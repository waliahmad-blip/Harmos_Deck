"""K6 / I300 — Section 4 residual composition as R1CS rows.

Research prototype. Part of the I300 research statement's constraint
system. NOT the deployed verifier; establishes no end-to-end security.

Composes the founder's acceptance predicate into the research R1CS:

    ||M v - lambda v|| <= tau        (non-strict; zero is the target)

WHAT THIS MODULE ENFORCES AS CONSTRAINTS (the computable core):

    per component i (2D operator, so i in {0, 1}):
        r_i = (M v)_i - lambda * v_i
    squared norm:
        sigma = r_0^2 + r_1^2

    Constraint rows:
        a*v0 = av0,  b*v1 = bv1,  c*v0 = cv0,  d*v1 = dv1
        lambda*v0 = lv0,  lambda*v1 = lv1
        (av0 + bv1 - lv0) * 1 = r0
        (cv0 + dv1 - lv1) * 1 = r1
        r0*r0 = r0sq,  r1*r1 = r1sq
        (r0sq + r1sq) * 1 = sigma

WHAT REMAINS DELIBERATELY OPEN (named obligations, not silent gaps):

    1. THE COMPARISON sigma <= tau_sq is NOT enforced here. Inequality
       in R1CS requires a bit-decomposition / range-check gadget; it must
       be specified and tested, not improvised. Until then the circuit
       computes sigma and the comparison happens outside the circuit.
    2. tau_sq PROVENANCE: the founder observed the code receives a squared
       threshold as a separate input without proving it derives from
       threshold_sum (threshold.py). Binding tau_sq -> threshold_sum is
       an open obligation.
    3. M PROVENANCE: binding the supplied matrix to the INTENDED KUN
       operator (not merely a well-formed 2x2) is an open obligation.

The non-strict boundary (sigma == tau_sq accepts) is the founder decision
recorded at 453596f; the eventual comparison gadget must accept equality.
"""

from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

_HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "k6_i300_lambda_binding", _HERE / "k6_i300_lambda_binding.py")
_lb = importlib.util.module_from_spec(_spec)
sys.modules.setdefault("k6_i300_lambda_binding", _lb)
_spec.loader.exec_module(_lb)

ext = _lb.ext
ext_add = _lb.ext_add
ext_sub = _lb.ext_sub
ext_mul = _lb.ext_mul
ext_neg = _lb.ext_neg
ext_is_zero = _lb.ext_is_zero
ext_eq = _lb.ext_eq
ExtElement = _lb.ExtElement
EXT_ONE = _lb.EXT_ONE
EXT_ZERO = _lb.EXT_ZERO

# ---------------------------------------------------------------------------
# Variable layout.
# ---------------------------------------------------------------------------

IDX_ONE = 0
IDX_A = 1
IDX_B = 2
IDX_C = 3
IDX_D = 4
IDX_LAM = 5
IDX_V0 = 6
IDX_V1 = 7
IDX_AV0 = 8
IDX_BV1 = 9
IDX_CV0 = 10
IDX_DV1 = 11
IDX_LV0 = 12
IDX_LV1 = 13
IDX_R0 = 14
IDX_R1 = 15
IDX_R0SQ = 16
IDX_R1SQ = 17
IDX_SIGMA = 18
IDX_TAU_SQ = 19      # supplied input; provenance binding OPEN
NUM_VARS = 20

VAR_NAMES = {
    IDX_ONE: "one",
    IDX_A: "a", IDX_B: "b", IDX_C: "c", IDX_D: "d",
    IDX_LAM: "lam", IDX_V0: "v0", IDX_V1: "v1",
    IDX_AV0: "av0", IDX_BV1: "bv1", IDX_CV0: "cv0", IDX_DV1: "dv1",
    IDX_LV0: "lv0", IDX_LV1: "lv1",
    IDX_R0: "r0", IDX_R1: "r1",
    IDX_R0SQ: "r0sq", IDX_R1SQ: "r1sq",
    IDX_SIGMA: "sigma", IDX_TAU_SQ: "tau_sq",
}

LinComb = Dict[int, ExtElement]


def _lc(*pairs: Tuple[int, ExtElement]) -> LinComb:
    return dict(pairs)


@dataclass(frozen=True)
class Constraint:
    a: LinComb
    b: LinComb
    c: LinComb
    label: str


def build_constraints() -> Tuple[Constraint, ...]:
    """The twelve constraints of the residual-composition row."""
    one = _lc((IDX_ONE, EXT_ONE))
    neg1 = ext_neg(EXT_ONE)
    return (
        Constraint(_lc((IDX_A, EXT_ONE)), _lc((IDX_V0, EXT_ONE)),
                   _lc((IDX_AV0, EXT_ONE)), "av0 = a*v0"),
        Constraint(_lc((IDX_B, EXT_ONE)), _lc((IDX_V1, EXT_ONE)),
                   _lc((IDX_BV1, EXT_ONE)), "bv1 = b*v1"),
        Constraint(_lc((IDX_C, EXT_ONE)), _lc((IDX_V0, EXT_ONE)),
                   _lc((IDX_CV0, EXT_ONE)), "cv0 = c*v0"),
        Constraint(_lc((IDX_D, EXT_ONE)), _lc((IDX_V1, EXT_ONE)),
                   _lc((IDX_DV1, EXT_ONE)), "dv1 = d*v1"),
        Constraint(_lc((IDX_LAM, EXT_ONE)), _lc((IDX_V0, EXT_ONE)),
                   _lc((IDX_LV0, EXT_ONE)), "lv0 = lam*v0"),
        Constraint(_lc((IDX_LAM, EXT_ONE)), _lc((IDX_V1, EXT_ONE)),
                   _lc((IDX_LV1, EXT_ONE)), "lv1 = lam*v1"),
        Constraint(_lc((IDX_AV0, EXT_ONE), (IDX_BV1, EXT_ONE),
                       (IDX_LV0, neg1)),
                   one, _lc((IDX_R0, EXT_ONE)), "r0 = av0+bv1-lv0"),
        Constraint(_lc((IDX_CV0, EXT_ONE), (IDX_DV1, EXT_ONE),
                       (IDX_LV1, neg1)),
                   one, _lc((IDX_R1, EXT_ONE)), "r1 = cv0+dv1-lv1"),
        Constraint(_lc((IDX_R0, EXT_ONE)), _lc((IDX_R0, EXT_ONE)),
                   _lc((IDX_R0SQ, EXT_ONE)), "r0sq = r0*r0"),
        Constraint(_lc((IDX_R1, EXT_ONE)), _lc((IDX_R1, EXT_ONE)),
                   _lc((IDX_R1SQ, EXT_ONE)), "r1sq = r1*r1"),
        Constraint(_lc((IDX_R0SQ, EXT_ONE), (IDX_R1SQ, EXT_ONE)),
                   one, _lc((IDX_SIGMA, EXT_ONE)), "sigma = r0sq+r1sq"),
        # tau_sq is a SUPPLIED input this row consumes; the identity
        # tau_sq * 1 = tau_sq pins it into the witness shape without
        # claiming provenance (binding to threshold_sum is OPEN).
        Constraint(_lc((IDX_TAU_SQ, EXT_ONE)), one,
                   _lc((IDX_TAU_SQ, EXT_ONE)), "tau_sq passthrough"),
    )


def build_witness(M: Tuple[ExtElement, ExtElement, ExtElement, ExtElement],
                  lam: ExtElement,
                  v: Tuple[ExtElement, ExtElement],
                  tau_sq: ExtElement) -> List[ExtElement]:
    """Honest witness: every aux cell determined by (M, lam, v, tau_sq)."""
    a, b, c, d = M
    v0, v1 = v
    av0 = ext_mul(a, v0)
    bv1 = ext_mul(b, v1)
    cv0 = ext_mul(c, v0)
    dv1 = ext_mul(d, v1)
    lv0 = ext_mul(lam, v0)
    lv1 = ext_mul(lam, v1)
    r0 = ext_sub(ext_add(av0, bv1), lv0)
    r1 = ext_sub(ext_add(cv0, dv1), lv1)
    r0sq = ext_mul(r0, r0)
    r1sq = ext_mul(r1, r1)
    sigma = ext_add(r0sq, r1sq)
    return [EXT_ONE, a, b, c, d, lam, v0, v1,
            av0, bv1, cv0, dv1, lv0, lv1,
            r0, r1, r0sq, r1sq, sigma, tau_sq]


def _dot(lc: LinComb, w: List[ExtElement]) -> ExtElement:
    acc = EXT_ZERO
    for idx, coeff in lc.items():
        acc = ext_add(acc, ext_mul(coeff, w[idx]))
    return acc


def satisfy(w: List[ExtElement]) -> Tuple[bool, str]:
    """Check every constraint. Returns (ok, first_failed_label or 'ok')."""
    if len(w) != NUM_VARS:
        return False, "witness_len"
    if not ext_eq(w[IDX_ONE], EXT_ONE):
        return False, "one_not_one"
    for con in build_constraints():
        lhs = ext_mul(_dot(con.a, w), _dot(con.b, w))
        rhs = _dot(con.c, w)
        if not ext_eq(lhs, rhs):
            return False, con.label
    return True, "ok"


def residual_sigma(M, lam, v) -> ExtElement:
    """Direct (non-circuit) squared residual, for differential agreement."""
    a, b, c, d = M
    v0, v1 = v
    r0 = ext_sub(ext_add(ext_mul(a, v0), ext_mul(b, v1)), ext_mul(lam, v0))
    r1 = ext_sub(ext_add(ext_mul(c, v0), ext_mul(d, v1)), ext_mul(lam, v1))
    return ext_add(ext_mul(r0, r0), ext_mul(r1, r1))


def eigenvector_for(M, lam):
    """An eigenvector of the 2x2 M for the eigenvalue lam: v = (b, lam - a).

    Derived from the first row of (M - lam I) v = 0; the second row
    vanishes exactly by the characteristic equation. Raises ValueError
    in the degenerate corner (b = 0 and lam = a with a non-scalar
    matrix) rather than silently returning a wrong vector — handling
    that corner needs a field inverse and is a named research limitation.
    """
    a, b, _c, d = M
    v0 = b
    v1 = ext_sub(lam, a)
    if ext_is_zero(v0) and ext_is_zero(v1):
        if ext_eq(a, d):
            return (EXT_ONE, EXT_ZERO)   # scalar matrix: any vector works
        raise ValueError(
            "degenerate eigenvector corner (b=0, lam=a, non-scalar M) is "
            "not handled in research scope; needs a field inverse — named "
            "limitation, not silently wrong")
    return (v0, v1)


def accepts_non_strict(sigma: ExtElement, tau_sq: ExtElement) -> bool:
    """The OUT-OF-CIRCUIT comparison, non-strict per the founder decision.

    This is reference behaviour for the eventual comparison gadget, which
    must accept equality (sigma == tau_sq) and reject beyond it. The
    gadget itself is an open obligation.
    """
    # Extension elements compare via their canonical integer encoding:
    # lexicographic on coefficients is NOT an order; for the research
    # scope we compare only BASE-FIELD (constant-coefficient) values,
    # which is where the fixed-point threshold lives (scaling.py maps
    # tau into a single KoalaBear element).
    if any(c != 0 for c in sigma[1:]) or any(c != 0 for c in tau_sq[1:]):
        raise ValueError(
            "non-strict comparison over extension-magnitude values is not "
            "defined in research scope; the comparison gadget obligation "
            "covers this case")
    return sigma[0] <= tau_sq[0]


OPEN_OBLIGATIONS: Tuple[str, ...] = (
    "comparison gadget: ENFORCED by k6_i300_compare_gadget (K=24, "
    "equality-accepting, wraparound-proof); wiring composed in "
    "k6_i300_section4_composed",
    "tau_sq provenance: bind the supplied squared threshold to "
    "threshold_sum (threshold.py) inside the circuit",
    "M provenance: bind the supplied 2x2 matrix to the intended KUN "
    "operator, not merely a well-formed matrix",
    "extension-magnitude comparison: define the order (or avoid it) when "
    "sigma or tau_sq has nonzero higher coefficients",
)


def report() -> str:
    cons = build_constraints()
    lines = [
        "Section 4 residual-composition R1CS row",
        f"  variables: {NUM_VARS}",
        f"  constraints: {len(cons)}",
        "  enforced: r_i = (Mv)_i - lam*v_i ; sigma = r0^2 + r1^2",
        "  open obligations:",
    ]
    for ob in OPEN_OBLIGATIONS:
        lines.append(f"    - {ob}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
    # Demo: eigenvector of the companion matrix -> sigma near zero.
    l1 = ext(4)
    l2 = ext(9)
    tr = ext_add(l1, l2)
    det = ext_mul(l1, l2)
    M = (EXT_ZERO, ext_neg(det), EXT_ONE, tr)
    # v = (b, lam - a) = (-det, l1) is the eigenvector for l1.
    v = eigenvector_for(M, l1)
    sigma = residual_sigma(M, l1, v)
    print(f"  sigma for a true eigenvector: zero={ext_is_zero(sigma)}")
    ok, why = satisfy(build_witness(M, l1, v, ext(0)))
    print(f"  circuit accepts the honest witness: {ok} ({why})")
