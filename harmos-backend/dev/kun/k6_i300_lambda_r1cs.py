"""K6 / I300 — the Section 3 characteristic equation as an R1CS row.

Research prototype. Part of the I300 research statement's constraint
system. NOT the deployed verifier; establishes no end-to-end security.

The Section 3 spectrum binding (k6_i300_lambda_binding) demonstrated
ALGEBRAICALLY that lambda is in the spectrum of the 2x2 operator M iff

    lambda^2 - tr(M)*lambda + det(M) = 0.

This module enforces that identity as R1CS constraints over the
degree-11 KoalaBear extension. Five constraints:

    1. lam * lam            = lam_sq
    2. (a + d) * lam        = tr_lam
    3. a * d                = ad
    4. b * c                = bc
    5. (lam_sq - tr_lam + ad) * 1 = bc      [the linear combination]

Constraint 5 is the characteristic equation itself, expressed in R1CS
form with the constant-one witness convention (w[0] = 1).

With this row, a fraudulent lambda (not in the spectrum) cannot satisfy
the constraint system — the acceptance predicate's lambda input is bound
to the operator inside the circuit, which is what flips the statement
wire s3.eigenvalue_lambda from UNBOUND to BOUND (research scope).
"""

from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

# Load the sibling arithmetic module (no package import; dev layout).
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
ext_is_zero = _lb.ext_is_zero
ext_eq = _lb.ext_eq
ext_neg = _lb.ext_neg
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
IDX_LAM_SQ = 6
IDX_TR_LAM = 7
IDX_AD = 8
IDX_BC = 9
NUM_VARS = 10

VAR_NAMES = {
    IDX_ONE: "one",
    IDX_A: "a", IDX_B: "b", IDX_C: "c", IDX_D: "d",
    IDX_LAM: "lam",
    IDX_LAM_SQ: "lam_sq", IDX_TR_LAM: "tr_lam",
    IDX_AD: "ad", IDX_BC: "bc",
}

# A linear combination: {variable index: extension-field coefficient}.
LinComb = Dict[int, ExtElement]


@dataclass(frozen=True)
class Constraint:
    a: LinComb
    b: LinComb
    c: LinComb
    label: str


def _lc(*pairs: Tuple[int, ExtElement]) -> LinComb:
    return dict(pairs)


def build_constraints() -> Tuple[Constraint, ...]:
    """The five constraints of the characteristic-equation row."""
    one = _lc((IDX_ONE, EXT_ONE))
    return (
        Constraint(_lc((IDX_LAM, EXT_ONE)), _lc((IDX_LAM, EXT_ONE)),
                   _lc((IDX_LAM_SQ, EXT_ONE)), "lam_sq = lam*lam"),
        Constraint(_lc((IDX_A, EXT_ONE), (IDX_D, EXT_ONE)),
                   _lc((IDX_LAM, EXT_ONE)),
                   _lc((IDX_TR_LAM, EXT_ONE)), "tr_lam = (a+d)*lam"),
        Constraint(_lc((IDX_A, EXT_ONE)), _lc((IDX_D, EXT_ONE)),
                   _lc((IDX_AD, EXT_ONE)), "ad = a*d"),
        Constraint(_lc((IDX_B, EXT_ONE)), _lc((IDX_C, EXT_ONE)),
                   _lc((IDX_BC, EXT_ONE)), "bc = b*c"),
        # (lam_sq - tr_lam + ad) * 1 = bc   <=>   the characteristic eq.
        Constraint(_lc((IDX_LAM_SQ, EXT_ONE), (IDX_TR_LAM, _lb.ext_neg(EXT_ONE)),
                       (IDX_AD, EXT_ONE)),
                   one,
                   _lc((IDX_BC, EXT_ONE)),
                   "char_eq: lam^2 - tr*lam + det = 0"),
    )


# ---------------------------------------------------------------------------
# Witness construction and satisfaction.
# ---------------------------------------------------------------------------

def build_witness(M: Tuple[ExtElement, ExtElement, ExtElement, ExtElement],
                  lam: ExtElement) -> List[ExtElement]:
    """Full witness for the characteristic-equation row.

    The aux values are the honest completions of the supplied operator
    entries and lambda. A prover supplying a lambda outside the spectrum
    will fail constraint 5 (or an aux consistency constraint) — there is
    no auxiliary assignment that rescues a wrong lambda, because the aux
    values are fully determined by a, b, c, d, lam.
    """
    a, b, c, d = M
    lam_sq = ext_mul(lam, lam)
    tr_lam = ext_mul(ext_add(a, d), lam)
    ad = ext_mul(a, d)
    bc = ext_mul(b, c)
    return [EXT_ONE, a, b, c, d, lam, lam_sq, tr_lam, ad, bc]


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


def enforce_lambda_spectrum(
        M: Tuple[ExtElement, ExtElement, ExtElement, ExtElement],
        lam: ExtElement) -> Tuple[bool, str]:
    """The circuit-facing verdict: does (M, lam) satisfy the row?"""
    return satisfy(build_witness(M, lam))


# ---------------------------------------------------------------------------
# Report.
# ---------------------------------------------------------------------------

def report() -> str:
    cons = build_constraints()
    lines = [
        "Section 3 characteristic-equation R1CS row",
        f"  variables: {NUM_VARS} ({', '.join(VAR_NAMES[i] for i in range(NUM_VARS))})",
        f"  constraints: {len(cons)}",
    ]
    for con in cons:
        lines.append(f"    [{con.label}]")
    lines.append(
        "  scope: research R1CS (I300 reference); the deployed verifier's")
    lines.append(
        "  Section 3 enforcement is a separate K5 item.")
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
    l1 = ext(4)
    l2 = ext(9)
    tr = ext_add(l1, l2)
    det = ext_mul(l1, l2)
    M = (EXT_ZERO, ext_neg(det), EXT_ONE, tr)   # companion, correct sign
    ok_true, why_true = enforce_lambda_spectrum(M, l1)
    ok_false, why_false = enforce_lambda_spectrum(M, ext_add(l1, EXT_ONE))
    print(f"  true eigenvalue accepted: {ok_true} ({why_true})")
    print(f"  impostor rejected:        {not ok_false} ({why_false})")
