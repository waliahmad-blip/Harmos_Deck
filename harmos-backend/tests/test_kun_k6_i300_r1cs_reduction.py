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
