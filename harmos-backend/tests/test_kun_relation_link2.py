"""Link 2 tests (turn 36, Review-7 R1 link 2) — the bridge, frozen.

Pointwise-on-H and polynomial-division-by-Z_H verdicts are EQUIVALENT
for every witness (valid, invalid, and random perturbed), and the
quotient round-trip Z_H * Q == R holds. This is the bridge from KUN's
full-opening relation check to the committed quotient form.
"""
import random
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND / "src"))

from harmos.lib.kun.relation_link2 import (  # noqa: E402
    residual_identity_equivalence, vanishing_poly, poly_divmod, poly_mul,
)
from harmos.lib.kun.relation_to_oracle_gate import build_trace  # noqa: E402


def test_valid_case_all_three_verdicts_agree_positive():
    cols, pts, _ = build_trace(True)
    r = residual_identity_equivalence(cols[0], cols[1], cols[2], pts)
    assert r["pointwise_zero_on_H"] and r["Z_H_divides_R"]
    assert r["quotient_roundtrip_ZH_times_Q_equals_R"]
    assert r["equivalent"]


def test_invalid_case_all_three_verdicts_agree_negative():
    cols, pts, _ = build_trace(False)
    r = residual_identity_equivalence(cols[0], cols[1], cols[2], pts)
    assert not r["pointwise_zero_on_H"] and not r["Z_H_divides_R"]
    assert r["equivalent"]


def test_random_witnesses_equivalence_holds():
    P = 2130706433
    rng = random.Random(20261209)
    from harmos.lib.kun.relation_to_oracle_gate import _domain_points
    pts = _domain_points()
    for _ in range(4):
        a = [rng.randrange(0, P) for _ in pts]
        b = [rng.randrange(0, P) for _ in pts]
        c = [(a[i] * b[i]) % P for i in range(len(pts))]
        r = residual_identity_equivalence(a, b, c, pts)
        assert r["equivalent"] and r["pointwise_zero_on_H"]


def test_quotient_degree_bound_general_case():
    # THE case the committed quotient lives in: random degree-15 columns,
    # deg(R)=30, deg(Q)=30-16=14 — the bound the FRI degree story consumes.
    # (The gate's valid fixture is the degenerate R==0 case: a=X, b=X^2,^
    # c=X^3 makes the polynomial product EXACTLY c, so Q=0.)
    M = _load_mod()
    g = M.general_case_equivalence()
    assert g["equivalent"] and g["pointwise_zero_on_H"]
    assert g["quotient_degree"] == 14 == g["expected_quotient_degree"]


def test_zero_residual_edge_case():
    # R identically zero: Q is the zero polynomial (degree 0 by
    # convention), all three verdicts positive and agreeing.
    cols, pts, _ = build_trace(True)
    r = residual_identity_equivalence(cols[0], cols[1], cols[2], pts)
    assert r["equivalent"] and r["pointwise_zero_on_H"]
    assert r["Z_H_divides_R"] and r["quotient_roundtrip_ZH_times_Q_equals_R"]
    assert r["quotient_degree"] == 0 == r["expected_quotient_degree"]


def _load_mod():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "k6l2t", BACKEND / "src" / "harmos" / "lib" / "kun" /
        "relation_link2.py")
    M = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("k6l2t", M)
    spec.loader.exec_module(M)
    return M


def test_vanishing_poly_roots_are_the_domain():
    P = 2130706433
    from harmos.lib.kun.relation_to_oracle_gate import _domain_points
    pts = _domain_points()
    Z = vanishing_poly(pts)
    for h in pts:
        assert sum(c * pow(h, k, P) for k, c in enumerate(Z)) % P == 0, (
            f"Z_H({h}) != 0 — the vanishing polynomial is wrong")
