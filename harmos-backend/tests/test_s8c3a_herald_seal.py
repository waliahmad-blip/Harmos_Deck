# -*- coding: utf-8 -*-
"""S8c-3a — BazarHeraldModel seals. Guard ON."""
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
from harmos.models.bazar import BazarHeraldModel, BazarRealmModel, new_herald_id
from harmos.services.bazar_realm import realm_service
from harmos.services.bazar_auth import herald_service as auth_service


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/s8c3a.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        # Genesis realm needed for mint_herald
        session.add(BazarRealmModel(
            realm_id="rlm_bazar_genesis", slug="harmos",
            name="Harmos Genesis", realm_type="P2P", status="ACTIVE",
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


@pytest.mark.asyncio
async def test_mint_herald_sealed(db):
    phone = f"+1{secrets.randbelow(10**10):010d}"
    herald = await auth_service.mint_herald(phone, db=db)
    events = await _events(db, "BAZAR_HERALD", herald.herald_id)
    assert "BAZAR_HERALD_MINTED" in events, f"got {events}"


@pytest.mark.asyncio
async def test_update_profile_sealed(db):
    phone = f"+1{secrets.randbelow(10**10):010d}"
    herald = await auth_service.mint_herald(phone, db=db)
    await auth_service.update_profile(herald.herald_id,
                                      display_name="New Name", db=db)
    events = await _events(db, "BAZAR_HERALD", herald.herald_id)
    assert "BAZAR_HERALD_PROFILE_UPDATED" in events, f"got {events}"


@pytest.mark.asyncio
async def test_burn_herald_sealed(db):
    phone = f"+1{secrets.randbelow(10**10):010d}"
    herald = await auth_service.mint_herald(phone, db=db)
    await auth_service.burn_herald(herald.herald_id, db=db)
    events = await _events(db, "BAZAR_HERALD", herald.herald_id)
    assert "BAZAR_HERALD_BURNED" in events, f"got {events}"
