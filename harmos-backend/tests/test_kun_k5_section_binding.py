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


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Newton verification accepts changed supplied power sums",
)
def test_newton_must_bind_supplied_power_sums():
    power_sums, coefficients, assignment = _newton_example()
    changed = [2.0, power_sums[1]]
    assert not newton.verify_witness(changed, coefficients, assignment)


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Newton verification accepts changed supplied coefficients",
)
def test_newton_must_bind_supplied_coefficients():
    power_sums, coefficients, assignment = _newton_example()
    changed = [7.0, 8.0]
    assert not newton.verify_witness(power_sums, changed, assignment)
