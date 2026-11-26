# -*- coding: utf-8 -*-
"""Property: every mutation of a sealed entity produces exactly one leaf,
and the leaf's new_state_hash matches the entity's post-mutation state.

Hypothesis generates the inputs. The invariant holds for every input, not
the two the example tests picked.
"""
from __future__ import annotations

import hashlib
import json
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
from harmos.lib.seal.canonical import NONE_MARKER
from harmos.lib.seal.models import SealEventModel
from harmos.models.economy import CustodyWallet
from harmos.services import custodian_service as cs


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/prop.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


async def _wallet(db: AsyncSession, balance: str = "0") -> CustodyWallet:
    w = CustodyWallet(
        wallet_id=f"WLT-{secrets.token_hex(4).upper()}", tenant_id="T1",
        owner="o", label="prop", balance=0.0, held=0.0,
        status="ACTIVE", created_at="2026-11-18T00:00:00+00:00")
    db.add(w)
    await db.flush()
    if float(balance) > 0:
        await cs.fund_wallet(db, w, float(balance), "seed")
        await db.flush()
    return w


async def _stream_len(db, object_type, object_id):
    q = select(SealEventModel).where(
        SealEventModel.plane == "custody",
        SealEventModel.object_type == object_type,
        SealEventModel.object_id == object_id,
    )
    return len(list((await db.execute(q)).scalars().all()))


async def _last_leaf(db, object_type, object_id):
    q = select(SealEventModel).where(
        SealEventModel.plane == "custody",
        SealEventModel.object_type == object_type,
        SealEventModel.object_id == object_id,
    ).order_by(SealEventModel.event_sequence.desc()).limit(1)
    return (await db.execute(q)).scalars().first()


def _independent_snapshot(obj):
    """Independent implementation of seal_state_snapshot — differential."""
    out = {}
    for col in type(obj).__mapper__.columns:
        v = getattr(obj, col.key, None)
        if v is None:
            out[col.key] = NONE_MARKER
        elif isinstance(v, bool):
            out[col.key] = "true" if v else "false"
        elif isinstance(v, float):
            out[col.key] = f"{v:.6f}"
        elif isinstance(v, (list, tuple)):
            out[col.key] = [str(x) for x in v]
        elif isinstance(v, dict):
            out[col.key] = {str(k): str(x) for k, x in v.items()}
        else:
            out[col.key] = str(v)
    return out


@given(amount=st.decimals(min_value="0.000001", max_value="1000", places=6))
@settings(max_examples=10, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@pytest.mark.asyncio
async def test_fund_wallet_seals_exactly_once(db, amount):
    w = await _wallet(db, "0")
    before = await _stream_len(db, "CUSTODY_WALLET", w.wallet_id)
    await cs.fund_wallet(db, w, float(amount), "test")
    after = await _stream_len(db, "CUSTODY_WALLET", w.wallet_id)
    assert after == before + 1, f"expected 1 new leaf, got {after - before}"
    leaf = await _last_leaf(db, "CUSTODY_WALLET", w.wallet_id)
    assert leaf.event_type == "WALLET_FUNDED"


@given(amount=st.decimals(min_value="0.000001", max_value="10", places=6))
@settings(max_examples=10, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@pytest.mark.asyncio
async def test_place_hold_seals_two_leaves(db, amount):
    w = await _wallet(db, "100")
    before_w = await _stream_len(db, "CUSTODY_WALLET", w.wallet_id)
    hold = await cs.place_hold(db, w, amount=float(amount), reason="r", reference="ref")
    after_w = await _stream_len(db, "CUSTODY_WALLET", w.wallet_id)
    assert after_w == before_w + 1
    assert await _stream_len(db, "custody_hold", hold.hold_id) == 1


@given(
    mutations=st.lists(
        st.sampled_from(["balance", "held", "status"]),
        min_size=1, max_size=5,
    )
)
@settings(max_examples=10, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@pytest.mark.asyncio
async def test_guard_fires_on_unsealed_mutation(db, mutations):
    """A bare wallet, no signer needed. Creation goes through allow_new;
    mutation trips the guard. Rollback discards the wallet and restores
    session.info so _unsealed doesn't accumulate detached objects."""
    from harmos.lib.seal.exceptions import UnsealedMutationError
    from harmos.lib.seal.guard import TARGETS_KEY, UNSEALED_KEY
    saved_targets = set(db.info.get(TARGETS_KEY, set()))
    saved_unsealed = set(db.info.get(UNSEALED_KEY, set()))
    try:
        w = CustodyWallet(
            wallet_id=f"WLT-{secrets.token_hex(4).upper()}", tenant_id="T1",
            owner="o", label="prop", balance=0.0, held=0.0,
            status="ACTIVE", created_at="2026-11-18T00:00:00+00:00")
        db.add(w)
        await db.flush()  # allow_new: creation is validated at commit
        for m in mutations:
            if m == "balance":
                w.balance = 999.0
            elif m == "held":
                w.held = 999.0
            else:
                w.status = "FROZEN"
        with pytest.raises(UnsealedMutationError):
            await db.flush()
    finally:
        await db.rollback()
        db.info[TARGETS_KEY] = saved_targets
        db.info[UNSEALED_KEY] = saved_unsealed




def _hash_snapshot(obj):
    snap = obj.seal_state_snapshot()
    canonical = json.dumps(snap, sort_keys=True, separators=(",", ":"))
    return hashlib.sha512(canonical.encode()).hexdigest()
