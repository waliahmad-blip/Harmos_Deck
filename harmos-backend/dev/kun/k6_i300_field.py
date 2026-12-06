"""Experimental degree-11 extension-field research prototype.

This module is not used by the deployed verifier. It is not constant-time,
has not received independent cryptographic review, and does not establish
FRI, transcript, commitment, or end-to-end soundness.

Polynomial coefficients are ordered from constant term upward.
"""

import json
import secrets
from functools import lru_cache

from harmos.lib.kun.section1_operator import KOALABEAR_P

P = KOALABEAR_P
DEGREE = 11
COEFFICIENT_BYTES = 4
ENCODED_BYTES = DEGREE * COEFFICIENT_BYTES


def _trim(values, prime):
    result = [int(value) % prime for value in values] or [0]
    while len(result) > 1 and result[-1] == 0:
        result.pop()
    return result


def _poly_sub(left, right, prime):
    size = max(len(left), len(right))
    values = [0] * size
    for index in range(size):
        a = left[index] if index < len(left) else 0
        b = right[index] if index < len(right) else 0
        values[index] = (a - b) % prime
    return _trim(values, prime)


def _poly_mul(left, right, prime):
    result = [0] * (len(left) + len(right) - 1)
    for i, a in enumerate(left):
        for j, b in enumerate(right):
            result[i + j] = (result[i + j] + a * b) % prime
    return _trim(result, prime)


def _poly_mod(dividend, divisor, prime):
    remainder = _trim(dividend, prime)
    divisor = _trim(divisor, prime)

    if divisor == [0]:
        raise ZeroDivisionError("zero polynomial divisor")

    inverse = pow(divisor[-1], prime - 2, prime)

    while remainder != [0] and len(remainder) >= len(divisor):
        shift = len(remainder) - len(divisor)
        factor = remainder[-1] * inverse % prime
        for index, value in enumerate(divisor):
            position = shift + index
            remainder[position] = (
                remainder[position] - factor * value
            ) % prime
        remainder = _trim(remainder, prime)

    return remainder


def _poly_gcd(left, right, prime):
    left = _trim(left, prime)
    right = _trim(right, prime)

    while right != [0]:
        left, right = right, _poly_mod(left, right, prime)

    if left == [0]:
        return [0]

    inverse = pow(left[-1], prime - 2, prime)
    return _trim([value * inverse for value in left], prime)


def _poly_pow_mod(base, exponent, modulus, prime):
    if exponent < 0:
        raise ValueError("negative exponent")

    result = [1]
    base = _poly_mod(base, modulus, prime)

    while exponent:
        if exponent & 1:
            result = _poly_mod(_poly_mul(result, base, prime), modulus, prime)
        exponent >>= 1
        if exponent:
            base = _poly_mod(_poly_mul(base, base, prime), modulus, prime)

    return _poly_mod(result, modulus, prime)


def _prime_factors(value):
    factors = set()
    divisor = 2
    while divisor * divisor <= value:
        while value % divisor == 0:
            factors.add(divisor)
            value //= divisor
        divisor += 1
    if value > 1:
        factors.add(value)
    return factors


def is_irreducible(modulus, prime):
    """Apply the finite-field irreducibility criterion; prime must be prime."""
    if prime < 2:
        raise ValueError("prime must be at least 2")

    modulus = _trim(modulus, prime)
    degree = len(modulus) - 1

    if degree < 1 or modulus[-1] != 1:
        raise ValueError("modulus must be monic with positive degree")

    x = _poly_mod([0, 1], modulus, prime)
    power = x
    checkpoints = {degree // factor for factor in _prime_factors(degree)}

    for step in range(1, degree + 1):
        power = _poly_pow_mod(power, prime, modulus, prime)
        if step in checkpoints:
            difference = _poly_sub(power, x, prime)
            if _poly_gcd(difference, modulus, prime) != [1]:
                return False

    return power == x


@lru_cache(maxsize=1)
def modulus():
    """Select the first irreducible x**11 + x + c in a fixed search."""
    for constant in range(1, 257):
        candidate = [constant, 1] + [0] * 9 + [1]
        if is_irreducible(candidate, P):
            return tuple(candidate)
    raise RuntimeError("no irreducible candidate found in the fixed search")


def _element(values):
    if len(values) != DEGREE:
        raise ValueError("wrong coefficient count")

    result = tuple(values)
    if any(type(value) is not int or not 0 <= value < P for value in result):
        raise ValueError("coefficients must be canonical base-field integers")

    return result


def add(left, right):
    left = _element(left)
    right = _element(right)
    return tuple((a + b) % P for a, b in zip(left, right))


def multiply(left, right):
    left = _element(left)
    right = _element(right)
    reduced = _poly_mod(_poly_mul(left, right, P), modulus(), P)
    return tuple(reduced + [0] * (DEGREE - len(reduced)))


def power(value, exponent):
    value = _element(value)
    if exponent < 0:
        raise ValueError("negative exponent")

    result = (1,) + (0,) * (DEGREE - 1)
    base = value

    while exponent:
        if exponent & 1:
            result = multiply(result, base)
        exponent >>= 1
        if exponent:
            base = multiply(base, base)

    return result


def inverse(value):
    value = _element(value)
    if not any(value):
        raise ZeroDivisionError("zero has no inverse")
    return power(value, P**DEGREE - 2)


def encode(value):
    value = _element(value)
    return b"".join(
        coefficient.to_bytes(COEFFICIENT_BYTES, "little")
        for coefficient in value
    )


def decode(data):
    if not isinstance(data, bytes) or len(data) != ENCODED_BYTES:
        raise ValueError("wrong encoded length")

    coefficients = [
        int.from_bytes(data[i:i + COEFFICIENT_BYTES], "little")
        for i in range(0, ENCODED_BYTES, COEFFICIENT_BYTES)
    ]
    return _element(coefficients)


def sample(source=secrets.token_bytes, max_draws_per_coefficient=1024):
    """Rejection-sample coefficients from a uniform byte source.

    This is a research sampler, not a Fiat-Shamir transcript implementation.
    """
    if max_draws_per_coefficient < 1:
        raise ValueError("max_draws_per_coefficient must be positive")

    coefficients = []

    for _ in range(DEGREE):
        for _ in range(max_draws_per_coefficient):
            raw = source(COEFFICIENT_BYTES)
            if not isinstance(raw, bytes) or len(raw) != COEFFICIENT_BYTES:
                raise ValueError("source returned the wrong number of bytes")
            value = int.from_bytes(raw, "little")
            if value < P:
                coefficients.append(value)
                break
        else:
            raise RuntimeError("rejection-sampling draw limit exceeded")

    return tuple(coefficients)


def research_report():
    chosen = modulus()
    return {
        "status": "experimental; not reviewed or used by the deployed verifier",
        "base_field": P,
        "extension_degree": DEGREE,
        "modulus_coefficients_low_to_high": list(chosen),
        "irreducibility_check": is_irreducible(chosen, P),
        "encoding": "eleven canonical four-byte little-endian coefficients",
        "encoded_bytes": ENCODED_BYTES,
        "caveat": (
            "No transcript integration, FRI theorem, commitment analysis, "
            "recursive verifier, or end-to-end security claim is established."
        ),
    }


if __name__ == "__main__":
    print(json.dumps(research_report(), indent=2, sort_keys=True))
