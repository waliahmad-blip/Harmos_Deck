"""Independent arithmetic and binding tests for the I300 power-sum slice."""

from dataclasses import replace
from fractions import Fraction
from pathlib import Path
from runpy import run_path

import pytest

from harmos.lib.kun import r1cs

M = run_path(str(Path(__file__).resolve().parents[1] / "dev/kun/k6_i300_power_sums.py"))
Statement = M["PowerSumStatement"]
P = M["P"]
N = M["DEGREE"]


def independent_power_sums(real, imag):
    """Compute real-coordinate traces using independent pair arithmetic."""
    dimension = len(real)
    matrix = [
        [(real[i][j], imag[i][j]) for j in range(dimension)]
        for i in range(dimension)
    ]
    current = matrix
    traces = []
    for power in range(1, dimension + 1):
        traces.append(sum(current[i][i][0] for i in range(dimension)) % P)
        if power == dimension:
            break
        next_matrix = []
        for i in range(dimension):
            row = []
            for j in range(dimension):
                real_sum = 0
                imag_sum = 0
                for k in range(dimension):
                    a, b = current[i][k]
                    c, d = matrix[k][j]
                    real_sum += a * c - b * d
                    imag_sum += a * d + b * c
                row.append((real_sum % P, imag_sum % P))
            next_matrix.append(row)
        current = next_matrix
    return tuple(traces)


def example(dimension):
    real = tuple(
        tuple((i * dimension + j + 1) % P for j in range(dimension))
        for i in range(dimension)
    )
    imag = tuple(
        tuple((P - 1 - i - 2 * j) % P for j in range(dimension))
        for i in range(dimension)
    )
    return Statement(real, imag, independent_power_sums(real, imag))


def nonzero_challenge():
    return (0, 1) + (0,) * (N - 2)


@pytest.mark.parametrize("dimension", [1, 2, 3])
def test_independent_matrix_calculation_and_honest_witness(dimension, monkeypatch):
    statement = example(dimension)
    witness = M["honest_witness"](statement)
    residuals = M["_residuals"](statement, witness)
    assert residuals
    assert all(value == 0 for value in residuals)
    monkeypatch.setitem(M["_ALGEBRAIC"], "sample_challenge", nonzero_challenge)
    assert M["verify"](statement, witness)


def test_added_trace_row_rejects_the_existing_first_wire_counterexample(monkeypatch):
    statement = example(2)
    witness = M["honest_witness"](statement)
    system, _, indices, _ = M["_compile"](statement, 2)
    changed = list(witness)
    changed[indices[0]] = (changed[indices[0]] + 1) % P
    false_claim = replace(
        statement,
        power_sums=((statement.power_sums[0] + 1) % P, statement.power_sums[1]),
    )
    residuals = M["_residuals"](false_claim, tuple(changed))
    assert residuals is not None
    assert residuals[-1] == P - 1
    violated = [str(getattr(c, "label", getattr(c, "name", "")))
                for c, v in zip(system.constraints, residuals) if v != 0]
    assert any("pow_1_trace" in lbl for lbl in violated), (
        f"counterexample must violate a pow_1_trace row; violated={violated}")
    assert system.constraints[-1].label == "i300_pow_1_trace"
    monkeypatch.setitem(M["_ALGEBRAIC"], "sample_challenge", nonzero_challenge)
    assert not M["verify"](false_claim, tuple(changed))


def test_claimed_later_power_sum_is_bound(monkeypatch):
    statement = example(2)
    witness = M["honest_witness"](statement)
    _, _, indices, _ = M["_compile"](statement, 2)
    changed = list(witness)
    changed[indices[1]] = (changed[indices[1]] + 1) % P
    false_claim = replace(
        statement,
        power_sums=(statement.power_sums[0], (statement.power_sums[1] + 1) % P),
    )
    residuals = M["_residuals"](false_claim, tuple(changed))
    assert residuals is not None
    assert any(residuals)
    monkeypatch.setitem(M["_ALGEBRAIC"], "sample_challenge", nonzero_challenge)
    assert not M["verify"](false_claim, tuple(changed))


def test_invalid_or_unbound_inputs_reject_before_sampling(monkeypatch):
    statement = example(2)
    witness = M["honest_witness"](statement)

    def forbidden():
        pytest.fail("invalid input reached the verifier draw")

    monkeypatch.setitem(M["_ALGEBRAIC"], "sample_challenge", forbidden)
    changed_real = ((0, statement.real[0][1]), statement.real[1])
    cases = (
        (replace(statement, profile_id="KUN-REF"), witness),
        (replace(statement, profile_id="KUN-Q300-EXP"), witness),
        (replace(statement, relation_id="other-relation"), witness),
        (replace(statement, real=changed_real), witness),
        (replace(statement, imag=((P, 0), (0, 0))), witness),
        (replace(statement, power_sums=(True, 0)), witness),
        (replace(statement, power_sums=(0,)), witness),
        (example(4), witness),
        (statement, (0,) + witness[1:]),
        (statement, witness[:-1]),
        (statement, list(witness)),
    )
    for claim, candidate in cases:
        assert not M["verify"](claim, candidate)


def test_false_claim_cannot_generate_an_honest_witness():
    statement = example(2)
    false_claim = replace(
        statement,
        power_sums=((statement.power_sums[0] + 1) % P, statement.power_sums[1]),
    )
    with pytest.raises(ValueError, match="claimed power sums"):
        M["honest_witness"](false_claim)


def test_sampler_exhaustion_rejects(monkeypatch):
    statement = example(1)
    witness = M["honest_witness"](statement)

    def unavailable():
        raise RuntimeError("sampling exhausted")

    monkeypatch.setitem(M["_ALGEBRAIC"], "sample_challenge", unavailable)
    assert not M["verify"](statement, witness)


@pytest.mark.parametrize("dimension", [1, 2, 3])
def test_root_bound_uses_actual_constraint_count(dimension):
    statement = example(dimension)
    system, _, _, _ = M["_compile"](statement, dimension)
    bound = M["single_check_error_bound"](dimension)
    assert bound == Fraction(system.num_constraints() - 1, P**N)
    assert bound < Fraction(1, 1 << 300)


def test_bound_rejects_unsupported_dimensions():
    for dimension in (0, 4, True, 1.0):
        with pytest.raises(ValueError, match="dimension"):
            M["single_check_error_bound"](dimension)
