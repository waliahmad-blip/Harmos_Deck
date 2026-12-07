"""Contract tests for the Section 3 lambda-spectrum binding.

Pin: exact field arithmetic on the x^3^ + x + 6 modulus, the
characteristic-equation equivalence for 2x2 matrices, acceptance of true
eigenvalues, rejection of impostors, and the honesty scope (the statement
wire stays UNBOUND — algebra is not R1CS enforcement).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
LAMBDA_MODULE = BACKEND_ROOT / "dev" / "kun" / "k6_i300_lambda_binding.py"
STATEMENT_MODULE = BACKEND_ROOT / "dev" / "kun" / "k6_i300_statement.py"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def lb():
    return _load("k6_i300_lambda_binding", LAMBDA_MODULE)


@pytest.fixture(scope="module")
def stmt():
    return _load("k6_i300_statement_stmt", STATEMENT_MODULE)


# ----------------------------------------------------------------------
# Extension-field arithmetic sanity.
# ----------------------------------------------------------------------

def test_base_prime_is_koalabear(lb):
    assert lb.KOALABEAR_P == 2**31 - 2**24 + 1
    assert lb.KOALABEAR_P == 2130706433


def test_constant_lift_and_addition(lb):
    a = lb.ext(5)
    b = lb.ext(7)
    assert lb.ext_eq(lb.ext_add(a, b), lb.ext(12))


def test_addition_wraps_mod_p(lb):
    a = lb.ext(lb.KOALABEAR_P - 1)
    b = lb.ext(1)
    assert lb.ext_eq(lb.ext_add(a, b), lb.ext(0))


def test_multiplication_of_constants(lb):
    assert lb.ext_eq(lb.ext_mul(lb.ext(6), lb.ext(7)), lb.ext(42))


def test_x_times_x_reduces_through_the_modulus(lb):
    # x * x = x^2, degree < 11, no reduction: coefficients [0, 0, 1].
    x = lb.ext_from_coeffs([0, 1])
    x2 = lb.ext_mul(x, x)
    assert x2[2] == 1 and sum(x2) == 1


def test_x11_reduction_matches_the_modulus(lb):
    # x^11 must reduce to -x - 6: coefficient of x is p-1, constant is p-6.
    x10 = lb.ext_from_coeffs([0] * 10 + [1])
    x1 = lb.ext_from_coeffs([0, 1])
    x11 = lb.ext_mul(x10, x1)
    assert x11[1] == lb.KOALABEAR_P - 1
    assert x11[0] == lb.KOALABEAR_P - 6
    assert all(x11[i] == 0 for i in range(2, lb.EXT_DEGREE))


def test_x12_equals_minus_x2_minus_6x(lb):
    x11 = lb.ext_from_coeffs([lb.KOALABEAR_P - 6, lb.KOALABEAR_P - 1]
                             + [0] * 9)
    x1 = lb.ext_from_coeffs([0, 1])
    x12 = lb.ext_mul(x11, x1)
    assert x12[2] == lb.KOALABEAR_P - 1
    assert x12[1] == lb.KOALABEAR_P - 6
    assert all(x12[i] == 0 for i in range(3, lb.EXT_DEGREE))


def test_elements_are_canonical_eleven_tuples(lb):
    e = lb.ext_from_coeffs(list(range(11)))
    assert len(e) == 11
    assert all(0 <= c < lb.KOALABEAR_P for c in e)


def test_from_coeffs_rejects_overlength(lb):
    with pytest.raises(ValueError):
        lb.ext_from_coeffs([1] * 12)


# ----------------------------------------------------------------------
# Characteristic-equation binding.
# ----------------------------------------------------------------------

def test_identity_matrix_binds_only_one(lb):
    I = (lb.EXT_ONE, lb.EXT_ZERO, lb.EXT_ZERO, lb.EXT_ONE)
    assert lb.binds_lambda(I, lb.EXT_ONE)
    assert not lb.binds_lambda(I, lb.ext(2))


def test_triangular_matrix_spectrum_is_the_diagonal(lb):
    l1 = lb.ext(3)
    l2 = lb.ext(11)
    M = (l1, lb.EXT_ONE, lb.EXT_ZERO, l2)
    assert lb.binds_lambda(M, l1)
    assert lb.binds_lambda(M, l2)
    assert not lb.binds_lambda(M, lb.ext(7))


def test_companion_matrix_has_the_requested_spectrum(lb):
    l1 = lb.ext_from_coeffs([3, 1] + [0] * 9)
    l2 = lb.ext_from_coeffs([5, 0, 2] + [0] * 8)
    tr = lb.ext_add(l1, l2)
    det = lb.ext_mul(l1, l2)
    M = lb.companion_matrix(tr, det)
    assert lb.ext_eq(lb.trace(M), tr)
    assert lb.ext_eq(lb.determinant(M), det)
    assert lb.binds_lambda(M, l1)
    assert lb.binds_lambda(M, l2)


def test_impostor_lambda_is_rejected(lb):
    l1 = lb.ext_from_coeffs([3, 1] + [0] * 9)
    l2 = lb.ext_from_coeffs([5, 0, 2] + [0] * 8)
    tr = lb.ext_add(l1, l2)
    det = lb.ext_mul(l1, l2)
    M = lb.companion_matrix(tr, det)
    impostor = lb.ext_add(l1, lb.EXT_ONE)
    # Guard the guard: the impostor must genuinely differ from both roots.
    assert not lb.ext_eq(impostor, l1)
    assert not lb.ext_eq(impostor, l2)
    assert not lb.binds_lambda(M, impostor)


def test_binding_is_exact_no_tolerance(lb):
    # Perturbing the matrix perturbs the spectrum; the old lambda must fail.
    l1 = lb.ext(4)
    l2 = lb.ext(9)
    M = lb.companion_matrix(lb.ext_add(l1, l2), lb.ext_mul(l1, l2))
    M_shifted = (M[0], M[1], M[2], lb.ext_add(M[3], lb.EXT_ONE))
    assert lb.binds_lambda(M, l1)
    assert not lb.binds_lambda(M_shifted, l1)


def test_residual_sign_structure(lb):
    # residual = lam^2 + det - tr*lam; verify against manual composition.
    l1 = lb.ext(2)
    l2 = lb.ext(5)
    M = lb.companion_matrix(lb.ext_add(l1, l2), lb.ext_mul(l1, l2))
    lam = l1
    manual = lb.ext_sub(
        lb.ext_add(lb.ext_mul(lam, lam), lb.determinant(M)),
        lb.ext_mul(lb.trace(M), lam))
    assert lb.ext_eq(lb.characteristic_equation_residual(M, lam), manual)
    assert lb.ext_is_zero(manual)


def test_scalar_matrix_double_root(lb):
    s = lb.ext(6)
    M = (s, lb.EXT_ZERO, lb.EXT_ZERO, s)
    assert lb.binds_lambda(M, s)
    assert not lb.binds_lambda(M, lb.ext(5))


def test_zero_matrix_binds_zero(lb):
    Z = (lb.EXT_ZERO,) * 4
    assert lb.binds_lambda(Z, lb.EXT_ZERO)
    assert not lb.binds_lambda(Z, lb.EXT_ONE)


# ----------------------------------------------------------------------
# Honesty scope: the statement wire stays UNBOUND.
# ----------------------------------------------------------------------

def test_statement_wire_bound_via_research_r1cs(stmt):
    stmt_obj = stmt.build_statement()
    s3 = [s for s in stmt_obj.sections if s.index == 3][0]
    wire = [w for w in s3.wires if w.name == "s3.eigenvalue_lambda"][0]
    assert wire.binding_status.value == "bound", (
        "wire expected BOUND via k6_i300_lambda_r1cs; a revert must be "
        "deliberate and paired with the R1CS module")
    assert "lambda_r1cs" in wire.note
def test_report_records_the_remaining_obligation(lb):
    rep = lb.build_report()
    assert rep.statement_wire_status == "UNBOUND"
    assert "R1CS" in rep.remaining_obligation
    assert "evidence, not enforcement" in rep.remaining_obligation


def test_report_summary_renders(lb):
    s = lb.build_report().summary()
    assert "s3.eigenvalue_lambda" in s
    assert "UNBOUND" in s
