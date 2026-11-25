# -*- coding: utf-8 -*-
"""The newly sealed identity tables must be impossible to write unsealed.

Each sealed table gets both halves: a bypass case that must raise, and the
wired service path that must produce a leaf. A guard that has become a no-op
turns the bypass half red.
"""
from __future__ import annotations

import asyncio
import secrets

import pytest
import pytest_asyncio
from sqlalchemy import String, Integer, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Mapped, mapped_column

from harmos.database import Base
import harmos.models  # noqa: F401
from harmos.lib.bazar_event_seal import (
    BAZAR_EVENT_ALGORITHM, BAZAR_EVENT_DIGEST, BAZAR_EVENT_VERSION, sign_delegation,
)
from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.revocation import RevocationList
from harmos.lib.revocation_store import STORE
from harmos.lib.seal import (
    ActorContext, SealStreamModel, SealWriter, UnsealedMutationError,
)
from harmos.models.bazar import BazarSignerModel, utc_now
from harmos.models.identity import (
    IdentityAuditEventModel, IdentityAuthAssertionModel, IdentityLoginAttemptModel,
    IdentityUserModel,
)
from harmos.services import identity_service
from harmos.services.bazar_deals import ChainWriter

TENANT = "tnt_bypass"
EMAIL = "bypass@example.test"
ACTOR = ActorContext("system", "svc_bypass", "e" * 128)


@pytest.fixture()
def engine(tmp_path):
    path = tmp_path / "bypass.db"
    eng = create_async_engine(f"sqlite+aiosqlite:///{path}")

    async def _create():
        async with eng.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(_create())
    yield eng
    asyncio.run(eng.dispose())


@pytest_asyncio.fixture()
async def db(engine, monkeypatch):
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    monkeypatch.setattr(identity_service, "AsyncSessionLocal", maker)
    monkeypatch.setenv(ChainWriter.SIGNER_SEED_ENV, secrets.token_hex(32))
    genesis = PQCSigner(secrets.token_hex(32))
    now = utc_now()
    key_class = declared_key_class()
    lst = RevocationList.issue(
        genesis, key_class=key_class, plane="bazar", sequence=1,
        issued_at=int(now), expires_at=int(now) + 3600, entries=[])
    STORE.reset_for_tests()
    STORE.install({"bazar": lst}, genesis_public_key_hex=genesis.public_key_hex)
    body = {
        "envelope_version": BAZAR_EVENT_VERSION, "algorithm_id": BAZAR_EVENT_ALGORITHM,
        "digest_algorithm": BAZAR_EVENT_DIGEST, "key_class": key_class,
        "key_id": PQCSigner(__import__("os").environ[ChainWriter.SIGNER_SEED_ENV]).fingerprint,
        "public_key_hex": PQCSigner(__import__("os").environ[ChainWriter.SIGNER_SEED_ENV]).public_key_hex,
        "plane": "bazar", "realm_scope": "*", "sequence": 1,
        "valid_from": str(now - 60), "valid_until": str(now + 3600),
    }
    signed = sign_delegation(genesis, body)
    async with maker() as session:
        session.add(BazarSignerModel(
            key_id=body["key_id"], public_key_hex=body["public_key_hex"],
            key_class=key_class, realm_scope="*", sequence=1,
            valid_from=str(now - 60), valid_until=str(now + 3600),
            delegation_body_json=__import__("json").dumps(signed.body, sort_keys=True),
            delegation_signature_hex=signed.signature_hex, status="ACTIVE"))
        user = IdentityUserModel(
            tenant_id=TENANT, email=EMAIL, password_hash="argon2-placeholder")
        session.add(user)
        await session.flush()
        await SealWriter(session).append(
            user, event_type="TENANT_CREATED", actor=ACTOR,
            payload={"tenant_id": TENANT})
        await session.flush()
        await session.commit()
    identity_service.identity_store._db_available = True
    identity_service.identity_store.sessions.clear()
    identity_service.identity_store.api_keys.clear()
    yield maker
    STORE.reset_for_tests()


async def _streams(maker, object_type):
    async with maker() as session:
        return (await session.execute(select(SealStreamModel).where(
            SealStreamModel.object_type == object_type))).scalars().all()


@pytest.mark.asyncio
async def test_unsealed_audit_event_raises(db):
    async with db() as session:
        session.add(IdentityAuditEventModel(
            event_id="AE-1", event_type="T", tenant_id=TENANT))
        await session.flush()
        with pytest.raises(UnsealedMutationError):
            await session.commit()


@pytest.mark.asyncio
async def test_persist_audit_event_seals(db):
    ok = await identity_service.identity_store.persist_audit_event(
        "AE-2", "LOGIN", TENANT, principal_id="p", entry_hash="0" * 128)
    assert ok is True
    assert len(await _streams(db, "identity_audit_event")) == 1


@pytest.mark.asyncio
async def test_unsealed_login_attempt_raises(db):
    async with db() as session:
        session.add(IdentityLoginAttemptModel(email=EMAIL, client_ip="1.1.1.1"))
        await session.flush()
        with pytest.raises(UnsealedMutationError):
            await session.commit()


@pytest.mark.asyncio
async def test_record_login_attempt_seals_and_bumps_counter(db):
    await identity_service.identity_store.record_login_attempt(EMAIL, "1.1.1.1", False, "bad")
    assert len(await _streams(db, "identity_login_attempt")) == 1
    async with db() as session:
        row = (await session.execute(select(IdentityUserModel).where(
            IdentityUserModel.email == EMAIL))).scalars().first()
        assert row.failed_login_attempts == 1


@pytest.mark.asyncio
async def test_unsealed_auth_assertion_raises(db):
    async with db() as session:
        session.add(IdentityAuthAssertionModel(
            assertion_id="AA-1", tenant_id=TENANT, assertion_digest="0" * 128))
        await session.flush()
        with pytest.raises(UnsealedMutationError):
            await session.commit()
