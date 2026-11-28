# -*- coding: utf-8 -*-
"""S8c-3d — seal 5 bazar gap models. Guard ON."""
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
from harmos.models.bazar import (
    HeraldStatus,
    BazarHeraldModel, BazarRealmModel, BazarShipmentModel,
    BazarDigitalDeliveryModel, new_herald_id,
)
from harmos.services.bazar_realm import realm_service
from harmos.services.bazar_deals import listing_service, deal_service
from harmos.services.bazar_reputation import VouchService as _ServiceClass
reputation_service = _ServiceClass()


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/s8c3d.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        session.add(BazarRealmModel(
            realm_id="rlm_bazar_genesis", slug="harmos",
            name="Genesis", realm_type="P2P", status="ACTIVE",
            owner_herald_id="HLD-genesis", member_count=0,
            created_at=1700000000.0, updated_at=1700000000.0))
        await session.flush()
        yield session
    await engine.dispose()


async def _events(db, object_type, object_id):
    q = select(SealEventModel).where(
        SealEventModel.plane == "bazar",
        SealEventModel.object_type == object_type,
        SealEventModel.object_id == object_id,
    ).order_by(SealEventModel.event_sequence)
    return [e.event_type for e in (await db.execute(q)).scalars().all()]


async def _herald(db, verdict=50):
    h = BazarHeraldModel(
        herald_id=new_herald_id(),
        phone_e164=f"+1{secrets.randbelow(10**10):010d}",
        phone_sha256=secrets.token_hex(32),
        display_name="t", verdict=verdict, tier=1, status=HeraldStatus.ACTIVE,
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
async def test_realm_member_sealed(db):
    seller = await _herald(db)
    rid = await _realm(db, seller)
    events = await _events(db, "BAZAR_REALM_MEMBER", f"{rid}:{seller.herald_id}")
    assert "BAZAR_REALM_MEMBER_JOINED" in events, f"got {events}"


@pytest.mark.asyncio
async def test_shipment_sealed(db):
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
    shipment = (await db.execute(
        select(BazarShipmentModel).where(BazarShipmentModel.deal_id == deal.deal_id)
    )).scalars().first()
    assert shipment is not None
    events = await _events(db, "BAZAR_SHIPMENT", shipment.shipment_id)
    assert "BAZAR_SHIPMENT_CREATED" in events, f"got {events}"


@pytest.mark.asyncio
async def test_listing_photo_sealed(db):
    seller = await _herald(db)
    rid = await _realm(db, seller)
    lst = await _active_listing(db, seller, rid)
    await listing_service.attach_photo(
        lst.listing_id, seller, r2_key="r2/p1",
        content_sha256="a" * 64, byte_size=1024, mime="image/jpeg", db=db)
    events = await _events(db, "BAZAR_LISTING_PHOTO", f"{lst.listing_id}:0")
    assert "BAZAR_LISTING_PHOTO_ATTACHED" in events, f"got {events}"


@pytest.mark.asyncio
async def test_digital_delivery_sealed(db):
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
    delivery = (await db.execute(
        select(BazarDigitalDeliveryModel).where(
            BazarDigitalDeliveryModel.deal_id == deal.deal_id)
    )).scalars().first()
    assert delivery is not None
    events = await _events(db, "BAZAR_DIGITAL_DELIVERY", delivery.delivery_id)
    assert "BAZAR_DIGITAL_DELIVERY_CREATED" in events, f"got {events}"


@pytest.mark.asyncio
async def test_vouch_sealed(db):
    voucher = await _herald(db, verdict=60)
    vouchee = await _herald(db)
    row = await reputation_service.vouch(
        voucher, vouchee.herald_id, note="trust", db=db)
    events = await _events(db, "BAZAR_VOUCH", row.vouch_id)
    assert "BAZAR_VOUCH_STAKED" in events, f"got {events}"
