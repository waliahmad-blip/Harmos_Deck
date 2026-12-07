"""K6 / I300 — Section 4 composed acceptance path.

Research prototype. Part of the I300 research statement. NOT the
deployed verifier; establishes no end-to-end security.

Chains the two research R1CS rows into ONE acceptance path implementing
the founder's predicate ||M v - lambda v|| <= tau (non-strict, zero
target):

    1. residual row (k6_i300_residual_r1cs): sigma = ||Mv - lam v||^1^
       as extension-field constraints, honest witness, tamper-checked.
    2. honest projection (to_base_checked): refuse extension-magnitude
       sigma rather than truncate — the projection justification stays
       a named open obligation.
    3. comparison gadget (k6_i300_compare_gadget): sigma <= tau in
       circuit, K = 24, equality-accepting, wraparound-proof.

accept() returns a full verdict trace so every intermediate verdict is
auditable. Remaining open obligations are inherited and listed.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import List, Tuple

_HERE = Path(__file__).resolve().parent


def _sibling(name: str):
    spec = importlib.util.spec_from_file_location(name, _HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod


_lb = _sibling("k6_i300_lambda_binding")
_rr = _sibling("k6_i300_residual_r1cs")
_cg = _sibling("k6_i300_compare_gadget")

ext = _lb.ext
ext_is_zero = _lb.ext_is_zero
ExtElement = _lb.ExtElement
Mat2 = Tuple[ExtElement, ExtElement, ExtElement, ExtElement]
Vec2 = Tuple[ExtElement, ExtElement]

TOTAL_CONSTRAINTS = len(_rr.build_constraints()) + len(_cg.build_constraints())


def accept(M: Mat2, lam: ExtElement, v: Vec2, tau: int) -> Tuple[bool, List[str]]:
    """The composed verdict. Returns (accepted, trace).

    trace records every stage verdict in order; a False at any stage
    propagates. tau is a base-field integer in [0, 2^24).
    """
    trace: List[str] = []

    # Stage 1: residual row over the extension field.
    w_res = _rr.build_witness(M, lam, v, ext(tau))
    ok_res, why_res = _rr.satisfy(w_res)
    trace.append(f"residual_row: {'ok' if ok_res else why_res}")
    if not ok_res:
        return False, trace

    # Stage 2: honest projection of sigma into the gadget domain.
    sigma_ext = w_res[_rr.IDX_SIGMA]
    try:
        sigma = _cg.to_base_checked(sigma_ext)
    except ValueError as exc:
        trace.append(f"projection: REFUSED ({exc})")
        return False, trace
    trace.append(f"projection: sigma={sigma}")

    # Stage 3: comparison gadget over the base field.
    ok_cmp, why_cmp, _ = _cg.try_build_witness(sigma, tau)
    trace.append(f"comparison_gadget: {'ok' if ok_cmp else why_cmp}")
    if not ok_cmp:
        return False, trace

    trace.append("accepted: ||Mv - lam v||^1^ <= tau (non-strict, zero target)")
    return True, trace


def zero_target_check(M: Mat2, lam: ExtElement) -> Tuple[bool, List[str]]:
    """A true eigenvector must be accepted with tau = 0 — the zero
    residual target made executable."""
    v = _rr.eigenvector_for(M, lam)
    return accept(M, lam, v, 0)


def report() -> str:
    lines = [
        "Section 4 composed acceptance path",
        f"  stages: residual row -> honest projection -> comparison gadget",
        f"  combined constraints: {TOTAL_CONSTRAINTS}",
        "  inherited open obligations:",
    ]
    for ob in _rr.OPEN_OBLIGATIONS:
        lines.append(f"    [residual] {ob}")
    for ob in _cg.OPEN_OBLIGATIONS:
        lines.append(f"    [gadget] {ob}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
    l1, l2 = ext(4), ext(9)
    tr = _lb.ext_add(l1, l2)
    det = _lb.ext_mul(l1, l2)
    M = (_lb.EXT_ZERO, _lb.ext_neg(det), _lb.EXT_ONE, tr)
    ok0, tr0 = zero_target_check(M, l1)
    print(f"  zero-target (true eigenvector, tau=0): accepted={ok0}")
    for line in tr0:
        print(f"    {line}")
    v_bad = (_lb.EXT_ONE, ext(2))
    ok_bad, tr_bad = accept(M, l1, v_bad, 0)
    print(f"  noneigenvector at tau=0: accepted={ok_bad} (must be False)")
    assert ok0 and not ok_bad
