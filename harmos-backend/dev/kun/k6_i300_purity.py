"""Nonrecursive, full-witness Section 2 relation for KUN-I300-EXP.

This checks a KoalaBear sum of squares. It is not a real-number purity
claim, the six-section KUN statement, or a deployed proof protocol.
"""

from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from runpy import run_path

from harmos.lib.kun.r1cs import R1CS, WitnessBuilder, purity_constraints

_ALGEBRAIC = run_path(str(Path(__file__).with_name("k6_i300_algebraic.py")))
P = _ALGEBRAIC["P"]
DEGREE = _ALGEBRAIC["DEGREE"]
PROFILE_ID = "KUN-I300-EXP"
RELATION_ID = "kun-section2-purity-field-v1"
MAX_DIMENSION = 8
Matrix = tuple[tuple[int, ...], ...]


@dataclass(frozen=True, slots=True)
class PurityStatement:
    """Two public matrices and their claimed field sum of entry squares."""

    real: Matrix
    imag: Matrix
    output: int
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
        type(statement) is not PurityStatement
        or type(statement.profile_id) is not str
        or statement.profile_id != PROFILE_ID
        or type(statement.relation_id) is not str
        or statement.relation_id != RELATION_ID
        or not _canonical(statement.output)
        or type(statement.real) is not tuple
    ):
        return None
    dimension = len(statement.real)
    if (
        not _valid_dimension(dimension)
        or not _square_matrix(statement.real, dimension)
        or not _square_matrix(statement.imag, dimension)
    ):
        return None
    return dimension


def _compile(statement, dimension):
    system, builder = R1CS(), WitnessBuilder()
    output_index = purity_constraints(
        system, builder, statement.real, statement.imag, dimension
    )
    prefix = (1,) + tuple(
        value
        for i in range(dimension)
        for j in range(dimension)
        for value in (statement.real[i][j], statement.imag[i][j])
    )
    values = tuple(builder.values)
    cells = dimension * dimension
    if (
        output_index != 4 * cells + 1
        or len(values) != output_index + 1
        or values[:len(prefix)] != prefix
        or system.num_constraints() != 2 * cells + 1
    ):
        raise RuntimeError("Section 2 constraint or witness layout changed")
    return system, values, output_index, prefix


def honest_witness(statement):
    """Build the witness for a well-formed, true field statement."""
    dimension = _dimension(statement)
    if dimension is None:
        raise ValueError("invalid Section 2 research statement")
    _, values, output_index, _ = _compile(statement, dimension)
    if values[output_index] != statement.output:
        raise ValueError("claimed output does not match Section 2 field purity")
    return values


def _residuals(statement, witness):
    dimension = _dimension(statement)
    if dimension is None or type(witness) is not tuple:
        return None
    if len(witness) != 4 * dimension * dimension + 2:
        return None
    if not all(_canonical(value) for value in witness):
        return None
    system, _, output_index, prefix = _compile(statement, dimension)
    if witness[:len(prefix)] != prefix or witness[output_index] != statement.output:
        return None
    return tuple(
        (row.a.eval(witness) * row.b.eval(witness) - row.c.eval(witness)) % P
        for row in system.constraints
    )


def verify(statement, witness):
    """Fix the residuals before drawing fresh verifier randomness."""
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
    """Root bound for a false, publicly bound claim and uniform challenge.

    The square rows and final sum row cannot all vanish on a witness for a
    false claim. Each row contributes one coefficient to the residual
    polynomial, so its degree is at most twice the number of cells.
    """
    if not _valid_dimension(dimension):
        raise ValueError("dimension outside the Section 2 experiment limits")
    return Fraction(2 * dimension * dimension, P**DEGREE)
