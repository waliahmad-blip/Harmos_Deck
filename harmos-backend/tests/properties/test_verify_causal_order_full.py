# -*- coding: utf-8 -*-
"""Comprehensive verify_causal_order — kill surviving mutants.

The 4-case test in test_verify_causal_order.py covers ordered/reversed/
missing. The 6 surviving mutants are likely:
- .desc() → .asc() (needs multi-event stream to distinguish)
- or → and (needs both-None case)
- < → <= (needs equal global_seq case)
"""
from __future__ import annotations
import secrets
import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from harmos.database import Base
import harmos.models  # noqa: F401
try:
    from _seal_helpers import provision_seal_signer
except ImportError:
    from tests._seal_helpers import provision_seal_signer
from harmos.lib.seal import ActorContext, SealVerifier, SealWriter
from harmos.models.economy import CustodyWallet

_ACTOR = ActorContext("system", "causal-full", "0" * 128)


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
    db.add(w); await db.flush()
    return w


async def _stream_with_events(db, n):
    w = await _wallet(db)
    evs = []
    for i in range(n):
        evs.append(await SealWriter(db).append(
            w, event_type=f"E{i}", actor=_ACTOR, payload={}))
    await db.flush()
    return w, evs


# ─── PROVES desc order: latest upstream event, not earliest ─────────
@pytest.mark.asyncio
async def test_uses_latest_upstream_event(db):
    """Upstream stream has 3 events (global_seq 1,2,3). Downstream is
    event 2 (global_seq 2). Correct (desc): up=e3 seq 3, 3<2=False.
    Wrong (asc): up=e1 seq 1, 1<2=True. So this kills .desc()→.asc()."""
    w, evs = await _stream_with_events(db, 3)
    result = await SealVerifier(db).verify_causal_order(
        w.wallet_id,  # stream A (same stream as evs)
        evs[1].event_id)  # event 2 in same stream
    # evs[1] is event 2 of 3. Latest is evs[2] seq 3. 3 < 2 = False.
    # If asc, up = evs[0] seq 1. 1 < 2 = True.
    assert result is False, "must use latest upstream event (desc)"


# ─── < vs <= is equivalent under UNIQUE(global_seq) ────────────────
# global_seq is UNIQUE on seal_events, so up.global_seq == down.global_seq
# is impossible. The < -> <= mutant is functionally equivalent. Accepted
# as unkillable.


# ─── PROVES `or` not `and` (both None) ─────────────────────────────
@pytest.mark.asyncio
async def test_both_missing_returns_false(db):
    """Both unknown -> False. If `or` mutated to `and`, both-None
    would still return False but through a different code path. But
    a test with only one missing proves `or` works, and this one
    proves both-None is handled."""
    result = await SealVerifier(db).verify_causal_order(
        "UNKNOWN-STREAM", "UNKNOWN-EVENT")
    assert result is False


# ─── Only upstream missing (already covered but reinforce) ─────────
@pytest.mark.asyncio
async def test_only_upstream_missing(db):
    w, evs = await _stream_with_events(db, 1)
    result = await SealVerifier(db).verify_causal_order(
        "UNKNOWN-STREAM", evs[0].event_id)
    assert result is False


# ─── Only downstream missing ────────────────────────────────────────
@pytest.mark.asyncio
async def test_only_downstream_missing(db):
    w, evs = await _stream_with_events(db, 1)
    result = await SealVerifier(db).verify_causal_order(
        w.wallet_id, "UNKNOWN-EVENT")
    assert result is False


# ─── Multi-event downstream stream ─────────────────────────────────
@pytest.mark.asyncio
async def test_downstream_in_multi_event_stream(db):
    """Downstream event is from a stream with multiple events.
    Correctly resolves via event_id, not stream_id."""
    w1, evs1 = await _stream_with_events(db, 1)  # seq 1
    w2, evs2 = await _stream_with_events(db, 3)  # seq 2,3,4
    # Downstream is evs2[1] (seq 3). Upstream is w1 (latest seq 1).
    # 1 < 3 = True.
    result = await SealVerifier(db).verify_causal_order(
        evs1[0].stream_id, evs2[1].event_id)
    assert result is True
