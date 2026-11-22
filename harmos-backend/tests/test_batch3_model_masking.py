# -*- coding: utf-8 -*-
"""Model identities never reach a user: three controls, written first.

Users see Harmos names only. The real model names and endpoints stay on the
server. A receipt's stored record is unchanged; only the public serialisation masks it.
"""
from __future__ import annotations

import json
from pathlib import Path

from harmos.models.proxy import ProxyReceiptModel

REAL_NAMES = ("llama", "noorix-embed", "bge-m3", "bge-reranker", "gpt-4o")
API_DIR = Path(__file__).resolve().parents[1] / "src" / "harmos" / "api" / "v1"


def test_1_a_receipt_never_serialises_a_real_model_name():
    row = ProxyReceiptModel(receipt_id="rcpt_test", model_requested="llama3.1:8b",
                            model_served="llama3.1:8b")
    out = json.dumps(row.to_dict())
    for name in REAL_NAMES:
        assert name not in out, f"receipt leaks {name}"
    assert row.to_dict()["model_served"] == "HARMOS-LOCAL"


def test_2_the_embedding_response_names_a_harmos_engine_not_a_model():
    text = (API_DIR / "oracle.py").read_text(encoding="utf-8")
    assert '"model": settings.ORACLE_EMBED_MODEL' not in text
    assert '"engine": "HARMOS-SEMANTIC"' in text


def test_3_the_rerank_response_names_a_harmos_engine_not_a_model():
    text = (API_DIR / "oracle.py").read_text(encoding="utf-8")
    assert '"model": settings.ORACLE_RERANK_MODEL' not in text
    assert '"engine": "HARMOS-RERANK"' in text
