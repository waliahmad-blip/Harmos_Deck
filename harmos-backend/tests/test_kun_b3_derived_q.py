"""L0-2 — derived q: arithmetic soundness accounting, wire compatibility."""
from __future__ import annotations

import math

from harmos.lib.kun import batched as kb


def test_derived_q_values():
    assert kb.derived_q(240) == 8
    assert kb.derived_q(1) == 1
    assert kb.derived_q(30) == 1
    assert kb.derived_q(31) == 2
    assert kb.derived_q(300) == 10


def test_derived_q_is_conservative_vs_true_log2():
    # 30 bits/query must never exceed the true margin log2(P)
    assert kb.BITS_PER_QUERY <= math.floor(math.log2(kb.P))
    # and q derived at the default must compound to >= the target
    q = kb.derived_q(kb.DEFAULT_TARGET_BITS)
    assert q * kb.BITS_PER_QUERY >= kb.DEFAULT_TARGET_BITS


def test_default_prove_uses_derived_q_byte_identically():
    traces = [[(i * 37 + tr * 11) % kb.P for i in range(256)] for tr in range(4)]
    auto = kb.batched_prove(traces)                      # q derived
    explicit = kb.batched_prove(traces, q=8)             # old pinned behavior
    assert kb.serialize(auto) == kb.serialize(explicit)
    ok, reason = kb.batched_verify(auto)
    assert ok, reason


def test_explicit_override_wins():
    traces = [[(i * 37 + tr * 11) % kb.P for i in range(256)] for tr in range(4)]
    pr = kb.batched_prove(traces, q=5)
    assert pr.q == 5 and len(pr.queries) == 5


def test_higher_target_raises_q():
    traces = [[(i * 37 + tr * 11) % kb.P for i in range(256)] for tr in range(4)]
    pr = kb.batched_prove(traces, target_bits=300)
    assert pr.q == 10
    ok, reason = kb.batched_verify(pr)
    assert ok, reason


def test_invalid_target_refused():
    try:
        kb.derived_q(0)
    except ValueError:
        return
    raise AssertionError("target_bits=0 must raise")
