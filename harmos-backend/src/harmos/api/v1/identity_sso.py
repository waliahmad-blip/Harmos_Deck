# -*- coding: utf-8 -*-
"""Provider-free identity routes: passkey ceremonies and PQ capabilities.

The four ceremony endpoints are public by necessity — a first-run user has no
credential yet, so no session can exist. Minting and consuming a capability
require an authenticated caller.
"""
from __future__ import annotations
from sqlalchemy import select
from harmos.lib.seal.models import SealEventModel
from harmos.models.identity_sso import IdentityCredentialModel
from fastapi import Query

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.deps import get_db, require_auth
from harmos.services import identity_sso_service as sso

# Every event type the identity plane seals (harvested from
# identity_sso_service.py and identity_service.py). The /events filter
# validates against this vocabulary — an unknown type is a 422, not a
# silent empty result.
_IDENTITY_EVENTS = frozenset({
    "API_KEY_DELETED",
    "API_KEY_EXPIRED",
    "API_KEY_TOUCHED",
    "API_KEY_UPSERTED",
    "AUDIT_EVENT",
    "CAPABILITY_CONSUMED",
    "CAPABILITY_MINTED",
    "CHALLENGE_CONSUMED",
    "CHALLENGE_ISSUED",
    "CREDENTIAL_ENROLLED",
    "CREDENTIAL_USED",
    "LOGIN_ATTEMPT",
    "LOGIN_RECORDED",
    "PRINCIPAL_CREATED",
    "SESSION_EXPIRED",
    "SESSION_REVOKED",
    "SESSION_TOUCHED",
    "SESSION_UPSERTED",
    "USER_DELETED",
    "USER_UPSERTED",
})

router = APIRouter(prefix="/identity", tags=["Identity"])

_CAPABILITY_STATUS = {
    sso.CapabilityNotFound: status.HTTP_404_NOT_FOUND,
    sso.CapabilityExpired: status.HTTP_410_GONE,
    sso.CapabilityConsumed: status.HTTP_409_CONFLICT,
    sso.CapabilityRealmMismatch: status.HTTP_403_FORBIDDEN,
    sso.CapabilitySignatureInvalid: status.HTTP_422_UNPROCESSABLE_ENTITY,
}


class BeginRegistrationIn(BaseModel):
    display_name: str = Field("", max_length=128)
    phone: str = Field("", max_length=32)
    email: str = Field("", max_length=256)


class FinishRegistrationIn(BaseModel):
    challenge_id: str
    principal_id: str
    credential: Dict[str, Any]


class BeginLoginIn(BaseModel):
    principal_id: str


class FinishLoginIn(BaseModel):
    challenge_id: str
    credential_id: str
    credential: Dict[str, Any]


class MintCapabilityIn(BaseModel):
    realm_id: str = Field(..., max_length=128)
    purpose: str = "ADMIT"
    ttl_seconds: int = Field(900, ge=30, le=86_400)


@router.post("/register/begin", status_code=status.HTTP_201_CREATED)
async def register_begin(body: BeginRegistrationIn,
                         db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    out = await sso.begin_registration(
        db, display_name=body.display_name, phone=body.phone, email=body.email)
    await db.commit()
    return out


@router.post("/register/finish")
async def register_finish(body: FinishRegistrationIn,
                          db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    try:
        out = await sso.finish_registration(
            db, challenge_id=body.challenge_id, principal_id=body.principal_id,
            credential=body.credential)
    except sso.CeremonyError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    await db.commit()
    return out


@router.post("/login/begin")
async def login_begin(body: BeginLoginIn,
                      db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    try:
        out = await sso.begin_login(db, principal_id=body.principal_id)
    except sso.CeremonyError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    await db.commit()
    return out


@router.post("/login/finish")
async def login_finish(body: FinishLoginIn,
                       db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    try:
        out = await sso.finish_login(
            db, challenge_id=body.challenge_id, credential_id=body.credential_id,
            credential=body.credential)
    except sso.CeremonyError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    await db.commit()
    return out


@router.post("/capabilities", status_code=status.HTTP_201_CREATED)
async def mint_capability(body: MintCapabilityIn, tenant: dict = Depends(require_auth),
                          db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    try:
        out = await sso.mint_capability(
            db, realm_id=body.realm_id, purpose=body.purpose,
            issued_by=str(tenant.get("tenant_id") or ""), ttl_seconds=body.ttl_seconds)
    except sso.CapabilityError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    await db.commit()
    return out


@router.get("/capabilities/{capability_id}")
async def capability_public(capability_id: str,
                            db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    row = await sso.read_capability(db, capability_id=capability_id)
    return {"capability_id": row.capability_id, "realm_id": row.realm_id,
            "purpose": row.purpose, "expires_at": row.expires_at,
            "consumed": row.consumed_at is not None}


@router.post("/capabilities/{capability_id}/consume")
async def capability_consume(capability_id: str, realm_id: str,
                             tenant: dict = Depends(require_auth),
                             db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    principal_id = str(tenant.get("tenant_id") or "")
    try:
        row = await sso.consume_capability(
            db, capability_id=capability_id, principal_id=principal_id,
            realm_id=realm_id)
    except sso.CapabilityError as exc:
        raise HTTPException(_CAPABILITY_STATUS.get(type(exc), status.HTTP_400_BAD_REQUEST),
                            str(exc)) from exc
    await db.commit()
    return {"capability_id": row.capability_id, "consumed_by": row.consumed_by,
            "consumed_at": row.consumed_at}


@router.get("/events")
async def list_identity_events(
    event_type: Optional[str] = Query(None, max_length=64),
    limit: int = Query(50, ge=1, le=200),
    before_seq: Optional[int] = Query(None, ge=0),
    tenant: Dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """The sealed identity events for the authenticated tenant, newest first.

    Every field is read from seal_events. The payload is not exposed — only
    its digest. CREDENTIAL_USED carries the credential_id in object_id; the
    principal_id is resolved in one extra query.
    """
    tenant_id = tenant["tenant_id"]

    q = (
        select(SealEventModel)
        .where(
            SealEventModel.plane == "identity",
            SealEventModel.realm_id == tenant_id,
        )
        .order_by(SealEventModel.global_seq.desc())
        .limit(limit)
    )
    if before_seq is not None:
        q = q.where(SealEventModel.global_seq < before_seq)
    if event_type:
        wanted = event_type.strip().upper()
        if wanted not in _IDENTITY_EVENTS:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"unknown identity event type: {wanted}",
            )
        q = q.where(SealEventModel.event_type == wanted)

    rows: List[SealEventModel] = list((await db.execute(q)).scalars().all())

    # Resolve credential_id -> principal_id in one query, not N.
    cred_ids = [r.object_id for r in rows if r.object_type == "identity_credential"]
    principals: Dict[str, str] = {}
    if cred_ids:
        pairs = (await db.execute(
            select(
                IdentityCredentialModel.credential_id,
                IdentityCredentialModel.principal_id,
            ).where(IdentityCredentialModel.credential_id.in_(cred_ids))
        )).all()
        principals = {cid: pid for cid, pid in pairs}

    events: List[Dict[str, Any]] = []
    for r in rows:
        e: Dict[str, Any] = {
            "event_type": r.event_type,
            "object_type": r.object_type,
            "object_id": r.object_id,
            "occurred_at": r.occurred_at,
            "payload_hash": r.payload_digest,
            "prev_hash": r.prev_leaf_hash,
            "leaf_hash": r.leaf_hash,
            "event_sequence": r.event_sequence,
            "global_seq": r.global_seq,
            "source": "ledger",
        }
        if r.object_type == "identity_credential":
            e["credential_id"] = r.object_id
            pid = principals.get(r.object_id)
            if pid:
                e["principal_id"] = pid
        events.append(e)

    return {
        "count": len(events),
        "source": "ledger",
        "next_before_seq": events[-1]["global_seq"] if len(events) == limit else None,
        "events": events,
    }
