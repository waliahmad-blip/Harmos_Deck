# -*- coding: utf-8 -*-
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

@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/s8c1.db")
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

@pytest.mark.asyncio
async def test_create_realm_sealed(db):
    from harmos.services.bazar_realm import realm_service
    h = await _herald(db)
    slug = f"rlm-{secrets.token_hex(4)}"
    r = await realm_service.create_realm(h, slug=slug, name="T", tagline="t",
        realm_type="P2P", accent="#00E5FF", db=db)
    rid = r.get("realm_id")
    assert rid
    assert "BAZAR_REALM_CREATED" in await _events(db, "BAZAR_REALM", rid)

@pytest.mark.asyncio
async def test_update_rules_sealed(db):
    from harmos.services.bazar_realm import realm_service
    h = await _herald(db)
    slug = f"rlm-{secrets.token_hex(4)}"
    r = await realm_service.create_realm(h, slug=slug, name="T", tagline="t",
        realm_type="P2P", accent="#00E5FF", db=db)
    rid = r.get("realm_id")
    await realm_service.update_rules(slug, h, {"inspection_hours": 48}, db=db)
    assert "BAZAR_REALM_RULES_UPDATED" in await _events(db, "BAZAR_REALM", rid)

@pytest.mark.asyncio
async def test_update_branding_sealed(db):
    from harmos.services.bazar_realm import realm_service
    h = await _herald(db)
    slug = f"rlm-{secrets.token_hex(4)}"
    r = await realm_service.create_realm(h, slug=slug, name="T", tagline="t",
        realm_type="P2P", accent="#00E5FF", db=db)
    rid = r.get("realm_id")
    await realm_service.update_branding(slug, h, {"accent": "#FF00FF"}, db=db)
    assert "BAZAR_REALM_BRANDING_UPDATED" in await _events(db, "BAZAR_REALM", rid)

@pytest.mark.asyncio
async def test_arm_fee_flip_sealed(db):
    from harmos.services.bazar_realm import realm_service
    h = await _herald(db)
    slug = f"rlm-{secrets.token_hex(4)}"
    r = await realm_service.create_realm(h, slug=slug, name="T", tagline="t",
        realm_type="P2P", accent="#00E5FF", db=db)
    rid = r.get("realm_id")
    await realm_service.arm_fee_flip(slug, h, fee_seal_usd=0.2,
        free_seals_per_month=5, fee_escrow_pct=1.5, db=db)
    assert "BAZAR_REALM_FEE_FLIP_ARMED" in await _events(db, "BAZAR_REALM", rid)

@pytest.mark.asyncio
async def test_create_listing_sealed(db):
    from harmos.services.bazar_realm import realm_service
    from harmos.services.bazar_deals import listing_service
    h = await _herald(db)
    slug = f"rlm-{secrets.token_hex(4)}"
    r = await realm_service.create_realm(h, slug=slug, name="T", tagline="t",
        realm_type="P2P", accent="#00E5FF", db=db)
    rid = r.get("realm_id")
    listing = await listing_service.create_listing(seller=h, title="L",
        price=10.0, currency="USD", realm_id=rid, db=db)
    assert "BAZAR_LISTING_CREATED" in await _events(db, "BAZAR_LISTING", listing.listing_id)

@pytest.mark.asyncio
async def test_publish_listing_sealed(db):
    from harmos.services.bazar_realm import realm_service
    from harmos.services.bazar_deals import listing_service
    h = await _herald(db)
    slug = f"rlm-{secrets.token_hex(4)}"
    r = await realm_service.create_realm(h, slug=slug, name="T", tagline="t",
        realm_type="P2P", accent="#00E5FF", db=db)
    rid = r.get("realm_id")
    listing = await listing_service.create_listing(seller=h, title="L",
        price=10.0, currency="USD", realm_id=rid, db=db)
    await listing_service.publish(listing.listing_id, h, db=db)
    assert "BAZAR_LISTING_PUBLISHED" in await _events(db, "BAZAR_LISTING", listing.listing_id)

@pytest.mark.asyncio
async def test_remove_listing_sealed(db):
    from harmos.services.bazar_realm import realm_service
    from harmos.services.bazar_deals import listing_service
    h = await _herald(db)
    slug = f"rlm-{secrets.token_hex(4)}"
    r = await realm_service.create_realm(h, slug=slug, name="T", tagline="t",
        realm_type="P2P", accent="#00E5FF", db=db)
    rid = r.get("realm_id")
    listing = await listing_service.create_listing(seller=h, title="L",
        price=10.0, currency="USD", realm_id=rid, db=db)
    await listing_service.remove(listing.listing_id, h, reason="t", db=db)
    assert "BAZAR_LISTING_REMOVED" in await _events(db, "BAZAR_LISTING", listing.listing_id)
