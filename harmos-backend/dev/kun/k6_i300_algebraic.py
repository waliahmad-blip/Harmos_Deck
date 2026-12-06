"""Isolated algebraic-check experiment for the I300 research profile.

This module evaluates base-field polynomials at degree-11 extension elements.
It is not a deployed verifier, transcript, commitment scheme, FRI theorem,
or end-to-end soundness proof.
"""

import json
from pathlib import Path
from runpy import run_path

_FIELD = run_path(str(Path(__file__).with_name("k6_i300_field.py")))
P = _FIELD["P"]
DEGREE = _FIELD["DEGREE"]
ZERO = (0,) * DEGREE


def _polynomial(coefficients):
    values = tuple(coefficients)

    if not values:
        raise ValueError("a polynomial needs at least one coefficient")
    if any(type(value) is not int or not 0 <= value < P for value in values):
        raise ValueError("coefficients must be canonical base-field integers")

    return values


def evaluate_base_polynomial(coefficients, challenge):
    """Evaluate ascending-order base-field coefficients using Horner's rule."""
    coefficients = _polynomial(coefficients)
    challenge = _FIELD["add"](ZERO, challenge)
    result = ZERO

    for coefficient in reversed(coefficients):
        result = _FIELD["multiply"](result, challenge)
        embedded = (coefficient,) + (0,) * (DEGREE - 1)
        result = _FIELD["add"](result, embedded)

    return result


def difference_degree(left, right):
    """Return the degree of left-right, or None if they are identical."""
    left = _polynomial(left)
    right = _polynomial(right)
    size = max(len(left), len(right))

    for index in range(size - 1, -1, -1):
        a = left[index] if index < len(left) else 0
        b = right[index] if index < len(right) else 0
        if (a - b) % P:
            return index

    return None


def equal_at_challenge(left, right, challenge):
    """Compare evaluations; equality at one challenge is not identity."""
    return (
        evaluate_base_polynomial(left, challenge)
        == evaluate_base_polynomial(right, challenge)
    )


def sample_challenge(source=None):
    """Use the research field sampler; this is not a Fiat-Shamir transcript."""
    if source is None:
        return _FIELD["sample"]()
    return _FIELD["sample"](source)


def research_report():
    left = (0, 1)
    right = (0, 0, 1)

    def scalar(value):
        return (value,) + (0,) * (DEGREE - 1)

    return {
        "status": "isolated research experiment; not a security proof",
        "extension_degree": DEGREE,
        "example_difference_degree": difference_degree(left, right),
        "equal_at_zero": equal_at_challenge(left, right, scalar(0)),
        "equal_at_one": equal_at_challenge(left, right, scalar(1)),
        "equal_at_two": equal_at_challenge(left, right, scalar(2)),
        "caveat": (
            "A single matching evaluation does not prove polynomial identity. "
            "No commitment, transcript, FRI theorem, recursion, or deployed "
            "verifier is implemented here."
        ),
    }


if __name__ == "__main__":
    print(json.dumps(research_report(), indent=2, sort_keys=True))
