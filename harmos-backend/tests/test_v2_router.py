# -*- coding: utf-8 -*-
"""The /v2/ merged dispute surface mirrors /v1/ dispute routes exactly.

The schema lists every mounted route without touching the database. Pinning a
bijection is the point: a v2 route that silently loses its v1 twin, or a v1
route with no v2 counterpart, both fail here.
"""
from __future__ import annotations

import pytest

from harmos.main import app

V1_PREFIXES = ("/v1/verdict", "/v1/bazar")


def _paths() -> dict:
    return app.openapi()["paths"]


def _v1_dispute() -> set[str]:
    return {p for p in _paths() if p.startswith(V1_PREFIXES)}


def _v2() -> set[str]:
    return {p for p in _paths() if p.startswith("/v2/")}


def test_1_the_surface_is_not_empty():
    assert len(_v2()) == 84
    assert len(_v1_dispute()) == 84


def test_2_every_v1_dispute_route_has_a_v2_twin():
    missing = {"/v2/" + p[len("/v1/"):] for p in _v1_dispute()} - _v2()
    assert not missing, sorted(missing)


def test_3_every_v2_route_has_a_v1_origin():
    orphan = _v2() - {"/v2/" + p[len("/v1/"):] for p in _v1_dispute()}
    assert not orphan, sorted(orphan)


def test_4_methods_match_route_for_route():
    paths = _paths()
    for v1 in sorted(_v1_dispute()):
        v2 = "/v2/" + v1[len("/v1/"):]
        assert set(paths[v1]) == set(paths[v2]), v1


def test_5_v2_routes_carry_at_least_one_method():
    for path, ops in _paths().items():
        if path.startswith("/v2/"):
            assert ops, path


@pytest.mark.parametrize("prefix", V1_PREFIXES)
def test_6_the_legacy_prefix_is_still_mounted(prefix):
    assert any(p.startswith(prefix) for p in _paths())
