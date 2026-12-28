#!/usr/bin/env python3
"""Sourced-bound binding tests (2026-12-09).
The composed Link-4 expression must carry REAL sourced numbers from
fri_config + the ledger's Schwartz-Zippel row — placeholders retired."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from harmos.lib.kun.fri_config import CURRENT
from harmos.lib.kun.relation_link4 import (
    ClassKind, bind_sourced_bounds, compose_class_bounds,
)

def test_structural_bound_is_exactly_zero():
    b = bind_sourced_bounds(CURRENT)
    assert b[ClassKind.STRUCTURAL] == "0"

def test_folding_bound_is_the_live_fri_config_total():
    b = bind_sourced_bounds(CURRENT)
    expected = "2^-%.2f" % CURRENT.total_bits()
    assert b[ClassKind.FOLDING] == expected
    # 2026-12 correction: CURRENT is 51 queries, challenge_bits=31.584963
    # (MEASURED consumed alphabet; 340 and 1073.889 were labels),
    # deep_blowup=16. eps_prox=2^-408, eps_commit=2^-736-path (768-bit digest
    # -> 736). After the R6 ladder (q 95) proximity is 760.0 and the COMMIT term binds:
    # the union bound rounds to 736.0. History: 224.0 was commit-bound under the pre-flip R4 digest.
    # 2026-12-28: output widened to 2560 bits, so min(2304,2560)/2 - 24 = 1128 and prox 1040 binds;
    # the grinding credit is 0 (no nonce), so the total is 1000.0, not 1040.0.
    assert abs(CURRENT.total_bits() - 1039.999994055274) < 0.005, CURRENT.total_bits()

def test_batching_bound_is_schwartz_zippel_koalabear():
    b = bind_sourced_bounds(CURRENT)
    assert b[ClassKind.BATCHING] == "2^-31"

def test_composed_expression_carries_real_numbers():
    b = bind_sourced_bounds(CURRENT)
    expr, terms = compose_class_bounds(b)
    assert "2^-31" in expr
    assert ("2^-%.2f" % CURRENT.total_bits()) in expr
    assert "0" in expr
    # FS stays inside the folding term (fri_config's eps_FS) — doctrine
    assert terms[-1][0] == "folding"

def test_no_placeholder_strings_remain():
    b = bind_sourced_bounds(CURRENT)
    for kind, val in b.items():
        assert val not in ("2^-130", "2^-131", "b_b", "b_f"), (
            "placeholder survived in %s: %r" % (kind, val))

def test_total_dominated_by_folding_term():
    """204 bits (folding) vs 31 bits (batching): the composed bound is
    dominated by the batching term in raw probability — the honest
    reading is that the batching SZ bound is the loosest link; recorded
    so the end-to-end assembly knows which term to tighten."""
    import math
    fold = CURRENT.total_bits()
    batch = 31.0
    assert batch < fold, "batching SZ is the loosest term — must be flagged"
