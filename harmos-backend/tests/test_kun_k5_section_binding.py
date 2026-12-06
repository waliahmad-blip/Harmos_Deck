"""Desired binding properties for the existing Section 2 and Newton helpers.

These strict expected failures record local counterexamples. They do not
claim that these helpers are reachable from a deployed verifier.
"""

import pytest

from harmos.lib.kun import r1cs
from harmos.lib.kun import section3_newton_r1cs as newton


def _satisfies(system, witness):
    prime = r1cs.KOALABEAR_P
    return all(
        (constraint.a.eval(witness) * constraint.b.eval(witness)) % prime
        == constraint.c.eval(witness)
        for constraint in system.constraints
    )


def _section2_example():
    system = r1cs.R1CS()
    builder = r1cs.WitnessBuilder()
    indices = r1cs.power_sums_constraints(
        system, builder, [[1, 2], [3, 4]], [[0, 0], [0, 0]], 2
    )
    if len(indices) != 2 or not _satisfies(system, builder.values):
        raise RuntimeError("Section 2 regression fixture is no longer valid")
    return system, list(builder.values), indices[0]


def _newton_example():
    power_sums = [1.0, 1.0]
    coefficients = [1.0, 0.0]
    assignment = newton.witness_assignment(power_sums, coefficients)
    if not newton.verify_witness(power_sums, coefficients, assignment):
        raise RuntimeError("Newton regression fixture is no longer valid")
    return power_sums, coefficients, assignment


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="The returned first power-sum wire is not constrained to the input trace",
)
def test_section2_first_power_sum_must_be_bound_to_input_trace():
    system, witness, first_index = _section2_example()
    witness[first_index] = (witness[first_index] + 1) % r1cs.KOALABEAR_P
    assert not _satisfies(system, witness)


def test_newton_must_bind_supplied_power_sums():
    power_sums, coefficients, assignment = _newton_example()
    changed = [2.0, power_sums[1]]
    assert not newton.verify_witness(changed, coefficients, assignment)


def test_newton_must_bind_supplied_coefficients():
    power_sums, coefficients, assignment = _newton_example()
    changed = [7.0, 8.0]
    assert not newton.verify_witness(power_sums, changed, assignment)


# Section 4 checks its assignment, but supplied public inputs must also
# be bound to that assignment. These are local-helper regression pins.


def _section4_example():
    from harmos.lib.kun import section4_eigenpair_r1cs as section4

    matrix = [[1 + 0j, 0j], [0j, 1 + 0j]]
    vectors = [[1 + 0j, 0j], [0j, 1 + 0j]]
    eigenvalues = [1.0, 1.0]
    tau_sq = 0.0
    assignment = section4.witness_assignment(matrix, vectors, eigenvalues, tau_sq)
    if not section4.verify_witness(matrix, vectors, eigenvalues, tau_sq, assignment):
        raise RuntimeError("Section 4 regression fixture is no longer valid")
    return section4, matrix, vectors, eigenvalues, tau_sq, assignment


@pytest.mark.parametrize(
    "changed",
    ("matrix", "vectors", "eigenvalues", "negative_tau_sq"),
)
def test_section4_must_bind_supplied_inputs(changed):
    section4, matrix, vectors, eigenvalues, tau_sq, assignment = _section4_example()

    if changed == "matrix":
        matrix = [[2 + 0j, 0j], [0j, 1 + 0j]]
    elif changed == "vectors":
        vectors = [[2 + 0j, 0j], [0j, 1 + 0j]]
    elif changed == "eigenvalues":
        eigenvalues = [2.0, 1.0]
    elif changed == "negative_tau_sq":
        tau_sq = -1.0
    else:
        raise RuntimeError("unknown Section 4 regression case")

    assert not section4.verify_witness(
        matrix, vectors, eigenvalues, tau_sq, assignment
    )


@pytest.mark.parametrize(
    "changed",
    (
        "matrix_within_tolerance",
        "threshold_within_tolerance",
        "missing_public_wire",
        "nonfinite_public_wire",
        "nonfinite_tolerance",
        "wrong_vector_shape",
    ),
)
def test_section4_exact_binding_and_invalid_inputs(changed):
    section4, matrix, vectors, eigenvalues, tau_sq, assignment = _section4_example()
    tol = 1e-9

    if changed == "matrix_within_tolerance":
        matrix[0][0] += 5e-10
    elif changed == "threshold_within_tolerance":
        tau_sq = 1e-12
    elif changed == "missing_public_wire":
        assignment = dict(assignment)
        del assignment["m_0_0_re"]
    elif changed == "nonfinite_public_wire":
        assignment = dict(assignment)
        assignment["lam_0"] = float("nan")
    elif changed == "nonfinite_tolerance":
        tol = float("nan")
    elif changed == "wrong_vector_shape":
        vectors = [[1 + 0j]]
    else:
        raise RuntimeError("unknown Section 4 boundary case")

    assert not section4.verify_witness(
        matrix, vectors, eigenvalues, tau_sq, assignment, tol
    )

@pytest.mark.parametrize(
    "changed",
    (
        "power_sum_within_tolerance",
        "coefficient_within_tolerance",
        "missing_power_sum",
        "missing_coefficient",
        "nonfinite_power_sum",
        "nonfinite_coefficient",
        "nonfinite_tolerance",
        "negative_tolerance",
        "wrong_coefficient_length",
    ),
)
def test_newton_exact_binding_and_invalid_inputs(changed):
    power_sums, coefficients, assignment = _newton_example()
    power_sums = list(power_sums)
    coefficients = list(coefficients)
    assignment = dict(assignment)
    tol = 1e-9

    if changed == "power_sum_within_tolerance":
        power_sums[0] += 5e-10
    elif changed == "coefficient_within_tolerance":
        coefficients[0] += 5e-10
    elif changed == "missing_power_sum":
        del assignment["p_1"]
    elif changed == "missing_coefficient":
        del assignment["e_1"]
    elif changed == "nonfinite_power_sum":
        assignment["p_1"] = float("nan")
    elif changed == "nonfinite_coefficient":
        coefficients[0] = float("inf")
    elif changed == "nonfinite_tolerance":
        tol = float("nan")
    elif changed == "negative_tolerance":
        tol = -1.0
    elif changed == "wrong_coefficient_length":
        coefficients.pop()
    else:
        raise RuntimeError("unknown Newton boundary case")

    assert not newton.verify_witness(power_sums, coefficients, assignment, tol)
