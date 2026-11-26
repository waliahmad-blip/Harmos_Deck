# -*- coding: utf-8 -*-
"""Differential: seal_state_snapshot vs an independent implementation.

If they disagree, one is wrong. The mixin's implementation is the one
the writer signs; the independent one is the reference.
"""
from __future__ import annotations

import pytest
from hypothesis import given, settings, strategies as st

from harmos.lib.seal.canonical import NONE_MARKER
from harmos.models.economy import CustodyWallet


def _independent_snapshot(obj):
    out = {}
    for col in type(obj).__mapper__.columns:
        v = getattr(obj, col.key, None)
        if v is None:
            out[col.key] = NONE_MARKER
        elif isinstance(v, bool):
            out[col.key] = "true" if v else "false"
        elif isinstance(v, float):
            out[col.key] = f"{v:.6f}"
        elif isinstance(v, (list, tuple)):
            out[col.key] = [str(x) for x in v]
        elif isinstance(v, dict):
            out[col.key] = {str(k): str(x) for k, x in v.items()}
        else:
            out[col.key] = str(v)
    return out


@given(
    balance=st.floats(min_value=0, max_value=1e6, allow_nan=False, allow_infinity=False),
    held=st.floats(min_value=0, max_value=1e6, allow_nan=False, allow_infinity=False),
    status=st.sampled_from(["ACTIVE", "FROZEN", "CLOSED"]),
)
@settings(max_examples=50, deadline=None)
def test_wallet_snapshot_matches_independent(balance, held, status):
    w = CustodyWallet(
        wallet_id="WLT-TEST", tenant_id="T1", owner="o", label="l",
        currency="HCR", balance=balance, held=held, status=status,
        metadata_json="{}", created_at="2026-11-18T00:00:00+00:00",
    )
    assert w.seal_state_snapshot() == _independent_snapshot(w)
