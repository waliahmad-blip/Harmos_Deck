"""Restricted operator-provenance and Section 2-to-3 I300 experiment.

The operator matrix and rho are separate public values. This experiment
does not assert that rho is an operator execution or bind the four
threshold terms. It is a full-witness reference check, not a deployed,
succinct, zero-knowledge, or FRI proof.
"""

from dataclasses import dataclass
from pathlib import Path
from runpy import run_path

from harmos.lib.kun.section1_operator import assemble_operator

_SECTION23 = run_path(str(Path(__file__).with_name("k6_i300_section23.py")))
P = _SECTION23["P"]
DEGREE = _SECTION23["DEGREE"]
PROFILE_ID = "KUN-I300-EXP"
RELATION_ID = "kun-operator-rho23-field-v1"
OPERATOR_ID = "kun-section1-five-term-field-v1"
DIMENSION = 2
Matrix = tuple[tuple[int, ...], ...]
FreeEntries = tuple[tuple[int, int, int], ...]


@dataclass(frozen=True, slots=True)
class OperatorParameters:
    """Canonical parameters for the two-dimensional research case."""

    laplacian_coeff: int
    w0: int
    w1: int
    m_sites: int
    kick: int
    g1: int
    g2: int
    g3: int
    s1: int
    s2: int
    s3: int
    a1: int
    a2: int
    free_entries: FreeEntries = ()


@dataclass(frozen=True, slots=True)
class Operator23Statement:
    """An assembled operator and an independent Section 2 matrix."""

    n: int
    params: OperatorParameters
    operator: Matrix
    rho: Matrix
    power_sums: tuple[int, ...]
    elementary: tuple[int, ...]
    profile_id: str = PROFILE_ID
    relation_id: str = RELATION_ID
    operator_id: str = OPERATOR_ID


_COEFFICIENTS = (
    "laplacian_coeff", "w0", "w1", "kick",
    "g1", "g2", "g3", "s1", "s2", "s3", "a1", "a2",
)


def _canonical(value):
    return type(value) is int and 0 <= value < P


def _matrix(value):
    return (
        type(value) is tuple
        and len(value) == DIMENSION
        and all(
            type(row) is tuple
            and len(row) == DIMENSION
            and all(_canonical(item) for item in row)
            for row in value
        )
    )


def _parameters(value):
    if (
        type(value) is not OperatorParameters
        or any(not _canonical(getattr(value, name)) for name in _COEFFICIENTS)
        or type(value.m_sites) is not int
        or value.m_sites not in (0, 1)
        or type(value.free_entries) is not tuple
        or len(value.free_entries) > DIMENSION * DIMENSION
    ):
        return None

    previous = None
    for entry in value.free_entries:
        if type(entry) is not tuple or len(entry) != 3:
            return None
        row, column, coefficient = entry
        if (
            type(row) is not int
            or type(column) is not int
            or not 0 <= row < DIMENSION
            or not 0 <= column < DIMENSION
            or not _canonical(coefficient)
            or coefficient == 0
        ):
            return None
        position = (row, column)
        if previous is not None and position <= previous:
            return None
        previous = position

    result = {name: getattr(value, name) for name in _COEFFICIENTS}
    result["m_sites"] = value.m_sites
    result["free_entries"] = list(value.free_entries)
    return result


def _assembled_matrix(n, params):
    sparse = assemble_operator(n, params)
    if sparse.dim != DIMENSION:
        raise RuntimeError("Section 1 operator dimension changed")
    dense = [[0] * DIMENSION for _ in range(DIMENSION)]
    for position, coefficient in sparse.entries.items():
        if (
            type(position) is not tuple
            or len(position) != 2
            or type(position[0]) is not int
            or type(position[1]) is not int
            or not 0 <= position[0] < DIMENSION
            or not 0 <= position[1] < DIMENSION
            or not _canonical(coefficient)
        ):
            raise RuntimeError("Section 1 operator returned a noncanonical entry")
        dense[position[0]][position[1]] = coefficient
    return tuple(tuple(row) for row in dense)


def _section_statement(statement):
    if (
        type(statement) is not Operator23Statement
        or type(statement.n) is not int
        or statement.n != 1
        or type(statement.profile_id) is not str
        or statement.profile_id != PROFILE_ID
        or type(statement.relation_id) is not str
        or statement.relation_id != RELATION_ID
        or type(statement.operator_id) is not str
        or statement.operator_id != OPERATOR_ID
        or not _matrix(statement.operator)
        or not _matrix(statement.rho)
    ):
        return None

    params = _parameters(statement.params)
    if params is None or _assembled_matrix(statement.n, params) != statement.operator:
        return None

    section = _SECTION23["Section23Statement"](
        statement.rho, statement.power_sums, statement.elementary
    )
    if _SECTION23["_power_statement"](section) is None:
        return None
    return section


def honest_witness(statement):
    """Build the Section 2 witness after checking operator provenance."""
    section = _section_statement(statement)
    if section is None:
        raise ValueError("invalid operator-provenance statement")
    return _SECTION23["honest_witness"](section)


def _residuals(statement, witness):
    section = _section_statement(statement)
    if section is None:
        return None
    return _SECTION23["_residuals"](section, witness)


def verify(statement, witness):
    """Check operator provenance and fix residuals before a fresh challenge."""
    residuals = _residuals(statement, witness)
    if residuals is None:
        return False
    algebraic = _SECTION23["_POWER"]["_ALGEBRAIC"]
    try:
        challenge = algebraic["sample_challenge"]()
    except RuntimeError:
        return False
    return algebraic["evaluate_base_polynomial"](residuals, challenge) == (0,) * DEGREE


def single_check_error_bound():
    """Conditional residual root bound for this restricted reference relation."""
    return _SECTION23["single_check_error_bound"](DIMENSION)
