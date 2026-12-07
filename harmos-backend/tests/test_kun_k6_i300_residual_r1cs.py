"""Contract tests for the Section 4 residual-composition R1CS row.

Pin: the twelve-constraint structure, exact residual/norm computation,
differential agreement with direct arithmetic, tamper rejection, the
non-strict out-of-circuit boundary, and the four named open obligations
(comparison gadget, tau provenance, M provenance, extension ordering).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent


def _load(name, relpath):
    spec = importlib.util.spec_from_file_location(name, BACKEND_ROOT / relpath)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def lb():
    return _load("lb_res", "dev/kun/k6_i300_lambda_binding.py")


@pytest.fixture(scope="module")
def rr():
    return _load("k6_i300_residual_r1cs", "dev/kun/k6_i300_residual_r1cs.py")


@pytest.fixture(scope="module")
def lr():
    return _load("lr_res", "dev/kun/k6_i300_lambda_r1cs.py")


@pytest.fixture(scope="module")
def setup(lb, rr):
    l1 = lb.ext(4)
    l2 = lb.ext(9)
    tr = lb.ext_add(l1, l2)
    det = lb.ext_mul(l1, l2)
    M = (lb.EXT_ZERO, lb.ext_neg(det), lb.EXT_ONE, tr)
    v = rr.eigenvector_for(M, l1)   # (b, lam - a) = (-det, l1)
    return M, l1, l2, v


# ----------------------------------------------------------------------
# Structure.
# ----------------------------------------------------------------------

def test_exactly_twelve_constraints(rr):
    assert len(rr.build_constraints()) == 12


def test_variable_count_pinned(rr):
    assert rr.NUM_VARS == 20
    assert rr.VAR_NAMES[rr.IDX_SIGMA] == "sigma"
    assert rr.VAR_NAMES[rr.IDX_TAU_SQ] == "tau_sq"


def test_comparison_gadget_is_declared_open(rr):
    joined = " ".join(rr.OPEN_OBLIGATIONS)
    assert "comparison gadget" in joined
    assert "threshold_sum" in joined
    assert "KUN operator" in joined


# ----------------------------------------------------------------------
# Satisfaction and differential agreement.
# ----------------------------------------------------------------------

def test_true_eigenvector_gives_zero_sigma(rr, lb, setup):
    M, l1, _l2, v = setup
    sigma = rr.residual_sigma(M, l1, v)
    assert lb.ext_is_zero(sigma)


def test_honest_witness_satisfies(rr, lb, setup):
    M, l1, _l2, v = setup
    ok, why = rr.satisfy(rr.build_witness(M, l1, v, lb.ext(5)))
    assert ok and why == "ok"


def test_circuit_sigma_matches_direct_computation(rr, lb, setup):
    M, l1, _l2, v = setup
    w = rr.build_witness(M, l1, v, lb.ext(5))
    ok, _ = rr.satisfy(w)
    assert ok
    assert lb.ext_eq(w[rr.IDX_SIGMA], rr.residual_sigma(M, l1, v))


def test_noneigenvector_gives_nonzero_sigma(rr, lb, setup):
    M, l1, _l2, _v = setup
    v_other = (lb.EXT_ONE, lb.ext(2))
    sigma = rr.residual_sigma(M, l1, v_other)
    assert not lb.ext_is_zero(sigma)


def test_wrong_lambda_inflates_sigma(rr, lb, setup):
    M, l1, l2, v = setup
    sigma_right = rr.residual_sigma(M, l1, v)
    sigma_wrong = rr.residual_sigma(M, l2, v)
    assert lb.ext_is_zero(sigma_right)
    assert not lb.ext_is_zero(sigma_wrong)


def test_tampered_residual_cell_fails(rr, lb, setup):
    M, l1, _l2, v = setup
    w = list(rr.build_witness(M, l1, v, lb.ext(5)))
    w[rr.IDX_R0] = lb.ext_add(w[rr.IDX_R0], lb.EXT_ONE)
    ok, why = rr.satisfy(w)
    assert not ok and why != "ok"


def test_tampered_sigma_fails(rr, lb, setup):
    M, l1, _l2, v = setup
    w = list(rr.build_witness(M, l1, v, lb.ext(5)))
    w[rr.IDX_SIGMA] = lb.ext_add(w[rr.IDX_SIGMA], lb.EXT_ONE)
    ok, why = rr.satisfy(w)
    assert not ok and why == "sigma = r0sq+r1sq"


def test_wrong_length_fails(rr, lb, setup):
    M, l1, _l2, v = setup
    w = rr.build_witness(M, l1, v, lb.ext(5))[:-1]
    ok, why = rr.satisfy(w)
    assert not ok and why == "witness_len"


def test_one_convention_enforced(rr, lb, setup):
    M, l1, _l2, v = setup
    w = list(rr.build_witness(M, l1, v, lb.ext(5)))
    w[rr.IDX_ONE] = lb.ext(3)
    ok, why = rr.satisfy(w)
    assert not ok and why == "one_not_one"


def test_agrees_with_lambda_r1cs_on_eigenvalues(rr, lb, lr, setup):
    # For a true eigenvalue/eigenvector both rows must accept the honest
    # witness; the spectrum row and the residual row are consistent.
    M, l1, l2, v = setup
    ok_spec, _ = lr.enforce_lambda_spectrum(M, l1)
    ok_res, _ = rr.satisfy(rr.build_witness(M, l1, v, lb.ext(5)))
    assert ok_spec and ok_res


# ----------------------------------------------------------------------
# Non-strict out-of-circuit boundary (reference for the future gadget).
# ----------------------------------------------------------------------

def test_boundary_equality_accepts(rr, lb):
    assert rr.accepts_non_strict(lb.ext(10), lb.ext(10)) is True


def test_below_accepts(rr, lb):
    assert rr.accepts_non_strict(lb.ext(9), lb.ext(10)) is True


def test_above_rejects(rr, lb):
    assert rr.accepts_non_strict(lb.ext(11), lb.ext(10)) is False


def test_zero_sigma_accepts_any_nonnegative_tau(rr, lb):
    assert rr.accepts_non_strict(lb.ext(0), lb.ext(0)) is True


def test_extension_magnitude_refused_until_gadget(rr, lb):
    # Higher-coefficient values raise rather than silently misorder.
    hi = lb.ext_from_coeffs([1, 1] + [0] * 9)
    with pytest.raises(ValueError):
        rr.accepts_non_strict(hi, lb.ext(10))


# ----------------------------------------------------------------------
# Statement coherence (no flip this time; note provenance only).
# ----------------------------------------------------------------------

def test_s4_residual_wire_still_bound_with_provenance():
    spec = importlib.util.spec_from_file_location(
        "stmt_res", BACKEND_ROOT / "dev" / "kun" / "k6_i300_statement.py")
    stmt = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("stmt_res", stmt)
    spec.loader.exec_module(stmt)
    obj = stmt.build_statement()
    s4 = [s for s in obj.sections if s.index == 4][0]
    wire = [w for w in s4.wires if w.name == "s4.residual_norm"][0]
    assert wire.binding_status.value == "bound"


def test_strict_pin_count_untouched():
    spec = importlib.util.spec_from_file_location(
        "stmt_res2", BACKEND_ROOT / "dev" / "kun" / "k6_i300_statement.py")
    stmt = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("stmt_res2", stmt)
    spec.loader.exec_module(stmt)
    assert len(stmt.build_statement().open_pins()) == 2


def test_report_names_all_obligations(rr):
    text = rr.report()
    for needle in ("comparison gadget", "threshold_sum", "KUN operator",
                   "extension-magnitude"):
        assert needle in text

def test_eigenvector_helper_satisfies_the_eigen_equation(lb, rr, setup):
    """The helper's vector must satisfy M v = lam v exactly — pinning the
    construction, not just its downstream consequences."""
    M, l1, _l2, v = setup
    a, b, c, d = M
    v0, v1 = v
    mv0 = lb.ext_add(lb.ext_mul(a, v0), lb.ext_mul(b, v1))
    mv1 = lb.ext_add(lb.ext_mul(c, v0), lb.ext_mul(d, v1))
    assert lb.ext_eq(mv0, lb.ext_mul(l1, v0))
    assert lb.ext_eq(mv1, lb.ext_mul(l1, v1))


def test_wrong_lambda_residual_is_guaranteed_nonzero(lb, rr, setup):
    """For distinct eigenvalues, residual = (lam1 - lam2) * v != 0 —
    a structural guarantee, not a lucky sample."""
    M, l1, l2, v = setup
    assert not lb.ext_eq(l1, l2)
    assert not lb.ext_is_zero(rr.residual_sigma(M, l2, v))
