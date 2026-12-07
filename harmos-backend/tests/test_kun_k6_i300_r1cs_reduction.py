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


@pytest.mark.parametrize("log_size", [0, 1, 2, 8, 24])
def test_isolated_roots_have_exact_requested_order(log_size):
    root = M["koalabear_subgroup_root"](log_size)
    order = 1 << log_size
    assert pow(root, order, P) == 1
    if log_size:
        assert pow(root, order // 2, P) != 1
    else:
        assert root == 1


def test_isolated_roots_are_nested_by_squaring():
    for log_size in range(24):
        larger = M["koalabear_subgroup_root"](log_size + 1)
        smaller = M["koalabear_subgroup_root"](log_size)
        assert larger * larger % P == smaller


def test_isolated_coset_squares_to_the_next_nested_coset():
    points = M["koalabear_coset_points"](4, 5)
    squared = {point * point % P for point in points}
    expected = set(M["koalabear_coset_points"](3, 25))
    assert squared == expected


def test_isolated_domain_is_bounded_distinct_and_disjoint_from_rows():
    statement = example()
    domain = M["candidate_evaluation_domain"](statement)
    points = domain["points"]
    size = 1 << domain["log_size"]
    inverse_offset = pow(domain["offset"], -1, P)

    assert len(points) == size
    assert len(set(points)) == size
    assert size > domain["identity_degree_bound"]
    assert set(points).isdisjoint(range(domain["row_count"]))
    assert all(0 < point < P for point in points)
    assert all(pow(point * inverse_offset % P, size, P) == 1 for point in points)
    assert domain == M["candidate_evaluation_domain"](statement)


def test_isolated_honest_identity_on_candidate_coset():
    statement = example()
    witness = M["_POWER"]["honest_witness"](statement)
    quotient = M["honest_quotient"](statement, witness)
    domain = M["candidate_evaluation_domain"](statement)
    values = M["evaluate_identity_on_points"](
        statement, witness, quotient, domain["points"]
    )
    assert len(values) == len(domain["points"])
    assert all(value == 0 for value in values)


def test_isolated_violated_row_is_detectable_on_candidate_coset():
    statement = example()
    witness = M["_POWER"]["honest_witness"](statement)
    _, _, indices, _ = M["_POWER"]["_compile"](statement, 2)
    changed = list(witness)
    changed[indices[0]] = (changed[indices[0]] + 1) % P
    changed = tuple(changed)
    false_claim = replace(
        statement,
        power_sums=((statement.power_sums[0] + 1) % P, statement.power_sums[1]),
    )
    residuals = M["_POWER"]["_residuals"](false_claim, changed)
    assert residuals is not None and any(residuals)

    domain = M["candidate_evaluation_domain"](false_claim)
    values = M["evaluate_identity_on_points"](
        false_claim, changed, (0,), domain["points"]
    )
    assert any(values)


@pytest.mark.parametrize("value", [-1, 25, True, 1.0])
def test_isolated_root_rejects_invalid_logarithms(value):
    with pytest.raises(ValueError, match="subgroup logarithm"):
        M["koalabear_subgroup_root"](value)


def test_isolated_domain_rejects_invalid_sizes_offsets_and_points():
    statement = example()
    witness = M["_POWER"]["honest_witness"](statement)
    quotient = M["honest_quotient"](statement, witness)

    for log_size, offset in ((0, 1), (13, 1), (1, 0), (1, P), (True, 1)):
        with pytest.raises(ValueError):
            M["koalabear_coset_points"](log_size, offset)
    for points in ((), (1, 1), (P,), (True,)):
        with pytest.raises(ValueError, match="points"):
            M["evaluate_identity_on_points"](statement, witness, quotient, points)
    for attempts in (0, 4097, True):
        with pytest.raises(ValueError, match="search limit"):
            M["candidate_evaluation_domain"](statement, attempts)


def _fold_test_embed(value):
    return (value % P,) + (0,) * (N - 1)


def _fold_test_base_evaluate(coefficients, point):
    value = 0
    for coefficient in reversed(coefficients):
        value = (value * point + coefficient) % P
    return value


@pytest.mark.parametrize("coefficient_index", range(N))
def test_scratch_fold_consumes_every_challenge_coefficient(coefficient_index):
    coefficients = (3, 2, 1, 4)
    points = M["koalabear_coset_points"](3, 5)
    values = tuple(
        _fold_test_embed(_fold_test_base_evaluate(coefficients, point))
        for point in points
    )
    alpha = tuple(int(index == coefficient_index) for index in range(N))
    next_points, next_values = M["fold_coset_layer"](points, values, alpha)

    for point, value in zip(next_points, next_values):
        even = (3 + point) % P
        odd = (2 + 4 * point) % P
        expected = tuple(
            ((even if index == 0 else 0) + (odd if index == coefficient_index else 0)) % P
            for index in range(N)
        )
        assert value == expected


def test_scratch_fold_matches_actual_section2_quotient_even_odd_split():
    statement = example()
    witness = M["_POWER"]["honest_witness"](statement)
    quotient = M["honest_quotient"](statement, witness)
    domain = M["candidate_evaluation_domain"](statement)
    points = domain["points"]
    values = tuple(
        _fold_test_embed(_fold_test_base_evaluate(quotient, point))
        for point in points
    )
    alpha = tuple(range(N))
    next_points, next_values = M["fold_coset_layer"](points, values, alpha)

    for point, value in zip(next_points, next_values):
        even = _fold_test_base_evaluate(quotient[::2], point)
        odd = _fold_test_base_evaluate(quotient[1::2], point)
        expected = tuple(
            ((even if index == 0 else 0) + alpha[index] * odd) % P
            for index in range(N)
        )
        assert value == expected


def test_scratch_two_rounds_preserve_extension_valued_inputs():
    coefficients = (3, 2, 1, 4)
    points = M["koalabear_coset_points"](3, 5)
    values = tuple(
        _fold_test_embed(_fold_test_base_evaluate(coefficients, point))
        for point in points
    )
    alpha_one = (0, 1) + (0,) * (N - 2)
    alpha_two = (0, 0, 1) + (0,) * (N - 3)
    points_one, values_one = M["fold_coset_layer"](points, values, alpha_one)
    points_two, values_two = M["fold_coset_layer"](points_one, values_one, alpha_two)

    expected = (3, 2, 1, 4) + (0,) * (N - 4)
    assert len(points_two) == 2
    assert all(value == expected for value in values_two)


def test_scratch_fold_rejects_malformed_inputs():
    points = M["koalabear_coset_points"](3, 5)
    values = tuple(_fold_test_embed(index) for index in range(len(points)))
    alpha = (1,) + (0,) * (N - 1)

    bad_points = (
        (),
        points[:3],
        (0,) + points[1:],
        (points[1], points[0]) + points[2:],
    )
    for candidate in bad_points:
        with pytest.raises(ValueError):
            M["fold_coset_layer"](candidate, values, alpha)

    bad_values = (
        (),
        values[:-1],
        list(values),
        ((P,) + (0,) * (N - 1),) + values[1:],
    )
    for candidate in bad_values:
        with pytest.raises(ValueError):
            M["fold_coset_layer"](points, candidate, alpha)

    bad_challenges = (
        (),
        (0,) * (N - 1),
        (P,) + (0,) * (N - 1),
        (True,) + (0,) * (N - 1),
    )
    for candidate in bad_challenges:
        with pytest.raises(ValueError):
            M["fold_coset_layer"](points, values, candidate)
