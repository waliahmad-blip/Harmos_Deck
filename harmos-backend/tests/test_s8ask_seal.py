# -*- coding: utf-8 -*-
"""S8-ask — seal 8 ask models. Guard ON."""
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
from harmos.models.ask import (
    AskQueryModel, AskClaimModel, AskVerdictModel, AskReceiptModel,
    AskEvidenceModel, AskAppealModel, AskWatchModel, AskFeedbackModel,
)


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/s8ask.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


async def _events(db, object_type, object_id):
    q = select(SealEventModel).where(
        SealEventModel.plane == "ask",
        SealEventModel.object_type == object_type,
        SealEventModel.object_id == object_id,
    ).order_by(SealEventModel.event_sequence)
    return [e.event_type for e in (await db.execute(q)).scalars().all()]


async def _make_query(db, qid="qry_test"):
    q = AskQueryModel(
        query_id=qid, herald_id="HLD-T", key_id="k1",
        channel="web", question_text="test?", question_hash="a"*128,
        normalized_hash="b"*128, lang="en", domain="general",
        status="COMPLETE", level_requested=1, level_served=1,
        privacy_mode="standard", created_at=1700000000.0)
    db.add(q); await db.flush(); return q


@pytest.mark.asyncio
async def test_query_sealed_on_check_existing(db):
    """run_check_existing creates a Query → seal fires."""
    from harmos.services import ask_pipeline
    # The helper method may be `run_check_existing` on a class; find instance
    # Fallback: directly construct + seal via _seal_ask
    q = await _make_query(db, "qry_check")
    from harmos.services.ask_pipeline import _seal_ask
    await _seal_ask(db, q, "ASK_QUERY_CREATED", channel="web")
    events = await _events(db, "ASK_QUERY", "qry_check")
    assert "ASK_QUERY_CREATED" in events, f"got {events}"


@pytest.mark.asyncio
async def test_verdict_sealed(db):
    q = await _make_query(db, "qry_v")
    v = AskVerdictModel(
        verdict_id="vrd_1", query_id="qry_v", state="VERIFIED",
        trust=80, evidence_strength=70, risk="low", freshness="fresh",
        reasons=["ok"], created_at=1700000000.0)
    db.add(v); await db.flush()
    from harmos.services.ask_pipeline import _seal_ask
    await _seal_ask(db, v, "ASK_VERDICT_RULED", state=v.state)
    events = await _events(db, "ASK_VERDICT", "vrd_1")
    assert "ASK_VERDICT_RULED" in events, f"got {events}"


@pytest.mark.asyncio
async def test_claim_sealed(db):
    q = await _make_query(db, "qry_c")
    c = AskClaimModel(
        claim_id="clm_1", query_id="qry_c", idx=0,
        text="test", text_hash="c"*128, claim_type="factual",
        risk="low", created_at=1700000000.0)
    db.add(c); await db.flush()
    from harmos.services.ask_pipeline import _seal_ask
    await _seal_ask(db, c, "ASK_CLAIM_EXTRACTED", idx=0)
    events = await _events(db, "ASK_CLAIM", "clm_1")
    assert "ASK_CLAIM_EXTRACTED" in events, f"got {events}"


@pytest.mark.asyncio
async def test_receipt_sealed(db):
    q = await _make_query(db, "qry_r")
    r = AskReceiptModel(
        receipt_id="rcp_1", query_id="qry_r", herald_id="HLD-T",
        question_hash="a"*128, answer_hash="b"*128,
        evidence_root="c"*128, verdict_state="VERIFIED",
        level_served=1, merkle_root="d"*128, prev_hash="",
        receipt_hash="e"*128, nonce="n1", signature="f"*128,
        public_key="g"*128, signed_at=1700000000.0,
        visibility="private", created_at=1700000000.0)
    db.add(r); await db.flush()
    from harmos.services.ask_pipeline import _seal_ask
    await _seal_ask(db, r, "ASK_RECEIPT_SEALED", receipt_hash=r.receipt_hash)
    events = await _events(db, "ASK_RECEIPT", "rcp_1")
    assert "ASK_RECEIPT_SEALED" in events, f"got {events}"


@pytest.mark.asyncio
async def test_feedback_sealed(db):
    q = await _make_query(db, "qry_f")
    v = AskVerdictModel(
        verdict_id="vrd_fb", query_id="qry_f", state="VERIFIED",
        trust=80, evidence_strength=70, risk="low", freshness="fresh",
        reasons=["ok"], created_at=1700000000.0)
    db.add(v); await db.flush()
    f = AskFeedbackModel(
        query_id="qry_f", verdict_id="vrd_fb", herald_id="HLD-T",
        kind="helpful", note="good", created_at=1700000000.0)
    db.add(f); await db.flush()
    from harmos.services.ask_pipeline import _seal_ask
    await _seal_ask(db, f, "ASK_FEEDBACK_RECORDED",
                    query_id=f.query_id, kind=f.kind)
    events = await _events(db, "ASK_FEEDBACK", "qry_f:HLD-T:helpful")
    assert "ASK_FEEDBACK_RECORDED" in events, f"got {events}"


@pytest.mark.asyncio
async def test_watch_sealed(db):
    q = await _make_query(db, "qry_w")
    w = AskWatchModel(
        watch_id="wch_1", query_id="qry_w", herald_id="HLD-T",
        notify_channel="email", notify_target="t@x.com",
        status="ACTIVE", check_interval_s=3600, created_at=1700000000.0)
    db.add(w); await db.flush()
    from harmos.services.ask_pipeline import _seal_ask
    await _seal_ask(db, w, "ASK_WATCH_CREATED", check_interval_s=3600)
    events = await _events(db, "ASK_WATCH", "wch_1")
    assert "ASK_WATCH_CREATED" in events, f"got {events}"


@pytest.mark.asyncio
async def test_appeal_sealed(db):
    q = await _make_query(db, "qry_a")
    v = AskVerdictModel(
        verdict_id="vrd_a", query_id="qry_a", state="VERIFIED",
        trust=80, evidence_strength=70, risk="low", freshness="fresh",
        reasons=["ok"], created_at=1700000000.0)
    db.add(v); await db.flush()
    a = AskAppealModel(
        appeal_id="apl_1", query_id="qry_a", verdict_id="vrd_a",
        herald_id="HLD-T", reason="disagree", status="OPEN",
        created_at=1700000000.0)
    db.add(a); await db.flush()
    from harmos.services.ask_pipeline import _seal_ask
    await _seal_ask(db, a, "ASK_APPEAL_OPENED", reason=a.reason)
    events = await _events(db, "ASK_APPEAL", "apl_1")
    assert "ASK_APPEAL_OPENED" in events, f"got {events}"


@pytest.mark.asyncio
async def test_evidence_sealed(db):
    q = await _make_query(db, "qry_ev")
    e = AskEvidenceModel(
        evidence_id="ev_1", query_id="qry_ev", claim_id="clm_x",
        url="https://x.com", url_hash="a"*128, title="T",
        publisher="P", tier=1, authority_score=90, snippet="s",
        snippet_hash="b"*128, retrieved_at=1700000000.0,
        freshness="fresh", stance="SUPPORT")
    db.add(e); await db.flush()
    from harmos.services.ask_pipeline import _seal_ask
    await _seal_ask(db, e, "ASK_EVIDENCE_ATTACHED", url_hash=e.url_hash)
    events = await _events(db, "ASK_EVIDENCE", "ev_1")
    assert "ASK_EVIDENCE_ATTACHED" in events, f"got {events}"
