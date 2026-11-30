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


_SESSION_BUNDLE = None
_SESSION_GENESIS = None


@pytest.fixture(scope="session", autouse=True)
def g3_store_installed(g3_bundle, g3_genesis):
    """Install the signed bundle for the whole test session.

    autouse: every test runs against a real signed clearance state, so no
    test can accidentally pass by exercising the 'no list' path while
    claiming a verified receipt.
    """
    global _SESSION_BUNDLE, _SESSION_GENESIS
    _SESSION_BUNDLE = g3_bundle
    _SESSION_GENESIS = g3_genesis.public_key_hex
    STORE.reset_for_tests()
    STORE.install(g3_bundle, genesis_public_key_hex=g3_genesis.public_key_hex)
    yield
    STORE.reset_for_tests()


@pytest.fixture(autouse=True)
def _restore_store():
    """Re-install the session bundle before every test.

    Any test that runs the app lifespan calls load_revocation(), which
    REPLACES the process-wide STORE with the production bundle. Every later
    test that reads STORE.get("receipts") then gets a list signed by a
    different genesis key and fails verification. The store is process-wide;
    a test that mutates it must put it back, and this fixture is the single
    place that does.
    """
    if _SESSION_BUNDLE is not None:
        if STORE._genesis_public_key_hex != _SESSION_GENESIS:
            STORE.reset_for_tests()
            STORE.install(_SESSION_BUNDLE, genesis_public_key_hex=_SESSION_GENESIS)
    yield

@pytest.fixture(autouse=True)
def _clear_dependency_overrides():
    """Clear app.dependency_overrides before every test.

    `app` is a module-level singleton and dependency_overrides is
    process-wide state. test_conclave_live installs a mock get_db in
    setUpClass; even with tearDownClass, a second installer or an early
    abort can leave it in place, and every later test then receives a mock
    session — db.add() hits a coroutine and raises
    AttributeError: 'coroutine' object has no attribute 'add'.

    Clearing before each test is the invariant: no test inherits another
    test's overrides.
    """
    from harmos.main import app as _app
    _app.dependency_overrides.clear()
    yield
    _app.dependency_overrides.clear()

