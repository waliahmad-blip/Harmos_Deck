# -*- coding: utf-8 -*-
"""KUN-PQ Section 5 — fixed-point range discipline.

WHY THIS EXISTS
    KoalaBear is 2^31 − 2^24 + 1 ≈ 2.13e9. Any value larger wraps silently.
    A product of two 31-bit values is 62 bits — it fits in the intermediate,
    but the result must be reduced. If the circuit does not prove the
    reduction happened correctly, a value can wrap and the proof accepts a
    wrong witness.

    This is the dominating cost of the circuit. Every value that enters a
    multiplication must be proven to fit, and every product must be proven to
    have been reduced correctly.

THE TECHNIQUE
    Decompose every value into limbs. Prove each limb is in [0, 2^limb_bits).
    Prove the reconstruction equals the original. That is the range check.

    At 16-bit limbs and 31-bit values, that is 2 limbs per value. Each limb
    check is a comparison, which in R1CS is a few gates. The reconstruction
    is one multiply-add per limb.

WHY 16-BIT LIMBS
    A 16-bit limb fits in a 31-bit field with room for the sum of two limbs
    (32 bits) and the product of two limbs (32 bits). 8-bit limbs would need
    4 limbs per value; 16-bit needs 2. The trade is fewer limbs vs more
    headroom per limb. 16 is the standard choice.

THE COST
    Per value: 2 limb checks + 1 reconstruction = ~6 gates.
    Per multiplication: 2 range checks (inputs) + 1 range check (output) +
    1 reduction proof = ~20 gates.
    At d = 4 with ~112 mults, that is ~2,240 gates. The doc says
    "dominating" — this is why.

WHAT THIS DOES NOT DO
    It does not compute the residual. It does not build the SOS certificate.
    It proves that every value in the circuit fits in the field, so no
    multiplication wraps silently.
"""
from __future__ import annotations

from typing import List, Tuple

from harmos.lib.kun.section1_operator import KOALABEAR_P


# ── The limb parameters ───────────────────────────────────────────────────

# 16-bit limbs. A 31-bit value needs 2 limbs. A 16-bit limb fits in the
# field with room for the sum of two limbs (32 bits) and the product of two
# limbs (32 bits).
LIMB_BITS = 16
LIMB_MASK = (1 << LIMB_BITS) - 1
LIMBS_PER_VALUE = 2  # 31 bits / 16 bits = 2


# ── Limb decomposition ────────────────────────────────────────────────────

def limb_decompose(value: int, limb_bits: int = LIMB_BITS,
                   n_limbs: int = LIMBS_PER_VALUE) -> List[int]:
    """Split a value into limbs, least-significant first.

    value = Σ limb_i · 2^(i · limb_bits)

    Each limb is in [0, 2^limb_bits). The reconstruction is exact.
    """
    if value < 0:
        raise ValueError(f"value must be >= 0, got {value}")
    mask = (1 << limb_bits) - 1
    limbs = []
    for i in range(n_limbs):
        limbs.append((value >> (i * limb_bits)) & mask)
    return limbs


def limb_recompose(limbs: List[int], limb_bits: int = LIMB_BITS) -> int:
    """Put the limbs back together. The inverse of limb_decompose."""
    value = 0
    for i, limb in enumerate(limbs):
        value |= limb << (i * limb_bits)
    return value


def limb_in_range(limb: int, limb_bits: int = LIMB_BITS) -> bool:
    """True when the limb is in [0, 2^limb_bits)."""
    return 0 <= limb < (1 << limb_bits)


# ── The range check ───────────────────────────────────────────────────────

def range_check(value: int, max_bits: int = 31) -> Tuple[bool, List[int]]:
    """Prove that value < 2^max_bits.

    Returns (ok, limbs). The limbs are the decomposition; the caller can
    use them to prove the reconstruction in-circuit.

    A value that does not fit is refused, not wrapped.
    """
    if value < 0:
        return False, []
    if value >= (1 << max_bits):
        return False, []
    limbs = limb_decompose(value)
    # Every limb must be in range.
    for limb in limbs:
        if not limb_in_range(limb):
            return False, limbs
    # The reconstruction must equal the original.
    if limb_recompose(limbs) != value:
        return False, limbs
    return True, limbs


def prove_reduction(product: int, modulus: int = KOALABEAR_P) -> Tuple[int, int]:
    """Prove that product = quotient · modulus + remainder, with remainder < modulus.

    Returns (quotient, remainder). The circuit checks:
        product == quotient · modulus + remainder
        remainder < modulus

    This is the reduction proof. Without it, a product that wraps is
    indistinguishable from one that does not.
    """
    if product < 0:
        raise ValueError(f"product must be >= 0, got {product}")
    quotient, remainder = divmod(product, modulus)
    return quotient, remainder


def prove_reduction_holds(product: int, quotient: int, remainder: int,
                          modulus: int = KOALABEAR_P) -> bool:
    """Verify the reduction proof: product == quotient · modulus + remainder.

    The circuit checks this identity. If it holds and remainder < modulus,
    the reduction is correct.
    """
    if remainder < 0 or remainder >= modulus:
        return False
    return product == quotient * modulus + remainder


# ── The full range discipline ─────────────────────────────────────────────

def check_all_in_range(values: List[int], max_bits: int = 31) -> Tuple[bool, List[str]]:
    """Check every value in a list. Returns (ok, failures).

    A failure names the value and why it failed. The circuit refuses the
    witness if any value is out of range.
    """
    failures: List[str] = []
    for i, v in enumerate(values):
        ok, _ = range_check(v, max_bits)
        if not ok:
            failures.append(f"value[{i}] = {v} is not in [0, 2^{max_bits})")
    return len(failures) == 0, failures


if __name__ == "__main__":
    # A value that fits.
    v = 12345
    ok, limbs = range_check(v)
    print(f"value {v}: in range = {ok}, limbs = {limbs}")
    print(f"  reconstruction: {limb_recompose(limbs)} == {v}: {limb_recompose(limbs) == v}")

    # A value that does not fit.
    v_big = 2**31
    ok, limbs = range_check(v_big)
    print(f"value {v_big}: in range = {ok} (should be False)")

    # A reduction proof.
    a = 1_000_000
    b = 1_000_000
    product = a * b
    q, r = prove_reduction(product)
    print(f"\nproduct {product} = {q} · {KOALABEAR_P} + {r}")
    print(f"  reduction holds: {prove_reduction_holds(product, q, r)}")
    print(f"  remainder in range: {r < KOALABEAR_P}")

    # A wrong reduction.
    print(f"  wrong quotient: {prove_reduction_holds(product, q + 1, r)}")
