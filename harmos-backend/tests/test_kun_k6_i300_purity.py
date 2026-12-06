"""Tests of the bounded Section 2 relation, not the full KUN protocol."""

from dataclasses import replace
from fractions import Fraction
from pathlib import Path
from runpy import run_path

import pytest

from harmos.lib.kun.r1cs import LinearCombination

M = run_path(str(Path(__file__).resolve().parents[1] / "dev/kun/k6_i300_purity.py"))
Statement = M["PurityStatement"]
P = M["P"]
N = M["DEGREE"]


def example(dimension):
    real = tuple(
        tuple(P - 1 - i - j for j in range(dimension))
        for i in range(dimension)
    )
    imag = tuple(
        tuple(i * dimension + j + 1 for j in range(dimension))
        for i in range(dimension)
    )
    total = sum(
        value * value for matrix in (real, imag) for row in matrix for value in row
    ) % P
    return Statement(real, imag, total)


def basis(index):
    return tuple(int(i == index) for i in range(N))


@pytest.mark.parametrize("dimension", [1, 2, 8])
def test_true_claim_and_challenge_after_residual_evaluation(dimension, monkeypatch):
    statement = example(dimension)
    witness = M["honest_witness"](statement)
    row_count = 2 * dimension**2 + 1
    assert witness[0] == 1
    assert witness[-1] == statement.output
    assert M["_residuals"](statement, witness) == (0,) * row_count

    events = []
    original_eval = LinearCombination.eval

    def record_eval(self, fixed_witness):
        assert fixed_witness == witness
        events.append("eval")
        return original_eval(self, fixed_witness)

    def draw():
        events.append("draw")
        return basis(1)

    monkeypatch.setattr(LinearCombination, "eval", record_eval)
    monkeypatch.setitem(M["_ALGEBRAIC"], "sample_challenge", draw)
    assert M["verify"](statement, witness)
    assert events == ["eval"] * (3 * row_count) + ["draw"]


def test_false_claim_leaves_a_nonzero_sum_row(monkeypatch):
    statement = example(2)
    witness = M["honest_witness"](statement)
    false_claim = replace(statement, output=(statement.output + 1) % P)
    candidate = witness[:-1] + (false_claim.output,)
    with pytest.raises(ValueError, match="claimed output"):
        M["honest_witness"](false_claim)
    assert M["_residuals"](false_claim, candidate) == (0,) * 8 + (P - 1,)
    monkeypatch.setitem(M["_ALGEBRAIC"], "sample_challenge", lambda: basis(1))
    assert not M["verify"](false_claim, candidate)


def test_section2_evaluation_does_not_project_to_base_field(monkeypatch):
    statement = Statement(((2,),), ((3,),), 13)
    witness = M["honest_witness"](statement)
    candidate = witness[:3] + (5, 8) + witness[5:]
    assert M["_residuals"](statement, candidate) == (P - 1, 1, 0)
    assert N == 11
    for index in range(1, N):
        challenge = basis(index)
        monkeypatch.setitem(M["_ALGEBRAIC"], "sample_challenge", lambda: challenge)
        assert not M["verify"](statement, candidate)


def test_unbound_or_malformed_inputs_reject_before_draw(monkeypatch):
    statement = example(1)
    witness = M["honest_witness"](statement)

    def forbidden():
        pytest.fail("invalid input reached the verifier draw")

    monkeypatch.setitem(M["_ALGEBRAIC"], "sample_challenge", forbidden)
    for claim, candidate in (
        (replace(statement, profile_id="KUN-REF"), witness),
        (replace(statement, profile_id="KUN-Q300-EXP"), witness),
        (replace(statement, relation_id="other-relation"), witness),
        (replace(statement, real=((0,),)), witness),
        (replace(statement, imag=((0,),)), witness),
        (replace(statement, imag=((1, 2),)), witness),
        (replace(statement, real=((P,),)), witness),
        (replace(statement, output=True), witness),
        (example(9), witness),
        (statement, (0,) + witness[1:]),
        (statement, witness[:-1] + ((witness[-1] + 1) % P,)),
        (statement, witness[:-1]),
        (statement, witness + (0,)),
        (statement, witness[:3] + (P,) + witness[4:]),
        (statement, list(witness)),
    ):
        assert not M["verify"](claim, candidate)


def test_sampler_exhaustion_rejects(monkeypatch):
    statement = example(1)
    witness = M["honest_witness"](statement)

    def unavailable():
        raise RuntimeError("sampling exhausted")

    monkeypatch.setitem(M["_ALGEBRAIC"], "sample_challenge", unavailable)
    assert not M["verify"](statement, witness)


def test_exact_single_relation_bound():
    bound = M["single_check_error_bound"]
    assert M["MAX_DIMENSION"] == 8
    assert bound(1) == Fraction(2, P**N)
    assert bound(8) == Fraction(128, P**11)
    assert bound(8) < Fraction(1, 1 << 300)
    for dimension in (0, 9, True, 1.0):
        with pytest.raises(ValueError, match="dimension"):
            bound(dimension)
