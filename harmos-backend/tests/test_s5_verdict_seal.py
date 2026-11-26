# -*- coding: utf-8 -*-
"""S5-A2.3 — verdict plane seal coverage."""
from __future__ import annotations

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
from harmos.lib.seal.exceptions import UnsealedMutationError
from harmos.lib.seal.models import SealEventModel
from harmos.services import verdict_service as vs


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/verdict.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


async def _events(db, object_type, object_id):
    q = select(SealEventModel).where(
        SealEventModel.plane == "custody",
        SealEventModel.object_type == object_type,
        SealEventModel.object_id == object_id,
    ).order_by(SealEventModel.event_sequence)
    return [e.event_type for e in (await db.execute(q)).scalars().all()]


@pytest.mark.asyncio
async def test_open_dispute_emits_leaf(db):
    d = await vs.open_dispute(db, "T1", claimant="a", respondent="b",
                              category="TEST", claim="test claim")
    await db.flush()
    assert "DISPUTE_OPENED" in await _events(db, "DISPUTE_CASE", d.dispute_id)


@pytest.mark.asyncio
async def test_assign_arbiter_emits_leaf(db):
    d = await vs.open_dispute(db, "T1", claimant="a", respondent="b",
                              category="TEST", claim="test claim")
    await db.flush()
    await vs.assign_arbiter(db, d, "arbiter1")
    assert "DISPUTE_ARBITER_ASSIGNED" in await _events(db, "DISPUTE_CASE", d.dispute_id)


@pytest.mark.asyncio
async def test_submit_evidence_emits_two_leaves(db):
    d = await vs.open_dispute(db, "T1", claimant="a", respondent="b",
                              category="TEST", claim="test claim")
    await db.flush()
    p = await vs.submit_evidence(db, d, submitted_by="a", side="claimant",
                                 kind="DOC", content="evidence", weight=1.0)
    await db.flush()
    assert "DISPUTE_EVIDENCE_ADDED" in await _events(db, "DISPUTE_CASE", d.dispute_id)
    assert "EVIDENCE_SUBMITTED" in await _events(db, "EVIDENCE_PACKET", p.evidence_id)


@pytest.mark.asyncio
async def test_retract_evidence_emits_two_leaves(db):
    d = await vs.open_dispute(db, "T1", claimant="a", respondent="b",
                              category="TEST", claim="test claim")
    await db.flush()
    p = await vs.submit_evidence(db, d, submitted_by="a", side="claimant",
                                 kind="DOC", content="evidence", weight=1.0)
    await db.flush()
    await vs.retract_evidence(db, d, p, actor="a")
    await db.flush()
    assert "DISPUTE_EVIDENCE_RETRACTED" in await _events(db, "DISPUTE_CASE", d.dispute_id)
    assert "EVIDENCE_RETRACTED" in await _events(db, "EVIDENCE_PACKET", p.evidence_id)


@pytest.mark.asyncio
async def test_rule_dispute_emits_two_leaves(db):
    d = await vs.open_dispute(db, "T1", claimant="a", respondent="b",
                              category="TEST", claim="test claim")
    await db.flush()
    await vs.submit_evidence(db, d, submitted_by="a", side="claimant",
                             kind="DOC", content="evidence", weight=1.0)
    await db.flush()
    v = await vs.rule_dispute(db, d)
    await db.flush()
    assert "DISPUTE_RULED" in await _events(db, "DISPUTE_CASE", d.dispute_id)
    assert "VERDICT_RECORDED" in await _events(db, "VERDICT_RECORD", v.verdict_id)


@pytest.mark.asyncio
async def test_close_dispute_emits_leaf(db):
    d = await vs.open_dispute(db, "T1", claimant="a", respondent="b",
                              category="TEST", claim="test claim")
    await db.flush()
    await vs.close_dispute(db, d, reason="test")
    assert "DISPUTE_CLOSED" in await _events(db, "DISPUTE_CASE", d.dispute_id)


@pytest.mark.asyncio
async def test_appeal_flow_emits_leaves(db):
    d = await vs.open_dispute(db, "T1", claimant="a", respondent="b",
                              category="TEST", claim="test claim")
    await db.flush()
    await vs.submit_evidence(db, d, submitted_by="a", side="claimant",
                             kind="DOC", content="evidence", weight=1.0)
    await db.flush()
    await vs.rule_dispute(db, d)
    await db.flush()
    await vs.open_appeal(db, d, grounds="test", actor="a")
    await db.flush()
    await vs.rule_appeal(db, d)
    await db.flush()
    events = await _events(db, "DISPUTE_CASE", d.dispute_id)
    assert "DISPUTE_APPEALED" in events
    assert "DISPUTE_APPEAL_RULED" in events


@pytest.mark.asyncio
async def test_dispute_mutation_without_leaf_raises(db):
    d = await vs.open_dispute(db, "T1", claimant="a", respondent="b",
                              category="TEST", claim="test claim")
    await db.flush()
    d.status = "CLOSED"
    with pytest.raises(UnsealedMutationError):
        await db.flush()
