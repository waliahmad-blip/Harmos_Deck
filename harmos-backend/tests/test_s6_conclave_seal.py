# -*- coding: utf-8 -*-
"""S6-conclave — escrow action + cosignature seals."""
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
from harmos.lib.seal.models import SealEventModel
from harmos.models.core import EscrowAction, EscrowCosignature


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/conclave.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


async def _events(db, object_type, object_id):
    q = select(SealEventModel).where(
        SealEventModel.plane == "conclave",
        SealEventModel.object_type == object_type,
        SealEventModel.object_id == object_id,
    ).order_by(SealEventModel.event_sequence)
    return [e.event_type for e in (await db.execute(q)).scalars().all()]


@pytest.mark.asyncio
async def test_escrow_action_sealed_directly(db):
    """Direct EscrowAction seal via the helper."""
    from harmos.api.v1.conclave import _seal_conclave
    ea = EscrowAction(
        escrow_id=f"ESC-{secrets.token_hex(4).upper()}",
        receipt_id="RCP-1", created_at="2026-11-26T00:00:00+00:00",
        agent_id="a1", tool_name="t1", parameters_json="{}",
        confidence_score=0.9, reasoning="r", status="PENDING",
    )
    db.add(ea)
    await db.flush()
    await _seal_conclave(db, ea, "ESCROW_ACTION_CREATED", status="PENDING")
    await db.flush()
    events = await _events(db, "ESCROW_ACTION", ea.escrow_id)
    assert events == ["ESCROW_ACTION_CREATED"], f"got {events}"


@pytest.mark.asyncio
async def test_escrow_cosignature_sealed_directly(db):
    """Direct EscrowCosignature seal via the helper."""
    from harmos.api.v1.conclave import _seal_conclave
    ec = EscrowCosignature(
        escrow_id="ESC-1", signer_id="s1", role="APPROVER",
        signature_hex="0" * 100, reason="test",
        created_at="2026-11-26T00:00:00+00:00",
    )
    db.add(ec)
    await db.flush()
    await _seal_conclave(db, ec, "ESCROW_COSIGNATURE_ADDED",
                         escrow_id="ESC-1", signer_id="s1")
    await db.flush()
    events = await _events(db, "ESCROW_COSIGNATURE", str(ec.id))
    assert events == ["ESCROW_COSIGNATURE_ADDED"], f"got {events}"


@pytest.mark.asyncio
async def test_resolution_columns_persist(db):
    """The three columns that were previously dead code now persist.

    EscrowAction is a sealed model now, so mutations need a leaf before
    flush. The real path (resolve_escrow) calls _seal_conclave; this
    test does the same."""
    from harmos.api.v1.conclave import _seal_conclave
    ea = EscrowAction(
        escrow_id=f"ESC-{secrets.token_hex(4).upper()}",
        receipt_id="RCP-1", created_at="2026-11-26T00:00:00+00:00",
        agent_id="a1", tool_name="t1", parameters_json="{}",
        confidence_score=0.9, reasoning="r", status="PENDING",
    )
    db.add(ea)
    await db.flush()
    # Creation seal so the row has a leaf (allow_new covers the first flush)
    await _seal_conclave(db, ea, "ESCROW_ACTION_CREATED", status="PENDING")
    # Now mutate the three resolution columns
    ea.status = "APPROVED"
    ea.resolved_at = "2026-11-26T01:00:00+00:00"
    ea.resolved_by = "op1"
    ea.resolution_notes = "looks good"
    await _seal_conclave(db, ea, "ESCROW_ACTION_RESOLVED",
                         escrow_id=ea.escrow_id, status="APPROVED",
                         resolved_by="op1")
    await db.flush()
    await db.refresh(ea)
    assert ea.resolved_at == "2026-11-26T01:00:00+00:00"
    assert ea.resolved_by == "op1"
    assert ea.resolution_notes == "looks good"
