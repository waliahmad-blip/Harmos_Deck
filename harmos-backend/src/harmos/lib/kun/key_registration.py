"""Tenant-key registration (advisor build-order item 3B).

Registration fixture for tenant keys entering the confidential layer.
Enforces the recorded custody rules at registration time:
  - every key gets a unique id, owner tenant, and creation stamp;
  - the F1-never-ancestor rule: a key may never be registered as the
    ancestor of itself (directly or transitively);
  - revocation is monotonic (a revoked key cannot be un-revoked).
Tests use this as the fixture foundation for tenant-key lifecycle work.
"""
from __future__ import annotations

import itertools
import time


class KeyRegistrationError(ValueError):
    pass


class TenantKeyRegistry:
    def __init__(self):
        self._keys = {}
        self._counter = itertools.count(1)

    def register(self, tenant: str, key_material_id: str, ancestors=()):
        if not tenant or not isinstance(tenant, str):
            raise KeyRegistrationError("tenant must be a non-empty string")
        if not key_material_id or not isinstance(key_material_id, str):
            raise KeyRegistrationError("key_material_id must be a non-empty string")
        kid = "tk-" + str(next(self._counter))
        anc = tuple(ancestors)
        # F1-never-ancestor: no self-ancestry, direct or transitive
        if kid in anc:
            raise KeyRegistrationError("F1 violation: key is its own ancestor")
        for a in anc:
            if a not in self._keys:
                raise KeyRegistrationError(f"unknown ancestor key: {a}")
            if self._is_ancestor(a, kid) or a == kid:
                raise KeyRegistrationError(
                    f"F1 violation: {a} would become its own ancestor via {kid}")
        self._keys[kid] = {
            "tenant": tenant,
            "key_material_id": key_material_id,
            "created": time.time(),
            "ancestors": anc,
            "revoked": False,
        }
        return kid

    def _is_ancestor(self, maybe_anc, of_kid):
        seen = set()
        stack = [of_kid]
        while stack:
            cur = stack.pop()
            if cur in seen:
                continue
            seen.add(cur)
            k = self._keys.get(cur)
            if k is None:
                continue
            for a in k["ancestors"]:
                if a == maybe_anc:
                    return True
                stack.append(a)
        return False

    def revoke(self, kid) -> None:
        if kid not in self._keys:
            raise KeyRegistrationError(f"unknown key: {kid}")
        self._keys[kid]["revoked"] = True

    def get(self, kid):
        return dict(self._keys[kid]) if kid in self._keys else None

    def active_for_tenant(self, tenant) -> list:
        return [k for k, v in self._keys.items()
                if v["tenant"] == tenant and not v["revoked"]]
