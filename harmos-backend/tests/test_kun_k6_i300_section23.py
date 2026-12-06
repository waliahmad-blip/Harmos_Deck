"""Independent checks of the restricted Section 2-to-3 I300 relation."""

from dataclasses import replace
from fractions import Fraction
from itertools import combinations, permutations
from pathlib import Path
from runpy import run_path

import pytest

M = run_path(str(Path(__file__).resolve().parents[1] / "dev/kun/k6_i300_section23.py"))
Statement = M["Section23Statement"]
P = M["P"]
N = M["DEGREE"]


def matrix_multiply(left, right):
    dimension = len(left)
    return tuple(
        tuple(
            sum(left[i][k] * right[k][j] for k in range(dimension)) % P
            for j in range(dimension)
        )
        for i in range(dimension)
    )


def independent_power_sums(matrix):
    dimension = len(matrix)
    current = matrix
    values = []
    for k in range(1, dimension + 1):
        values.append(sum(current[i][i] for i in range(dimension)) % P)
        if k < dimension:
            current = matrix_multiply(current, matrix)
    return tuple(values)


def determinant(matrix):
    dimension = len(matrix)
    total = 0
    for ordering in permutations(range(dimension)):
        inversions = sum(
            ordering[i] > ordering[j]
            for i in range(dimension)
            for j in range(i + 1, dimension)
        )
        product = 1
        for row, column in enumerate(ordering):
            product *= matrix[row][column]
        total += (-1 if inversions % 2 else 1) * product
    return total % P


def independent_elementary(matrix):
    dimension = len(matrix)
    result = []
    for size in range(1, dimension + 1):
        total = 0
        for indices in combinations(range(dimension), size):
            minor = tuple(
                tuple(matrix[i][j] for j in indices) for i in indices
            )
            total += determinant(minor)
        result.append(total % P)
    return tuple(result)


def example(dimension):
    matrix = tuple(
        tuple((i * dimension + j + 1 + 2 * i * j) % P for j in range(dimension))
        for i in range(dimension)
    )
    return Statement(
        matrix,
        independent_power_sums(matrix),
        independent_elementary(matrix),
    )


def nonzero_challenge():
    return (0, 1) + (0,) * (N - 2)


@pytest.mark.parametrize("dimension", [1, 2, 3])
def test_composed_relation_against_independent_matrix_and_minor_calculations(
    dimension, monkeypatch
):
    statement = example(dimension)
    witness = M["honest_witness"](statement)
    residuals = M["_residuals"](statement, witness)
    assert residuals is not None
    assert all(value == 0 for value in residuals)

    events = []
    original = M["_POWER"]["_residuals"]

    def record_power_residuals(power_statement, candidate):
        result = original(power_statement, candidate)
        events.append("power-residuals")
        return result

    def draw():
        events.append("draw")
        return nonzero_challenge()

    monkeypatch.setitem(M["_POWER"], "_residuals", record_power_residuals)
    monkeypatch.setitem(M["_POWER"]["_ALGEBRAIC"], "sample_challenge", draw)
    assert M["verify"](statement, witness)
    assert events == ["power-residuals", "draw"]


def test_projected_pair_valued_traces_are_not_general_scalar_newton_inputs():
    power = M["_POWER"]
    real = ((0, 0), (0, 0))
    imag = ((1, 0), (0, 0))
    statement = power["PowerSumStatement"](real, imag, (0, P - 1))
    witness = power["honest_witness"](statement)
    residuals = power["_residuals"](statement, witness)
    assert residuals is not None
    assert all(value == 0 for value in residuals)

    scalar_e2 = ((0 - (P - 1)) * pow(2, -1, P)) % P
    real_determinant = 0
    assert scalar_e2 != real_determinant


def test_changed_elementary_coefficient_is_rejected(monkeypatch):
    statement = example(2)
    witness = M["honest_witness"](statement)
    changed = replace(
        statement,
        elementary=(statement.elementary[0], (statement.elementary[1] + 1) % P),
    )
    residuals = M["_residuals"](changed, witness)
    assert residuals is not None
    assert residuals[-1] == 2
    assert all(value == 0 for value in residuals[:-1])
    monkeypatch.setitem(M["_POWER"]["_ALGEBRAIC"], "sample_challenge", nonzero_challenge)
    assert not M["verify"](changed, witness)
    with pytest.raises(ValueError, match="Newton identities"):
        M["honest_witness"](changed)


def test_malformed_or_unbound_inputs_reject_before_challenge(monkeypatch):
    statement = example(2)
    witness = M["honest_witness"](statement)

    def forbidden():
        pytest.fail("invalid or unbound input reached the verifier draw")

    monkeypatch.setitem(M["_POWER"]["_ALGEBRAIC"], "sample_challenge", forbidden)
    changed_matrix = (
        ((statement.matrix[0][0] + 1) % P, statement.matrix[0][1]),
        statement.matrix[1],
    )
    cases = (
        (replace(statement, profile_id="KUN-REF"), witness),
        (replace(statement, profile_id="KUN-Q300-EXP"), witness),
        (replace(statement, relation_id="other-relation"), witness),
        (replace(statement, matrix=changed_matrix), witness),
        (replace(statement, power_sums=((statement.power_sums[0] + 1) % P,
                                        statement.power_sums[1])), witness),
        (replace(statement, elementary=(True, 0)), witness),
        (replace(statement, elementary=(0,)), witness),
        (example(4), witness),
        (statement, (0,) + witness[1:]),
        (statement, witness[:-1]),
        (statement, list(witness)),
    )
    for claim, candidate in cases:
        assert not M["verify"](claim, candidate)


def test_sampler_exhaustion_rejects(monkeypatch):
    statement = example(1)
    witness = M["honest_witness"](statement)

    def unavailable():
        raise RuntimeError("sampling exhausted")

    monkeypatch.setitem(M["_POWER"]["_ALGEBRAIC"], "sample_challenge", unavailable)
    assert not M["verify"](statement, witness)


@pytest.mark.parametrize("dimension", [1, 2, 3])
def test_root_bound_uses_both_sections_actual_row_count(dimension):
    statement = example(dimension)
    power_statement = M["_power_statement"](statement)
    system, _, _, _ = M["_POWER"]["_compile"](power_statement, dimension)
    expected = Fraction(system.num_constraints() + dimension - 1, P**N)
    assert M["single_check_error_bound"](dimension) == expected
    assert expected < Fraction(1, 1 << 300)


def test_bound_rejects_unsupported_dimensions():
    for dimension in (0, 4, True, 1.0):
        with pytest.raises(ValueError, match="dimension"):
            M["single_check_error_bound"](dimension)
