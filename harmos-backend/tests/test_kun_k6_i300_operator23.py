"""Operator-provenance tests for the restricted I300 reference experiment."""

from dataclasses import replace
from fractions import Fraction
from pathlib import Path
from runpy import run_path

import pytest

M = run_path(str(Path(__file__).resolve().parents[1] / "dev/kun/k6_i300_operator23.py"))
Parameters = M["OperatorParameters"]
Statement = M["Operator23Statement"]
P = M["P"]
N = M["DEGREE"]


def example():
    params = Parameters(
        laplacian_coeff=3,
        w0=2,
        w1=5,
        m_sites=1,
        kick=13,
        g1=0,
        g2=0,
        g3=0,
        s1=0,
        s2=0,
        s3=0,
        a1=0,
        a2=0,
        free_entries=((0, 1, 7), (1, 0, 11)),
    )
    # Independent two-dimensional arithmetic:
    # Laplacian: diagonal 6, off-diagonal -6.
    # Projector: diagonal 2 and 5.
    # Free entries: off-diagonal 7 and 11.
    # Kick and the weight's kick contribution: 13 + 150.
    operator = ((8, 164), (168, 11))
    rho = ((1, 2), (3, 4))
    # trace(rho) = 5, trace(rho^2) = 29, determinant(rho) = -2.
    return Statement(1, params, operator, rho, (5, 29), (5, P - 2))


def nonzero_challenge():
    return (0, 1) + (0,) * (N - 2)


def test_actual_operator_matches_independent_two_dimensional_calculation(monkeypatch):
    statement = example()
    params = M["_parameters"](statement.params)
    assert params is not None
    assert M["_assembled_matrix"](statement.n, params) == statement.operator

    witness = M["honest_witness"](statement)
    residuals = M["_residuals"](statement, witness)
    assert residuals is not None
    assert all(value == 0 for value in residuals)
    monkeypatch.setitem(
        M["_SECTION23"]["_POWER"]["_ALGEBRAIC"],
        "sample_challenge",
        nonzero_challenge,
    )
    assert M["verify"](statement, witness)


def test_bad_operator_or_unbound_public_values_reject_before_sampling(monkeypatch):
    statement = example()
    witness = M["honest_witness"](statement)

    def forbidden():
        pytest.fail("invalid or unbound input reached the verifier draw")

    monkeypatch.setitem(
        M["_SECTION23"]["_POWER"]["_ALGEBRAIC"],
        "sample_challenge",
        forbidden,
    )
    cases = (
        (replace(statement, profile_id="KUN-REF"), witness),
        (replace(statement, profile_id="KUN-Q300-EXP"), witness),
        (replace(statement, relation_id="other-relation"), witness),
        (replace(statement, operator_id="other-operator"), witness),
        (replace(statement, n=True), witness),
        (replace(statement, n=2), witness),
        (replace(statement, operator=((9, 164), (168, 11))), witness),
        (replace(statement, rho=((2, 2), (3, 4))), witness),
        (replace(statement, power_sums=(6, 29)), witness),
        (replace(statement, params=replace(statement.params, kick=14)), witness),
        (replace(statement, params=replace(statement.params, m_sites=2)), witness),
        (replace(statement, params=replace(statement.params, w0=True)), witness),
        (replace(statement, params=replace(
            statement.params, free_entries=((1, 0, 11), (0, 1, 7))
        )), witness),
        (replace(statement, params=replace(
            statement.params, free_entries=((0, 1, 7), (0, 1, 8))
        )), witness),
        (replace(statement, params=replace(
            statement.params, free_entries=((2, 0, 1),)
        )), witness),
        (replace(statement, params=replace(
            statement.params, free_entries=((0, 0, 0),)
        )), witness),
        (statement, witness[:-1]),
        (statement, list(witness)),
    )
    for claim, candidate in cases:
        assert not M["verify"](claim, candidate)


def test_changed_newton_coefficient_is_rejected(monkeypatch):
    statement = example()
    witness = M["honest_witness"](statement)
    changed = replace(
        statement,
        elementary=(statement.elementary[0], (statement.elementary[1] + 1) % P),
    )
    residuals = M["_residuals"](changed, witness)
    assert residuals is not None
    assert residuals[-1] == 2
    assert all(value == 0 for value in residuals[:-1])
    monkeypatch.setitem(
        M["_SECTION23"]["_POWER"]["_ALGEBRAIC"],
        "sample_challenge",
        nonzero_challenge,
    )
    assert not M["verify"](changed, witness)


def test_rho_is_not_claimed_to_be_an_operator_execution(monkeypatch):
    statement = example()
    independent_rho = replace(
        statement,
        rho=((1, 0), (0, 1)),
        power_sums=(2, 2),
        elementary=(2, 1),
    )
    first_witness = M["honest_witness"](statement)
    second_witness = M["honest_witness"](independent_rho)
    monkeypatch.setitem(
        M["_SECTION23"]["_POWER"]["_ALGEBRAIC"],
        "sample_challenge",
        nonzero_challenge,
    )
    assert statement.operator == independent_rho.operator
    assert statement.rho != independent_rho.rho
    assert M["verify"](statement, first_witness)
    assert M["verify"](independent_rho, second_witness)


def test_bad_operator_cannot_generate_honest_witness():
    statement = example()
    bad = replace(statement, operator=((0, 0), (0, 0)))
    with pytest.raises(ValueError, match="operator-provenance"):
        M["honest_witness"](bad)


def test_sampler_exhaustion_rejects(monkeypatch):
    statement = example()
    witness = M["honest_witness"](statement)

    def unavailable():
        raise RuntimeError("sampling exhausted")

    monkeypatch.setitem(
        M["_SECTION23"]["_POWER"]["_ALGEBRAIC"],
        "sample_challenge",
        unavailable,
    )
    assert not M["verify"](statement, witness)


def test_conditional_bound_is_the_existing_section23_bound():
    bound = M["single_check_error_bound"]()
    assert bound == M["_SECTION23"]["single_check_error_bound"](2)
    assert bound < Fraction(1, 1 << 300)
