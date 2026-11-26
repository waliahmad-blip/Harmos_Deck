# -*- coding: utf-8 -*-
"""S7 phase 2: verify_batch — root recomputation, tamper detection."""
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
from harmos.lib.seal import ActorContext, SealVerifier, SealWriter, TAMPERED, VERIFIED
from harmos.lib.seal.models import SealEventModel
from harmos.models.economy import CustodyWallet

_ACTOR = ActorContext("system", "verify-test", "0" * 128)


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/vb.db")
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
        owner="o", label="v", balance=0.0, held=0.0,
        status="ACTIVE", created_at="2026-11-18T00:00:00+00:00")
    db.add(w); await db.flush()
    return w


async def _batch(db, n=3):
    wallets = [await _wallet(db) for _ in range(n)]
    batch_id = f"BATCH-{secrets.token_hex(4).upper()}"
    result = await SealWriter(db).append_batch(
        items=[
            {"entity": w, "event_type": "EVT", "payload": {"i": i}}
            for i, w in enumerate(wallets)
        ],
        batch_id=batch_id, epoch_day=20000, actor=_ACTOR,
    )
    await db.flush()
    return batch_id, result


@pytest.mark.asyncio
async def test_verify_batch_intact_returns_verified(db):
    batch_id, _ = await _batch(db, 3)
    result = await SealVerifier(db).verify_batch(batch_id)
    assert result.status == VERIFIED, f"got {result}"


@pytest.mark.asyncio
async def test_verify_batch_unknown_returns_tampered(db):
    result = await SealVerifier(db).verify_batch("UNKNOWN-BATCH")
    assert result.status == TAMPERED
    assert "not found" in result.reason


@pytest.mark.asyncio
async def test_verify_batch_tampered_leaf_returns_tampered(db):
    """Corrupt one individual event's leaf_hash; root recomputation fails."""
    batch_id, _ = await _batch(db, 3)
    # Find one non-BATCH_SEALED event
    q = select(SealEventModel).where(
        SealEventModel.batch_id == batch_id,
        SealEventModel.event_type == "EVT",
    ).limit(1)
    ev = (await db.execute(q)).scalars().first()
    # Tamper the leaf hash (raw SQL, bypasses guard)
    await db.execute(text(
        "UPDATE seal_events SET leaf_hash = :h WHERE event_id = :eid"),
        {"h": "f" * 128, "eid": ev.event_id})
    db.expire_all()
    result = await SealVerifier(db).verify_batch(batch_id)
    assert result.status == TAMPERED, f"got {result}"
    assert "mismatch" in result.reason


@pytest.mark.asyncio
async def test_verify_batch_tampered_batch_row_returns_tampered(db):
    """Tamper the seal_batches.batch_root; verify catches it."""
    batch_id, _ = await _batch(db, 3)
    await db.execute(text(
        "UPDATE seal_batches SET batch_root = :h WHERE batch_id = :bid"),
        {"h": "0" * 128, "bid": batch_id})
    db.expire_all()
    result = await SealVerifier(db).verify_batch(batch_id)
    assert result.status == TAMPERED, f"got {result}"
    assert "mismatch" in result.reason


@pytest.mark.asyncio
async def test_verify_batch_missing_events_returns_tampered(db):
    """Delete the individual events; verify sees no leaves."""
    batch_id, _ = await _batch(db, 3)
    await db.execute(text(
        "DELETE FROM seal_events WHERE batch_id = :bid AND event_type = 'EVT'"),
        {"bid": batch_id})
    db.expire_all()
    result = await SealVerifier(db).verify_batch(batch_id)
    assert result.status == TAMPERED
    assert "no individual events" in result.reason


@pytest.mark.asyncio
@pytest.mark.parametrize("n", [1, 2, 5, 10, 25])
async def test_verify_batch_any_size(db, n):
    """Any batch size verifies."""
    batch_id, result = await _batch(db, n)
    assert result["event_count"] == n
    verdict = await SealVerifier(db).verify_batch(batch_id)
    assert verdict.status == VERIFIED, f"n={n}: got {verdict}"
