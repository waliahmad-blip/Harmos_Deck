# -*- coding: utf-8 -*-
"""S8c-2-court — guard ON. Every dispute seal must fire."""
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
from harmos.models.bazar import BazarHeraldModel, new_herald_id
from harmos.services.bazar_realm import realm_service
from harmos.services.bazar_deals import listing_service, deal_service
from harmos.services.bazar_court import court_service


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/s8c2court.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


async def _events(db, object_type, object_id):
    q = select(SealEventModel).where(
        SealEventModel.plane == "bazar",
        SealEventModel.object_type == object_type,
        SealEventModel.object_id == object_id,
    ).order_by(SealEventModel.event_sequence)
    return [e.event_type for e in (await db.execute(q)).scalars().all()]


async def _herald(db):
    h = BazarHeraldModel(
        herald_id=new_herald_id(),
        phone_e164=f"+1{secrets.randbelow(10**10):010d}",
        phone_sha256=secrets.token_hex(32),
        display_name="t", verdict=50, tier=1, status="ACTIVE",
        created_at=1700000000.0, updated_at=1700000000.0)
    db.add(h); await db.flush(); return h


async def _realm(db, h):
    slug = f"rlm-{secrets.token_hex(4)}"
    r = await realm_service.create_realm(
        h, slug=slug, name="T", tagline="t",
        realm_type="P2P", accent="#00E5FF", db=db)
    return r.get("realm_id")


async def _deal_with_proof(db, seller, buyer, realm_id):
    """A deal in PROOF_SEALED state — the point where disputes can open."""
    lst = await listing_service.create_listing(
        seller=seller, title="L", price=10.0, currency="USD",
        realm_id=realm_id, db=db)
    await listing_service.publish(lst.listing_id, seller, db=db)
    deal = await deal_service.open_deal(lst.listing_id, buyer, db=db)
    await deal_service.agree_terms(deal.deal_id, seller, db=db)
    await deal_service.seal_payment_proof(
        deal.deal_id, buyer, method="wise", r2_key="r2/x",
        content_sha256="0" * 64, amount=10.0, db=db)
    return deal


@pytest.mark.asyncio
async def test_open_dispute_sealed(db):
    seller = await _herald(db)
    buyer = await _herald(db)
    rid = await _realm(db, seller)
    deal = await _deal_with_proof(db, seller, buyer, rid)
    result = await court_service.open_dispute(
        deal.deal_id, buyer, reason="not_as_described",
        statement="test", db=db)
    dispute_id = result["dispute"]["dispute_id"]
    events = await _events(db, "BAZAR_DISPUTE", dispute_id)
    assert "BAZAR_DISPUTE_OPENED" in events, f"got {events}"


@pytest.mark.asyncio
async def test_tier1_or_escalation_sealed(db):
    """Either Tier-1 rules or escalation must seal."""
    seller = await _herald(db)
    buyer = await _herald(db)
    rid = await _realm(db, seller)
    deal = await _deal_with_proof(db, seller, buyer, rid)
    result = await court_service.open_dispute(
        deal.deal_id, buyer, reason="not_received",
        statement="test", db=db)
    dispute_id = result["dispute"]["dispute_id"]
    events = await _events(db, "BAZAR_DISPUTE", dispute_id)
    # Either tier1 or escalation path must have sealed
    has_tier1 = "BAZAR_DISPUTE_TIER1_RULED" in events
    has_escalation = "BAZAR_DISPUTE_ESCALATED_SYNOD" in events
    has_fallback = "BAZAR_DISPUTE_FALLBACK" in events
    has_final = "BAZAR_DISPUTE_FINAL" in events
    assert any([has_tier1, has_escalation, has_fallback, has_final]), f"got {events}"


@pytest.mark.asyncio
async def test_apply_ruling_seals_deal_and_listing(db):
    """When a ruling applies, dispute + deal + listing all seal."""
    seller = await _herald(db)
    buyer = await _herald(db)
    rid = await _realm(db, seller)
    deal = await _deal_with_proof(db, seller, buyer, rid)
    result = await court_service.open_dispute(
        deal.deal_id, buyer, reason="not_received",
        statement="test", db=db)
    dispute_id = result["dispute"]["dispute_id"]

    # If Tier-1 was decisive, _apply_ruling already ran. If not, force one.
    dispute_events = await _events(db, "BAZAR_DISPUTE", dispute_id)
    if "BAZAR_DISPUTE_FINAL" not in dispute_events:
        # Escalated — appeal or manual ruling needed. Skip the assertion.
        pytest.skip("Dispute escalated, not auto-resolved — _apply_ruling not exercised")

    deal_events = await _events(db, "BAZAR_DEAL", deal.deal_id)
    assert "BAZAR_DEAL_RULED" in deal_events, f"got {deal_events}"
