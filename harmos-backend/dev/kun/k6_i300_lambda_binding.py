"""K6 / I300 — Section 3 lambda-spectrum binding.

Research prototype. Not connected to the deployed verifier. Establishes
no end-to-end security by itself.

Obligation addressed (KUN-I300 statement, Section 3, wire
s3.eigenvalue_lambda, currently UNBOUND):

    "bind lambda to the operator spectrum so the acceptance predicate
     is meaningful"

For the two-dimensional operator M over a commutative field, lambda lies
in the spectrum of M if and only if it satisfies the characteristic
equation

    lambda^2 - tr(M) * lambda + det(M) = 0,

where tr(M) = a + d and det(M) = a*d - b*c for M = [[a, b], [c, d]].
This module implements that check EXACTLY over the degree-11 extension
of KoalaBear defined by the irreducible modulus x^11 + x + 6 (the field
selected by dev/kun/k6_i300_field.py; the arithmetic here is a
self-contained minimal implementation so this module has no import
coupling to that file's internal API).

HONESTY SCOPE: this demonstrates the ALGEBRAIC binding. The statement
wire s3.eigenvalue_lambda remains UNBOUND until this constraint is
enforced inside the R1CS (a constraint row, not a Python if). Nothing
here flips the statement's binding status.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

# ---------------------------------------------------------------------------
# KoalaBear base field and the degree-11 extension modulus.
# ---------------------------------------------------------------------------

KOALABEAR_P = 2**31 - 2**24 + 1          # 2,130,706,433
EXT_DEGREE = 11
# x^11 + x + 6 = 0  =>  x^11 = -x - 6
MODULUS_X11_MINUS_X_COEFF = KOALABEAR_P - 1   # coefficient of x in x^3^ reduction
MODULUS_CONSTANT = KOALABEAR_P - 6            # constant term in x^11 reduction

# An extension element is a tuple of 11 base-field coefficients
# (little-endian: index i is the coefficient of x^i).
ExtElement = Tuple[int, ...]


def ext(value: int = 0) -> ExtElement:
    """Lift a base-field integer into the extension (constant polynomial)."""
    v = value % KOALABEAR_P
    coeffs = [0] * EXT_DEGREE
    coeffs[0] = v
    return tuple(coeffs)


def ext_from_coeffs(coeffs: List[int]) -> ExtElement:
    """Build an extension element from up to 11 coefficients, reducing mod p."""
    if len(coeffs) > EXT_DEGREE:
        raise ValueError(
            f"at most {EXT_DEGREE} coefficients, got {len(coeffs)}")
    padded = list(coeffs) + [0] * (EXT_DEGREE - len(coeffs))
    return tuple(c % KOALABEAR_P for c in padded)


def _reduce_high(a: List[int]) -> ExtElement:
    """Reduce coefficients of degree >= EXT_DEGREE using x^3^ = -x - 6."""
    a = list(a)
    for i in range(len(a) - 1, EXT_DEGREE - 1, -1):
        c = a[i] % KOALABEAR_P
        if c:
            a[i] = 0
            j = i - EXT_DEGREE
            a[j] = (a[j] + c * MODULUS_CONSTANT) % KOALABEAR_P
            a[j + 1] = (a[j + 1] + c * MODULUS_X11_MINUS_X_COEFF) % KOALABEAR_P
    while len(a) > EXT_DEGREE:
        a.pop()
    return tuple(c % KOALABEAR_P for c in a)


def ext_add(a: ExtElement, b: ExtElement) -> ExtElement:
    return tuple((x + y) % KOALABEAR_P for x, y in zip(a, b))


def ext_neg(a: ExtElement) -> ExtElement:
    return tuple((-x) % KOALABEAR_P for x in a)


def ext_sub(a: ExtElement, b: ExtElement) -> ExtElement:
    return ext_add(a, ext_neg(b))


def ext_mul(a: ExtElement, b: ExtElement) -> ExtElement:
    out = [0] * (2 * EXT_DEGREE - 1)
    for i, xa in enumerate(a):
        if xa == 0:
            continue
        for j, xb in enumerate(b):
            if xb == 0:
                continue
            out[i + j] = (out[i + j] + xa * xb) % KOALABEAR_P
    return _reduce_high(out)


def ext_scaler(scalar: int, a: ExtElement) -> ExtElement:
    s = scalar % KOALABEAR_P
    return tuple((s * x) % KOALABEAR_P for x in a)


EXT_ZERO: ExtElement = ext(0)
EXT_ONE: ExtElement = ext(1)


def ext_is_zero(a: ExtElement) -> bool:
    return all(x == 0 for x in a)


def ext_eq(a: ExtElement, b: ExtElement) -> bool:
    return tuple(x % KOALABEAR_P for x in a) == tuple(x % KOALABEAR_P for x in b)


# ---------------------------------------------------------------------------
# The two-dimensional operator and the characteristic-equation binding.
# ---------------------------------------------------------------------------

# M is [[a, b], [c, d]] over the extension field.
Mat2 = Tuple[ExtElement, ExtElement, ExtElement, ExtElement]


def trace(M: Mat2) -> ExtElement:
    a, _b, _c, d = M
    return ext_add(a, d)


def determinant(M: Mat2) -> ExtElement:
    a, b, c, d = M
    return ext_sub(ext_mul(a, d), ext_mul(b, c))


def characteristic_equation_residual(M: Mat2, lam: ExtElement) -> ExtElement:
    """lambda^2 - tr(M)*lambda + det(M), computed exactly in the field.

    Zero IF AND ONLY IF lambda is in the spectrum of M (for 2x2 over a
    commutative field, the characteristic equation captures the whole
    spectrum: both eigenvalues, with multiplicity).
    """
    lam2 = ext_mul(lam, lam)
    tr_lam = ext_mul(trace(M), lam)
    return ext_sub(ext_add(lam2, determinant(M)), tr_lam)


def binds_lambda(M: Mat2, lam: ExtElement) -> bool:
    """True iff lambda satisfies the characteristic equation of M exactly.

    This is the algebraic spectrum binding: no tolerance, no approximation —
    a field equality. A lambda that fails this check is NOT in the spectrum
    and must be rejected by any sound acceptance predicate.
    """
    return ext_is_zero(characteristic_equation_residual(M, lam))


def companion_matrix(tr: ExtElement, det: ExtElement) -> Mat2:
    """The companion matrix of x^2 - tr*x + det.

    M = [[0, -det], [1, tr]] has exactly that characteristic polynomial,
    so its spectrum is precisely the roots of the polynomial. Used to
    construct matrices with KNOWN spectra for differential testing.
    """
    return (EXT_ZERO, ext_neg(det), EXT_ONE, tr)


# ---------------------------------------------------------------------------
# Report: what this demonstrates and what remains open.
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class LambdaBindingReport:
    algebraic_binding_demonstrated: bool
    statement_wire: str
    statement_wire_status: str
    remaining_obligation: str

    def summary(self) -> str:
        return (
            "lambda-spectrum binding (Section 3)\n"
            f"  algebraic binding demonstrated: "
            f"{self.algebraic_binding_demonstrated}\n"
            f"  statement wire: {self.statement_wire} "
            f"[{self.statement_wire_status}]\n"
            f"  remaining obligation: {self.remaining_obligation}"
        )


def build_report() -> LambdaBindingReport:
    return LambdaBindingReport(
        algebraic_binding_demonstrated=True,
        statement_wire="s3.eigenvalue_lambda",
        statement_wire_status="UNBOUND",
        remaining_obligation=(
            "enforce the characteristic-equation constraint as an R1CS row "
            "over the extension field inside the complete statement; the "
            "Python check here is evidence, not enforcement"
        ),
    )


if __name__ == "__main__":
    # Demo: a companion matrix with known spectrum.
    l1 = ext_from_coeffs([3, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0])
    l2 = ext_from_coeffs([5, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0])
    tr = ext_add(l1, l2)
    det = ext_mul(l1, l2)
    M = companion_matrix(tr, det)
    print(build_report().summary())
    print(f"  binds(l1) = {binds_lambda(M, l1)}")
    print(f"  binds(l2) = {binds_lambda(M, l2)}")
    print(f"  binds(l1+1) = {binds_lambda(M, ext_add(l1, EXT_ONE))}")
