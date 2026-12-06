"""Nonrecursive Section 2 power-sum experiment for KUN-I300-EXP.

The two matrices represent coordinates in the formal algebra with i*i = -1
over KoalaBear. This experiment returns the real-coordinate traces of the
first d powers. It does not enforce Hermiticity, real-number semantics, the
remaining KUN sections, FRI, or zero knowledge.
"""

from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from runpy import run_path

from harmos.lib.kun import r1cs

_ALGEBRAIC = run_path(str(Path(__file__).with_name("k6_i300_algebraic.py")))
P = _ALGEBRAIC["P"]
DEGREE = _ALGEBRAIC["DEGREE"]
PROFILE_ID = "KUN-I300-EXP"
RELATION_ID = "kun-section2-power-sums-field-v1"
MAX_DIMENSION = 3
Matrix = tuple[tuple[int, ...], ...]


@dataclass(frozen=True, slots=True)
class PowerSumStatement:
    """Public matrix coordinates and claimed real-coordinate traces."""

    real: Matrix
    imag: Matrix
    power_sums: tuple[int, ...]
    profile_id: str = PROFILE_ID
    relation_id: str = RELATION_ID


def _canonical(value):
    return type(value) is int and 0 <= value < P


def _valid_dimension(dimension):
    return type(dimension) is int and 1 <= dimension <= MAX_DIMENSION


def _square_matrix(matrix, dimension):
    return (
        type(matrix) is tuple
        and len(matrix) == dimension
        and all(
            type(row) is tuple
            and len(row) == dimension
            and all(_canonical(value) for value in row)
            for row in matrix
        )
    )


def _dimension(statement):
    if (
        type(statement) is not PowerSumStatement
        or type(statement.profile_id) is not str
        or statement.profile_id != PROFILE_ID
        or type(statement.relation_id) is not str
        or statement.relation_id != RELATION_ID
        or type(statement.real) is not tuple
    ):
        return None
    dimension = len(statement.real)
    if (
        not _valid_dimension(dimension)
        or not _square_matrix(statement.real, dimension)
        or not _square_matrix(statement.imag, dimension)
        or type(statement.power_sums) is not tuple
        or len(statement.power_sums) != dimension
        or not all(_canonical(value) for value in statement.power_sums)
    ):
        return None
    return dimension


def _compile(statement, dimension):
    system = r1cs.R1CS()
    builder = r1cs.WitnessBuilder()
    indices = tuple(
        r1cs.power_sums_constraints(
            system, builder, statement.real, statement.imag, dimension
        )
    )
    prefix = (
        (1,)
        + tuple(value for row in statement.real for value in row)
        + tuple(value for row in statement.imag for value in row)
    )
    values = tuple(builder.values)
    if (
        len(indices) != dimension
        or len(set(indices)) != dimension
        or indices[0] != len(prefix)
        or values[:len(prefix)] != prefix
        or any(type(index) is not int or not 0 <= index < len(values) for index in indices)
    ):
        raise RuntimeError("Section 2 power-sum witness layout changed")

    # The existing builder does not constrain the first returned power sum.
    # Add that row only in this separate experiment; legacy behavior is intact.
    trace = r1cs.LinearCombination()
    for i in range(dimension):
        trace.add_term(1 + i * dimension + i, 1)
    system.add_constraint(
        trace,
        r1cs.LinearCombination.constant(0),
        r1cs.LinearCombination.constant(indices[0]),
        "i300_pow_1_trace",
    )
    return system, values, indices, prefix


def honest_witness(statement):
    """Build a full witness for a true, well-formed field statement."""
    dimension = _dimension(statement)
    if dimension is None:
        raise ValueError("invalid Section 2 power-sum statement")
    _, values, indices, _ = _compile(statement, dimension)
    if tuple(values[index] for index in indices) != statement.power_sums:
        raise ValueError("claimed power sums do not match the constructed witness")
    return values


def _residuals(statement, witness):
    dimension = _dimension(statement)
    if dimension is None or type(witness) is not tuple:
        return None
    system, built, indices, prefix = _compile(statement, dimension)
    if len(witness) != len(built) or not all(_canonical(value) for value in witness):
        return None
    if witness[:len(prefix)] != prefix:
        return None
    if tuple(witness[index] for index in indices) != statement.power_sums:
        return None
    return tuple(
        (row.a.eval(witness) * row.b.eval(witness) - row.c.eval(witness)) % P
        for row in system.constraints
    )


def verify(statement, witness):
    """Fix all residuals before drawing a fresh extension-field challenge."""
    residuals = _residuals(statement, witness)
    if residuals is None:
        return False
    try:
        challenge = _ALGEBRAIC["sample_challenge"]()
    except RuntimeError:
        return False
    value = _ALGEBRAIC["evaluate_base_polynomial"](residuals, challenge)
    return value == (0,) * DEGREE


def single_check_error_bound(dimension):
    """Residual-polynomial root bound under fresh uniform sampling.

    This concerns only the bounded power-sum relation. It assumes the
    degree-11 construction is a field and does not establish a full-protocol
    soundness bound.
    """
    if not _valid_dimension(dimension):
        raise ValueError("dimension outside the power-sum experiment limits")
    zero = tuple(tuple(0 for _ in range(dimension)) for _ in range(dimension))
    statement = PowerSumStatement(zero, zero, (0,) * dimension)
    system, _, _, _ = _compile(statement, dimension)
    return Fraction(system.num_constraints() - 1, P**DEGREE)
