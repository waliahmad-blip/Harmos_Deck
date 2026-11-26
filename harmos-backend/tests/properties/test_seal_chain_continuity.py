# -*- coding: utf-8 -*-
"""Property: a chain of appends produces a continuous, well-ordered chain.

For any list of event types, every leaf's prev_leaf_hash equals the
previous leaf's leaf_hash, and event_sequence is 0, 1, 2, ... exactly.
Catches a writer mutant that skips stream.chain_head update, or one that
computes prev from the wrong source.
"""
from __future__ import annotations

import secrets

import pytest
import pytest_asyncio
from hypothesis import HealthCheck, given, settings, strategies as st
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from harmos.database import Base
import harmos.models  # noqa: F401
try:
    from _seal_helpers import provision_seal_signer
except ImportError:
    from tests._seal_helpers import provision_seal_signer
from harmos.lib.seal import ActorContext, SealWriter
from harmos.lib.seal.envelope import GENESIS_PREV
from harmos.lib.seal.models import SealEventModel
from harmos.models.economy import CustodyWallet

_ACTOR = ActorContext("system", "chain-test", "0" * 128)


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/chain.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


def _bare_wallet() -> CustodyWallet:
    return CustodyWallet(
        wallet_id=f"WLT-{secrets.token_hex(4).upper()}", tenant_id="T1",
        owner="o", label="chain", balance=0.0, held=0.0,
        status="ACTIVE", created_at="2026-11-18T00:00:00+00:00")


@given(events=st.lists(
    st.text(min_size=1, max_size=32, alphabet=st.characters(
        whitelist_categories=("Lu", "Ll", "Nd", "Pc"))),
    min_size=1, max_size=10))
@settings(max_examples=10, deadline=None,
          suppress_health_check=[HealthCheck.function_scoped_fixture])
@pytest.mark.asyncio
async def test_chain_continuous_and_ordered(db, events):
    """Every leaf's prev equals the prior leaf's hash; sequences are 0..n-1."""
    w = _bare_wallet()
    db.add(w)
    await db.flush()

    leaves = []
    for et in events:
        ev = await SealWriter(db).append(
            w, event_type=et, actor=_ACTOR, payload={"i": len(leaves)})
        leaves.append(ev)
    await db.flush()

    # First leaf's prev is GENESIS_PREV
    assert leaves[0].prev_leaf_hash == GENESIS_PREV
    assert leaves[0].event_sequence == 0
    assert leaves[0].chain_length == 1

    # Each subsequent leaf chains to the previous
    for i in range(1, len(leaves)):
        assert leaves[i].prev_leaf_hash == leaves[i - 1].leaf_hash, (
            f"leaf {i} prev != leaf {i-1} hash: "
            f"{leaves[i].prev_leaf_hash[:16]} != {leaves[i-1].leaf_hash[:16]}")
        assert leaves[i].event_sequence == i, (
            f"leaf {i} seq = {leaves[i].event_sequence}")
        assert leaves[i].chain_length == i + 1

    # Verify against the DB rows, not just the in-memory objects
    q = select(SealEventModel).where(
        SealEventModel.object_id == w.wallet_id,
        SealEventModel.plane == "custody",
    ).order_by(SealEventModel.event_sequence)
    rows = list((await db.execute(q)).scalars().all())
    assert len(rows) == len(events)
    for i in range(1, len(rows)):
        assert rows[i].prev_leaf_hash == rows[i - 1].leaf_hash


@given(n=st.integers(min_value=2, max_value=8))
@settings(max_examples=6, deadline=None,
          suppress_health_check=[HealthCheck.function_scoped_fixture])
@pytest.mark.asyncio
async def test_chain_head_matches_last_leaf(db, n):
    """After N appends, the stream's chain_head equals the last leaf."""
    from harmos.lib.seal.models import SealStreamModel
    w = _bare_wallet()
    db.add(w)
    await db.flush()

    last = None
    for i in range(n):
        last = await SealWriter(db).append(
            w, event_type=f"EVT_{i}", actor=_ACTOR, payload={})
    await db.flush()

    q = select(SealStreamModel).where(
        SealStreamModel.object_id == w.wallet_id,
        SealStreamModel.plane == "custody",
    )
    stream = (await db.execute(q)).scalars().first()
    assert stream is not None
    assert stream.chain_head == last.leaf_hash
    assert stream.chain_length == n
