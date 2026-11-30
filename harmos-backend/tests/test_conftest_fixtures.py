# -*- coding: utf-8 -*-
"""The two autouse fixtures must actually do what they claim.

WHY THIS FILE EXISTS
    tests/conftest.py installs two autouse fixtures:
      _restore_store            — re-installs the session bundle before each test
      _clear_dependency_overrides — clears app.dependency_overrides before each test

    Both guard against process-wide state leaking between files. A fixture
    that silently fails is worse than no fixture: the pollution returns and
    nothing says so. These tests prove each one works by deliberately
    poisoning the state and asserting the fixture cleans it.
"""
from __future__ import annotations

import pytest

from harmos.lib.revocation_store import STORE


def test_restore_store_reinstalls_the_session_bundle():
    """Poison the store, then prove the next test sees the session bundle.

    The fixture runs before this test, so the store is already the session
    bundle. We poison it here; the NEXT test asserts it was restored.
    """
    genesis_before = STORE._genesis_public_key_hex
    assert genesis_before, "session bundle not installed — fixture did not run"

    # Poison: replace the store with an empty one.
    # reset_for_tests() sets _genesis_public_key_hex to "" (empty string),
    # not None. The assertion is on falsiness, not identity.
    STORE.reset_for_tests()
    assert not STORE._genesis_public_key_hex, "reset did not clear"


def test_restore_store_restored_after_poison():
    """The previous test poisoned the store; the fixture must have restored it."""
    assert STORE._genesis_public_key_hex, (
        "store was not restored — _restore_store is not working")
    assert STORE._lists, "store has no lists — _restore_store is not working"


def test_clear_dependency_overrides_clears_before_each_test():
    """Install an override, then prove the next test sees it cleared."""
    from harmos.main import app
    from harmos.deps import get_db

    async def _poison():
        yield None

    app.dependency_overrides[get_db] = _poison
    assert get_db in app.dependency_overrides, "override not installed"


def test_clear_dependency_overrides_cleared_after_poison():
    """The previous test installed an override; the fixture must have cleared it."""
    from harmos.main import app

    assert not app.dependency_overrides, (
        f"overrides survived: {list(app.dependency_overrides)} — "
        "_clear_dependency_overrides is not working")
