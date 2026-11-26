# -*- coding: utf-8 -*-
"""verify_causal_order(upstream_stream_id, downstream_event_id) -> bool.

Returns True iff the upstream stream's latest event has a lower
global_seq than the downstream event. False if either is missing.

The 16 surviving mutants on this function were all "no tests" — no test
called it. This proves the three branches: ordered, reversed, missing.
"""
from __future__ import annotations

import secrets

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from harmos.database import Base
import harmos.models  # noqa: F401
try:
    from _seal_helpers import provision_seal_signer
except ImportError:
    from tests._seal_helpers import provision_seal_signer
from harmos.lib.seal import ActorContext, SealVerifier, SealWriter
from harmos.models.economy import CustodyWallet

_ACTOR = ActorContext("system", "causal-test", "0" * 128)


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/causal.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


async def _wallet(db):
    w = CustodyWallet(
        wallet_id=f"WLT-{secrets.token_hex(4).upper()}", tenant_id="T1",
        owner="o", label="causal", balance=0.0, held=0.0,
        status="ACTIVE", created_at="2026-11-18T00:00:00+00:00")
    db.add(w)
    await db.flush()
    return w


async def _two_streams(db):
    """Create two independent streams. Returns (upstream_ev, downstream_ev)."""
    w1 = await _wallet(db)
    up = await SealWriter(db).append(
        w1, event_type="UPSTREAM", actor=_ACTOR, payload={})
    w2 = await _wallet(db)
    down = await SealWriter(db).append(
        w2, event_type="DOWNSTREAM", actor=_ACTOR, payload={})
    await db.flush()
    return up, down


@pytest.mark.asyncio
async def test_causal_order_ordered_returns_true(db):
    """Upstream created before downstream -> True."""
    up, down = await _two_streams(db)
    v = SealVerifier(db)
    result = await v.verify_causal_order(up.stream_id, down.event_id)
    assert result is True, f"expected True, got {result}"


@pytest.mark.asyncio
async def test_causal_order_reversed_returns_false(db):
    """Downstream created before upstream -> False."""
    up, down = await _two_streams(db)
    v = SealVerifier(db)
    result = await v.verify_causal_order(down.stream_id, up.event_id)
    assert result is False, f"expected False, got {result}"


@pytest.mark.asyncio
async def test_causal_order_missing_upstream_returns_false(db):
    """Unknown upstream stream -> False."""
    _, down = await _two_streams(db)
    v = SealVerifier(db)
    result = await v.verify_causal_order("UNKNOWN-STREAM-ID", down.event_id)
    assert result is False, f"expected False, got {result}"


@pytest.mark.asyncio
async def test_causal_order_missing_downstream_returns_false(db):
    """Unknown downstream event -> False."""
    up, _ = await _two_streams(db)
    v = SealVerifier(db)
    result = await v.verify_causal_order(up.stream_id, "UNKNOWN-EVENT-ID")
    assert result is False, f"expected False, got {result}"
