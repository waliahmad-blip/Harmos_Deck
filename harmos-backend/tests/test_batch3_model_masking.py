# -*- coding: utf-8 -*-
"""Model identities never reach a user.

Users see Harmos names only. The real model names and endpoints stay on the
server. The stored record keeps the real name — masking is serialisation-only —
which the earlier version of this file never asserted.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from harmos.models.proxy import ProxyReceiptModel

REAL_NAMES = ("llama3.1:8b", "noorix-embed", "bge-m3", "bge-reranker", "gpt-4o")
MASKED_WORDS = ("llama", "noorix-embed", "bge-m3", "bge-reranker", "gpt-4o")
API_DIR = Path(__file__).resolve().parents[1] / "src" / "harmos" / "api" / "v1"


def _row(real: str) -> ProxyReceiptModel:
    return ProxyReceiptModel(receipt_id="rcpt_test", model_requested=real, model_served=real)


@pytest.mark.parametrize("real", REAL_NAMES)
def test_1_the_stored_record_keeps_the_real_name(real):
    row = _row(real)
    assert row.model_requested == real
    assert row.model_served == real


@pytest.mark.parametrize("real", REAL_NAMES)
def test_2_serialisation_masks_the_real_name(real):
    out = _row(real).to_dict()
    assert out["model_requested"] == "HARMOS-LOCAL"
    assert out["model_served"] == "HARMOS-LOCAL"
    rendered = json.dumps(out)
    for word in MASKED_WORDS:
        assert word not in rendered, f"receipt leaks {word}"


def test_3_the_public_receipt_key_set_is_exactly_documented():
    out = _row("llama3.1:8b").to_dict()
    assert set(out) == {
        "receipt_id", "herald_id", "key_id", "model_requested", "model_served",
        "provider", "outcome", "manifest_hash", "response_hash", "merkle_root",
        "prev_hash", "receipt_hash", "nonce", "signature", "public_key",
        "signed_at", "prompt_tokens", "completion_tokens", "latency_ms",
        "cost_usd", "created_at",
    }


def test_4_the_embedding_response_names_a_harmos_engine_not_a_model():
    text = (API_DIR / "oracle.py").read_text(encoding="utf-8")
    assert '"model": settings.ORACLE_EMBED_MODEL' not in text
    assert '"engine": "HARMOS-SEMANTIC"' in text


def test_5_the_rerank_response_names_a_harmos_engine_not_a_model():
    text = (API_DIR / "oracle.py").read_text(encoding="utf-8")
    assert '"model": settings.ORACLE_RERANK_MODEL' not in text
    assert '"engine": "HARMOS-RERANK"' in text


def test_6_model_served_alone_is_also_masked():
    row = ProxyReceiptModel(receipt_id="r", model_requested="HARMOS-LOCAL",
                            model_served="gpt-4o")
    out = row.to_dict()
    assert out["model_served"] == "HARMOS-LOCAL"
    assert "gpt-4o" not in json.dumps(out)


def test_7_the_provider_field_is_not_an_endpoint():
    out = _row("llama3.1:8b").to_dict()
    assert "http" not in str(out.get("provider") or "")
    assert ":" not in str(out.get("provider") or "")
