# -*- coding: utf-8 -*-
"""S8c-2-deals — guard ON. Every deal seal must fire with the guard active."""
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


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/s8c2.db")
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


async def _active_listing(db, h, realm_id, listing_type="physical"):
    lst = await listing_service.create_listing(
        seller=h, title="L", price=10.0, currency="USD",
        realm_id=realm_id, listing_type=listing_type, db=db)
    await listing_service.publish(lst.listing_id, h, db=db)
    return lst


@pytest.mark.asyncio
async def test_open_deal_sealed(db):
    seller = await _herald(db)
    buyer = await _herald(db)
    rid = await _realm(db, seller)
    lst = await _active_listing(db, seller, rid)
    deal = await deal_service.open_deal(
        lst.listing_id, buyer, notes="test", db=db)
    events = await _events(db, "BAZAR_DEAL", deal.deal_id)
    assert "BAZAR_DEAL_OPENED" in events, f"got {events}"


@pytest.mark.asyncio
async def test_agree_terms_sealed(db):
    seller = await _herald(db)
    buyer = await _herald(db)
    rid = await _realm(db, seller)
    lst = await _active_listing(db, seller, rid)
    deal = await deal_service.open_deal(lst.listing_id, buyer, db=db)
    await deal_service.agree_terms(deal.deal_id, seller, db=db)
    events = await _events(db, "BAZAR_DEAL", deal.deal_id)
    assert "BAZAR_DEAL_AGREED" in events, f"got {events}"


@pytest.mark.asyncio
async def test_update_terms_sealed(db):
    seller = await _herald(db)
    buyer = await _herald(db)
    rid = await _realm(db, seller)
    lst = await _active_listing(db, seller, rid)
    deal = await deal_service.open_deal(lst.listing_id, buyer, db=db)
    await deal_service.update_terms(deal.deal_id, buyer,
                                    {"courier_preference": "DHL"}, db=db)
    events = await _events(db, "BAZAR_DEAL", deal.deal_id)
    assert "BAZAR_DEAL_TERMS_UPDATED" in events, f"got {events}"


@pytest.mark.asyncio
async def test_proof_sealed(db):
    seller = await _herald(db)
    buyer = await _herald(db)
    rid = await _realm(db, seller)
    lst = await _active_listing(db, seller, rid)
    deal = await deal_service.open_deal(lst.listing_id, buyer, db=db)
    await deal_service.agree_terms(deal.deal_id, seller, db=db)
    await deal_service.seal_payment_proof(
        deal.deal_id, buyer, method="wise", r2_key="r2/x",
        content_sha256="0" * 64, amount=10.0, db=db)
    events = await _events(db, "BAZAR_DEAL", deal.deal_id)
    assert "BAZAR_DEAL_PROOF_SEALED" in events, f"got {events}"


@pytest.mark.asyncio
async def test_ship_deliver_sealed(db):
    seller = await _herald(db)
    buyer = await _herald(db)
    rid = await _realm(db, seller)
    lst = await _active_listing(db, seller, rid)
    deal = await deal_service.open_deal(lst.listing_id, buyer, db=db)
    await deal_service.agree_terms(deal.deal_id, seller, db=db)
    await deal_service.seal_payment_proof(
        deal.deal_id, buyer, method="wise", r2_key="r2/x",
        content_sha256="0" * 64, amount=10.0, db=db)
    await deal_service.add_tracking(
        deal.deal_id, seller, courier="dhl", tracking_no="TRK123", db=db)
    await deal_service.mark_delivered(deal.deal_id, source="carrier", db=db)
    events = await _events(db, "BAZAR_DEAL", deal.deal_id)
    assert "BAZAR_DEAL_SHIPPED" in events, f"got {events}"
    assert "BAZAR_DEAL_DELIVERED" in events, f"got {events}"


@pytest.mark.asyncio
async def test_cancel_deal_sealed(db):
    seller = await _herald(db)
    buyer = await _herald(db)
    rid = await _realm(db, seller)
    lst = await _active_listing(db, seller, rid)
    deal = await deal_service.open_deal(lst.listing_id, buyer, db=db)
    await deal_service.cancel_deal(deal.deal_id, buyer, reason="test", db=db)
    events = await _events(db, "BAZAR_DEAL", deal.deal_id)
    assert "BAZAR_DEAL_CANCELLED" in events, f"got {events}"
    listing_events = await _events(db, "BAZAR_LISTING", lst.listing_id)
    assert "BAZAR_LISTING_REACTIVATED" in listing_events, f"got {listing_events}"


@pytest.mark.asyncio
async def test_deliver_digital_sealed(db):
    seller = await _herald(db)
    buyer = await _herald(db)
    rid = await _realm(db, seller)
    lst = await _active_listing(db, seller, rid, listing_type="digital")
    deal = await deal_service.open_deal(lst.listing_id, buyer, db=db)
    await deal_service.agree_terms(deal.deal_id, seller, db=db)
    await deal_service.seal_payment_proof(
        deal.deal_id, buyer, method="wise", r2_key="r2/x",
        content_sha256="0" * 64, amount=10.0, db=db)
    await deal_service.deliver_digital(
        deal.deal_id, seller, payload_sha256="a" * 64,
        payload_kind="file", db=db)
    events = await _events(db, "BAZAR_DEAL", deal.deal_id)
    assert "BAZAR_DEAL_DELIVERED" in events, f"got {events}"
