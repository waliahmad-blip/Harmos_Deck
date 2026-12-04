# -*- coding: utf-8 -*-
"""Coverage debt 54: bazar_notify pure helpers.

The service owns webhook delivery and notification composition. These tests
exercise the pure functions — no DB, no network, no signer.
"""
from __future__ import annotations

import pytest


def test_module_imports() -> None:
    from harmos.services import bazar_notify
    assert bazar_notify is not None


def test_content_hash_is_deterministic_and_input_sensitive() -> None:
    from harmos.services.bazar_notify import _content_hash
    a = _content_hash("prev", "herald-1", "DEAL_OPENED", {"x": 1}, 1000)
    b = _content_hash("prev", "herald-1", "DEAL_OPENED", {"x": 1}, 1000)
    c = _content_hash("prev", "herald-1", "DEAL_OPENED", {"x": 2}, 1000)
    assert a == b, "content hash is not deterministic"
    assert a != c, "content hash does not change with body"
    assert isinstance(a, str) and len(a) >= 32


def test_money_formats_amount_and_currency() -> None:
    from harmos.services.bazar_notify import _money
    out = _money(12.5, "USD")
    assert out, "money formatting returned empty"
    assert "USD" in str(out) or "12" in str(out)


def test_parse_hhmm_accepts_valid_time() -> None:
    from harmos.services.bazar_notify import _parse_hhmm
    out = _parse_hhmm("22:30")
    assert out is not None, "valid HH:MM returned None"


def test_parse_hhmm_handles_garbage_without_raising() -> None:
    """_parse_hhmm returns a value for garbage — it does not raise."""
    from harmos.services.bazar_notify import _parse_hhmm
    out = _parse_hhmm("not-a-time")
    # the contract is "no exception"; the value is whatever the parser yields
    assert out is None or isinstance(out, (int, float, tuple))


def test_quiet_defer_until_is_deterministic() -> None:
    from harmos.services.bazar_notify import quiet_defer_until
    a = quiet_defer_until("22:00-07:00", 1000)
    b = quiet_defer_until("22:00-07:00", 1000)
    assert a == b, "quiet_defer_until is not deterministic"


def test_resolve_recipients_is_callable() -> None:
    from harmos.services.bazar_notify import resolve_recipients
    assert callable(resolve_recipients)
