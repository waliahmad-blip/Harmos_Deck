"""Tests for the bounded Section 2 R1CS quotient experiment."""

from dataclasses import replace
from pathlib import Path
from runpy import run_path

import pytest

M = run_path(str(Path(__file__).resolve().parents[1] / "dev/kun/k6_i300_r1cs_reduction.py"))
PowerSumStatement = M["_POWER"]["PowerSumStatement"]
P = M["P"]
N = M["DEGREE"]


def example():
    return PowerSumStatement(
        ((1, 2), (3, 4)),
        ((0, 0), (0, 0)),
        (5, 29),
    )


def base_evaluate(coefficients, point):
    value = 0
    for coefficient in reversed(coefficients):
        value = (value * point + coefficient) % P
    return value


def extension_basis():
    return (0, 1) + (0,) * (N - 2)


def test_interpolation_matches_every_actual_section2_row():
    statement = example()
    witness = M["_POWER"]["honest_witness"](statement)
    system, _, _, _ = M["_POWER"]["_compile"](statement, 2)
    a, b, c, vanishing = M["constraint_polynomials"](statement, witness)

    for point, row in enumerate(system.constraints):
        assert base_evaluate(a, point) == row.a.eval(witness)
        assert base_evaluate(b, point) == row.b.eval(witness)
        assert base_evaluate(c, point) == row.c.eval(witness)
        assert base_evaluate(vanishing, point) == 0


def test_honest_quotient_has_zero_remainder_and_verifies(monkeypatch):
    statement = example()
    witness = M["_POWER"]["honest_witness"](statement)
    quotient = M["honest_quotient"](statement, witness)
    a, b, c, vanishing = M["constraint_polynomials"](statement, witness)
    numerator = M["_add"](M["_multiply"](a, b), M["_negative"](c))
    checked_quotient, remainder = M["_divide_monic"](numerator, vanishing)
    assert quotient == checked_quotient
    assert remainder == (0,)

    draws = []

    def draw():
        draws.append(True)
        return extension_basis()

    monkeypatch.setitem(M["_ALGEBRAIC"], "sample_challenge", draw)
    assert M["verify"](statement, witness, quotient)
    assert draws == [True]


def test_bad_first_power_sum_fails_at_a_violated_domain_row(monkeypatch):
    statement = example()
    witness = M["_POWER"]["honest_witness"](statement)
    _, _, indices, _ = M["_POWER"]["_compile"](statement, 2)

    changed_witness = list(witness)
    changed_witness[indices[0]] = (changed_witness[indices[0]] + 1) % P
    changed_statement = replace(
        statement,
        power_sums=((statement.power_sums[0] + 1) % P, statement.power_sums[1]),
    )
    changed_witness = tuple(changed_witness)
    residuals = M["_POWER"]["_residuals"](changed_statement, changed_witness)
    assert residuals is not None
    violated = next(index for index, value in enumerate(residuals) if value != 0)

    with pytest.raises(ValueError, match="does not satisfy"):
        M["honest_quotient"](changed_statement, changed_witness)

    point = (violated,) + (0,) * (N - 1)
    monkeypatch.setitem(M["_ALGEBRAIC"], "sample_challenge", lambda: point)
    assert not M["verify"](changed_statement, changed_witness, (0,))


def test_changed_quotient_fails_at_an_extension_point(monkeypatch):
    statement = example()
    witness = M["_POWER"]["honest_witness"](statement)
    quotient = M["honest_quotient"](statement, witness)
    changed = ((quotient[0] + 1) % P,) + quotient[1:]

    monkeypatch.setitem(M["_ALGEBRAIC"], "sample_challenge", extension_basis)
    assert not M["verify"](statement, witness, changed)


def test_invalid_quotients_reject_before_sampling(monkeypatch):
    statement = example()
    witness = M["_POWER"]["honest_witness"](statement)
    system, _, _, _ = M["_POWER"]["_compile"](statement, 2)

    def forbidden():
        pytest.fail("invalid quotient reached the verifier challenge")

    monkeypatch.setitem(M["_ALGEBRAIC"], "sample_challenge", forbidden)
    for quotient in (
        (),
        (P,),
        (True,),
        (0, 0),
        (1,) * system.num_constraints(),
    ):
        assert not M["verify"](statement, witness, quotient)


def test_unsupported_dimension_rejects_before_sampling(monkeypatch):
    real = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    imag = ((0, 0, 0), (0, 0, 0), (0, 0, 0))
    statement = PowerSumStatement(real, imag, (3, 3, 3))
    witness = M["_POWER"]["honest_witness"](statement)

    def forbidden():
        pytest.fail("unsupported dimension reached the verifier challenge")

    monkeypatch.setitem(M["_ALGEBRAIC"], "sample_challenge", forbidden)
    assert not M["verify"](statement, witness, (0,))


def test_sampler_exhaustion_rejects(monkeypatch):
    statement = example()
    witness = M["_POWER"]["honest_witness"](statement)
    quotient = M["honest_quotient"](statement, witness)

    def unavailable():
        raise RuntimeError("sampling exhausted")

    monkeypatch.setitem(M["_ALGEBRAIC"], "sample_challenge", unavailable)
    assert not M["verify"](statement, witness, quotient)

def _independent_poly_multiply(left, right):
    result = [0] * (len(left) + len(right) - 1)
    for i, a in enumerate(left):
        for j, b in enumerate(right):
            result[i + j] = (result[i + j] + a * b) % P
    return result


def _independent_poly_subtract(left, right):
    size = max(len(left), len(right))
    result = [
        (
            (left[i] if i < len(left) else 0)
            - (right[i] if i < len(right) else 0)
        ) % P
        for i in range(size)
    ]
    while len(result) > 1 and result[-1] == 0:
        result.pop()
    return result


def test_nonzero_identity_polynomial_matches_actual_violated_rows():
    statement = example()
    witness = M["_POWER"]["honest_witness"](statement)
    system, _, indices, _ = M["_POWER"]["_compile"](statement, 2)

    changed = list(witness)
    changed[indices[0]] = (changed[indices[0]] + 1) % P
    changed = tuple(changed)
    false_claim = replace(
        statement,
        power_sums=((statement.power_sums[0] + 1) % P, statement.power_sums[1]),
    )
    residuals = M["_POWER"]["_residuals"](false_claim, changed)
    assert residuals is not None
    assert any(residuals)

    a, b, c, vanishing = M["constraint_polynomials"](false_claim, changed)
    quotient = (3, 4)
    identity = _independent_poly_subtract(
        _independent_poly_subtract(_independent_poly_multiply(a, b), c),
        _independent_poly_multiply(vanishing, quotient),
    )
    assert identity != [0]
    assert len(identity) - 1 <= 2 * system.num_constraints() - 2
    for point, residual in enumerate(residuals):
        assert base_evaluate(identity, point) == residual


def test_conditional_bound_uses_actual_row_count():
    from fractions import Fraction

    statement = example()
    system, _, _, _ = M["_POWER"]["_compile"](statement, 2)
    bound = M["conditional_row_error_bound"](statement)
    assert bound == Fraction(2 * system.num_constraints() - 2, P**N)
    assert bound < Fraction(1, 1 << 300)

    one = PowerSumStatement(((2,),), ((0,),), (2,))
    assert M["conditional_row_error_bound"](one) == 0


def test_independent_small_field_root_bound_exhaustively():
    from itertools import product

    prime = 5
    # H = {0, 1}; A, B, C are the independently interpolated lines.
    # Q is a constant because the permitted degree is at most m - 2.
    for a0, a1, b0, b1, c0, c1 in product(range(prime), repeat=6):
        if (a0 * b0 - c0) % prime == 0 and (a1 * b1 - c1) % prime == 0:
            continue
        for q in range(prime):
            roots = 0
            for x in range(prime):
                a = (a0 + (a1 - a0) * x) % prime
                b = (b0 + (b1 - b0) * x) % prime
                c = (c0 + (c1 - c0) * x) % prime
                z = x * (x - 1) % prime
                if (a * b - c - z * q) % prime == 0:
                    roots += 1
            assert roots <= 2


def test_partial_ledger_cannot_claim_complete_soundness():
    ledger = run_path(
        str(Path(__file__).resolve().parents[1] / "dev/kun/k6_i300_ledger.py")
    )
    result = ledger["bounded_section2_reduction_ledger"]()
    bound = M["conditional_row_error_bound"](example())
    assert result["known_partial_bound"] == {
        "numerator": bound.numerator,
        "denominator": bound.denominator,
    }
    assert result["complete_union_bound"] is None
    assert result["numerical_target_met"] is None
    assert set(result["missing_bounds"]) == {
        "fri_proximity",
        "other_interactive_events",
    }
    assert not result["coverage_reference_supplied"]
    assert not result["metadata_ready_for_review"]
    assert not result["cryptographic_proof_established"]
