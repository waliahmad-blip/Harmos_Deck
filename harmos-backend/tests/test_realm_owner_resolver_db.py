# -*- coding: utf-8 -*-
"""The resolver against a real database.

The unit tests prove the dependency's shape. These prove the query: that a
realm with an owner_tenant_id resolves, that a realm without one does not, and
that the cache is invalidated when ownership changes.
"""
from __future__ import annotations

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from harmos.models.bazar import BazarRealmModel


@pytest_asyncio.fixture
async def maker(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/resolver.db")
    async with engine.begin() as conn:
        await conn.run_sync(BazarRealmModel.metadata.create_all)
    yield async_sessionmaker(bind=engine, expire_on_commit=False)
    await engine.dispose()


@pytest.mark.asyncio
async def test_resolver_finds_owned_realm(maker) -> None:
    import harmos.services.bazar_realm as br

    br.invalidate_realm_owner_cache()
    async with maker() as s:
        s.add(BazarRealmModel(
            realm_id="rlm_owned", slug="owned", name="Owned",
            owner_herald_id="hrl_1", owner_tenant_id="owner@example.com",
        ))
        await s.commit()

    async with maker() as s:
        found = await br.primary_realm_for_tenant("owner@example.com", db=s)
    assert found == "rlm_owned"
    br.invalidate_realm_owner_cache()


@pytest.mark.asyncio
async def test_resolver_returns_none_for_unowned_tenant(maker) -> None:
    import harmos.services.bazar_realm as br

    br.invalidate_realm_owner_cache()
    async with maker() as s:
        s.add(BazarRealmModel(
            realm_id="rlm_orphan", slug="orphan", name="Orphan",
            owner_herald_id="hrl_2", owner_tenant_id=None,
        ))
        await s.commit()

    async with maker() as s:
        found = await br.primary_realm_for_tenant("nobody@example.com", db=s)
    assert found is None
    br.invalidate_realm_owner_cache()


@pytest.mark.asyncio
async def test_resolver_prefers_oldest_realm(maker) -> None:
    import harmos.services.bazar_realm as br

    br.invalidate_realm_owner_cache()
    async with maker() as s:
        s.add(BazarRealmModel(
            realm_id="rlm_first", slug="first", name="First",
            owner_herald_id="hrl_3", owner_tenant_id="multi@example.com",
            created_at=1000.0,
        ))
        s.add(BazarRealmModel(
            realm_id="rlm_second", slug="second", name="Second",
            owner_herald_id="hrl_4", owner_tenant_id="multi@example.com",
            created_at=2000.0,
        ))
        await s.commit()

    async with maker() as s:
        found = await br.primary_realm_for_tenant("multi@example.com", db=s)
    assert found == "rlm_first", "the oldest realm must win, deterministically"
    br.invalidate_realm_owner_cache()


@pytest.mark.asyncio
async def test_cache_invalidation_after_ownership_change(maker) -> None:
    import harmos.services.bazar_realm as br

    br.invalidate_realm_owner_cache()
    async with maker() as s:
        s.add(BazarRealmModel(
            realm_id="rlm_move", slug="move", name="Move",
            owner_herald_id="hrl_5", owner_tenant_id="old@example.com",
        ))
        await s.commit()

    async with maker() as s:
        assert await br.primary_realm_for_tenant("old@example.com", db=s) == "rlm_move"

    async with maker() as s:
        realm = await s.get(BazarRealmModel, "rlm_move")
        realm.owner_tenant_id = "new@example.com"
        await s.commit()

    br.invalidate_realm_owner_cache("old@example.com")
    br.invalidate_realm_owner_cache("new@example.com")

    async with maker() as s:
        assert await br.primary_realm_for_tenant("old@example.com", db=s) is None
        assert await br.primary_realm_for_tenant("new@example.com", db=s) == "rlm_move"
    br.invalidate_realm_owner_cache()
