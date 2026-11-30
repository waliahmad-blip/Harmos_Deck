# -*- coding: utf-8 -*-
"""Identity plane write coverage — the sealed models, exercised.

WHY THIS FILE EXISTS
    identity_store writes through its own AsyncSessionLocal, bound to the
    application database. In tests that database is empty, so every write
    logged "Could not parse SQLAlchemy URL" and returned False. The nine
    sealed identity models therefore had zero write coverage: the seal path
    ran in production and nowhere else.

    This file patches identity_service.AsyncSessionLocal onto a scratch
    engine — the same pattern test_bazar_realm.py uses for bazar_auth — and
    asserts that a real write produces a real seal stream.

WHY A SIGNER IS REQUIRED
    SealWriter.append resolves a signer through ChainWriter._resolve_signer,
    which needs an ACTIVE delegated BazarSignerModel row AND
    HARMOS_BAZAR_SIGNER_SEED matching that row's public key. Without both,
    every seal raises and save_* swallows the exception and returns False.
    The signer fixture below provides both, exactly as test_identity_sso does.
"""
from __future__ import annotations

import asyncio
import json
import secrets

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from harmos.database import Base
import harmos.models  # noqa: F401 — registers every mapper
from harmos.lib.bazar_event_seal import (
    BAZAR_EVENT_ALGORITHM, BAZAR_EVENT_DIGEST, BAZAR_EVENT_VERSION,
    sign_delegation,
)
from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.seal.models import SealStreamModel
from harmos.models.bazar import BazarSignerModel, utc_now
from harmos.services import identity_service
from harmos.services.bazar_deals import ChainWriter


@pytest.fixture()
def engine(tmp_path):
    eng = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/identity.db")

    async def _create():
        async with eng.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(_create())
    yield eng
    asyncio.run(eng.dispose())


@pytest_asyncio.fixture()
async def patched(engine, monkeypatch):
    """Scratch session factory + an ACTIVE delegated signer.

    The signer is what makes SealWriter.append succeed. Without it every
    save_* returns False and the test proves nothing.
    """
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    monkeypatch.setattr(identity_service, "AsyncSessionLocal", maker)
    monkeypatch.setattr(identity_service.identity_store, "_db_available", True)

    seed = secrets.token_hex(32)
    signer = PQCSigner(seed)
    genesis = PQCSigner(secrets.token_hex(32))
    now = utc_now()
    kc = declared_key_class()
    body = {
        "envelope_version": BAZAR_EVENT_VERSION,
        "algorithm_id": BAZAR_EVENT_ALGORITHM,
        "digest_algorithm": BAZAR_EVENT_DIGEST,
        "key_class": kc,
        "key_id": signer.fingerprint,
        "public_key_hex": signer.public_key_hex,
        "plane": "bazar", "realm_scope": "*", "sequence": 1,
        "valid_from": str(now - 60), "valid_until": str(now + 3600),
    }
    signed = sign_delegation(genesis, body)

    async with maker() as s:
        s.add(BazarSignerModel(
            key_id=signer.fingerprint, public_key_hex=signer.public_key_hex,
            key_class=kc, realm_scope="*", sequence=1,
            valid_from=str(now - 60), valid_until=str(now + 3600),
            delegation_body_json=json.dumps(signed.body, sort_keys=True),
            delegation_signature_hex=signed.signature_hex, status="ACTIVE"))
        await s.commit()

    # _resolve_signer checks G3 revocation. Without a bazar list it raises
    # RevocationStoreError and every save_* swallows it and returns False.
    from harmos.lib.revocation import RevocationList
    from harmos.lib.revocation_store import STORE
    lst = RevocationList.issue(
        genesis, key_class=kc, plane="bazar", sequence=1,
        issued_at=int(now), expires_at=int(now) + 3600, entries=[])
    _saved_lists = dict(STORE._lists)
    _saved_genesis = STORE._genesis_public_key_hex
    STORE.reset_for_tests()
    STORE.install({"bazar": lst}, genesis_public_key_hex=genesis.public_key_hex)

    monkeypatch.setenv(ChainWriter.SIGNER_SEED_ENV, seed)
    yield maker

    STORE.reset_for_tests()
    if _saved_lists:
        STORE.install(_saved_lists, genesis_public_key_hex=_saved_genesis)


async def _streams(maker, object_type: str) -> list[SealStreamModel]:
    async with maker() as s:
        return list((await s.execute(
            select(SealStreamModel).where(
                SealStreamModel.object_type == object_type)
        )).scalars().all())


def _account(email: str):
    from harmos.api.v1.auth import TenantAccount
    from harmos.core.security import hash_password

    return TenantAccount(
        tenant_id=email, email=email,
        password_hash=hash_password("Correct-Horse-9!"),
        role="Operator Tier", plan="free",
        clearance="CONFIDENTIAL", is_active=True,
    )


@pytest.mark.asyncio
async def test_save_tenant_writes_row_and_leaf(patched) -> None:
    email = f"probe-{secrets.token_hex(4)}@example.com"
    ok = await identity_service.identity_store.save_tenant(_account(email))
    assert ok is True, "save_tenant returned False — the seal path did not run"

    streams = await _streams(patched, "identity_user")
    assert len(streams) == 1, f"expected one stream, got {len(streams)}"
    assert streams[0].object_id == email


@pytest.mark.asyncio
async def test_save_session_writes_row_and_leaf(patched) -> None:
    from harmos.api.v1.auth import ActiveSession

    session_id = secrets.token_hex(16)
    sess = ActiveSession(
        session_id=session_id, tenant_id="probe@example.com",
        jti=secrets.token_hex(8), client_ip="127.0.0.1",
        user_agent="pytest", created_at=0.0,
        last_active_at=0.0, expires_at=9e9,
    )

    ok = await identity_service.identity_store.save_session(sess)
    assert ok is True, "save_session returned False — the seal path did not run"

    streams = await _streams(patched, "identity_session")
    assert len(streams) == 1
    assert streams[0].object_id == session_id


@pytest.mark.asyncio
async def test_save_api_key_writes_row_and_leaf(patched) -> None:
    from harmos.core.security import APIKeyManager
    from harmos.api.v1.auth import APIKeyMetadata

    gen = APIKeyManager.generate("probe@example.com", is_test=True)
    # generate() returns a dict; the raw key is under "raw_key".
    raw = gen.get("raw_key") or gen.get("api_key") or gen.get("key")
    assert raw, f"generate() returned no raw key: {sorted(gen)}"
    key_hash = APIKeyManager.hash_key(raw)

    meta = APIKeyMetadata(
        key_id=f"key_{secrets.token_hex(8)}",
        key_hash=key_hash,
        tenant_id="probe@example.com",
        label="probe",
        fingerprint=key_hash[:16],
        scopes=["read"],
        is_test=True,
        allowed_ips=None,
        created_at=0.0,
        expires_at=9e9,
        last_used_at=None,
        is_active=True,
    )

    ok = await identity_service.identity_store.save_api_key(meta)
    assert ok is True, "save_api_key returned False — the seal path did not run"

    streams = await _streams(patched, "identity_api_key")
    assert len(streams) == 1
    assert streams[0].object_id == meta.key_hash


@pytest.mark.asyncio
async def test_second_save_appends_to_the_same_stream(patched) -> None:
    """A second write must extend the chain, not start a new one."""
    email = f"twice-{secrets.token_hex(4)}@example.com"
    account = _account(email)

    assert await identity_service.identity_store.save_tenant(account) is True
    account.plan = "team"
    assert await identity_service.identity_store.save_tenant(account) is True

    streams = await _streams(patched, "identity_user")
    assert len(streams) == 1, "a second write must not create a second stream"
    assert streams[0].chain_length == 2, (
        f"expected 2 leaves, got {streams[0].chain_length}")
