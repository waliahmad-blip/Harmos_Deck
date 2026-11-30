# -*- coding: utf-8 -*-
"""Marketplace API — external tenant onboarding (M1) + verification (M2)."""
from __future__ import annotations

import base64
import json
import logging
import secrets
from typing import Any, Dict, Tuple

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.deps import get_db
from harmos.lib.bazar_event_seal import (
    BAZAR_EVENT_ALGORITHM,
    BAZAR_EVENT_DIGEST,
    BAZAR_EVENT_VERSION,
    sign_delegation,
)
from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.models.bazar import (
    BazarHeraldModel, BazarRealmModel, BazarSessionModel, BazarSignerModel, utc_now,
)
from harmos.schemas.marketplace import (
    DelegationInfo,
    MarketplaceRegisterRequest,
    MarketplaceRegisterResponse,
    MarketplaceVerifyRequest,
    MarketplaceVerifyResponse,
    SignerInfo,
)
from harmos.services.bazar_deals import ChainWriter
from harmos.api.v1.bazar import require_herald

logger = logging.getLogger("harmos.marketplace")
router = APIRouter(prefix="/marketplace", tags=["Marketplace"])

_DELEGATION_TTL_SECONDS = 365 * 24 * 3600


@router.post("/register", response_model=MarketplaceRegisterResponse,
             status_code=status.HTTP_201_CREATED)
async def register_marketplace(
    body: MarketplaceRegisterRequest,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
    db: AsyncSession = Depends(get_db),
) -> MarketplaceRegisterResponse:
    """Register a marketplace realm and mint a PQ signing delegation."""
    herald, _session = auth

    existing = (await db.execute(
        select(BazarRealmModel).where(BazarRealmModel.slug == body.slug)
    )).scalars().first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"slug '{body.slug}' already registered as realm {existing.realm_id}")

    from harmos.services.bazar_realm import realm_service
    realm_result = await realm_service.create_realm(
        herald, slug=body.slug, name=body.name,
        tagline=body.tagline, realm_type=body.realm_type,
        accent=body.accent,
        owner_tenant_id=getattr(_session, "tenant_id", None),
        db=db,
    )
    if isinstance(realm_result, dict):
        realm_id = realm_result.get("realm_id")
    else:
        realm_id = getattr(realm_result, "realm_id", None)
    if not realm_id:
        raise HTTPException(
            status_code=500,
            detail=f"create_realm returned no realm_id: {realm_result!r}")

    seed_hex = secrets.token_hex(32)
    signer = PQCSigner(seed_hex)
    now = utc_now()
    valid_from = str(now - 60)
    valid_until = str(now + _DELEGATION_TTL_SECONDS)
    key_class = declared_key_class()

    try:
        platform_row, platform_signer = await ChainWriter._resolve_signer(db, realm_id)
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"platform signer unavailable — retry: {exc}") from exc

    delegation_body: Dict[str, Any] = {
        "envelope_version": BAZAR_EVENT_VERSION,
        "algorithm_id": BAZAR_EVENT_ALGORITHM,
        "digest_algorithm": BAZAR_EVENT_DIGEST,
        "key_class": key_class,
        "key_id": signer.fingerprint,
        "public_key_hex": signer.public_key_hex,
        "plane": "bazar",
        "realm_scope": realm_id,
        "sequence": 1,
        "valid_from": valid_from,
        "valid_until": valid_until,
    }
    signed = sign_delegation(platform_signer, delegation_body)

    db.add(BazarSignerModel(
        key_id=signer.fingerprint,
        public_key_hex=signer.public_key_hex,
        key_class=key_class,
        realm_scope=realm_id,
        sequence=1,
        valid_from=valid_from,
        valid_until=valid_until,
        delegation_body_json=json.dumps(signed.body, sort_keys=True),
        delegation_signature_hex=signed.signature_hex,
        status="ACTIVE",
    ))
    await db.flush()

    logger.info("MARKETPLACE registered: %s -> %s", body.slug, realm_id)

    return MarketplaceRegisterResponse(
        realm_id=realm_id,
        slug=body.slug,
        realm_type=body.realm_type,
        signer=SignerInfo(
            key_id=signer.fingerprint,
            public_key_hex=signer.public_key_hex,
            key_class=key_class,
            realm_scope=realm_id,
        ),
        delegation=DelegationInfo(
            body=signed.body,
            signature_hex=signed.signature_hex,
        ),
        seed_hex=seed_hex,
        created_at=now,
    )


@router.post("/verify", response_model=MarketplaceVerifyResponse, openapi_extra={"security": []})
async def verify_marketplace_signature(
    body: MarketplaceVerifyRequest,
    db: AsyncSession = Depends(get_db),
) -> MarketplaceVerifyResponse:
    """Verify a marketplace signature against its registered public key.

    verified=false is a RESULT, not an error. HTTP 200 always.
    """
    now = utc_now()

    signer_row = (await db.execute(
        select(BazarSignerModel).where(BazarSignerModel.key_id == body.key_id)
    )).scalars().first()

    if signer_row is None:
        return MarketplaceVerifyResponse(
            verified=False, key_id=body.key_id, checked_at=now,
            reason="key_id not registered",
            reason_code="key_not_registered")

    if signer_row.status != "ACTIVE":
        return MarketplaceVerifyResponse(
            verified=False, key_id=body.key_id,
            public_key_hex=signer_row.public_key_hex,
            realm_id=signer_row.realm_scope,
            checked_at=now,
            reason=f"signer status is {signer_row.status}",
            reason_code="signer_not_active")

    try:
        payload = base64.b64decode(body.payload_b64, validate=True)
    except Exception as exc:
        return MarketplaceVerifyResponse(
            verified=False, key_id=body.key_id,
            public_key_hex=signer_row.public_key_hex,
            realm_id=signer_row.realm_scope,
            checked_at=now,
            reason=f"payload_b64 decode failed: {exc}",
            reason_code="payload_malformed")

    context = body.context.encode("utf-8") if isinstance(body.context, str) else body.context
    try:
        ok = PQCSigner.verify_message(
            payload, body.signature_hex,
            signer_row.public_key_hex, context=context)
    except Exception as exc:
        return MarketplaceVerifyResponse(
            verified=False, key_id=body.key_id,
            public_key_hex=signer_row.public_key_hex,
            realm_id=signer_row.realm_scope,
            checked_at=now,
            reason=f"verify failed: {exc}",
            reason_code="verify_error")

    return MarketplaceVerifyResponse(
        verified=ok, key_id=body.key_id,
        public_key_hex=signer_row.public_key_hex,
        realm_id=signer_row.realm_scope,
        checked_at=now,
        reason="" if ok else "signature does not verify under registered key",
        reason_code="" if ok else "signature_mismatch")
