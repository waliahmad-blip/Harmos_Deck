# -*- coding: utf-8 -*-
"""Capability invariants: single use, realm binding, expiry, signature.

A replay must fail because the seal says so, not because a TTL happened to be
short. Each refusal is exercised on its own.
"""
from __future__ import annotations

import asyncio
import json
import os
import secrets

import pytest
import pytest_asyncio
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from harmos.database import Base
import harmos.models  # noqa: F401
from harmos.lib.bazar_event_seal import (
    BAZAR_EVENT_ALGORITHM, BAZAR_EVENT_DIGEST, BAZAR_EVENT_VERSION, sign_delegation,
)
from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.revocation import RevocationList
from harmos.lib.revocation_store import STORE
from harmos.lib.seal import SealStreamModel, UnsealedMutationError
from harmos.models.bazar import BazarSignerModel, utc_now
from harmos.models.identity_sso import (
    IdentityCapabilityModel, IdentityCredentialModel, IdentityPrincipalModel,
)
from harmos.services import identity_sso_service as sso
from harmos.services.bazar_deals import ChainWriter

REALM = "rlm_bazar_genesis"
OTHER = "rlm_other"
PRINCIPAL = "PRN-TEST"


@pytest.fixture()
def engine(tmp_path):
    path = tmp_path / "sso.db"
    eng = create_async_engine(f"sqlite+aiosqlite:///{path}")

    async def _create():
        async with eng.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(_create())
    yield eng
    asyncio.run(eng.dispose())


@pytest_asyncio.fixture()
async def db(engine):
    """A session on a scratch engine, with a bazar-only revocation list.

    Saves and restores BOTH the process-wide STORE and the signer-seed env
    var. Without the restore, every later test that reads STORE.get("receipts")
    or resolves a signer sees this file's state — the store and the env are
    process-wide, and a test that mutates them must put them back.
    """
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    seed = secrets.token_hex(32)
    signer = PQCSigner(seed)
    genesis = PQCSigner(secrets.token_hex(32))
    now = utc_now()
    key_class = declared_key_class()
    lst = RevocationList.issue(
        genesis, key_class=key_class, plane="bazar", sequence=1,
        issued_at=int(now), expires_at=int(now) + 3600, entries=[])
    body = {
        "envelope_version": BAZAR_EVENT_VERSION, "algorithm_id": BAZAR_EVENT_ALGORITHM,
        "digest_algorithm": BAZAR_EVENT_DIGEST, "key_class": key_class,
        "key_id": signer.fingerprint, "public_key_hex": signer.public_key_hex,
        "plane": "bazar", "realm_scope": "*", "sequence": 1,
        "valid_from": str(now - 60), "valid_until": str(now + 3600),
    }
    signed = sign_delegation(genesis, body)

    # ── save ──
    _saved_lists = dict(STORE._lists)
    _saved_genesis = STORE._genesis_public_key_hex
    _saved_seed = os.environ.get(ChainWriter.SIGNER_SEED_ENV)

    # ── install this file's state ──
    os.environ[ChainWriter.SIGNER_SEED_ENV] = seed
    STORE.reset_for_tests()
    STORE.install({"bazar": lst}, genesis_public_key_hex=genesis.public_key_hex)

    async with maker() as session:
        session.add(BazarSignerModel(
            key_id=signer.fingerprint, public_key_hex=signer.public_key_hex,
            key_class=key_class, realm_scope="*", sequence=1,
            valid_from=str(now - 60), valid_until=str(now + 3600),
            delegation_body_json=json.dumps(signed.body, sort_keys=True),
            delegation_signature_hex=signed.signature_hex, status="ACTIVE"))
        await session.commit()
    async with maker() as session:
        yield session

    # ── restore (no trailing reset — that would wipe what we just installed) ──
    STORE.reset_for_tests()
    if _saved_lists:
        STORE.install(_saved_lists, genesis_public_key_hex=_saved_genesis)
    if _saved_seed is None:
        os.environ.pop(ChainWriter.SIGNER_SEED_ENV, None)
    else:
        os.environ[ChainWriter.SIGNER_SEED_ENV] = _saved_seed



@pytest.mark.asyncio
async def test_mint_then_consume(db):
    minted = await sso.mint_capability(db, realm_id=REALM, purpose="ADMIT")
    await db.commit()
    cap = await sso.consume_capability(
        db, capability_id=minted["capability_id"], principal_id=PRINCIPAL, realm_id=REALM)
    await db.commit()
    assert cap.consumed_at is not None
    assert cap.consumed_by == PRINCIPAL


@pytest.mark.asyncio
async def test_second_consumption_refused(db):
    minted = await sso.mint_capability(db, realm_id=REALM, purpose="ADMIT")
    await db.commit()
    await sso.consume_capability(db, capability_id=minted["capability_id"],
                                 principal_id=PRINCIPAL, realm_id=REALM)
    await db.commit()
    with pytest.raises(sso.CapabilityConsumed):
        await sso.consume_capability(db, capability_id=minted["capability_id"],
                                     principal_id="PRN-2", realm_id=REALM)


@pytest.mark.asyncio
async def test_expired_refused(db):
    minted = await sso.mint_capability(db, realm_id=REALM, purpose="ADMIT",
                                       ttl_seconds=-1)
    await db.commit()
    with pytest.raises(sso.CapabilityExpired):
        await sso.consume_capability(db, capability_id=minted["capability_id"],
                                     principal_id=PRINCIPAL, realm_id=REALM)


@pytest.mark.asyncio
async def test_other_realm_refused(db):
    minted = await sso.mint_capability(db, realm_id=REALM, purpose="ADMIT")
    await db.commit()
    with pytest.raises(sso.CapabilityRealmMismatch):
        await sso.consume_capability(db, capability_id=minted["capability_id"],
                                     principal_id=PRINCIPAL, realm_id=OTHER)


@pytest.mark.asyncio
async def test_forged_signature_refused(db):
    minted = await sso.mint_capability(db, realm_id=REALM, purpose="ADMIT")
    await db.commit()
    env = minted["envelope"]
    env["signature"] = "00" * 32
    await db.execute(text("update identity_capabilities set envelope_json = :j "
                          "where capability_id = :c"),
                     {"j": json.dumps(env, sort_keys=True), "c": minted["capability_id"]})
    await db.commit()
    with pytest.raises(sso.CapabilitySignatureInvalid):
        await sso.consume_capability(db, capability_id=minted["capability_id"],
                                     principal_id=PRINCIPAL, realm_id=REALM)


@pytest.mark.asyncio
async def test_body_drift_refused(db):
    minted = await sso.mint_capability(db, realm_id=REALM, purpose="ADMIT")
    await db.commit()
    await db.execute(text("update identity_capabilities set purpose = 'INVITE' "
                          "where capability_id = :c"), {"c": minted["capability_id"]})
    await db.commit()
    with pytest.raises(sso.CapabilitySignatureInvalid):
        await sso.consume_capability(db, capability_id=minted["capability_id"],
                                     principal_id=PRINCIPAL, realm_id=REALM)


@pytest.mark.asyncio
async def test_unknown_purpose_refused(db):
    with pytest.raises(sso.CapabilityError):
        await sso.mint_capability(db, realm_id=REALM, purpose="NOPE")


@pytest.mark.asyncio
async def test_challenge_is_single_use(db):
    ident = await sso._store_challenge(db, b"abc", "register", PRINCIPAL)
    await db.commit()
    await sso._consume_challenge(db, ident)
    await db.commit()
    with pytest.raises(sso.CeremonyError):
        await sso._consume_challenge(db, ident)


@pytest.mark.asyncio
async def test_unsealed_principal_raises(db):
    db.add(IdentityPrincipalModel(principal_id="PRN-X", display_name="x"))
    await db.flush()
    with pytest.raises(UnsealedMutationError):
        await db.commit()


@pytest.mark.asyncio
async def test_capability_stream_is_written(db):
    minted = await sso.mint_capability(db, realm_id=REALM, purpose="ADMIT")
    await db.commit()
    streams = (await db.execute(select(SealStreamModel).where(
        SealStreamModel.object_type == "identity_capability"))).scalars().all()
    assert len(streams) == 1
    assert minted["capability_id"] in streams[0].object_id


@pytest.mark.asyncio
async def test_capability_is_labelled_sovereign(db):
    minted = await sso.mint_capability(db, realm_id=REALM, purpose="ADMIT")
    await db.commit()
    row = await db.get(IdentityCapabilityModel, minted["capability_id"])
    assert row.evidence_class == "SOVEREIGN_PQ"


@pytest.mark.asyncio
async def test_credential_defaults_to_protocol_mandated(db):
    row = IdentityCredentialModel(credential_id="c1", principal_id="p", public_key="k")
    db.add(row)
    await db.flush()
    assert row.evidence_class == "PROTOCOL_MANDATED"
