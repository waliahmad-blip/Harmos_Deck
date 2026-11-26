# -*- coding: utf-8 -*-
"""Batch settlement isolation: a failed batch must not leak into the next."""
from __future__ import annotations
import secrets
import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from harmos.database import Base
import harmos.models  # noqa: F401
try:
    from _seal_helpers import provision_seal_signer
except ImportError:
    from tests._seal_helpers import provision_seal_signer
from harmos.models.economy import CustodyLedgerEntry, CustodyWallet
from harmos.services import custodian_service as cs


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/batch.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


async def _wallet(db, balance="0"):
    w = CustodyWallet(
        wallet_id=f"WLT-{secrets.token_hex(4).upper()}", tenant_id="T1",
        owner="o", label="batch", balance=0.0, held=0.0,
        status="ACTIVE", created_at="2026-11-18T00:00:00+00:00")
    db.add(w); await db.flush()
    if float(balance) > 0:
        await cs.fund_wallet(db, w, float(balance), "seed")
        await db.flush()
    return w


@pytest.mark.asyncio
async def test_failed_batch_does_not_leak(db):
    wallet_src = await _wallet(db, "100.0")
    dst = await _wallet(db, "0.0")
    b1 = await cs.create_settlement(db, "T1", from_wallet=wallet_src.wallet_id,
        to_wallet=dst.wallet_id, amount=10.0, reference="r1", hold_id=None)
    b2 = await cs.create_settlement(db, "T1", from_wallet=wallet_src.wallet_id,
        to_wallet=dst.wallet_id, amount=20.0, reference="r2", hold_id=None)
    b3 = await cs.create_settlement(db, "T1", from_wallet=wallet_src.wallet_id,
        to_wallet=dst.wallet_id, amount=30.0, reference="r3", hold_id=None)
    await db.flush()
    # Capture IDs as strings before the call. The savepoint inside
    # batch_execute_settlements rolls back on failure, expiring batch
    # objects. Accessing b2.batch_id after the call triggers a sync
    # refresh -> MissingGreenlet. Strings immune.
    b1_id, b2_id, b3_id = b1.batch_id, b2.batch_id, b3.batch_id
    b2.fee = 999.0
    await db.flush()
    result = await cs.batch_execute_settlements(db, "T1", [b1_id, b2_id, b3_id])
    assert result["executed_count"] == 2, f"got {result}"
    assert result["failed_count"] == 1, f"got {result}"
    assert b2_id in [f["batch_id"] for f in result["failed"]]
    await db.refresh(dst); await db.refresh(wallet_src)
    assert abs(dst.balance - 40.0) < 0.001, f"dst.balance = {dst.balance}"
    q = select(CustodyLedgerEntry).where(
        CustodyLedgerEntry.reference == b2_id)
    rows = list((await db.execute(q)).scalars().all())
    settle_rows = [r for r in rows if r.kind == "SETTLE_OUT"]
    assert len(settle_rows) == 0, f"b2 leaked {len(settle_rows)} SETTLE_OUT rows"
