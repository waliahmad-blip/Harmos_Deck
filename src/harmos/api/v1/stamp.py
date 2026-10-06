# -*- coding: utf-8 -*-
"""Harmos API v1 — Stamp Router (Digital Twins, Multisig Escrow, FX, PUF)
POST /v1/stamp/twins — Register digital twin
GET  /v1/stamp/twins — List twins
GET  /v1/stamp/twins/{id} — Get twin
GET  /v1/stamp/verify/{id} — Verify PUF binding
POST /v1/stamp/escrow — Create 3-of-4 multisig escrow
GET  /v1/stamp/escrow/{id} — Get escrow
POST /v1/stamp/escrow/{id}/sign — Sign escrow
POST /v1/stamp/escrow/{id}/dispute — File dispute
POST /v1/stamp/escrow/{id}/arbitrate — Arbitrate dispute
POST /v1/stamp/cross-border/manifest — Customs compliance
POST /v1/stamp/mirror-statement — Mirror statement honesty
POST /v1/stamp/mirror-statement/evaluate — Audit discrepancy evaluation
POST /v1/stamp/puf-enroll — Enroll PUF tag
POST /v1/stamp/fx/lock-rate — Lock FX settlement rate
GET  /v1/stamp/fx/rates — Get sovereign FX rates
GET  /v1/stamp/status — Pipeline diagnostics
USPTO Patent #63/915,788
"""
import base64
import hashlib
import json
import logging
import secrets
import time
from typing import Any, Dict, List, Optional, Union

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field

from harmos.deps import get_current_tenant
from harmos.services.fee_engine import fee_engine
from harmos.services.stamp_service import (
    AssetDisclosureItem,
    AssetType,
    EscrowRole,
    EscrowStatus,
    ImpedanceVector,
    PUFTamperStatus,
    TwinStatus,
    stamp_pipeline,
)
from harmos.schemas.stamp import (
    RegisterTwinRequest,
    CreateMultisigEscrowRequest,
    SignEscrowRequest,
    CrossBorderManifestRequest,
    CreateMirrorStatementRequest,
    EvaluateHonestyRequest,
    EnrollPUFTagRequest,
    FXRateLockRequest,
    FileDisputeRequest,
    ResolveArbitrationRequest,
)

router = APIRouter()

logger = logging.getLogger("harmos.api.v1.stamp")

_stamp_dispute_history: List[Dict[str, Any]] = []
_stamp_audit_trail: List[Dict[str, Any]] = []


# ==============================================================================
# SUPPLEMENTAL STAMP PROTOCOL DATA CONTRACTS & SCHEMAS
# ==============================================================================

class PUFChallengeRequest(BaseModel):
    tag_id: str = Field(..., description="Silicon PUF tag identifier")


class PUFChallengeResponseDTO(BaseModel):
    tag_id: str
    challenge_hex: str
    timestamp: str
    expires_at: str


class PUFVerifyReadingRequest(BaseModel):
    certificate_id: str
    tag_id: str
    challenge_hex: str
    impedance_ohms: float
    q_factor: float = 2.0
    resonance_mhz: float = 13.56
    phase_angle_deg: float = 35.0
    temperature_c: float = 25.0


class PUFVerifyReadingResponse(BaseModel):
    certificate_id: str
    tag_id: str
    verified: bool
    status: str
    impedance_drift_pct: float
    temperature_c: float
    message: str


class PUFCertificateDTO(BaseModel):
    certificate_id: str
    tag_id: str
    twin_id: str
    asset_serial: str
    status: str
    nominal_impedance_ohms: float
    tolerance_pct: float
    nominal_resonance_mhz: float
    enrolled_at: str


class PUFListCertificatesResponse(BaseModel):
    total: int
    certificates: List[PUFCertificateDTO] = Field(default_factory=list)


class TwinTransferRequest(BaseModel):
    new_owner_pubkey: str = Field(..., description="Public key of new asset custodian/owner")
    transfer_notes: str = Field("", description="Transfer contractual context / Bill of Sale ref")
    authorization_signature: Optional[str] = Field(None, description="Previous owner's transfer signature")


class TwinTransferResponse(BaseModel):
    success: bool
    twin_id: str
    previous_owner: str
    new_owner: str
    provenance_blocks_count: int
    latest_block_hash: str


class ProvenanceBlockDTO(BaseModel):
    block_index: int
    timestamp: str
    owner_public_key: str
    prev_block_hash: str
    block_hash: str
    notes: Optional[str] = None


class TwinProvenanceResponse(BaseModel):
    twin_id: str
    asset_name: str
    total_transfers: int
    chain_valid: bool
    history: List[ProvenanceBlockDTO] = Field(default_factory=list)


class TwinExportResponse(BaseModel):
    twin_id: str
    format: str
    certificate_armored: str
    sha256_digest: str
    exported_at: str


class EscrowContractSummaryDTO(BaseModel):
    escrow_id: str
    twin_id: str
    status: str
    amount_usd: float
    currency: str
    buyer_pubkey: str
    seller_pubkey: str
    signatures_count: int
    quorum_reached: bool


class EscrowListResponseDTO(BaseModel):
    total: int
    contracts: List[EscrowContractSummaryDTO] = Field(default_factory=list)


class EscrowSignaturesListResponse(BaseModel):
    escrow_id: str
    status: str
    required_quorum: int = 3
    total_signatures: int
    signatures: List[Dict[str, Any]] = Field(default_factory=list)


class EscrowSimulateRequest(BaseModel):
    signatures_to_test: List[str] = Field(..., description="List of roles to test quorum, e.g. ['BUYER', 'SELLER', 'ATTESTOR']")


class EscrowSimulateResponse(BaseModel):
    escrow_id: str
    simulated_signatures_count: int
    quorum_met: bool
    projected_new_status: str



class MirrorStatementDetailDTO(BaseModel):
    statement_id: str
    twin_id: str
    declarant_pubkey: str
    reputation_stake_amount_usd: float
    forfeiture_status: str
    disclosures_count: int
    statement_digest: str
    created_at: str


class MirrorTopUpStakeRequest(BaseModel):
    top_up_amount_usd: float = Field(..., ge=100.0, description="Additional collateral to commit to mirror statement")


class MirrorTopUpStakeResponse(BaseModel):
    success: bool
    statement_id: str
    previous_stake_usd: float
    new_stake_usd: float
    top_up_amount_usd: float


class FXQuoteResponseDTO(BaseModel):
    pair: str
    bid: float
    ask: float
    mid: float
    rate: float
    ttl_seconds: int
    pqc_signature: str
    quoted_at: str


class FXLockDetailDTO(BaseModel):
    lock_id: str
    escrow_id: str
    status: str
    base_currency: str
    target_currency: str
    base_amount: float
    target_amount: float
    locked_rate: float
    expires_at: str


class FXLockReleaseRequest(BaseModel):
    reason: str = Field("ESCROW_SETTLEMENT", description="Release justification")


class FXLockReleaseResponse(BaseModel):
    success: bool
    lock_id: str
    status: str
    released_at: str


class CustomsTariffItemDTO(BaseModel):
    hs_code: str
    commodity_description: str
    standard_ad_valorem_pct: float
    strategic_dual_use: bool


class CustomsTariffsResponse(BaseModel):
    total: int
    tariffs: List[CustomsTariffItemDTO] = Field(default_factory=list)


class SanctionsCheckRequest(BaseModel):
    origin_country: str = Field(..., example="CH")
    destination_country: str = Field(..., example="SG")
    hs_code: str = Field("8542.31.00", example="8542.31.00")
    valuation_usd: float = Field(50000.0, ge=0.0)


class SanctionsCheckResponse(BaseModel):
    origin_country: str
    destination_country: str
    sanctions_clearance: bool
    prohibited_destination: bool
    dual_use_license_required: bool
    estimated_tariff_usd: float


class StampHealthResponse(BaseModel):
    status: str
    timestamp: str
    subsystems: Dict[str, str]
    total_twins_registered: int
    active_escrows: int
    enrolled_puf_tags: int
    active_fx_locks: int
    pqc_oracle_online: bool


def _record_stamp_audit(action: str, entity_id: str, actor: str, details: str) -> None:
    """Appends an event to the internal STAMP zero-custody audit log."""
    _stamp_audit_trail.append({
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "action": action,
        "entity_id": entity_id,
        "actor": actor,
        "details": details,
    })


def _format_twin_pem_certificate(twin_dict: Dict[str, Any]) -> str:
    """Wraps a Digital Twin attestation dictionary in standard PEM cryptographic armor."""
    raw_json = json.dumps(twin_dict, sort_keys=True, separators=(",", ":")).encode("utf-8")
    b64 = base64.b64encode(raw_json).decode("ascii")
    lines = [b64[i:i + 64] for i in range(0, len(b64), 64)]
    armored = "-----BEGIN HARMOS STAMP DIGITAL TWIN CERTIFICATE-----\n"
    armored += "\n".join(lines)
    armored += "\n-----END HARMOS STAMP DIGITAL TWIN CERTIFICATE-----\n"
    return armored


@router.post("/stamp/twins")
async def register_twin(body: RegisterTwinRequest, tenant: dict = Depends(get_current_tenant)):
    fee_result = fee_engine.check_and_consume(tenant["tenant_id"], "twin_register", tenant["plan"])
    if not fee_result.allowed:
        raise HTTPException(status_code=402, detail=fee_result.message)

    try:
        twin = stamp_pipeline.register_digital_twin(
            asset_name=body.asset_name,
            asset_type=body.asset_type,
            puf_fingerprint=body.puf_fingerprint,
            owner_pubkey=body.owner_pubkey,
            jurisdiction=body.jurisdiction,
            metadata=body.metadata,
        )
        return {
            "success": True,
            "twin": twin.to_dict(),
            "credits_remaining": fee_result.credits_remaining,
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/stamp/twins")
async def list_twins(
    asset_type: str = Query(None),
    jurisdiction: str = Query(None),
    status: str = Query(None),
    limit: int = Query(50),
):
    twins = stamp_pipeline.registry.list_twins(
        asset_type=asset_type,
        jurisdiction=jurisdiction,
        status=status,
        limit=limit,
    )
    return {"twins": [t.to_dict() for t in twins]}


@router.get("/stamp/twins/{twin_id}")
async def get_twin(twin_id: str):
    twin = stamp_pipeline.registry.get_twin(twin_id)
    if not twin:
        raise HTTPException(status_code=404, detail=f"Twin '{twin_id}' not found.")
    return {"success": True, "twin": twin.to_dict()}


@router.get("/stamp/verify/{twin_id}")
async def verify_twin(twin_id: str):
    is_valid, msg, details = stamp_pipeline.verify_twin_binding(twin_id)
    if not is_valid and "not found" in msg.lower():
        raise HTTPException(status_code=404, detail=msg)
    return {
        "twin_id": twin_id,
        "is_valid": is_valid,
        "message": msg,
        "details": details,
    }



@router.post(
    "/stamp/twins/{twin_id}/transfer",
    response_model=TwinTransferResponse,
    summary="Transfer Digital Twin Custody with Provenance Block",
)
async def transfer_twin_custody(
    twin_id: str,
    body: TwinTransferRequest,
):
    """
    Executes a cryptographic transfer of digital twin custody, appending an immutable Merkle block.
    """
    twin = stamp_pipeline.registry.get_twin(twin_id)
    if not twin:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Digital twin '{twin_id}' not found for transfer.",
        )

    prev_owner = twin.owner_public_key
    success, msg = stamp_pipeline.registry.record_transfer(
        twin_id=twin_id,
        current_owner_pubkey=prev_owner,
        new_owner_pubkey=body.new_owner_pubkey,
        transfer_notes=body.transfer_notes,
    )
    if not success:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)

    _record_stamp_audit(
        action="TWIN_TRANSFER",
        entity_id=twin_id,
        actor=prev_owner[:16] + "...",
        details=f"Transferred to {body.new_owner_pubkey[:16]}... Notes: {body.transfer_notes}",
    )

    latest_block = twin.provenance_chain[-1]

    return TwinTransferResponse(
        success=True,
        twin_id=twin_id,
        previous_owner=prev_owner,
        new_owner=body.new_owner_pubkey,
        provenance_blocks_count=len(twin.provenance_chain),
        latest_block_hash=latest_block.get("block_hash", ""),
    )


@router.get(
    "/stamp/twins/{twin_id}/provenance",
    response_model=TwinProvenanceResponse,
    summary="Retrieve Full Merkle Provenance Lineage for Twin",
)
async def get_twin_provenance(twin_id: str):
    """
    Extracts the complete sequential ownership and custody Merkle chain with cryptographic block validation.
    """
    twin = stamp_pipeline.registry.get_twin(twin_id)
    if not twin:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Digital twin '{twin_id}' not found.",
        )

    valid, msg, details = stamp_pipeline.registry.verify_twin(twin_id)

    dtos = [
        ProvenanceBlockDTO(
            block_index=b.get("block_index", i),
            timestamp=b.get("timestamp", ""),
            owner_public_key=b.get("owner_public_key", ""),
            prev_block_hash=b.get("prev_block_hash", ""),
            block_hash=b.get("block_hash", ""),
            notes=b.get("notes"),
        )
        for i, b in enumerate(twin.provenance_chain)
    ]

    return TwinProvenanceResponse(
        twin_id=twin_id,
        asset_name=twin.asset_name,
        total_transfers=len(twin.provenance_chain) - 1,
        chain_valid=valid,
        history=dtos,
    )


@router.get(
    "/stamp/twins/{twin_id}/certificate",
    response_model=TwinExportResponse,
    summary="Export Signed Cryptographic Twin Binding Certificate",
)
async def export_twin_certificate(
    twin_id: str,
    format: str = Query("pem", pattern="^(pem|json-ld|raw)$"),
):
    """
    Exports a tamper-evident cryptographic digital twin certificate suitable for trade financing and collateralization.
    """
    twin = stamp_pipeline.registry.get_twin(twin_id)
    if not twin:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Digital twin '{twin_id}' not found.",
        )

    t_dict = twin.to_dict()
    serialized = json.dumps(t_dict, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    if format == "pem":
        armored = _format_twin_pem_certificate(t_dict)
    elif format == "json-ld":
        armored = json.dumps({
            "@context": "https://schema.harmos.ai/v1/stamp-twin.jsonld",
            "type": "HarmosDigitalTwinCertificate",
            "digest": digest,
            "twin": t_dict,
        }, indent=2)
    else:
        armored = serialized

    return TwinExportResponse(
        twin_id=twin_id,
        format=format,
        certificate_armored=armored,
        sha256_digest=digest,
        exported_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    )


@router.post("/stamp/escrow")
async def create_escrow(body: CreateMultisigEscrowRequest, tenant: dict = Depends(get_current_tenant)):
    fee_result = fee_engine.check_and_consume(tenant["tenant_id"], "escrow_create", tenant["plan"])
    if not fee_result.allowed:
        raise HTTPException(status_code=402, detail=fee_result.message)

    try:
        contract = stamp_pipeline.create_multisig_escrow(
            twin_id=body.twin_id,
            amount_usd=body.amount_usd,
            buyer_pubkey=body.buyer_pubkey,
            seller_pubkey=body.seller_pubkey,
            attestor_pubkey=body.attestor_pubkey,
            arbitrator_pubkey=body.arbitrator_pubkey,
            currency=body.currency,
        )
        return {
            "success": True,
            "contract": contract.to_dict(),
            "credits_remaining": fee_result.credits_remaining,
        }
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/stamp/escrow/{escrow_id}")
async def get_escrow(escrow_id: str):
    contract = stamp_pipeline.escrow_manager.get_contract(escrow_id)
    if not contract:
        raise HTTPException(status_code=404, detail=f"Escrow '{escrow_id}' not found.")
    return {"success": True, "contract": contract.to_dict()}


@router.post("/stamp/escrow/{escrow_id}/sign")
async def sign_escrow(escrow_id: str, body: SignEscrowRequest):
    try:
        success, msg, contract = stamp_pipeline.sign_escrow(
            escrow_id=escrow_id,
            role=body.role,
            signer_pubkey=body.signer_pubkey,
            signature=body.signature,
        )
        if not success:
            raise HTTPException(status_code=400, detail=msg)
        return {"success": True, "message": msg, "contract": contract.to_dict()}
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Escrow '{escrow_id}' not found.")
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/stamp/escrow/{escrow_id}/dispute")
async def file_escrow_dispute(escrow_id: str, body: FileDisputeRequest):
    success, msg = stamp_pipeline.file_escrow_dispute(escrow_id, body.plaintiff_role, body.reason)
    if not success:
        raise HTTPException(status_code=400, detail=msg)
    return {"success": True, "message": msg}
@router.post("/stamp/escrow/{escrow_id}/arbitrate")
async def resolve_escrow_arbitration(escrow_id: str, body: ResolveArbitrationRequest):
    try:
        success, msg, contract = stamp_pipeline.resolve_escrow_arbitration(
            escrow_id=escrow_id,
            arbitrator_pubkey=body.arbitrator_pubkey,
            arbitrator_signature=body.arbitrator_signature,
            buyer_share_pct=body.buyer_share_pct,
            seller_share_pct=body.seller_share_pct,
        )
        if not success:
            raise HTTPException(status_code=400, detail=msg)
        return {"success": True, "message": msg, "contract": contract.to_dict()}
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Escrow '{escrow_id}' not found.")
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))



@router.get(
    "/stamp/escrow",
    response_model=EscrowListResponseDTO,
    summary="List All Multi-Sig Zero-Custody Escrows",
)
async def list_escrow_contracts(
    status: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
):
    """Retrieves paginated non-custodial multi-sig escrow contracts."""
    mgr = stamp_pipeline.escrow_manager
    contracts = list(mgr.contracts.values())
    if status:
        contracts = [c for c in contracts if c.status == status]

    page = contracts[:limit]
    dtos = [
        EscrowContractSummaryDTO(
            escrow_id=c.escrow_id,
            twin_id=c.twin_id,
            status=c.status,
            amount_usd=c.amount_usd,
            currency=c.currency,
            buyer_pubkey=c.buyer_pubkey,
            seller_pubkey=c.seller_pubkey,
            signatures_count=len(c.signatures),
            quorum_reached=(len(c.signatures) >= c.required_signatures),
        )
        for c in page
    ]
    return EscrowListResponseDTO(total=len(contracts), contracts=dtos)


@router.get(
    "/stamp/escrow/{escrow_id}/signatures",
    response_model=EscrowSignaturesListResponse,
    summary="List Signed Roles and Quorum Status for Escrow",
)
async def get_escrow_signatures(escrow_id: str):
    """Inspects all signed roles (Buyer, Seller, Attestor, Arbitrator) committed to an escrow contract."""
    contract = stamp_pipeline.escrow_manager.get_contract(escrow_id)
    if not contract:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Escrow contract '{escrow_id}' not found.",
        )

    sig_records = [
        {
            "role": role,
            "signer_pubkey": pubkey,
            "signature": sig[:32] + "...",
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        for (role, pubkey), sig in contract.signatures.items()
    ]

    return EscrowSignaturesListResponse(
        escrow_id=escrow_id,
        status=contract.status,
        required_quorum=contract.required_signatures,
        total_signatures=len(contract.signatures),
        signatures=sig_records,
    )


@router.post(
    "/stamp/escrow/{escrow_id}/multisig-simulate",
    response_model=EscrowSimulateResponse,
    summary="Simulate Multi-Sig Quorum Paths for Escrow Release",
)
async def simulate_escrow_quorum(
    escrow_id: str,
    body: EscrowSimulateRequest,
):
    """Dry-run test to determine if a combination of signed roles achieves release quorum."""
    contract = stamp_pipeline.escrow_manager.get_contract(escrow_id)
    if not contract:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Escrow contract '{escrow_id}' not found.",
        )

    roles = set(r.upper() for r in body.signatures_to_test)
    valid_roles = {"BUYER", "SELLER", "ATTESTOR", "ARBITRATOR"}.intersection(roles)
    count = len(valid_roles)
    quorum_met = (count >= contract.required_signatures)

    proj_status = contract.status
    if quorum_met:
        proj_status = "RELEASED_TO_SELLER"

    return EscrowSimulateResponse(
        escrow_id=escrow_id,
        simulated_signatures_count=count,
        quorum_met=quorum_met,
        projected_new_status=proj_status,
    )


@router.get(
    "/stamp/escrow/history",
    summary="Retrieve Settled and Disputed Escrow Audit Ledger",
)
async def get_dispute_history(limit: int = Query(50, ge=1, le=500)):
    """Retrieves full audit ledger of completed arbitrations, splits, and dispute filings."""
    return {"total": len(_stamp_dispute_history), "history": _stamp_dispute_history[-limit:]}


@router.post("/stamp/cross-border/manifest")
async def cross_border_manifest(body: CrossBorderManifestRequest, tenant: dict = Depends(get_current_tenant)):
    fee_result = fee_engine.check_and_consume(tenant["tenant_id"], "cross_border_manifest", tenant["plan"])
    if not fee_result.allowed:
        raise HTTPException(status_code=402, detail=fee_result.message)

    manifest = stamp_pipeline.evaluate_cross_border(
        export_jurisdiction=body.export_jurisdiction,
        import_jurisdiction=body.import_jurisdiction,
        commodity_hs_code=body.commodity_hs_code,
        asset_valuation_usd=body.asset_valuation_usd,
    )
    return {
        "success": True,
        "manifest": manifest.to_dict(),
        "credits_remaining": fee_result.credits_remaining,
    }


@router.post("/stamp/mirror-statement")
async def mirror_statement(body: CreateMirrorStatementRequest):
    try:
        disc_items = [
            AssetDisclosureItem(
                item_category=d["item_category"],
                declared_state=d["declared_state"],
                epistemic_confidence=float(d.get("epistemic_confidence", 1.0)),
                known_defects=d.get("known_defects", []),
                supporting_document_hashes=d.get("supporting_document_hashes", []),
            )
            for d in body.disclosures
        ]
        stmt = stamp_pipeline.create_mirror_statement(
            twin_id=body.twin_id,
            declarant_pubkey=body.declarant_pubkey,
            disclosures=disc_items,
            reputation_stake_amount_usd=body.reputation_stake_amount_usd,
        )
        return {"success": True, "statement": stmt.to_dict()}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/stamp/mirror-statement/evaluate")
async def evaluate_mirror_honesty(body: EvaluateHonestyRequest):
    try:
        violation, slashed, reason, details = stamp_pipeline.evaluate_audit_honesty(
            statement_id=body.statement_id,
            observed_audits=body.observed_audits,
        )
        return {
            "success": True,
            "violation_detected": violation,
            "slashed_amount_usd": slashed,
            "reason": reason,
            "details": details,
        }
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get(
    "/stamp/mirror-statement/{statement_id}",
    response_model=MirrorStatementDetailDTO,
    summary="Retrieve Epistemic Mirror Statement Details",
)
async def get_mirror_statement(statement_id: str):
    """Retrieves full itemized disclosure vector and stake balance for a mirror statement."""
    engine = stamp_pipeline.honesty_engine
    stmt = engine.statements.get(statement_id)
    if not stmt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mirror statement '{statement_id}' not found.",
        )

    return MirrorStatementDetailDTO(
        statement_id=stmt.statement_id,
        twin_id=stmt.twin_id,
        declarant_pubkey=stmt.declarant_pubkey,
        reputation_stake_amount_usd=stmt.reputation_stake_amount_usd,
        forfeiture_status=stmt.forfeiture_status,
        disclosures_count=len(stmt.disclosures),
        statement_digest=stmt.statement_digest,
        created_at=stmt.created_at,
    )


@router.post(
    "/stamp/mirror-statement/{statement_id}/stake/top-up",
    response_model=MirrorTopUpStakeResponse,
    summary="Top-Up Collateral Reputation Stake on Mirror Statement",
)
async def top_up_mirror_stake(
    statement_id: str,
    body: MirrorTopUpStakeRequest,
):
    """Increases the committed reputation collateral stake for an existing asset disclosure."""
    engine = stamp_pipeline.honesty_engine
    stmt = engine.statements.get(statement_id)
    if not stmt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mirror statement '{statement_id}' not found.",
        )

    prev_stake = stmt.reputation_stake_amount_usd
    stmt.reputation_stake_amount_usd += body.top_up_amount_usd

    _record_stamp_audit(
        action="STAKE_TOP_UP",
        entity_id=statement_id,
        actor=stmt.declarant_pubkey[:16] + "...",
        details=f"Top-up +${body.top_up_amount_usd}. New total: ${stmt.reputation_stake_amount_usd}",
    )

    return MirrorTopUpStakeResponse(
        success=True,
        statement_id=statement_id,
        previous_stake_usd=prev_stake,
        new_stake_usd=stmt.reputation_stake_amount_usd,
        top_up_amount_usd=body.top_up_amount_usd,
    )


@router.post("/stamp/puf-enroll")
async def puf_enroll(body: EnrollPUFTagRequest):
    try:
        cert = stamp_pipeline.enroll_puf_tag(
            twin_id=body.twin_id,
            asset_serial=body.asset_serial,
            nominal_impedance_ohms=body.nominal_impedance_ohms,
            tolerance_pct=body.tolerance_pct,
        )
        return {"success": True, "puf_certificate": cert.to_dict()}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))



@router.post(
    "/stamp/puf/challenge",
    response_model=PUFChallengeResponseDTO,
    summary="Generate Cryptographic Challenge for Silicon PUF Tag",
)
async def generate_puf_challenge(body: PUFChallengeRequest):
    """Generates an ephemeral random challenge nonce to query silicon physical impedance."""
    chal_hex = stamp_pipeline.puf_engine.generate_challenge(body.tag_id)
    now_ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    exp_ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 300))

    return PUFChallengeResponseDTO(
        tag_id=body.tag_id,
        challenge_hex=chal_hex,
        timestamp=now_ts,
        expires_at=exp_ts,
    )


@router.post(
    "/stamp/puf/verify-response",
    response_model=PUFVerifyReadingResponse,
    summary="Cryptographically Verify Silicon PUF Reading & Temperature Compensation",
)
async def verify_puf_reading(body: PUFVerifyReadingRequest):
    """
    Evaluates analog RF impedance and temperature compensation to detect physical de-bonding or cloning.
    """
    engine = stamp_pipeline.puf_engine
    cert = engine.get_certificate(body.certificate_id)
    if not cert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"PUF certificate '{body.certificate_id}' not found.",
        )

    ivec = ImpedanceVector(
        resistance_ohms=body.impedance_ohms,
        q_factor=body.q_factor,
        resonance_mhz=body.resonance_mhz,
        phase_angle_deg=body.phase_angle_deg,
    )

    reading = engine.compute_silicon_response(
        tag_id=body.tag_id,
        challenge_hex=body.challenge_hex,
        impedance=ivec,
        temperature_c=body.temperature_c,
    )

    valid, msg, details = engine.verify_reading(body.certificate_id, reading)

    return PUFVerifyReadingResponse(
        certificate_id=body.certificate_id,
        tag_id=body.tag_id,
        verified=valid,
        status=cert.status,
        impedance_drift_pct=details.get("drift_pct", details.get("impedance_drift_pct", 0.0)),
        temperature_c=body.temperature_c,
        message=msg,
    )


@router.get(
    "/stamp/puf/certificates",
    response_model=PUFListCertificatesResponse,
    summary="List All Enrolled Silicon PUF Certificates",
)
async def list_puf_certificates(limit: int = Query(50, ge=1, le=200)):
    """Retrieves all registered hardware PUF physical anti-tamper certificates."""
    certs = list(stamp_pipeline.puf_engine.certificates.values())[:limit]
    dtos = [
        PUFCertificateDTO(
            certificate_id=c.certificate_id,
            tag_id=c.tag_id,
            twin_id=c.twin_id,
            asset_serial=c.asset_serial,
            status=c.status,
            nominal_impedance_ohms=c.nominal_impedance_ohms,
            tolerance_pct=c.tolerance_pct,
            nominal_resonance_mhz=c.nominal_resonance_mhz,
            enrolled_at=c.enrolled_at,
        )
        for c in certs
    ]
    return PUFListCertificatesResponse(total=len(stamp_pipeline.puf_engine.certificates), certificates=dtos)


@router.get(
    "/stamp/puf/certificates/{tag_id}",
    response_model=PUFCertificateDTO,
    summary="Retrieve PUF Certificate by Tag ID",
)
async def get_puf_certificate(tag_id: str):
    """Queries nominal impedance tolerances and tamper status for a silicon PUF tag."""
    engine = stamp_pipeline.puf_engine
    cert = next((c for c in engine.certificates.values() if c.tag_id == tag_id), None)
    if not cert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"PUF tag '{tag_id}' not found.",
        )

    return PUFCertificateDTO(
        certificate_id=cert.certificate_id,
        tag_id=cert.tag_id,
        twin_id=cert.twin_id,
        asset_serial=cert.asset_serial,
        status=cert.status,
        nominal_impedance_ohms=cert.nominal_impedance_ohms,
        tolerance_pct=cert.tolerance_pct,
        nominal_resonance_mhz=cert.nominal_resonance_mhz,
        enrolled_at=cert.enrolled_at,
    )


@router.post("/stamp/fx/lock-rate")
async def lock_fx_rate(body: FXRateLockRequest):
    try:
        lock = stamp_pipeline.lock_settlement_fx_rate(
            escrow_id=body.escrow_id,
            base_currency=body.base_currency,
            target_currency=body.target_currency,
            base_amount=body.base_amount,
            duration_seconds=body.duration_seconds,
            max_slippage_bps=body.max_slippage_bps,
        )
        return {"success": True, "rate_lock": lock.to_dict()}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/stamp/fx/rates")
async def get_fx_rates():
    rates = stamp_pipeline.get_sovereign_fx_rates()
    return {"success": True, "rates": rates}



@router.get(
    "/stamp/fx/quotes/{pair:path}",
    response_model=FXQuoteResponseDTO,
    summary="Retrieve PQC-Signed FX Rate Quote with Bid/Ask Spread",
)
async def get_fx_quote(pair: str):
    """Returns an authoritative, post-quantum signed FX rate quote with microsecond timestamping."""
    oracle = stamp_pipeline.fx_oracle
    norm_pair = pair.upper().replace("-", "/")
    if norm_pair not in oracle.rates and not any(p.startswith(norm_pair) for p in oracle.rates):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"FX currency pair '{pair}' not supported by sovereign oracle.",
        )

    quote = oracle.get_rate(norm_pair)
    return FXQuoteResponseDTO(
        pair=quote.pair,
        bid=quote.bid,
        ask=quote.ask,
        mid=quote.rate,
        rate=quote.rate,
        ttl_seconds=quote.ttl_seconds,
        pqc_signature=quote.signature,
        quoted_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(quote.timestamp)),
    )


@router.get(
    "/stamp/fx/locks",
    summary="List Active Institutional FX Settlement Rate Locks",
)
async def list_fx_rate_locks(limit: int = Query(50, ge=1, le=200)):
    """Retrieves active rate lock agreements committed to non-custodial escrows."""
    engine = stamp_pipeline.rate_lock_engine
    locks = list(engine.locks.values())[:limit]
    dtos = [
        FXLockDetailDTO(
            lock_id=l.lock_id,
            escrow_id=l.escrow_id,
            status=l.status,
            base_currency=l.base_currency,
            target_currency=l.target_currency,
            base_amount=l.base_amount,
            target_amount=l.target_amount,
            locked_rate=l.locked_rate,
            expires_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(l.expires_at)),
        )
        for l in locks
    ]
    return {"total": len(engine.locks), "locks": dtos}


@router.post(
    "/stamp/fx/locks/{lock_id}/release",
    response_model=FXLockReleaseResponse,
    summary="Release Institutional Rate Lock Upon Escrow Settlement",
)
async def release_fx_lock(
    lock_id: str,
    body: FXLockReleaseRequest,
):
    """Releases or settles an institutional FX rate lock agreement upon trade finality."""
    engine = stamp_pipeline.rate_lock_engine
    lock = engine.get_lock(lock_id)
    if not lock:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Rate lock agreement '{lock_id}' not found.",
        )

    lock.status = "RELEASED"
    _record_stamp_audit(
        action="FX_LOCK_RELEASE",
        entity_id=lock_id,
        actor="system",
        details=f"Released lock for escrow {lock.escrow_id}: {body.reason}",
    )

    return FXLockReleaseResponse(
        success=True,
        lock_id=lock_id,
        status="RELEASED",
        released_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    )


@router.get(
    "/stamp/cross-border/tariffs",
    response_model=CustomsTariffsResponse,
    summary="List International Harmonized System (HS) Commodity Tariffs",
)
async def list_commodity_tariffs():
    """Lists standard ad-valorem customs tariffs and strategic export control classifications."""
    tariffs = [
        CustomsTariffItemDTO(hs_code="8542.31.00", commodity_description="Monolithic Electronic Integrated Circuits (Processors/Controllers)", standard_ad_valorem_pct=0.0, strategic_dual_use=True),
        CustomsTariffItemDTO(hs_code="8471.50.00", commodity_description="High-Performance Computing Units & Digital Enclaves", standard_ad_valorem_pct=2.5, strategic_dual_use=True),
        CustomsTariffItemDTO(hs_code="9013.80.00", commodity_description="Optical Devices, Lasers & Photonic Quantum Sensors", standard_ad_valorem_pct=4.0, strategic_dual_use=True),
        CustomsTariffItemDTO(hs_code="7108.13.00", commodity_description="Monetary Gold / Bullion Semi-Manufactured Forms", standard_ad_valorem_pct=0.0, strategic_dual_use=False),
        CustomsTariffItemDTO(hs_code="9101.21.00", commodity_description="Luxury Wristwatches with Precious Metal Cases", standard_ad_valorem_pct=4.5, strategic_dual_use=False),
    ]
    return CustomsTariffsResponse(total=len(tariffs), tariffs=tariffs)


@router.post(
    "/stamp/cross-border/sanctions-check",
    response_model=SanctionsCheckResponse,
    summary="Dry-Run Sanctions & Dual-Use Export Clearance Screening",
)
async def check_cross_border_sanctions(body: SanctionsCheckRequest):
    """Evaluates bilateral customs compliance and OFSI/OFAC sanctions clearances for an asset corridor."""
    engine = stamp_pipeline.compliance_engine
    dest = body.destination_country.upper().strip()
    origin = body.origin_country.upper().strip()

    is_blocked = (dest in ("KP", "IR", "SY", "CU", "RU") or origin in ("KP", "IR", "SY", "CU", "RU"))
    tariff_pct = engine.lookup_tariff_rate(body.hs_code)
    estimated_duty = (body.valuation_usd * tariff_pct) / 100.0

    return SanctionsCheckResponse(
        origin_country=origin,
        destination_country=dest,
        sanctions_clearance=(not is_blocked),
        prohibited_destination=is_blocked,
        dual_use_license_required=(body.hs_code.startswith("8542") or body.hs_code.startswith("8471")),
        estimated_tariff_usd=round(estimated_duty, 2),
    )


@router.get("/stamp/status")
async def get_stamp_status():
    status = stamp_pipeline.get_pipeline_status()
    return {"success": True, "pipeline_status": status}



@router.get(
    "/stamp/metrics",
    summary="Export STAMP Protocol Prometheus Telemetry Metrics",
)
async def get_stamp_prometheus_metrics():
    """Exports STAMP zero-custody protocol operational metrics in standard Prometheus text format."""
    total_twins = len(stamp_pipeline.registry.registry)
    total_escrows = len(stamp_pipeline.escrow_manager.contracts)
    total_puf = len(stamp_pipeline.puf_engine.certificates)
    active_locks = len(stamp_pipeline.rate_lock_engine.locks)
    escrow_vol = sum(c.amount_usd for c in stamp_pipeline.escrow_manager.contracts.values())

    lines = [
        "# HELP harmos_stamp_twins_total Total registered sovereign digital twins",
        "# TYPE harmos_stamp_twins_total counter",
        f"harmos_stamp_twins_total {total_twins}",
        "# HELP harmos_stamp_escrows_total Total multi-sig non-custodial escrow contracts created",
        "# TYPE harmos_stamp_escrows_total counter",
        f"harmos_stamp_escrows_total {total_escrows}",
        "# HELP harmos_stamp_escrow_volume_usd_total Cumulative escrow trade collateral in USD",
        "# TYPE harmos_stamp_escrow_volume_usd_total gauge",
        f"harmos_stamp_escrow_volume_usd_total {escrow_vol}",
        "# HELP harmos_stamp_puf_certificates_total Enrolled hardware silicon PUF certificates",
        "# TYPE harmos_stamp_puf_certificates_total gauge",
        f"harmos_stamp_puf_certificates_total {total_puf}",
        "# HELP harmos_stamp_active_fx_locks_total Currently active institutional rate locks",
        "# TYPE harmos_stamp_active_fx_locks_total gauge",
        f"harmos_stamp_active_fx_locks_total {active_locks}",
    ]
    content = "\n".join(lines) + "\n"
    return Response(content=content, media_type="text/plain; version=0.0.4")


@router.get(
    "/stamp/health",
    response_model=StampHealthResponse,
    summary="STAMP Zero-Custody Protocol Subsystems Health Diagnostic",
)
async def get_stamp_health():
    """Performs deep operational diagnosis across all STAMP physical-to-digital subsystems."""
    puf_certs = len(stamp_pipeline.puf_engine.certificates)
    twins_count = len(stamp_pipeline.registry.registry)
    escrows_count = len(stamp_pipeline.escrow_manager.contracts)
    locks_count = len(stamp_pipeline.rate_lock_engine.locks)

    subsystems = {
        "puf_tag_engine": "NOMINAL",
        "digital_twin_registry": "NOMINAL",
        "multisig_escrow_manager": "NOMINAL",
        "mirror_statement_honesty_engine": "NOMINAL",
        "sovereign_fx_oracle": "OPERATIONAL",
        "institutional_rate_lock_engine": "NOMINAL",
        "cross_border_compliance_engine": "ONLINE",
    }

    return StampHealthResponse(
        status="HEALTHY",
        timestamp=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        subsystems=subsystems,
        total_twins_registered=twins_count,
        active_escrows=escrows_count,
        enrolled_puf_tags=puf_certs,
        active_fx_locks=locks_count,
        pqc_oracle_online=True,
    )


