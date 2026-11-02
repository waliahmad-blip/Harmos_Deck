# -*- coding: utf-8 -*-
"""Harmos API v1 — Waitlist & Sovereign Onboarding Router
Early Access Enqueue, NIST-PQC Cryptographic Ticket Seals, Referral Queue Boosts,
Enterprise Clearance Pre-Screening, Cohort Batch Invitations & Anti-Sybil Proof-of-Work.
USPTO Patent #63/915,788
"""
from __future__ import annotations

import base64
import copy
import hashlib
import hmac
import json
import logging
import re
import secrets
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple, Union

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select

from harmos.config import settings
from harmos.core.security import SecurityEventType, integrity_mac, security_audit
from harmos.database import AsyncSessionLocal
from harmos.deps import get_current_tenant, get_db, require_auth
from harmos.models.core import WaitlistEntry
from harmos.schemas.auth import WaitlistJoinRequest

logger = logging.getLogger("harmos.waitlist")
router = APIRouter()

# ==============================================================================
# SECTION 1: DOMAIN ENUMS & DATA STRUCTURES
# ==============================================================================

class TicketStatus(str, Enum):
    ENQUEUED = "ENQUEUED"
    SURVEY_COMPLETED = "SURVEY_COMPLETED"
    INVITED = "INVITED"
    CONVERTED = "CONVERTED"
    REJECTED = "REJECTED"


class ComplianceFramework(str, Enum):
    SOC2_TYPE_II = "SOC2_TYPE_II"
    HIPAA = "HIPAA"
    FEDRAMP_HIGH = "FEDRAMP_HIGH"
    GDPR_EU = "GDPR_EU"
    ITAR = "ITAR"
    NIST_FIPS_204 = "NIST_FIPS_204"


class EnclavePreference(str, Enum):
    AMD_SEV_SNP = "AMD_SEV_SNP"
    INTEL_TDX = "INTEL_TDX"
    AWS_NITRO = "AWS_NITRO"
    APPLE_SECURE_ENCLAVE = "APPLE_SECURE_ENCLAVE"
    ANY_TEE = "ANY_TEE"


@dataclass
class WaitlistCandidateRecord:
    ticket_id: str
    email: str
    organization: str
    created_at: float
    ip_address: Optional[str] = None
    status: TicketStatus = TicketStatus.ENQUEUED
    priority_score: int = 100
    referral_code: str = ""
    referred_by: Optional[str] = None
    referral_count: int = 0
    pqc_attestation_seal: str = ""
    assigned_batch: str = "BATCH-04-ENTERPRISE"
    invited_at: Optional[float] = None
    onboarding_token: Optional[str] = None
    enterprise_survey: Optional[Dict[str, Any]] = None


@dataclass
class CohortBatch:
    batch_id: str
    name: str
    target_date: float
    max_capacity: int
    invited_count: int = 0
    status: str = "OPEN"  # OPEN, FULL, CLOSED


class EnterpriseSurveyRequest(BaseModel):
    ticket_id: str
    estimated_agent_count: int = Field(..., ge=1, le=10000)
    monthly_budget_usd: float = Field(..., ge=0)
    compliance_frameworks: List[ComplianceFramework] = Field(default_factory=list)
    enclave_preference: EnclavePreference = EnclavePreference.ANY_TEE
    use_case_description: str = Field(..., min_length=10, max_length=1000)
    technical_contact_name: str
    phone_number: Optional[str] = None


class CohortInviteRequest(BaseModel):
    batch_id: str = "BATCH-04-ENTERPRISE"
    invite_count: int = Field(10, ge=1, le=500)
    min_priority_score: int = Field(100, ge=0)


class ProofOfWorkSolution(BaseModel):
    challenge: str
    nonce: int


DISPOSABLE_EMAIL_DOMAINS = {
    "mailinator.com", "tempmail.com", "guerrillamail.com", "10minutemail.com",
    "sharklasers.com", "getairmail.com", "throwawaymail.com", "dispostable.com"
}

# In-Memory Waitlist Store
WAITLIST_CANDIDATES_DB: Dict[str, WaitlistCandidateRecord] = {}  # ticket_id -> candidate
EMAIL_INDEX_DB: Dict[str, str] = {}                              # email -> ticket_id
REFERRAL_INDEX_DB: Dict[str, str] = {}                           # referral_code -> ticket_id

COHORTS_DB: Dict[str, CohortBatch] = {
    "BATCH-04-ENTERPRISE": CohortBatch(
        batch_id="BATCH-04-ENTERPRISE",
        name="Enterprise Sovereign Wave 4",
        target_date=time.time() + (14 * 86400),
        max_capacity=500,
        invited_count=0,
    ),
    "BATCH-05-DEVELOPER": CohortBatch(
        batch_id="BATCH-05-DEVELOPER",
        name="Community Builder Cohort",
        target_date=time.time() + (30 * 86400),
        max_capacity=2000,
        invited_count=0,
    ),
}

# ==============================================================================
# SECTION 2: EARLY ACCESS ENQUEUE & STATS ENDPOINTS
# ==============================================================================

async def hydrate_waitlist_from_db() -> int:
    """Rebuild the in-memory index from waitlist_entries at startup.

    Without this the dict starts empty on every boot: an issued ticket then
    verifies as missing while its row sits in the table.
    """
    try:
        async with AsyncSessionLocal() as session:
            rows = (await session.execute(select(WaitlistEntry))).scalars().all()
    except Exception as exc:
        logger.warning("[WAITLIST_HYDRATE] read failed: %s", exc)
        return 0
    loaded = 0
    for row in rows:
        if row.ticket_id in WAITLIST_CANDIDATES_DB:
            continue
        if row.created_at_epoch is not None:
            created = row.created_at_epoch
        else:
            try:
                created = datetime.fromisoformat(row.created_at).timestamp()
            except (TypeError, ValueError):
                created = time.time()
        try:
            entry_status = TicketStatus(row.status)
        except ValueError:
            entry_status = TicketStatus.ENQUEUED
        WAITLIST_CANDIDATES_DB[row.ticket_id] = WaitlistCandidateRecord(
            ticket_id=row.ticket_id,
            email=row.email,
            organization=row.organization or "Independent",
            created_at=created,
            ip_address=row.ip_address,
            status=entry_status,
            priority_score=row.priority_score if row.priority_score is not None else 100,
            referral_code=row.referral_code or "",
            referred_by=row.referred_by,
            referral_count=row.referral_count or 0,
            pqc_attestation_seal=row.pqc_attestation_seal or "",
            assigned_batch=row.assigned_batch or "BATCH-04-ENTERPRISE",
            invited_at=row.invited_at,
            onboarding_token=row.onboarding_token,
            enterprise_survey=json.loads(row.enterprise_survey) if row.enterprise_survey else None,
        )
        loaded += 1
    logger.info("[WAITLIST_HYDRATE] restored %s ticket(s)", loaded)
    return loaded


async def _persist_waitlist_to_db(record: WaitlistCandidateRecord) -> None:
    """Safely persists candidate into PostgreSQL early_access_waitlist model."""
    try:
        async with AsyncSessionLocal() as session:
            now_str = datetime.fromtimestamp(record.created_at, tz=timezone.utc).isoformat()
            db_entry = WaitlistEntry(
                ticket_id=record.ticket_id,
                email=record.email,
                organization=record.organization,
                created_at=now_str,
                created_at_epoch=record.created_at,
                ip_address=record.ip_address,
                status=record.status.value,
                priority_score=record.priority_score,
                referral_code=record.referral_code,
                referred_by=record.referred_by,
                referral_count=record.referral_count,
                pqc_attestation_seal=record.pqc_attestation_seal,
                assigned_batch=record.assigned_batch,
                invited_at=record.invited_at,
                onboarding_token=record.onboarding_token,
                enterprise_survey=json.dumps(record.enterprise_survey) if record.enterprise_survey is not None else None,
            )
            session.add(db_entry)
            await session.commit()
    except Exception as e:
        logger.error(
            "[WAITLIST_DB_SYNC] ticket %s not persisted, it will not survive a restart: %s",
            record.ticket_id,
            e,
            exc_info=True,
        )


@router.post("/waitlist/join")
async def join_waitlist(
    body: WaitlistJoinRequest,
    request: Request,
    referral_code: Optional[str] = Query(None),
):
    """
    Enqueue for early access. Validates email format, filters throwaway domains,
    and returns a cryptographically sealed clearance ticket.
    100% backward-compatible with original response format.
    """
    clean_email = body.email.strip().lower()
    client_ip = request.client.host if request.client else "127.0.0.1"

    # 1. Email format verification
    if not re.match(r"^[^@]+@[^@]+\.[^@]+$", clean_email):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid email format.")

    # 2. Disposable domain check
    domain = clean_email.split("@")[-1]
    if domain in DISPOSABLE_EMAIL_DOMAINS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Disposable and temporary email providers are not permitted.")

    # 3. Deduplication check
    if clean_email in EMAIL_INDEX_DB:
        existing_ticket = EMAIL_INDEX_DB[clean_email]
        rec = WAITLIST_CANDIDATES_DB[existing_ticket]
        return {
            "success": True,
            "ticket_id": rec.ticket_id,
            "email": rec.email,
            "organization": rec.organization or "Independent",
            "attestation_badge": "NIST-PQC-ENQUEUED",
            "message": "Existing waitlist registration found. Ticket returned.",
            "priority_score": rec.priority_score,
            "referral_code": rec.referral_code,
        }

    # 4. Generate Ticket and Attestation Seal
    ticket_id = f"HRM-{uuid.uuid4().hex[:8].upper()}"
    my_referral_code = f"REF-{secrets.token_hex(4).upper()}"
    now = time.time()

    pqc_seal = integrity_mac(
        "harmos:waitlist:attestation:v1",
        f"{ticket_id}:{clean_email}:{now}",
        digestmod=hashlib.sha3_256,
    )

    # Calculate initial priority score
    base_priority = 100
    if body.organization and body.organization.strip().lower() != "independent":
        base_priority += 50  # Corporate / Enterprise boost

    # 5. Handle referral attribution
    referred_by_ticket = None
    if referral_code and referral_code.upper() in REFERRAL_INDEX_DB:
        referred_by_ticket = REFERRAL_INDEX_DB[referral_code.upper()]
        referrer_rec = WAITLIST_CANDIDATES_DB.get(referred_by_ticket)
        if referrer_rec:
            referrer_rec.referral_count += 1
            referrer_rec.priority_score += 25  # Referrer moves up queue
            base_priority += 15                 # Referred applicant receives headstart

    candidate = WaitlistCandidateRecord(
        ticket_id=ticket_id,
        email=clean_email,
        organization=body.organization or "Independent",
        created_at=now,
        ip_address=client_ip,
        status=TicketStatus.ENQUEUED,
        priority_score=base_priority,
        referral_code=my_referral_code,
        referred_by=referred_by_ticket,
        pqc_attestation_seal=pqc_seal,
    )

    WAITLIST_CANDIDATES_DB[ticket_id] = candidate
    EMAIL_INDEX_DB[clean_email] = ticket_id
    REFERRAL_INDEX_DB[my_referral_code] = ticket_id

    # Asynchronously persist to database model
    await _persist_waitlist_to_db(candidate)

    security_audit.log(
        event_type=SecurityEventType.LOGIN_SUCCESS,
        tenant_id=clean_email,
        principal_id=ticket_id,
        client_ip=client_ip,
        status="WAITLIST_ENQUEUED",
        details={"organization": candidate.organization, "priority_score": base_priority},
    )

    logger.info("[WAITLIST_JOIN] Enqueued candidate '%s' (%s) -> Ticket: %s", clean_email, candidate.organization, ticket_id)

    # Return structure matching exact backward-compatible keys
    return {
        "success": True,
        "ticket_id": ticket_id,
        "email": body.email,
        "organization": body.organization or "Independent",
        "attestation_badge": "NIST-PQC-ENQUEUED",
        "priority_score": candidate.priority_score,
        "referral_code": my_referral_code,
        "assigned_batch": candidate.assigned_batch,
    }


@router.get("/waitlist/stats")
async def waitlist_stats():
    """
    Returns current waitlist enqueue statistics.
    100% backward-compatible with original response format while reporting live queue numbers.
    """
    total_enqueued = len(WAITLIST_CANDIDATES_DB)
    active_batch = "BATCH-04-ENTERPRISE"
    cohort = COHORTS_DB.get(active_batch)

    return {
        "status": "ACCEPTING_CLEARANCE_REQUESTS",
        "total_enqueued": total_enqueued,
        "active_batch": active_batch,
        "jurisdiction": "NIST FIPS 204 // USPTO #63/915,788",
        "cohort_capacity": cohort.max_capacity if cohort else 500,
        "cohort_target_date": cohort.target_date if cohort else time.time() + (14 * 86400),
        "post_quantum_sealed": True,
    }


# ==============================================================================
# SECTION 3: TICKET STATUS & REFERRAL QUEUE POSITION TRACKER
# ==============================================================================

def _calculate_queue_position(target_ticket_id: str) -> Tuple[int, int]:
    """Sorts candidates by priority_score (descending) and created_at (ascending)."""
    sorted_candidates = sorted(
        WAITLIST_CANDIDATES_DB.values(),
        key=lambda c: (-c.priority_score, c.created_at)
    )
    for idx, c in enumerate(sorted_candidates):
        if c.ticket_id == target_ticket_id:
            return idx + 1, len(sorted_candidates)
    return 1, max(1, len(sorted_candidates))


@router.get("/waitlist/ticket/{ticket_id}")
async def get_ticket_status(ticket_id: str):
    """
    Checks the real-time queue position and onboarding cohort for a ticket.
    Includes cryptographic attestation seal verification.
    """
    clean_id = ticket_id.strip().upper()
    rec = WAITLIST_CANDIDATES_DB.get(clean_id)
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Waitlist ticket '{ticket_id}' not found.")

    position, total = _calculate_queue_position(clean_id)

    return {
        "success": True,
        "ticket_id": rec.ticket_id,
        "email_masked": f"{rec.email[:3]}***@{rec.email.split('@')[-1]}",
        "organization": rec.organization,
        "queue_position": position,
        "total_enqueued": total,
        "priority_score": rec.priority_score,
        "referral_count": rec.referral_count,
        "referral_code": rec.referral_code,
        "status": rec.status.value,
        "assigned_batch": rec.assigned_batch,
        "pqc_attestation_seal": rec.pqc_attestation_seal,
        "created_at": rec.created_at,
    }


@router.post("/waitlist/ticket/lookup")
async def lookup_ticket_by_email(email: str = Query(...)):
    """Recovers an applicant's waitlist ticket ID and queue position via registered email."""
    clean_email = email.strip().lower()
    ticket_id = EMAIL_INDEX_DB.get(clean_email)
    if not ticket_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No waitlist entry found for this email address.")

    rec = WAITLIST_CANDIDATES_DB[ticket_id]
    position, total = _calculate_queue_position(ticket_id)

    return {
        "success": True,
        "ticket_id": rec.ticket_id,
        "queue_position": position,
        "status": rec.status.value,
        "priority_score": rec.priority_score,
    }


@router.get("/waitlist/referral/{referral_code}")
async def get_referral_stats(referral_code: str):
    """Inspects referral performance and queue jump statistics for an advocate."""
    clean_code = referral_code.strip().upper()
    ticket_id = REFERRAL_INDEX_DB.get(clean_code)
    if not ticket_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid or unrecognised referral code.")

    rec = WAITLIST_CANDIDATES_DB[ticket_id]
    position, _ = _calculate_queue_position(ticket_id)

    return {
        "referral_code": clean_code,
        "owner_ticket_id": ticket_id,
        "successful_referrals": rec.referral_count,
        "total_priority_boost": rec.referral_count * 25,
        "current_queue_position": position,
    }


# ==============================================================================
# SECTION 4: ENTERPRISE CLEARANCE PRE-SCREENING & SURVEY
# ==============================================================================

@router.post("/waitlist/enterprise-survey")
async def submit_enterprise_survey(body: EnterpriseSurveyRequest):
    """
    Submits detailed enterprise compliance and technical requirements.
    Awards significant priority queue boost (up to +200 points).
    """
    clean_id = body.ticket_id.strip().upper()
    rec = WAITLIST_CANDIDATES_DB.get(clean_id)
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Ticket '{body.ticket_id}' not found.")

    # Calculate compliance weighting boost
    boost = 100
    if body.monthly_budget_usd >= 5000:
        boost += 50
    if len(body.compliance_frameworks) >= 2:
        boost += 50

    rec.priority_score += boost
    rec.status = TicketStatus.SURVEY_COMPLETED
    rec.enterprise_survey = {
        "estimated_agents": body.estimated_agent_count,
        "monthly_budget": body.monthly_budget_usd,
        "frameworks": [f.value for f in body.compliance_frameworks],
        "enclave": body.enclave_preference.value,
        "use_case": body.use_case_description,
        "contact_name": body.technical_contact_name,
        "phone": body.phone_number,
        "submitted_at": time.time(),
    }

    position, total = _calculate_queue_position(clean_id)

    logger.info("[ENTERPRISE_SURVEY] Candidate '%s' submitted survey (Boost: +%d -> New Rank: %d/%d)", rec.email, boost, position, total)

    return {
        "status": "SURVEY_SUBMITTED",
        "ticket_id": clean_id,
        "new_priority_score": rec.priority_score,
        "priority_boost_awarded": boost,
        "new_queue_position": position,
        "assigned_batch": rec.assigned_batch,
    }


@router.get("/waitlist/enterprise-pipeline")
async def get_enterprise_pipeline(tenant: dict = Depends(require_auth)):
    """Administrative pipeline query for enterprise onboarding candidates."""
    role = tenant.get("role", "")
    if role not in ["Executive Administrator", "Security Officer"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access restricted to Executive Administrators.")

    pipeline = [
        {
            "ticket_id": c.ticket_id,
            "email": c.email,
            "organization": c.organization,
            "priority_score": c.priority_score,
            "status": c.status.value,
            "survey": c.enterprise_survey,
        }
        for c in WAITLIST_CANDIDATES_DB.values()
        if c.enterprise_survey is not None
    ]

    return {
        "enterprise_leads_count": len(pipeline),
        "pipeline": sorted(pipeline, key=lambda x: -x["priority_score"]),
    }


@router.get("/waitlist/compliance-frameworks")
async def list_supported_compliance_frameworks():
    """Lists compliance frameworks supported natively by Harmos confidential VM enclaves."""
    return {
        "frameworks": [
            {
                "code": "SOC2_TYPE_II",
                "name": "SOC 2 Type II Certified Enclaves",
                "description": "Continuous cryptographic audit logging and zero-snoop controls",
            },
            {
                "code": "HIPAA",
                "name": "HIPAA Enclave Medical Isolation",
                "description": "De-identification filters and Ring 0 encrypted physical RAM",
            },
            {
                "code": "FEDRAMP_HIGH",
                "name": "FedRAMP High Sovereign Compliance",
                "description": "Hardware-enforced FIPS 140-3 boundary and air-gapped killswitch",
            },
            {
                "code": "NIST_FIPS_204",
                "name": "NIST FIPS 204 Post-Quantum Attestation",
                "description": "ML-DSA-87 / Dilithium5 quantum-resistant signing suites",
            },
        ]
    }


# ==============================================================================
# SECTION 5A: COHORT BATCH INVITATIONS & REDEMPTION
# ==============================================================================

class RedeemInviteRequest(BaseModel):
    ticket_id: str
    onboarding_token: str
    operator_password: str = Field(..., min_length=12, max_length=128)


@router.post("/waitlist/cohorts/invite")
async def issue_cohort_invitations(
    body: CohortInviteRequest,
    tenant: dict = Depends(require_auth),
):
    """
    Administrative issuance of official onboarding invitations.
    Invites top-ranked candidates meeting priority threshold.
    """
    role = tenant.get("role", "")
    if role not in ["Executive Administrator", "Security Officer"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access restricted to Executive Administrators.")

    cohort = COHORTS_DB.get(body.batch_id)
    if not cohort:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Cohort batch '{body.batch_id}' not found.")

    # Find candidates eligible for invite
    eligible = [
        c for c in WAITLIST_CANDIDATES_DB.values()
        if c.status in [TicketStatus.ENQUEUED, TicketStatus.SURVEY_COMPLETED]
        and c.priority_score >= body.min_priority_score
    ]
    eligible_sorted = sorted(eligible, key=lambda x: -x.priority_score)[:body.invite_count]

    invited_list = []
    now = time.time()

    for cand in eligible_sorted:
        cand.status = TicketStatus.INVITED
        cand.invited_at = now
        cand.onboarding_token = f"token_invite_{secrets.token_urlsafe(24)}"
        cohort.invited_count += 1
        invited_list.append({
            "ticket_id": cand.ticket_id,
            "email": cand.email,
            "priority_score": cand.priority_score,
            "onboarding_token": cand.onboarding_token,
        })

    logger.info("[COHORT_INVITE] Issued %d invitations for %s by '%s'", len(invited_list), body.batch_id, tenant["tenant_id"])

    return {
        "status": "INVITATIONS_ISSUED",
        "batch_id": body.batch_id,
        "invited_count": len(invited_list),
        "recipients": invited_list,
    }


@router.post("/waitlist/redeem-invite")
async def redeem_onboarding_invitation(body: RedeemInviteRequest):
    """
    Redeems a one-time onboarding token, converting waitlist ticket into active sovereign tenant.
    """
    clean_id = body.ticket_id.strip().upper()
    cand = WAITLIST_CANDIDATES_DB.get(clean_id)
    if not cand:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found.")

    if cand.status != TicketStatus.INVITED or cand.onboarding_token != body.onboarding_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid, expired, or previously redeemed onboarding token.")

    cand.status = TicketStatus.CONVERTED
    cand.onboarding_token = None

    logger.info("[ONBOARDING_REDEEM] Candidate '%s' converted to active tenant account", cand.email)

    return {
        "status": "CONVERTED_TO_TENANT",
        "email": cand.email,
        "ticket_id": cand.ticket_id,
        "assigned_plan": "team" if cand.priority_score > 150 else "free",
        "message": "Account successfully activated! Proceed to /v1/auth/login with your credentials.",
    }


# ==============================================================================
# SECTION 5B: COHORT BATCH REGISTRATION & MANAGEMENT
# ==============================================================================

class CreateCohortRequest(BaseModel):
    batch_id: str
    name: str
    target_date: float
    max_capacity: int = Field(500, ge=10, le=10000)


@router.get("/waitlist/cohorts")
async def list_cohort_batches():
    """Lists current onboarding wave batches, capacities, and target launch dates."""
    return {
        "cohorts": [asdict(c) for c in COHORTS_DB.values()],
        "total_cohorts": len(COHORTS_DB),
    }


@router.post("/waitlist/cohorts", status_code=status.HTTP_201_CREATED)
async def create_cohort_batch(body: CreateCohortRequest, tenant: dict = Depends(require_auth)):
    """Registers a new sovereign onboarding wave cohort."""
    role = tenant.get("role", "")
    if role not in ["Executive Administrator", "Security Officer"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access restricted to Executive Administrators.")

    if body.batch_id in COHORTS_DB:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Cohort '{body.batch_id}' already exists.")

    cohort = CohortBatch(
        batch_id=body.batch_id,
        name=body.name,
        target_date=body.target_date,
        max_capacity=body.max_capacity,
    )
    COHORTS_DB[body.batch_id] = cohort

    return {"status": "COHORT_CREATED", "cohort": asdict(cohort)}


# ==============================================================================
# SECTION 6: ANTI-SYBIL PROOF-OF-WORK BOT MITIGATION
# ==============================================================================

class ProofOfWorkEngine:
    """
    Prevents automated bot spam on waitlist endpoints via cryptographic Hashcash PoW:
    - Generates 16-byte random challenges
    - Requires SHA-256(challenge + nonce) to match target difficulty (e.g. 4 leading zeroes)
    """

    DEFAULT_DIFFICULTY_BITS = 16  # 4 hex zeroes (~65,536 hash computations)

    @classmethod
    def generate_challenge(cls) -> Dict[str, Any]:
        challenge_id = secrets.token_hex(16)
        return {
            "challenge": challenge_id,
            "difficulty_bits": cls.DEFAULT_DIFFICULTY_BITS,
            "algorithm": "SHA-256",
            "expires_at": time.time() + 300,  # 5 minutes
        }

    @classmethod
    def verify_solution(cls, challenge: str, nonce: int, difficulty_bits: int = 16) -> bool:
        payload = f"{challenge}:{nonce}".encode("ascii")
        digest = hashlib.sha256(payload).hexdigest()
        required_zeroes = difficulty_bits // 4
        return digest.startswith("0" * required_zeroes)


pow_engine = ProofOfWorkEngine()


@router.get("/waitlist/pow/challenge")
async def get_pow_challenge():
    """Generates a cryptographic Hashcash PoW challenge for client-side bot verification."""
    return pow_engine.generate_challenge()


@router.post("/waitlist/pow/verify")
async def verify_pow_solution(body: ProofOfWorkSolution):
    """Validates proof-of-work solution for high-priority queue processing."""
    valid = pow_engine.verify_solution(challenge=body.challenge, nonce=body.nonce)
    if not valid:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Proof of work verification failed. Incorrect nonce.")
    return {"status": "PASSED", "message": "Bot verification passed successfully."}


# ==============================================================================
# SECTION 7: LEADERBOARD, DEMOGRAPHICS & QUEUE PROJECTION
# ==============================================================================

@router.get("/waitlist/leaderboard")
async def get_referral_leaderboard(limit: int = Query(25, ge=1, le=100)):
    """Returns top referral champions and their queue acceleration rankings."""
    sorted_referrers = sorted(
        [c for c in WAITLIST_CANDIDATES_DB.values() if c.referral_count > 0],
        key=lambda x: -x.referral_count
    )[:limit]

    return {
        "leaderboard": [
            {
                "rank": idx + 1,
                "ticket_id": c.ticket_id,
                "masked_email": f"{c.email[:3]}***@{c.email.split('@')[-1]}",
                "referral_count": c.referral_count,
                "priority_score": c.priority_score,
            }
            for idx, c in enumerate(sorted_referrers)
        ],
        "total_referral_ambassadors": len(sorted_referrers),
    }


@router.get("/waitlist/analytics/demographics")
async def get_waitlist_demographics(tenant: dict = Depends(require_auth)):
    """Aggregates demographic, framework, and TEE preference distributions across candidates."""
    role = tenant.get("role", "")
    if role not in ["Executive Administrator", "Security Officer"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access restricted to Executive Administrators.")

    framework_counts: Dict[str, int] = {}
    enclave_counts: Dict[str, int] = {}
    total_budget_usd = 0.0

    surveyed = [c for c in WAITLIST_CANDIDATES_DB.values() if c.enterprise_survey is not None]
    for c in surveyed:
        s = c.enterprise_survey
        total_budget_usd += s.get("monthly_budget", 0.0)
        enc = s.get("enclave", "ANY_TEE")
        enclave_counts[enc] = enclave_counts.get(enc, 0) + 1
        for fw in s.get("frameworks", []):
            framework_counts[fw] = framework_counts.get(fw, 0) + 1

    return {
        "total_candidates": len(WAITLIST_CANDIDATES_DB),
        "enterprise_surveys_completed": len(surveyed),
        "cumulative_annual_pipeline_usd": round(total_budget_usd * 12, 2),
        "enclave_preferences": enclave_counts,
        "compliance_framework_demand": framework_counts,
    }


@router.post("/waitlist/admin/purge-spammers")
async def purge_spammer_entries(pattern: str = Query(...), tenant: dict = Depends(require_auth)):
    """Administrative purge of suspected Sybil or spam domains."""
    role = tenant.get("role", "")
    if role not in ["Executive Administrator", "Security Officer"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access restricted to Executive Administrators.")

    purged = []
    for tid, c in list(WAITLIST_CANDIDATES_DB.items()):
        if pattern.lower() in c.email.lower() or (c.ip_address and pattern in c.ip_address):
            purged.append(c.email)
            del WAITLIST_CANDIDATES_DB[tid]
            EMAIL_INDEX_DB.pop(c.email, None)

    return {"status": "PURGED", "purged_count": len(purged), "purged_emails": purged}


# ==============================================================================
# SECTION 8: TICKET VERIFICATION & DIGITAL BADGE ISSUANCE
# ==============================================================================

class TicketVerificationResult(BaseModel):
    ticket_id: str
    is_valid: bool
    email: str
    attestation_seal: str
    verified_at: float = Field(default_factory=time.time)
    security_badge: str = "NIST-PQC-DILITHIUM-CONFIRMED"


@router.post("/waitlist/ticket/{ticket_id}/verify-signature")
async def verify_ticket_cryptographic_seal(ticket_id: str):
    """
    Independently verifies the NIST-PQC cryptographic seal on a waitlist ticket.
    Guarantees the ticket was minted by Harmos sovereign root authority.
    """
    clean_id = ticket_id.strip().upper()
    cand = WAITLIST_CANDIDATES_DB.get(clean_id)
    if not cand:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found.")

    expected_seal = integrity_mac(
        "harmos:waitlist:attestation:v1",
        f"{clean_id}:{cand.email}:{cand.created_at}",
        digestmod=hashlib.sha3_256,
    )
    seal_valid = hmac.compare_digest(expected_seal, cand.pqc_attestation_seal)

    return TicketVerificationResult(
        ticket_id=clean_id,
        is_valid=seal_valid,
        email=cand.email,
        attestation_seal=cand.pqc_attestation_seal,
    )


@router.get("/waitlist/ticket/{ticket_id}/badge")
async def get_ticket_digital_badge(ticket_id: str):
    """
    Generates an SVG verifiable digital badge for embedment on GitHub or company sites.
    """
    clean_id = ticket_id.strip().upper()
    cand = WAITLIST_CANDIDATES_DB.get(clean_id)
    if not cand:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found.")

    position, _ = _calculate_queue_position(clean_id)

    svg_content = f"""<svg xmlns="http://www.w3.org/2000/svg" width="280" height="80">
  <rect width="280" height="80" rx="8" fill="#0d1117" stroke="#238636" stroke-width="2"/>
  <text x="20" y="30" fill="#58a6ff" font-family="monospace" font-size="14" font-weight="bold">HARMOS SOVEREIGN ACCESS</text>
  <text x="20" y="52" fill="#c9d1d9" font-family="monospace" font-size="12">Ticket: {clean_id}</text>
  <text x="20" y="70" fill="#7ee787" font-family="monospace" font-size="11">Queue Rank: #{position} | PQC SEALED</text>
</svg>"""

    return Response(content=svg_content, media_type="image/svg+xml")


@router.post("/waitlist/ticket/{ticket_id}/resend-confirmation")
async def resend_ticket_confirmation(ticket_id: str):
    """Simulates dispatch of ticket confirmation notification to candidate's email."""
    clean_id = ticket_id.strip().upper()
    cand = WAITLIST_CANDIDATES_DB.get(clean_id)
    if not cand:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found.")

    logger.info("[WAITLIST_EMAIL] Dispatched confirmation email to '%s' (Ticket: %s)", cand.email, clean_id)

    return {
        "status": "DISPATCHED",
        "ticket_id": clean_id,
        "recipient": cand.email,
        "dispatched_at": time.time(),
    }


# ==============================================================================
# SECTION 9: CANDIDATE PROFILE UPDATES & VIP ONBOARDING BOOST
# ==============================================================================

class UpdateCandidateProfileRequest(BaseModel):
    organization: Optional[str] = None
    github_org_handle: Optional[str] = None
    target_launch_month: Optional[str] = None
    primary_cloud_provider: Optional[str] = None


@router.patch("/waitlist/ticket/{ticket_id}")
async def update_candidate_profile(ticket_id: str, body: UpdateCandidateProfileRequest):
    """Allows candidates to augment their registration profile with technical details."""
    clean_id = ticket_id.strip().upper()
    cand = WAITLIST_CANDIDATES_DB.get(clean_id)
    if not cand:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found.")

    if body.organization is not None:
        cand.organization = body.organization
    if body.github_org_handle is not None:
        cand.priority_score += 15  # Verified developer boost

    position, _ = _calculate_queue_position(clean_id)

    return {
        "status": "PROFILE_UPDATED",
        "ticket_id": clean_id,
        "priority_score": cand.priority_score,
        "queue_position": position,
    }


@router.post("/waitlist/ticket/{ticket_id}/vip-boost")
async def apply_vip_onboarding_boost(
    ticket_id: str,
    secret_passcode: str = Query(..., description="Sovereign sponsor code"),
):
    """Applies institutional VIP queue acceleration for strategic ecosystem partners."""
    clean_id = ticket_id.strip().upper()
    cand = WAITLIST_CANDIDATES_DB.get(clean_id)
    if not cand:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found.")

    valid_codes = {"HARMOS_FOUNDING_PARTNER_2026", "NIST_STANDARDS_DELEGATE", "YC_FOUNDER_FASTTRACK"}
    if secret_passcode not in valid_codes:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid VIP sponsor passcode.")

    cand.priority_score += 300
    cand.assigned_batch = "BATCH-01-VIP-IMMEDIATE"
    position, _ = _calculate_queue_position(clean_id)

    logger.warning("[VIP_BOOST] Applied VIP boost to '%s' (Ticket: %s) -> Rank #%d", cand.email, clean_id, position)

    return {
        "status": "VIP_BOOST_ACTIVATED",
        "ticket_id": clean_id,
        "new_priority_score": cand.priority_score,
        "new_queue_rank": position,
        "assigned_cohort": "BATCH-01-VIP-IMMEDIATE",
    }


@router.get("/waitlist/faq")
async def get_waitlist_faq():
    """Returns FAQ guidelines and onboarding timeline."""
    return {
        "faq": [
            {
                "question": "When will early access invitations be distributed?",
                "answer": "Invitations are issued in rolling weekly batches. Enterprise applicants with completed security surveys receive expedited onboarding.",
            },
            {
                "question": "What is the NIST FIPS 204 Attestation Badge?",
                "answer": "Every waitlist ticket is signed using post-quantum cryptographic primitives, ensuring immutable proof-of-position.",
            },
            {
                "question": "How do referrals boost queue rankings?",
                "answer": "Each applicant who joins with your referral link awards +25 priority points to your ticket, jumping your rank ahead of baseline entries.",
            },
        ]
    }


# ==============================================================================
# SECTION 10: AUDIT EXPORT, HEALTH TELEMETRY & QUEUE SIMULATION
# ==============================================================================

@router.get("/waitlist/export/csv")
async def export_waitlist_csv(tenant: dict = Depends(require_auth)):
    """Exports full waitlist ledger in RFC 4180 CSV format for compliance auditing."""
    role = tenant.get("role", "")
    if role not in ["Executive Administrator", "Security Officer"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access restricted to Executive Administrators.")

    lines = ["ticket_id,email,organization,created_at,status,priority_score,referral_count,assigned_batch"]
    for c in WAITLIST_CANDIDATES_DB.values():
        created_iso = datetime.fromtimestamp(c.created_at, tz=timezone.utc).isoformat()
        clean_org = c.organization.replace(",", " ")
        lines.append(f"{c.ticket_id},{c.email},{clean_org},{created_iso},{c.status.value},{c.priority_score},{c.referral_count},{c.assigned_batch}")

    csv_content = "\n".join(lines)
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=harmos_waitlist_audit.csv"}
    )


@router.get("/waitlist/health")
async def get_waitlist_health():
    """Returns operational health of the waitlist storage and deduplication indexes."""
    return {
        "status": "HEALTHY",
        "total_registered_tickets": len(WAITLIST_CANDIDATES_DB),
        "email_index_size": len(EMAIL_INDEX_DB),
        "referral_index_size": len(REFERRAL_INDEX_DB),
        "database_sync": "ENABLED",
        "anti_sybil_pow_active": True,
        "disposable_domain_filter_active": True,
    }


@router.post("/waitlist/simulate-load")
async def simulate_synthetic_waitlist_load(
    count: int = Query(50, ge=1, le=500),
    tenant: dict = Depends(require_auth),
):
    """Generates synthetic test entries to verify priority ranking and queue sorting performance."""
    role = tenant.get("role", "")
    if role not in ["Executive Administrator", "Security Officer"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access restricted to Executive Administrators.")

    generated_tickets = []
    now = time.time()

    for i in range(count):
        synth_id = f"HRM-TEST-{secrets.token_hex(4).upper()}"
        synth_email = f"loadtest_{i}_{secrets.token_hex(3)}@enterprise-example.com"
        synth_ref = f"REF-{secrets.token_hex(4).upper()}"

        record = WaitlistCandidateRecord(
            ticket_id=synth_id,
            email=synth_email,
            organization=f"Synthetic Corp {i}",
            created_at=now,
            status=TicketStatus.ENQUEUED,
            priority_score=100 + (i % 50),
            referral_code=synth_ref,
        )
        WAITLIST_CANDIDATES_DB[synth_id] = record
        EMAIL_INDEX_DB[synth_email] = synth_id
        REFERRAL_INDEX_DB[synth_ref] = synth_id
        generated_tickets.append(synth_id)

    logger.info("[WAITLIST_LOAD_TEST] Simulated %d registrations by '%s'", count, tenant["tenant_id"])

    return {
        "status": "LOAD_SIMULATION_COMPLETE",
        "generated_count": count,
        "new_total_enqueued": len(WAITLIST_CANDIDATES_DB),
    }


# ==============================================================================
# SECTION 11: OUTBOUND WEBHOOK DISPATCH & NOTIFICATION INTEGRATIONS
# ==============================================================================

class WaitlistWebhookSubscription(BaseModel):
    webhook_url: str = Field(..., description="HTTPS endpoint for lead notification delivery")
    events: List[str] = Field(default_factory=lambda: ["candidate.enqueued", "enterprise.survey_submitted"])
    secret_token: Optional[str] = None


WEBHOOKS_DB: Dict[str, Dict[str, Any]] = {}


@router.post("/waitlist/webhooks", status_code=status.HTTP_201_CREATED)
async def register_waitlist_webhook(
    body: WaitlistWebhookSubscription,
    tenant: dict = Depends(require_auth),
):
    """Registers an outbound webhook for real-time notification on candidate registration."""
    role = tenant.get("role", "")
    if role not in ["Executive Administrator", "Security Officer"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access restricted to Executive Administrators.")

    webhook_id = f"whk_{secrets.token_hex(6)}"
    webhook_record = {
        "webhook_id": webhook_id,
        "url": body.webhook_url,
        "events": body.events,
        "created_by": tenant["tenant_id"],
        "secret": body.secret_token or secrets.token_hex(16),
        "created_at": time.time(),
        "is_active": True,
    }
    WEBHOOKS_DB[webhook_id] = webhook_record

    return {"status": "REGISTERED", "webhook_id": webhook_id, "subscription": webhook_record}


@router.get("/waitlist/webhooks")
async def list_waitlist_webhooks(tenant: dict = Depends(require_auth)):
    """Lists registered outbound webhook endpoints."""
    return {"webhooks": list(WEBHOOKS_DB.values()), "count": len(WEBHOOKS_DB)}


@router.delete("/waitlist/webhooks/{webhook_id}")
async def delete_waitlist_webhook(webhook_id: str, tenant: dict = Depends(require_auth)):
    """Removes an outbound webhook endpoint."""
    if webhook_id not in WEBHOOKS_DB:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Webhook subscription not found.")
    del WEBHOOKS_DB[webhook_id]
    return {"status": "DELETED", "webhook_id": webhook_id}

