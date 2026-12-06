"""Nonrecursive base-field Section 2-to-Section 3 I300 experiment.

The public matrix has KoalaBear entries and no imaginary coordinates.
The verifier sees the full witness. This is not the complete KUN operator
statement, a succinct proof, FRI, or a deployed verifier.
"""

from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from runpy import run_path

_POWER = run_path(str(Path(__file__).with_name("k6_i300_power_sums.py")))
P = _POWER["P"]
DEGREE = _POWER["DEGREE"]
MAX_DIMENSION = _POWER["MAX_DIMENSION"]
PROFILE_ID = "KUN-I300-EXP"
RELATION_ID = "kun-section23-base-field-v1"
Matrix = tuple[tuple[int, ...], ...]


@dataclass(frozen=True, slots=True)
class Section23Statement:
    """Public base-field matrix, power sums, and elementary coefficients."""

    matrix: Matrix
    power_sums: tuple[int, ...]
    elementary: tuple[int, ...]
    profile_id: str = PROFILE_ID
    relation_id: str = RELATION_ID


def _canonical(value):
    return type(value) is int and 0 <= value < P


def _power_statement(statement):
    if (
        type(statement) is not Section23Statement
        or type(statement.profile_id) is not str
        or statement.profile_id != PROFILE_ID
        or type(statement.relation_id) is not str
        or statement.relation_id != RELATION_ID
        or type(statement.matrix) is not tuple
    ):
        return None
    dimension = len(statement.matrix)
    if (
        type(statement.elementary) is not tuple
        or len(statement.elementary) != dimension
        or not all(_canonical(value) for value in statement.elementary)
    ):
        return None

    zero_imaginary = tuple(
        tuple(0 for _ in range(dimension)) for _ in range(dimension)
    )
    power_statement = _POWER["PowerSumStatement"](
        statement.matrix, zero_imaginary, statement.power_sums
    )
    if _POWER["_dimension"](power_statement) is None:
        return None
    return power_statement


def _newton_residuals(statement):
    """Newton identities over KoalaBear, with elementary coefficient e0 = 1."""
    dimension = len(statement.power_sums)
    result = []
    for k in range(1, dimension + 1):
        right = 0
        for i in range(1, k + 1):
            previous = 1 if k == i else statement.elementary[k - i - 1]
            sign = 1 if i % 2 else -1
            right += sign * previous * statement.power_sums[i - 1]
        result.append((k * statement.elementary[k - 1] - right) % P)
    return tuple(result)


def honest_witness(statement):
    """Build a full Section 2 witness for a true composed statement."""
    power_statement = _power_statement(statement)
    if power_statement is None:
        raise ValueError("invalid base-field Section 2-to-3 statement")
    witness = _POWER["honest_witness"](power_statement)
    if any(_newton_residuals(statement)):
        raise ValueError("elementary coefficients do not satisfy Newton identities")
    return witness


def _residuals(statement, witness):
    power_statement = _power_statement(statement)
    if power_statement is None:
        return None
    power_residuals = _POWER["_residuals"](power_statement, witness)
    if power_residuals is None:
        return None
    return power_residuals + _newton_residuals(statement)


def verify(statement, witness):
    """Fix both sections' residuals before drawing one fresh challenge."""
    residuals = _residuals(statement, witness)
    if residuals is None:
        return False
    try:
        challenge = _POWER["_ALGEBRAIC"]["sample_challenge"]()
    except RuntimeError:
        return False
    value = _POWER["_ALGEBRAIC"]["evaluate_base_polynomial"](
        residuals, challenge
    )
    return value == (0,) * DEGREE


def single_check_error_bound(dimension):
    """Root bound for this bounded relation under the stated field assumptions."""
    if type(dimension) is not int or not 1 <= dimension <= MAX_DIMENSION:
        raise ValueError("dimension outside the Section 2-to-3 experiment limits")

    zero = tuple(tuple(0 for _ in range(dimension)) for _ in range(dimension))
    statement = Section23Statement(zero, (0,) * dimension, (0,) * dimension)
    power_statement = _power_statement(statement)
    system, _, _, _ = _POWER["_compile"](power_statement, dimension)
    combined_rows = system.num_constraints() + dimension
    return Fraction(combined_rows - 1, P**DEGREE)
