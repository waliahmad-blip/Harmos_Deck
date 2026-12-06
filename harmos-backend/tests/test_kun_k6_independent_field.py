"""Independent arithmetic checks for the experimental degree-11 field.

The reference calculations below do not call the prototype's polynomial
reduction, multiplication, exponentiation, or irreducibility helpers.
They are additional tests, not an external cryptographic audit.
"""

from itertools import product
from pathlib import Path
from random import Random
from runpy import run_path

FIELD = run_path(
    str(Path(__file__).resolve().parents[1] / "dev/kun/k6_i300_field.py")
)
P = FIELD["P"]
N = FIELD["DEGREE"]


def trim(values, prime):
    result = [value % prime for value in values] or [0]
    while len(result) > 1 and result[-1] == 0:
        result.pop()
    return result


def remainder(dividend, divisor, prime):
    result = trim(dividend, prime)
    divisor = trim(divisor, prime)

    if divisor == [0]:
        raise ZeroDivisionError("zero polynomial")

    inverse = pow(divisor[-1], -1, prime)

    while result != [0] and len(result) >= len(divisor):
        shift = len(result) - len(divisor)
        factor = result[-1] * inverse % prime

        for index, coefficient in enumerate(divisor):
            result[shift + index] = (
                result[shift + index] - factor * coefficient
            ) % prime

        result = trim(result, prime)

    return result


def multiply_mod(left, right, modulus, prime):
    product_values = [0] * (len(left) + len(right) - 1)

    for i, a in enumerate(left):
        for j, b in enumerate(right):
            product_values[i + j] += a * b

    return remainder(product_values, modulus, prime)


def power_mod(base, exponent, modulus, prime):
    result = [1]
    base = remainder(base, modulus, prime)

    while exponent:
        if exponent & 1:
            result = multiply_mod(result, base, modulus, prime)
        base = multiply_mod(base, base, modulus, prime)
        exponent //= 2

    return result


def gcd_poly(left, right, prime):
    left = trim(left, prime)
    right = trim(right, prime)

    while right != [0]:
        left, right = right, remainder(left, right, prime)

    inverse = pow(left[-1], -1, prime)
    return trim([coefficient * inverse for coefficient in left], prime)


def brute_irreducible(polynomial, prime):
    degree = len(polynomial) - 1

    for factor_degree in range(1, degree // 2 + 1):
        for coefficients in product(range(prime), repeat=factor_degree):
            factor = list(coefficients) + [1]
            if remainder(polynomial, factor, prime) == [0]:
                return False

    return True


def test_implementation_matches_brute_force_on_small_fields():
    check = FIELD["is_irreducible"]

    for prime in (2, 3):
        for degree in range(2, 5):
            for coefficients in product(range(prime), repeat=degree):
                polynomial = list(coefficients) + [1]
                assert check(polynomial, prime) == brute_irreducible(
                    polynomial, prime
                )


def test_degree_11_polynomial_with_independent_frobenius_arithmetic():
    modulus = [6, 1] + [0] * 9 + [1]
    x = [0, 1]

    assert N == 11
    assert tuple(modulus) == FIELD["modulus"]()

    frobenius = x
    first = None

    for step in range(1, N + 1):
        frobenius = power_mod(frobenius, P, modulus, P)
        if step == 1:
            first = frobenius

    difference = trim(
        [
            (first[index] if index < len(first) else 0)
            - (x[index] if index < len(x) else 0)
            for index in range(max(len(first), len(x)))
        ],
        P,
    )

    assert gcd_poly(difference, modulus, P) == [1]
    assert frobenius == x


def test_multiplication_against_independent_polynomial_reduction():
    modulus = [6, 1] + [0] * 9 + [1]
    rng = Random(906)

    for _ in range(12):
        left = tuple(rng.randrange(P) for _ in range(N))
        right = tuple(rng.randrange(P) for _ in range(N))
        expected = multiply_mod(left, right, modulus, P)
        expected = tuple(expected + [0] * (N - len(expected)))

        assert FIELD["multiply"](left, right) == expected

def test_additional_exhaustive_small_field_cases():
    check = FIELD["is_irreducible"]

    for prime, degree in ((2, 5), (3, 5), (5, 2), (5, 3)):
        for coefficients in product(range(prime), repeat=degree):
            polynomial = list(coefficients) + [1]
            assert check(polynomial, prime) == brute_irreducible(
                polynomial, prime
            )

import pytest as _pytest_k5


def test_k5_distinct_bytes_produce_distinct_challenges():
    from harmos.lib.kun.transcript_p2 import TranscriptP2

    domain = bytes.fromhex("6861726d6f732f6b352f6c6f63616c2d627974652d70726f62652f7631")
    label = bytes.fromhex("")
    left = bytes.fromhex("00000000")
    right = bytes.fromhex("0100007f")

    first = TranscriptP2(domain)
    second = TranscriptP2(domain)
    first.absorb(label, left)
    second.absorb(label, right)

    assert first.challenge(16) != second.challenge(16)


# This pin uses one concrete nonempty-label collision through the actual
# integration factory. It does not assert that all distinct inputs must
# produce distinct finite-length challenges.


def test_k5_integration_factory_binds_known_nonempty_label_pair():
    from harmos.lib.kun.integration import default_transcript

    domain = b"harmos/k5/integration-factory-probe/v1"
    first = default_transcript(domain)
    second = default_transcript(domain)
    first.absorb(b"edge", bytes(4))
    second.absorb(b"edge", P.to_bytes(4, "little"))
    first.absorb(b"continuation", b"same-following-message")
    second.absorb(b"continuation", b"same-following-message")

    assert first.challenge(16) != second.challenge(16)

def test_k5_byte_element_encoding_vectors():
    from harmos.lib.kun.transcript_p2 import P as transcript_p
    from harmos.lib.kun.transcript_p2 import _bytes_to_elems

    vectors = (
        (b"", [0, 0, 0, 0]),
        (bytes.fromhex("00"), [1, 0, 0, 0, 0]),
        (bytes.fromhex("0000"), [2, 0, 0, 0, 0]),
        (bytes.fromhex("ffffff"), [3, 0, 0, 0, (1 << 24) - 1]),
        (bytes(4), [4, 0, 0, 0, 0, 0]),
        (transcript_p.to_bytes(4, "little"), [4, 0, 0, 0, 1, 127]),
    )
    for data, expected in vectors:
        assert _bytes_to_elems(data) == expected
        assert all(0 <= element < transcript_p for element in expected)


def test_k5_byte_element_encoding_round_trips_bounded_corpus():
    from harmos.lib.kun.transcript_p2 import P as transcript_p
    from harmos.lib.kun.transcript_p2 import _bytes_to_elems

    samples = (
        b"",
        bytes.fromhex("00"),
        bytes.fromhex("0000"),
        bytes.fromhex("000000"),
        bytes(4),
        transcript_p.to_bytes(4, "little"),
        bytes(range(64)),
        bytes(65536),
    )
    encodings = []
    for data in samples:
        elements = _bytes_to_elems(data)
        assert all(0 <= element < transcript_p for element in elements)
        length = sum(elements[i] << (16 * i) for i in range(4))
        assert length == len(data)
        reconstructed = b"".join(
            element.to_bytes(3, "little") for element in elements[4:]
        )[:length]
        assert reconstructed == data
        encodings.append(tuple(elements))
    assert len(set(encodings)) == len(encodings)
    assert _bytes_to_elems(bytes(65536))[:4] == [0, 1, 0, 0]


def test_k5_byte_element_encoding_rejects_non_bytes():
    from harmos.lib.kun.transcript_p2 import _bytes_to_elems

    with _pytest_k5.raises(TypeError):
        _bytes_to_elems("not bytes")



def test_k5_byte_element_encoding_exhaustive_two_bytes():
    from harmos.lib.kun.transcript_p2 import _bytes_to_elems

    for low in range(256):
        for high in range(256):
            encoded = _bytes_to_elems(bytes((low, high)))
            assert encoded == [2, 0, 0, 0, low + (high << 8)]


def test_k5_standalone_fri_characteristic_obstruction():
    from harmos.lib.kun.fri import FP, fp_add, fp_mul
    from harmos.lib.kun.section1_operator import KOALABEAR_P

    assert P == KOALABEAR_P == 2_130_706_433
    assert FP == 3_221_225_473
    assert FP > P

    # The same canonical integers represent p - 1 and 1 in both fields.
    # Their sum is zero in KoalaBear but p, which is nonzero, in standalone FRI.
    minus_one = (P - 1,) + (0,) * (N - 1)
    one = (1,) + (0,) * (N - 1)
    assert FIELD["add"](minus_one, one) == (0,) * N
    assert fp_add(P - 1, 1) == P
    assert P % FP != 0

    # The direct integer mapping also fails to preserve this multiplication.
    assert ((P - 1) * (P - 1)) % P == 1
    assert fp_mul(P - 1, P - 1) != 1


def test_k6_row_domain_and_standalone_fri_domain_are_distinct_examples():
    from harmos.lib.kun.fri import domain

    reduction = run_path(
        str(Path(__file__).resolve().parents[1] / "dev/kun/k6_i300_r1cs_reduction.py")
    )
    statement = reduction["_POWER"]["PowerSumStatement"](
        ((1, 2), (3, 4)),
        ((0, 0), (0, 0)),
        (5, 29),
    )
    witness = reduction["_POWER"]["honest_witness"](statement)
    _, _, _, vanishing = reduction["constraint_polynomials"](statement, witness)

    # The bounded row-interpolation domain contains zero. This particular
    # standalone FRI multiplicative-domain example does not.
    assert vanishing[0] == 0
    fri_domain = domain(64)
    assert len(fri_domain) == 64
    assert 0 not in fri_domain
