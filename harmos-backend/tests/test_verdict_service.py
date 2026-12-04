# -*- coding: utf-8 -*-
"""Coverage debt 55: verdict_service pure helpers.

The service computes verdicts over sealed evidence. These tests exercise the
pure functions — no DB, no signer, no network.
"""
from __future__ import annotations

import pytest


def test_module_imports() -> None:
    from harmos.services import verdict_service
    assert verdict_service is not None


def test_sha_is_deterministic_and_input_sensitive() -> None:
    """_sha takes a string (it calls .encode() on its argument)."""
    from harmos.services.verdict_service import _sha
    a = _sha("payload")
    b = _sha("payload")
    c = _sha("different")
    assert a == b, "sha is not deterministic"
    assert a != c, "sha does not change with input"
    assert isinstance(a, str) and len(a) >= 32


def test_merkle_is_deterministic_and_input_sensitive() -> None:
    """_merkle is order-insensitive by design (it sorts its leaves)."""
    from harmos.services.verdict_service import _merkle
    a = _merkle(["a", "b", "c"])
    b = _merkle(["a", "b", "c"])
    c = _merkle(["a", "b", "d"])
    assert a == b, "merkle is not deterministic"
    assert a != c, "merkle does not change with leaf content"
    # order-insensitivity is the contract, not a bug
    assert _merkle(["a", "b", "c"]) == _merkle(["c", "b", "a"])


def test_tokenize_splits_text() -> None:
    from harmos.services.verdict_service import _tokenize
    out = _tokenize("the quick brown fox")
    assert out, "tokenize returned empty"
    assert len(list(out)) >= 3


def test_relevance_scores_matching_higher() -> None:
    from harmos.services.verdict_service import _relevance, _tokenize
    q = _tokenize("hardware root of trust")
    match = _relevance(q, "the hardware root of trust is a TPM")
    miss = _relevance(q, "completely unrelated text about weather")
    assert match > miss, f"matching text scored {match}, unrelated scored {miss}"


def test_engine_selects_from_weights() -> None:
    from harmos.services.verdict_service import _engine
    out = _engine(1.0, 0.0)
    assert out is not None, "engine selection returned None"


def test_classify_batch_error_returns_code_and_retry() -> None:
    """_classify_batch_error returns (code, retry_after_s) — a tuple."""
    from harmos.services.verdict_service import _classify_batch_error
    out = _classify_batch_error(ValueError("boom"))
    assert isinstance(out, tuple) and len(out) == 2, f"expected 2-tuple, got {out!r}"
    code, retry = out
    assert isinstance(code, str) and code, "error code is empty"
    assert retry is None or isinstance(retry, (int, float))


def test_serializers_are_callable() -> None:
    from harmos.services import verdict_service
    for name in ("dispute_to_dict", "evidence_to_dict", "verdict_to_dict",
                 "timeline_to_dict", "citation_to_dict"):
        assert callable(getattr(verdict_service, name, None)), f"{name} not callable"
