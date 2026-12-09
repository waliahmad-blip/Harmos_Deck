"""KUN-RELATION-TO-ORACLE-GATE tests (turn 34, Review-7 R1).

The valid-codeword / invalid-computation fixture: the invalid case's
columns are EXACT codewords (low-degree verdict PASSES — distance is
zero), and the relation check is the detector. Frozen: both verdicts,
the named rejection identity, the full-opening reference, the K6-alone
behavior, and the Review-7 sweep-correction arithmetic.
"""
import math
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND / "src"))

from harmos.lib.kun.relation_to_oracle_gate import (  # noqa: E402
    run_gate, build_trace, low_degree_verdict, relation_verdict,
    full_opening_reference,
)


def _case(valid):
    cols, pts, identity = build_trace(valid)
    return cols, pts, identity


def test_valid_computation_both_verdicts_pass():
    cols, pts, _ = _case(True)
    ld, _ = low_degree_verdict(cols)
    rel, identity, _ = relation_verdict(cols, pts)
    assert ld and rel and "holds on all of H" in identity


def test_invalid_computation_low_degree_PASSES():
    # THE FINDING: the invalid computation's columns are exact codewords —
    # no low-degree test can detect it (distance is zero).
    cols, _, _ = _case(False)
    ld, details = low_degree_verdict(cols)
    assert ld, f"low-degree must pass the exact codewords: {details}"
    for d in details:
        assert d["true_terminal_degree"] == 0


def test_invalid_computation_relation_rejects_with_named_identity():
    cols, pts, _ = _case(False)
    rel, identity, summary = relation_verdict(cols, pts)
    assert not rel
    assert "VIOLATED" in identity
    assert summary["violated_points"] == len(pts)


def test_full_opening_reference_agrees_with_relation_verdict():
    for valid in (True, False):
        cols, pts, _ = _case(valid)
        ref = full_opening_reference(cols, pts)
        rel, identity, _ = relation_verdict(cols, pts)
        assert ref["reference_verdict"] == rel


def test_gate_record_carries_the_finding():
    r = run_gate()
    assert "relation check is the detector" in r["FINDING"].lower(), (
        f"FINDING text drifted: {r['FINDING'][:120]}")
    assert r["invalid_computation"]["low_degree_verdict"] == "pass"
    assert r["invalid_computation"]["relation_verdict"] == "reject"


def test_review7_sweep_arithmetic_frozen():
    # alpha = 7/96 (m=3): 76q = 287.10 bits (< 300); 80q = 302.21
    a76 = 76 * (-math.log2(7 / 96))
    a80 = 80 * (-math.log2(7 / 96))
    assert abs(a76 - 287.10) < 0.05 and abs(a80 - 302.21) < 0.05
    # m=20: alpha = 41/640 -> 76q >= 300
    assert 76 * (-math.log2((1 / 16) * (1 + 1 / 40))) >= 300
    # and the label-narrowing: the VerifiedClaim detail carries the
    # experimental-relation identification (no I300 strength assertion)
    from harmos.lib.kun.i300_exp_verifier import K6Proof
    import inspect
    src = inspect.getsource(K6Proof)
    # the detail lives in profile_registry's dispatch; check the module
    pr_src = (BACKEND / "src" / "harmos" / "lib" / "kun" /
              "profile_registry.py").read_text()
    assert "EXPERIMENTAL RELATION" in pr_src
    assert "no I300 strength" in pr_src
