# -*- coding: utf-8 -*-
"""S8-ask — run_verification multi-entity seal. Guard ON.

Tests the exact pattern run_verification uses: query + N claims + N evidence
+ verdict all created in one transaction, each sealed. Plus chain integrity
and negative (unsealed mutation raises).
"""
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
from harmos.lib.seal.models import SealEventModel
from harmos.lib.seal import SealVerifier
from harmos.lib.seal.exceptions import UnsealedMutationError
from harmos.models.ask import (
    AskQueryModel, AskClaimModel, AskEvidenceModel, AskVerdictModel,
)


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/s8ask_rv.db")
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


@pytest.mark.asyncio
async def test_multi_entity_seal_in_one_transaction(db):
    """Query + 3 claims + 2 evidence + verdict all seal in one transaction.

    This is the exact pattern run_verification uses. If this passes, the
    guard handles multi-entity correctly and run_verification won't roll
    back mid-transaction.
    """
    from harmos.services.ask_pipeline import _seal_ask

    q = AskQueryModel(
        query_id="qry_multi", herald_id="HLD-T", key_id="k1",
        channel="web", question_text="test?", question_hash="a"*128,
        normalized_hash="b"*128, lang="en", domain="general",
        status="SEALED", level_requested=1, level_served=1,
        privacy_mode="standard", created_at=1700000000.0)
    db.add(q)

    claims = []
    for i in range(3):
        c = AskClaimModel(
            claim_id=f"clm_{i}", query_id="qry_multi", idx=i,
            text=f"claim {i}", text_hash=f"{i}"*128, claim_type="factual",
            risk="low", created_at=1700000000.0)
        db.add(c)
        claims.append(c)

    evidence = []
    for i in range(2):
        e = AskEvidenceModel(
            evidence_id=f"ev_{i}", query_id="qry_multi", claim_id="clm_0",
            url=f"https://x{i}.com", url_hash=f"{i}"*128, title=f"T{i}",
            publisher="P", tier=1, authority_score=90, snippet="s",
            snippet_hash=f"{i}"*128, retrieved_at=1700000000.0,
            freshness="fresh", stance="SUPPORT")
        db.add(e)
        evidence.append(e)

    v = AskVerdictModel(
        verdict_id="vrd_multi", query_id="qry_multi", state="VERIFIED",
        trust=80, evidence_strength=70, risk="low", freshness="fresh",
        reasons=["ok"], created_at=1700000000.0)
    db.add(v)

    # Seal each — first call arms all dirty, subsequent calls arm their own
    await _seal_ask(db, q, "ASK_QUERY_SEALED", status="SEALED")
    for c in claims:
        await _seal_ask(db, c, "ASK_CLAIM_EXTRACTED", idx=c.idx)
    for e in evidence:
        await _seal_ask(db, e, "ASK_EVIDENCE_ATTACHED", url_hash=e.url_hash)
    await _seal_ask(db, v, "ASK_VERDICT_RULED", state="VERIFIED")

    # Verify all events fired
    assert "ASK_QUERY_SEALED" in await _events(db, "ASK_QUERY", "qry_multi")
    for i in range(3):
        assert "ASK_CLAIM_EXTRACTED" in await _events(db, "ASK_CLAIM", f"clm_{i}")
    for i in range(2):
        assert "ASK_EVIDENCE_ATTACHED" in await _events(db, "ASK_EVIDENCE", f"ev_{i}")
    assert "ASK_VERDICT_RULED" in await _events(db, "ASK_VERDICT", "vrd_multi")

    # Verify chain integrity — every stream VERIFIED
    verifier = SealVerifier(db)
    for obj_type, obj_id in [
        ("ASK_QUERY", "qry_multi"),
        ("ASK_CLAIM", "clm_0"),
        ("ASK_CLAIM", "clm_1"),
        ("ASK_CLAIM", "clm_2"),
        ("ASK_EVIDENCE", "ev_0"),
        ("ASK_EVIDENCE", "ev_1"),
        ("ASK_VERDICT", "vrd_multi"),
    ]:
        result = await verifier.verify_stream(
            plane="ask", object_type=obj_type, object_id=obj_id)
        assert result.status == "VERIFIED", f"{obj_type}/{obj_id}: {result}"


@pytest.mark.asyncio
async def test_unsealed_mutation_raises(db):
    """Guard fires on unsealed mutation — proves the guard is ON."""
    q = AskQueryModel(
        query_id="qry_neg", herald_id="HLD-T", key_id="k1",
        channel="web", question_text="test?", question_hash="a"*128,
        normalized_hash="b"*128, lang="en", domain="general",
        status="SEALED", level_requested=1, level_served=1,
        privacy_mode="standard", created_at=1700000000.0)
    db.add(q)
    await db.flush()

    # Mutate without seal — guard must fire
    q.status = "COMPLETE"
    with pytest.raises(UnsealedMutationError):
        await db.flush()


@pytest.mark.asyncio
async def test_receipt_seal_after_flush(db):
    """AskReceiptService.seal produces ASK_RECEIPT_SEALED after flush."""
    from harmos.services.ask_pipeline import _seal_ask
    from harmos.models.ask import AskReceiptModel

    q = AskQueryModel(
        query_id="qry_rcpt", herald_id="HLD-T", key_id="k1",
        channel="web", question_text="test?", question_hash="a"*128,
        normalized_hash="b"*128, lang="en", domain="general",
        status="SEALED", level_requested=1, level_served=1,
        privacy_mode="standard", created_at=1700000000.0)
    db.add(q)
    await _seal_ask(db, q, "ASK_QUERY_SEALED", status="SEALED")

    r = AskReceiptModel(
        receipt_id="rcp_test", query_id="qry_rcpt", herald_id="HLD-T",
        question_hash="a"*128, answer_hash="b"*128,
        evidence_root="c"*128, verdict_state="VERIFIED",
        level_served=1, merkle_root="d"*128, prev_hash="",
        receipt_hash="e"*128, nonce="n1", signature="f"*128,
        public_key="g"*128, signed_at=1700000000.0,
        visibility="private", created_at=1700000000.0)
    db.add(r)
    await db.flush()
    await _seal_ask(db, r, "ASK_RECEIPT_SEALED",
                    receipt_hash=r.receipt_hash,
                    verdict_state=str(r.verdict_state),
                    level_served=r.level_served)

    events = await _events(db, "ASK_RECEIPT", "rcp_test")
    assert "ASK_RECEIPT_SEALED" in events, f"got {events}"

    verifier = SealVerifier(db)
    result = await verifier.verify_stream(
        plane="ask", object_type="ASK_RECEIPT", object_id="rcp_test")
    assert result.status == "VERIFIED", f"chain: {result}"
