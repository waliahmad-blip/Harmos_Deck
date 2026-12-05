# -*- coding: utf-8 -*-
"""Rotation must preserve the bundle's shape and every required plane.

WHY THIS FILE EXISTS
    rotate_revocation.py iterated the top-level document instead of its
    "planes" mapping. Each run replaced the whole mapping with one bogus list
    named "planes", and the gateway refused to start: missing ask, bazar,
    receipts. The serializer was wrong; the fail-closed check was right.

    These tests prove the serializer now unwraps, iterates plane->wire, and
    re-wraps — and that a rotation cannot silently drop a required plane.
"""
from __future__ import annotations

import json
import time

import pytest

from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.revocation import RevocationList
from harmos.lib.revocation_store import (
    REQUIRED_PLANES,
    RevocationStoreError,
    load_bundle_file,
)


@pytest.fixture()
def genesis() -> PQCSigner:
    return PQCSigner("ab" * 32)


def _write_bundle(path, genesis, *, planes=None, ttl=3600):
    """Write a correctly-shaped bundle. ttl short enough to force rotation."""
    now = int(time.time())
    kc = declared_key_class()
    targets = planes if planes is not None else sorted(REQUIRED_PLANES)
    doc = {
        "planes": {
            plane: RevocationList.issue(
                genesis, key_class=kc, plane=plane, sequence=1,
                issued_at=now, expires_at=now + ttl, entries=[],
            ).to_dict()
            for plane in targets
        }
    }
    path.write_text(json.dumps(doc, indent=2, sort_keys=True))
    return path


def test_rotation_preserves_every_required_plane(tmp_path, genesis, monkeypatch):
    import scripts.rotate_revocation as rot

    bundle = _write_bundle(tmp_path / "bundle.json", genesis, ttl=3600)
    monkeypatch.setattr(rot, "BUNDLE_PATH", bundle)
    monkeypatch.setattr(rot, "PQCSigner", lambda seed=None: genesis)
        # The script hard-requires the seed env before touching the
    # The script hard-requires the seed env before touching the
    # signer; without this main() returns 1 with
    # "FATAL: HARMOS_GENESIS_SEED not set".
    monkeypatch.setenv("HARMOS_GENESIS_SEED", "ab" * 32)

    assert rot.main() == 0

    doc = json.loads(bundle.read_text())
    assert set(doc) == {"planes"}, f"top-level must be exactly 'planes', got {set(doc)}"
    assert set(doc["planes"]) == REQUIRED_PLANES, (
        f"rotation dropped a plane: {REQUIRED_PLANES - set(doc['planes'])}")


def test_rotated_bundle_loads(tmp_path, genesis, monkeypatch):
    import scripts.rotate_revocation as rot

    bundle = _write_bundle(tmp_path / "bundle.json", genesis, ttl=3600)
    monkeypatch.setattr(rot, "BUNDLE_PATH", bundle)
    monkeypatch.setattr(rot, "PQCSigner", lambda seed=None: genesis)
        # The script hard-requires the seed env before touching the
    # The script hard-requires the seed env before touching the
    # signer; without this main() returns 1 with
    # "FATAL: HARMOS_GENESIS_SEED not set".
    monkeypatch.setenv("HARMOS_GENESIS_SEED", "ab" * 32)

    assert rot.main() == 0

    lists = load_bundle_file(
        str(bundle), genesis_public_key_hex=genesis.public_key_hex)
    assert set(lists) == REQUIRED_PLANES
    for plane, lst in lists.items():
        assert lst.plane == plane


def test_rotation_bumps_sequence(tmp_path, genesis, monkeypatch):
    import scripts.rotate_revocation as rot

    bundle = _write_bundle(tmp_path / "bundle.json", genesis, ttl=3600)
    monkeypatch.setattr(rot, "BUNDLE_PATH", bundle)
    monkeypatch.setattr(rot, "PQCSigner", lambda seed=None: genesis)
        # The script hard-requires the seed env before touching the
    # The script hard-requires the seed env before touching the
    # signer; without this main() returns 1 with
    # "FATAL: HARMOS_GENESIS_SEED not set".
    monkeypatch.setenv("HARMOS_GENESIS_SEED", "ab" * 32)

    assert rot.main() == 0

    doc = json.loads(bundle.read_text())
    for plane, wire in doc["planes"].items():
        assert wire["sequence"] == 2, f"{plane}: expected seq 2, got {wire['sequence']}"


def test_rotation_refuses_when_a_required_plane_is_missing(tmp_path, genesis, monkeypatch):
    """Control: a bundle already missing a plane must be refused, not rotated."""
    import scripts.rotate_revocation as rot

    partial = sorted(REQUIRED_PLANES)[:-1]
    bundle = _write_bundle(tmp_path / "bundle.json", genesis, planes=partial, ttl=3600)
    monkeypatch.setattr(rot, "BUNDLE_PATH", bundle)
    monkeypatch.setattr(rot, "PQCSigner", lambda seed=None: genesis)
        # The script hard-requires the seed env before touching the
    # The script hard-requires the seed env before touching the
    # signer; without this main() returns 1 with
    # "FATAL: HARMOS_GENESIS_SEED not set".
    monkeypatch.setenv("HARMOS_GENESIS_SEED", "ab" * 32)

    assert rot.main() == 1, "rotation must refuse a bundle missing a required plane"


def test_loader_refuses_a_single_wire_as_planes(tmp_path, genesis):
    """Control: the exact malformed shape the old script wrote must be refused."""
    now = int(time.time())
    kc = declared_key_class()
    wire = RevocationList.issue(
        genesis, key_class=kc, plane="planes", sequence=2,
        issued_at=now, expires_at=now + 3600, entries=[],
    ).to_dict()
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"planes": wire}))

    with pytest.raises(RevocationStoreError) as exc:
        load_bundle_file(str(bad), genesis_public_key_hex=genesis.public_key_hex)
    assert "missing required plane" in str(exc.value)
