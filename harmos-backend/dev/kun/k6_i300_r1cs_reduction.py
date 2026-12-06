"""Bounded Section 2 R1CS-to-polynomial research experiment.

The verifier receives the complete witness and reconstructs every row.
There is no committed oracle, succinct proof, FRI theorem, zero knowledge,
or deployed verifier here.
"""

from pathlib import Path
from runpy import run_path

_POWER = run_path(str(Path(__file__).with_name("k6_i300_power_sums.py")))
_ALGEBRAIC = _POWER["_ALGEBRAIC"]
_FIELD = _ALGEBRAIC["_FIELD"]
P = _POWER["P"]
DEGREE = _POWER["DEGREE"]
MAX_DIMENSION = 2
RELATION_ID = "kun-section2-r1cs-quotient-field-v1"


def _trim(values):
    result = list(values) or [0]
    while len(result) > 1 and result[-1] == 0:
        result.pop()
    return tuple(result)


def _add(left, right):
    size = max(len(left), len(right))
    return _trim(
        (
            (left[i] if i < len(left) else 0)
            + (right[i] if i < len(right) else 0)
        ) % P
        for i in range(size)
    )


def _negative(values):
    return _trim((-value) % P for value in values)


def _multiply(left, right):
    result = [0] * (len(left) + len(right) - 1)
    for i, a in enumerate(left):
        for j, b in enumerate(right):
            result[i + j] = (result[i + j] + a * b) % P
    return _trim(result)


def _evaluate(values, point):
    result = 0
    for coefficient in reversed(values):
        result = (result * point + coefficient) % P
    return result


def _divide_by_linear(polynomial, root):
    """Divide a monic vanishing polynomial by X - root."""
    degree = len(polynomial) - 1
    if degree < 1:
        raise ValueError("linear division requires positive degree")
    quotient = [0] * degree
    quotient[-1] = polynomial[-1]
    for index in range(degree - 2, -1, -1):
        quotient[index] = (polynomial[index + 1] + root * quotient[index + 1]) % P
    if (polynomial[0] + root * quotient[0]) % P:
        raise RuntimeError("domain point is not a root of the vanishing polynomial")
    return _trim(quotient)


def _divide_monic(dividend, divisor):
    """Return quotient and remainder for a monic base-field divisor."""
    dividend = list(_trim(dividend))
    divisor = _trim(divisor)
    if divisor == (0,) or divisor[-1] != 1:
        raise ValueError("divisor must be nonzero and monic")
    quotient = [0] * max(1, len(dividend) - len(divisor) + 1)

    while dividend != [0] and len(dividend) >= len(divisor):
        shift = len(dividend) - len(divisor)
        factor = dividend[-1]
        quotient[shift] = factor
        for index, coefficient in enumerate(divisor):
            dividend[shift + index] = (
                dividend[shift + index] - factor * coefficient
            ) % P
        dividend = list(_trim(dividend))

    return _trim(quotient), _trim(dividend)


def _prepare(statement, witness):
    dimension = _POWER["_dimension"](statement)
    if dimension is None or not 1 <= dimension <= MAX_DIMENSION:
        return None
    residuals = _POWER["_residuals"](statement, witness)
    if residuals is None:
        return None
    system, _, _, _ = _POWER["_compile"](statement, dimension)
    count = system.num_constraints()
    if count < 1 or count >= P or len(residuals) != count:
        raise RuntimeError("unexpected Section 2 constraint count")

    # Domain H consists of the distinct base-field values 0 through count-1.
    vanishing = (1,)
    for point in range(count):
        vanishing = _multiply(vanishing, ((-point) % P, 1))

    polynomials = [[0] * count for _ in range(3)]
    for point, row in enumerate(system.constraints):
        basis = _divide_by_linear(vanishing, point)
        denominator = _evaluate(basis, point)
        if denominator == 0:
            raise RuntimeError("interpolation denominator is zero")
        inverse = pow(denominator, -1, P)
        values = (row.a.eval(witness), row.b.eval(witness), row.c.eval(witness))
        for column, value in enumerate(values):
            scale = value * inverse % P
            for index, coefficient in enumerate(basis):
                polynomials[column][index] = (
                    polynomials[column][index] + scale * coefficient
                ) % P

    a, b, c = (_trim(polynomial) for polynomial in polynomials)
    return a, b, c, vanishing, residuals, count


def constraint_polynomials(statement, witness):
    """Return interpolated A, B, C and the domain vanishing polynomial."""
    prepared = _prepare(statement, witness)
    if prepared is None:
        raise ValueError("invalid or unsupported Section 2 statement or witness")
    return prepared[:4]


def honest_quotient(statement, witness):
    """Construct a quotient only for a witness satisfying every source row."""
    prepared = _prepare(statement, witness)
    if prepared is None:
        raise ValueError("invalid or unsupported Section 2 statement or witness")
    a, b, c, vanishing, residuals, _ = prepared
    if any(residuals):
        raise ValueError("witness does not satisfy every Section 2 constraint")
    numerator = _add(_multiply(a, b), _negative(c))
    quotient, remainder = _divide_monic(numerator, vanishing)
    if remainder != (0,):
        raise RuntimeError("satisfied rows produced a nonzero quotient remainder")
    return quotient


def _valid_quotient(quotient, count):
    if type(quotient) is not tuple or not quotient:
        return False
    if any(type(value) is not int or not 0 <= value < P for value in quotient):
        return False
    if len(quotient) > 1 and quotient[-1] == 0:
        return False
    if count == 1:
        return quotient == (0,)
    return len(quotient) <= count - 1


def verify(statement, witness, quotient):
    """Check the fixed quotient identity at a fresh extension-field point."""
    prepared = _prepare(statement, witness)
    if prepared is None:
        return False
    a, b, c, vanishing, _, count = prepared
    if not _valid_quotient(quotient, count):
        return False

    try:
        challenge = _ALGEBRAIC["sample_challenge"]()
    except RuntimeError:
        return False

    evaluate = _ALGEBRAIC["evaluate_base_polynomial"]
    a_at = evaluate(a, challenge)
    b_at = evaluate(b, challenge)
    c_at = evaluate(c, challenge)
    z_at = evaluate(vanishing, challenge)
    q_at = evaluate(quotient, challenge)
    negative_c = tuple((-value) % P for value in c_at)
    left = _FIELD["add"](_FIELD["multiply"](a_at, b_at), negative_c)
    right = _FIELD["multiply"](z_at, q_at)
    return left == right

def conditional_row_error_bound(statement):
    """Root bound for fixed inputs with at least one violated source row.

    If the degree-11 construction is a field and the challenge is fresh
    and uniform after the witness and permitted quotient are fixed, the
    nonzero quotient-identity polynomial has degree at most 2*m - 2.
    This does not establish event coverage or a complete protocol bound.
    """
    from fractions import Fraction

    dimension = _POWER["_dimension"](statement)
    if dimension is None or not 1 <= dimension <= MAX_DIMENSION:
        raise ValueError("invalid or unsupported Section 2 statement")
    system, _, _, _ = _POWER["_compile"](statement, dimension)
    count = system.num_constraints()
    if count < 1 or count >= P:
        raise RuntimeError("unexpected Section 2 constraint count")
    return Fraction(2 * count - 2, P**DEGREE)
