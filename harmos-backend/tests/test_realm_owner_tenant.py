# -*- coding: utf-8 -*-
"""Realm ownership: the resolver, the cache, and the dependency.

The dependency is the single enforcement point for realm scope. These tests
prove it passes a realm-owning tenant through, refuses a tenant with no realm,
and that the cache cannot outlive a fact that changed.
"""
from __future__ import annotations

import asyncio

import pytest
from fastapi import HTTPException


def test_require_realm_tenant_passes_through() -> None:
    from harmos.deps import require_realm_tenant

    tenant = {
        "tenant_id": "core@harmos.ai",
        "role": "Executive Administrator",
        "plan": "enterprise",
        "realm_id": "rlm_bazar_genesis",
    }
    out = asyncio.run(require_realm_tenant(tenant))
    assert out["realm_id"] == "rlm_bazar_genesis"
    assert out["tenant_id"] == "core@harmos.ai"


def test_require_realm_tenant_refuses_without_realm(monkeypatch) -> None:
    from harmos.deps import require_realm_tenant
    import harmos.services.bazar_realm as br

    async def _no_realm(tenant_id, db=None):
        return None

    monkeypatch.setattr(br, "primary_realm_for_tenant", _no_realm)

    tenant = {"tenant_id": "nobody@example.com", "role": "Operator Tier", "plan": "free"}
    with pytest.raises(HTTPException) as exc:
        asyncio.run(require_realm_tenant(tenant))
    assert exc.value.status_code == 403
    assert "owns a realm" in exc.value.detail


def test_require_realm_tenant_attaches_resolved_realm(monkeypatch) -> None:
    from harmos.deps import require_realm_tenant
    import harmos.services.bazar_realm as br

    async def _found(tenant_id, db=None):
        return "rlm_resolved"

    monkeypatch.setattr(br, "primary_realm_for_tenant", _found)

    tenant = {"tenant_id": "owner@example.com", "role": "Operator Tier", "plan": "team"}
    out = asyncio.run(require_realm_tenant(tenant))
    assert out["realm_id"] == "rlm_resolved"
    assert out["tenant_id"] == "owner@example.com"


def test_cache_invalidation_one_tenant() -> None:
    import harmos.services.bazar_realm as br

    br._realm_owner_cache["a@b.c"] = (0.0, "rlm_x")
    br._realm_owner_cache["d@e.f"] = (0.0, "rlm_y")
    br.invalidate_realm_owner_cache("a@b.c")
    assert "a@b.c" not in br._realm_owner_cache
    assert "d@e.f" in br._realm_owner_cache
    br.invalidate_realm_owner_cache()


def test_cache_invalidation_all() -> None:
    import harmos.services.bazar_realm as br

    br._realm_owner_cache["a@b.c"] = (0.0, "rlm_x")
    br._realm_owner_cache["d@e.f"] = (0.0, "rlm_y")
    br.invalidate_realm_owner_cache()
    assert not br._realm_owner_cache


def test_resolver_returns_none_for_empty_tenant() -> None:
    from harmos.services.bazar_realm import primary_realm_for_tenant

    assert asyncio.run(primary_realm_for_tenant("")) is None
