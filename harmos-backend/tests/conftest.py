# -*- coding: utf-8 -*-
"""Session-wide PQ fixtures for the G3 revocation wave.

A REAL Genesis keypair (random 32-byte seed, ML-DSA-87) signs a REAL
revocation bundle covering every required plane. No mocks, no simulated
signatures. The bundle is installed into the process-wide store so both
direct verify calls and endpoint reads see genuine signed clearance.

The genesis signer is exposed as a fixture so tests can issue revoked-key
lists, stale lists and wrong-root lists — all real signatures — and prove
the gates fire.
"""
from __future__ import annotations

import os
import secrets
import time

# The sentinel pipeline is a module-level singleton: its watchdog is
# built at import, so a pinned baseline must exist before any test
# module imports it. Real code hashing is out of scope for tests.
os.environ.setdefault("HARMOS_GOLDEN_IMAGE_HASH", "ab" * 32)

import pytest

from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.revocation import RevocationList
from harmos.lib.revocation_store import REQUIRED_PLANES, STORE


@pytest.fixture(scope="session")
def g3_genesis() -> PQCSigner:
    """The test Genesis root. Random seed per session; never stored."""
    return PQCSigner(secrets.token_hex(32))


@pytest.fixture(scope="session")
def g3_bundle(g3_genesis: PQCSigner) -> dict[str, RevocationList]:
    """One real signed empty list per required plane."""
    now = int(time.time())
    key_class = declared_key_class()
    return {
        plane: RevocationList.issue(
            g3_genesis, key_class=key_class, plane=plane, sequence=1,
            issued_at=now, expires_at=now + 3600, entries=[])
        for plane in sorted(REQUIRED_PLANES)
    }


@pytest.fixture(scope="session", autouse=True)
def g3_store_installed(g3_bundle, g3_genesis):
    """Install the signed bundle for the whole test session.

    autouse: every test runs against a real signed clearance state, so no
    test can accidentally pass by exercising the 'no list' path while
    claiming a verified receipt.
    """
    STORE.reset_for_tests()
    STORE.install(g3_bundle, genesis_public_key_hex=g3_genesis.public_key_hex)
    yield
    STORE.reset_for_tests()
