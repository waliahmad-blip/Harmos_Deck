# -*- coding: utf-8 -*-
"""Seed the genesis signer and realm on a fresh database.

WHY THIS EXISTS
    The lifespan creates tables, hydrates identity, ensures the admin, and
    starts the engine — but never seeds a realm or a signer. On a fresh
    database GET /v1/bazar/realms/bazar returns 404, and every route that
    defaults to GENESIS_REALM_ID has nothing to point at. The handoff names
    this as Production Concern #2.

ORDER MATTERS
    The signer must exist before anything seals. ChainWriter._resolve_signer
    looks for an ACTIVE signer whose key_id matches HARMOS_BAZAR_SIGNER_SEED;
    if none matches it refuses, and every seal fails. So:

        ensure_genesis_signer(db)   -> creates the signer, sets the env var
        identity_store.ensure_admin -> now has a signer to seal under
        seed_genesis_realm(db)      -> creates the realm, seals it

    The lifespan calls them in that order.

THE OWNER IS NOT A CHOICE
    bazar_auth.OWNER_PLACEHOLDER is the sentinel the first-signup adoption
    path compares against (maybe_adopt_genesis_ownership). The realm is seeded
    with that placeholder and settings.auto_owner_on_first_signup = True, so
    the first real human to complete OTP verify becomes the owner exactly once,
    by an atomic compare-and-swap.

THE GUARD HAS TWO CHECKS
    _before_flush validates mutations (TARGETS_KEY). _before_commit validates
    creations (UNSEALED_KEY). SealWriter.append adds to TARGETS but does NOT
    remove from UNSEALED, so a helper sealing a NEW object must discard it
    from _unsealed(session) after append or commit fires
    UnsealedMutationError. This module does that explicitly.
"""
from __future__ import annotations

import json
import logging
import os
import secrets

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.lib.bazar_event_seal import (
    BAZAR_EVENT_ALGORITHM, BAZAR_EVENT_DIGEST, BAZAR_EVENT_VERSION,
    sign_delegation,
)
from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.seal.guard import _unsealed
from harmos.models.bazar import (
    BazarRealmModel, BazarSignerModel, RealmStatus, RealmType, utc_now,
)
from harmos.services.bazar_auth import OWNER_PLACEHOLDER
from harmos.services.bazar_realm import GENESIS_REALM_ID, _seal_bazar

log = logging.getLogger("harmos.genesis.seed")

GENESIS_SLUG = "bazar"
GENESIS_NAME = "Bazar"
GENESIS_OWNER_TENANT = "core@harmos.ai"
SIGNER_SEED_ENV = "HARMOS_BAZAR_SIGNER_SEED"


async def ensure_genesis_signer(db: AsyncSession) -> BazarSignerModel:
    """One ACTIVE delegated signer, or create one. Idempotent.

    Sets HARMOS_BAZAR_SIGNER_SEED to the seed it used, so
    ChainWriter._resolve_signer finds this row on the next seal. Without that
    the signer exists but nothing can seal under it.

    `seed` is assigned in every branch before it is used. The previous
    version left it undefined when HARMOS_BAZAR_SIGNER_SEED was already set,
    so the first call on a fresh database raised NameError and the realm was
    never seeded.
    """
    configured = os.environ.get(SIGNER_SEED_ENV, "").strip()

    if configured:
        seed = configured
        signer = PQCSigner(seed)
        row = (await db.execute(
            select(BazarSignerModel).where(
                BazarSignerModel.key_id == signer.fingerprint,
                BazarSignerModel.status == "ACTIVE",
            )
        )).scalars().first()
        if row is not None:
            return row
    else:
        row = (await db.execute(
            select(BazarSignerModel).where(BazarSignerModel.status == "ACTIVE")
        )).scalars().first()
        if row is not None:
            # The row exists but we cannot derive its seed. _resolve_signer
            # will refuse until the env var is set to the matching seed.
            log.warning("genesis.signer_exists_without_seed key_id=%s", row.key_id)
            return row
        seed = secrets.token_hex(32)
        signer = PQCSigner(seed)

    now = utc_now()
    key_class = declared_key_class()
    body = {
        "envelope_version": BAZAR_EVENT_VERSION,
        "algorithm_id": BAZAR_EVENT_ALGORITHM,
        "digest_algorithm": BAZAR_EVENT_DIGEST,
        "key_class": key_class,
        "key_id": signer.fingerprint,
        "public_key_hex": signer.public_key_hex,
        "plane": "bazar",
        "realm_scope": "*",
        "sequence": 1,
        "valid_from": str(now - 60),
        "valid_until": str(now + 365 * 24 * 3600),
    }
    signed = sign_delegation(signer, body)

    row = BazarSignerModel(
        key_id=signer.fingerprint,
        public_key_hex=signer.public_key_hex,
        key_class=key_class,
        realm_scope="*",
        sequence=1,
        valid_from=str(now - 60),
        valid_until=str(now + 365 * 24 * 3600),
        delegation_body_json=json.dumps(signed.body, sort_keys=True),
        delegation_signature_hex=signed.signature_hex,
        status="ACTIVE",
    )
    db.add(row)
    await db.flush()
    await db.commit()

    os.environ[SIGNER_SEED_ENV] = seed
    log.info("genesis.signer_seeded key_id=%s", row.key_id)
    return row

async def seed_genesis_realm(db: AsyncSession) -> bool:
    """Create the genesis realm if absent. Returns True when created."""
    existing = await db.get(BazarRealmModel, GENESIS_REALM_ID)
    if existing is not None:
        return False

    await ensure_genesis_signer(db)

    realm = BazarRealmModel(
        realm_id=GENESIS_REALM_ID,
        slug=GENESIS_SLUG,
        name=GENESIS_NAME,
        realm_type=RealmType.P2P,
        status=RealmStatus.ACTIVE,
        owner_herald_id=OWNER_PLACEHOLDER,
        owner_tenant_id=GENESIS_OWNER_TENANT,
        accent="#00E5FF",
        member_count=1,
        activated_at=utc_now(),
        settings={"auto_owner_on_first_signup": True},
    )
    db.add(realm)
    await db.flush()

    await _seal_bazar(
        db, realm, "BAZAR_REALM_CREATED",
        slug=GENESIS_SLUG, name=GENESIS_NAME,
        realm_type=realm.realm_type,
        owner_tenant_id=GENESIS_OWNER_TENANT,
        owner_herald_id=OWNER_PLACEHOLDER,
    )

    # The guard's _before_commit checks UNSEALED_KEY. SealWriter.append adds
    # to TARGETS but does not remove from UNSEALED, so a creation sealed here
    # must be discarded explicitly or commit fires UnsealedMutationError.
    _unsealed(db).discard(realm)

    await db.commit()
    log.info("genesis.realm_seeded realm_id=%s", GENESIS_REALM_ID)
    return True
