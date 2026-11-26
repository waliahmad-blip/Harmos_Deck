# -*- coding: utf-8 -*-
"""Property: any tamper with a sealed event yields TAMPERED, not VERIFIED.

Catches a verifier that doesn't check a field, and one that returns
VERIFIED on any non-empty signature.

Two subtleties:
  · SealVerifier(session).verify_stream(plane, object_type, object_id)
  · Raw SQL UPDATE bypasses the ORM identity map, so the session must
    expire after tampering or verify_stream reads cached pre-tamper rows.
"""
from __future__ import annotations

import secrets

import pytest
import pytest_asyncio
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from harmos.database import Base
import harmos.models  # noqa: F401
try:
    from _seal_helpers import provision_seal_signer
except ImportError:
    from tests._seal_helpers import provision_seal_signer
from harmos.lib.seal import (
    ActorContext, SealWriter, SealVerifier, TAMPERED, VERIFIED,
)
from harmos.models.economy import CustodyWallet

_ACTOR = ActorContext("system", "tamper-test", "0" * 128)


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/tamper.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


async def _sealed_chain(db, n: int = 1):
    """Create a wallet and seal N events. Returns (wallet, events)."""
    w = CustodyWallet(
        wallet_id=f"WLT-{secrets.token_hex(4).upper()}", tenant_id="T1",
        owner="o", label="tamper", balance=0.0, held=0.0,
        status="ACTIVE", created_at="2026-11-18T00:00:00+00:00")
    db.add(w)
    await db.flush()
    events = []
    for i in range(n):
        ev = await SealWriter(db).append(
            w, event_type=f"EVT_{i}", actor=_ACTOR, payload={"i": i})
        events.append(ev)
    await db.flush()
    return w, events


async def _verify(db, wallet_id):
    """SealVerifier(session).verify_stream(plane, object_type, object_id)."""
    v = SealVerifier(db)
    return await v.verify_stream("custody", "CUSTODY_WALLET", wallet_id)


async def _tamper_and_verify(db, wallet_id, event_id, sql, params):
    """Raw SQL tamper, expire ORM cache, verify.

    db.execute(text(...)) hits the DB, but verify_stream re-queries through
    the ORM and returns cached pre-tamper rows unless we expire first.
    """
    await db.execute(text(sql), {**params, "eid": event_id})
    db.expire_all()
    return await _verify(db, wallet_id)


@pytest.mark.asyncio
async def test_intact_chain_verifies(db):
    """Baseline: an unmodified chain verifies."""
    w, events = await _sealed_chain(db, n=2)
    verdict = await _verify(db, w.wallet_id)
    assert verdict.status == VERIFIED, f"expected VERIFIED, got {verdict}"


@pytest.mark.asyncio
async def test_tampered_leaf_hash_yields_tampered(db):
    """Direct DB tamper of leaf_hash must yield TAMPERED."""
    w, events = await _sealed_chain(db, n=1)
    verdict = await _tamper_and_verify(
        db, w.wallet_id, events[0].event_id,
        "UPDATE seal_events SET leaf_hash = :h WHERE event_id = :eid",
        {"h": "f" * 128})
    assert verdict.status == TAMPERED, f"expected TAMPERED, got {verdict}"


@pytest.mark.asyncio
async def test_tampered_new_state_hash_yields_tampered(db):
    """Direct DB tamper of new_state_hash must yield TAMPERED."""
    w, events = await _sealed_chain(db, n=1)
    verdict = await _tamper_and_verify(
        db, w.wallet_id, events[0].event_id,
        "UPDATE seal_events SET new_state_hash = :h WHERE event_id = :eid",
        {"h": "0" * 128})
    assert verdict.status == TAMPERED, f"expected TAMPERED, got {verdict}"


@pytest.mark.asyncio
async def test_tampered_signature_yields_tampered(db):
    """Direct DB tamper of signature_hex must yield TAMPERED."""
    w, events = await _sealed_chain(db, n=1)
    bad_sig = "a" * len(events[0].signature_hex)
    verdict = await _tamper_and_verify(
        db, w.wallet_id, events[0].event_id,
        "UPDATE seal_events SET signature_hex = :s WHERE event_id = :eid",
        {"s": bad_sig})
    assert verdict.status == TAMPERED, f"expected TAMPERED, got {verdict}"


@pytest.mark.asyncio
async def test_tampered_prev_leaf_hash_yields_tampered(db):
    """Direct DB tamper of prev_leaf_hash breaks the link."""
    w, events = await _sealed_chain(db, n=2)
    verdict = await _tamper_and_verify(
        db, w.wallet_id, events[1].event_id,
        "UPDATE seal_events SET prev_leaf_hash = :h WHERE event_id = :eid",
        {"h": "0" * 128})
    assert verdict.status == TAMPERED, f"expected TAMPERED, got {verdict}"


@pytest.mark.asyncio
async def test_tampered_payload_digest_yields_tampered(db):
    """Direct DB tamper of payload_digest breaks the signed body."""
    w, events = await _sealed_chain(db, n=1)
    verdict = await _tamper_and_verify(
        db, w.wallet_id, events[0].event_id,
        "UPDATE seal_events SET payload_digest = :h WHERE event_id = :eid",
        {"h": "e" * 128})
    assert verdict.status == TAMPERED, f"expected TAMPERED, got {verdict}"


@pytest.mark.asyncio
async def test_tampered_old_state_hash_yields_tampered(db):
    """Direct DB tamper of old_state_hash breaks the signed body."""
    w, events = await _sealed_chain(db, n=1)
    verdict = await _tamper_and_verify(
        db, w.wallet_id, events[0].event_id,
        "UPDATE seal_events SET old_state_hash = :h WHERE event_id = :eid",
        {"h": "d" * 128})
    assert verdict.status == TAMPERED, f"expected TAMPERED, got {verdict}"


@pytest.mark.asyncio
async def test_tampered_event_type_yields_tampered(db):
    """Direct DB tamper of event_type breaks the signed body."""
    w, events = await _sealed_chain(db, n=1)
    verdict = await _tamper_and_verify(
        db, w.wallet_id, events[0].event_id,
        "UPDATE seal_events SET event_type = :t WHERE event_id = :eid",
        {"t": "FORGED_EVENT"})
    assert verdict.status == TAMPERED, f"expected TAMPERED, got {verdict}"
