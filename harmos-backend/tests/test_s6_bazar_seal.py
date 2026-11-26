# -*- coding: utf-8 -*-
"""S6-A1 — bazar seals proven end-to-end through real service paths."""
from __future__ import annotations

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from harmos.database import Base
import harmos.models  # noqa: F401
from harmos.lib.seal.models import SealEventModel


@pytest_asyncio.fixture()
async def db(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/bazar.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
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
async def test_raise_flag_creates_seal_leaf(db):
    """flag_service.raise_flag emits BAZAR_MODERATION_FLAG_RAISED."""
    from harmos.services.bazar_flags import flag_service
    # Use whatever the first valid category/severity is
    result = await flag_service.raise_flag(
        herald_id="herald-1", category="manual", severity="high",
        summary="test flag", db=db)
    flag_id = result["flag"]["flag_id"]
    events = await _events(db, "BAZAR_MODERATION_FLAG", flag_id)
    assert "BAZAR_MODERATION_FLAG_RAISED" in events, f"events={events}"


@pytest.mark.asyncio
async def test_raise_flag_merge_seals(db):
    """A second raise on the same dedupe_key merges and seals the merge."""
    from harmos.services.bazar_flags import flag_service
    r1 = await flag_service.raise_flag(
        herald_id="herald-1", category="manual", severity="high",
        summary="first", db=db)
    flag_id = r1["flag"]["flag_id"]
    r2 = await flag_service.raise_flag(
        herald_id="herald-1", category="manual", severity="high",
        summary="second", db=db)
    assert r2["merged"] is True, f"expected merge, got {r2}"
    events = await _events(db, "BAZAR_MODERATION_FLAG", flag_id)
    assert "BAZAR_MODERATION_FLAG_RAISED" in events
    assert "BAZAR_MODERATION_FLAG_MERGED" in events, f"events={events}"
