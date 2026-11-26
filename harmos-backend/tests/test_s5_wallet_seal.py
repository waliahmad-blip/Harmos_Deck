# -*- coding: utf-8 -*-
"""S5-A2.2 — every CustodyWallet transition emits exactly one leaf."""
from __future__ import annotations

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from harmos.database import Base
import harmos.models  # noqa: F401
from harmos.lib.seal import SealEventModel, UnsealedMutationError
from harmos.services import custodian_service as svc
from tests._seal_helpers import provision_seal_signer

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/wallet.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


def _oid():
    cols = {c.key for c in SealEventModel.__mapper__.columns}
    for cand in ("object_id", "seal_object_id", "object_key"):
        if cand in cols:
            return getattr(SealEventModel, cand)
    raise AssertionError(f"no object-id column among {sorted(cols)}")


async def _leaves(session, object_id):
    col = _oid()
    rows = (await session.execute(
        select(SealEventModel).where(col == object_id)
        .order_by(SealEventModel.event_sequence)
    )).scalars().all()
    return rows


async def _wallet(db, tenant="t1"):
    return await svc.create_wallet(db, tenant, owner="ops", label="treasury", currency="HCR")


class TestWalletSeal:
    async def test_create_emits_one_leaf(self, db):
        w = await _wallet(db)
        leaves = await _leaves(db, w.wallet_id)
        assert [l.event_type for l in leaves] == ["WALLET_CREATED"]
        assert leaves[0].event_sequence == 0

    async def test_update_emits_leaf_and_moves_state(self, db):
        w = await _wallet(db)
        before = (await _leaves(db, w.wallet_id))[-1].new_state_hash
        await svc.update_wallet(db, w, label="renamed")
        leaves = await _leaves(db, w.wallet_id)
        assert [l.event_type for l in leaves] == ["WALLET_CREATED", "WALLET_UPDATED"]
        assert leaves[-1].new_state_hash != before

    async def test_freeze_emits_leaf(self, db):
        w = await _wallet(db)
        await svc.freeze_wallet(db, w, reason="aml review")
        leaves = await _leaves(db, w.wallet_id)
        assert leaves[-1].event_type == "WALLET_FROZEN"
        assert w.frozen_reason == "aml review"

    async def test_unfreeze_emits_leaf(self, db):
        w = await _wallet(db)
        await svc.freeze_wallet(db, w, reason="x")
        await svc.unfreeze_wallet(db, w)
        leaves = await _leaves(db, w.wallet_id)
        assert leaves[-1].event_type == "WALLET_UNFROZEN"
        assert w.frozen_reason is None

    async def test_close_emits_leaf(self, db):
        w = await _wallet(db)
        await svc.close_wallet(db, w)
        leaves = await _leaves(db, w.wallet_id)
        assert leaves[-1].event_type == "WALLET_CLOSED"
        assert w.closed_at is not None

    async def test_fund_emits_leaf_and_moves_state(self, db):
        w = await _wallet(db)
        before = (await _leaves(db, w.wallet_id))[-1].new_state_hash
        await svc.fund_wallet(db, w, 10.0, "seed")
        leaves = await _leaves(db, w.wallet_id)
        assert leaves[-1].event_type == "WALLET_FUNDED"
        assert leaves[-1].new_state_hash != before
        assert w.balance == 10.0

    async def test_fund_payload_binds_the_amount(self, db):
        a = await _wallet(db, "t1")
        b = await _wallet(db, "t2")
        await svc.fund_wallet(db, a, 10.0, "same")
        await svc.fund_wallet(db, b, 20.0, "same")
        da = (await _leaves(db, a.wallet_id))[-1].payload_digest
        dbb = (await _leaves(db, b.wallet_id))[-1].payload_digest
        assert da != dbb

    async def test_chain_links_are_unbroken(self, db):
        w = await _wallet(db)
        await svc.update_wallet(db, w, label="two")
        await svc.freeze_wallet(db, w, reason="hold")
        await svc.unfreeze_wallet(db, w)
        await svc.fund_wallet(db, w, 5.0, "top up")
        leaves = await _leaves(db, w.wallet_id)
        assert len(leaves) == 5
        assert [l.event_sequence for l in leaves] == [0, 1, 2, 3, 4]
        for prev, cur in zip(leaves, leaves[1:]):
            assert cur.prev_leaf_hash == prev.leaf_hash
        # old_state_hash is the empty-state digest: no caller supplies old_state
        assert len({l.old_state_hash for l in leaves}) == 1


class TestWalletNegativeControls:
    async def test_direct_label_mutation_without_leaf_raises(self, db):
        w = await _wallet(db)
        w.label = "sneaky"
        with pytest.raises(UnsealedMutationError):
            await db.commit()

    async def test_direct_balance_mutation_without_leaf_raises(self, db):
        w = await _wallet(db)
        w.balance = 999.0
        with pytest.raises(UnsealedMutationError):
            await db.commit()
