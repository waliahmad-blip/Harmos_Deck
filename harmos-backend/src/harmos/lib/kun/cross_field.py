"""KUN — cross-field differential (test 14): Thabit's provenance rule.

Two 31-bit fields, one division-free golden kernel. Below SAFE_BOUND the
fields must agree bit-for-bit (ring homomorphism from Z — agreement is a
theorem). Above it, each result must equal the exact big-int value mod
its own prime (provenance recorded, never assumed). See docs/CROSS_FIELD.md.
"""

from __future__ import annotations

from dataclasses import dataclass

KOALABEAR_P = (1 << 31) - (1 << 24) + 1  # 2130706433, prime (Plonky3 KoalaBear)
MERSENNE31_P = (1 << 31) - 1             # 2147483647
SAFE_BOUND = min(KOALABEAR_P, MERSENNE31_P)


def _check_field(p: int) -> None:
    if p not in (KOALABEAR_P, MERSENNE31_P):
        raise ValueError(f"unknown field modulus {p}")


def f_add(a: int, b: int, p: int) -> int:
    _check_field(p)
    return (a + b) % p


def f_mul(a: int, b: int, p: int) -> int:
    _check_field(p)
    return (a * b) % p


def f_pow(base: int, exp: int, p: int) -> int:
    _check_field(p)
    return pow(base, exp, p)


def f_inv(a: int, p: int) -> int:
    _check_field(p)
    return pow(a, p - 2, p)


def golden_kernel_exact(weights: list[int], xs: list[int]) -> int:
    """The golden kernel over the integers — the provenance anchor."""
    if len(weights) != len(xs):
        raise ValueError(
            f"weights length {len(weights)} != xs length {len(xs)}"
        )
    if not weights:
        raise ValueError("kernel needs at least one term")
    total = 0
    for w, x in zip(weights, xs):
        total += w * x * x
    return total


def golden_kernel_field(
    weights: list[int], xs: list[int], p: int
) -> int:
    """The same kernel in field arithmetic — mults and adds only."""
    _check_field(p)
    if len(weights) != len(xs):
        raise ValueError(
            f"weights length {len(weights)} != xs length {len(xs)}"
        )
    if not weights:
        raise ValueError("kernel needs at least one term")
    acc = 0
    for w, x in zip(weights, xs):
        # reduce inputs so field arithmetic operates on field elements
        wr = w % p
        xr = x % p
        sq = f_mul(xr, xr, p)
        term = f_mul(wr, sq, p)
        acc = f_add(acc, term, p)
    return acc


@dataclass(frozen=True)
class CrossFieldResult:
    """Outcome of the cross-field differential on one input set."""

    exact: int
    koalabear: int
    mersenne31: int
    in_safe_range: bool
    agree: bool            # bit-agreement below SAFE_BOUND
    provenance_ok: bool    # each field == exact mod its prime


def cross_field_check(
    weights: list[int], xs: list[int]
) -> CrossFieldResult:
    """Run the differential: agreement below SAFE_BOUND, provenance above."""
    exact = golden_kernel_exact(weights, xs)
    kb = golden_kernel_field(weights, xs, KOALABEAR_P)
    m31 = golden_kernel_field(weights, xs, MERSENNE31_P)

    # Agreement theorem scope: the reductions mod p1 and p2 coincide
    # exactly when the exact value is the canonical representative in
    # [0, min(p1, p2)). Negative values reduce to different residues
    # by construction — that is divergence, not a bug.
    in_range = 0 <= exact < SAFE_BOUND

    agree = kb == m31
    provenance_ok = (kb == exact % KOALABEAR_P) and (m31 == exact % MERSENNE31_P)

    if in_range and not agree:
        raise AssertionError(
            f"cross-field disagreement below SAFE_BOUND: "
            f"koalabear={kb} mersenne31={m31} exact={exact} — "
            f"a hidden normalization or field-dependent constant"
        )

    return CrossFieldResult(
        exact=exact,
        koalabear=kb,
        mersenne31=m31,
        in_safe_range=in_range,
        agree=agree,
        provenance_ok=provenance_ok,
    )


def golden_vector() -> CrossFieldResult:
    """The §85.3 golden vector: passes eight terms perfectly, term 9
    slightly off — the corrected circuit rejects, the buggy one accepts.
    Here: the kernel's canonical small input, which MUST agree."""
    return cross_field_check(
        weights=[1, 2, 3, 4, 5, 6, 7, 8],
        xs=[2, 3, 5, 7, 11, 13, 17, 19],
    )
