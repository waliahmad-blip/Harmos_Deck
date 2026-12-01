# -*- coding: utf-8 -*-
"""KUN-PQ Section 3 — Newton's identities.

WHY THIS EXISTS
    Section 2 gives the power sums p_k = Tr(ρ^k). Section 3 turns them into
    the elementary symmetric polynomials e_k, which give the characteristic
    polynomial, which gives the spectrum {λᵢ}.

    The al-Karaji trade: Newton's identities are O(d²), Leverrier–Faddeev is
    O(d⁴). At d = 4 that is 10 operations instead of 256. At d = 16 it is 136
    instead of 65,536. The differential test proves both give the same
    polynomial.

THE IDENTITY
    k · e_k = Σ_{i=1}^{k} (-1)^{i-1} · e_{k-i} · p_i

    with e_0 = 1. So:
        e_1 = p_1
        e_2 = (p_1·e_1 - p_2) / 2
        e_3 = (p_1·e_2 - p_2·e_1 + p_3) / 3
        e_4 = (p_1·e_3 - p_2·e_2 + p_3·e_1 - p_4) / 4

THE CHARACTERISTIC POLYNOMIAL
    λ^d - e_1 λ^{d-1} + e_2 λ^{d-2} - ... + (-1)^d e_d

    So c_k = (-1)^k · e_k. The coefficients are real for a Hermitian ρ.

WHY THIS REPLACES THE DETERMINANT
    The docs say: "No in-circuit determinant. Lambda_i supplied as witness,
    constrained by Newton's identities: p_k = Tr(ρ^k) uniquely determines the
    characteristic polynomial — al-Karaji's sums-of-powers lineage."

    A determinant is O(d³) per evaluation and needs a division-free
    algorithm in-circuit. Newton's identities are O(d²) and need only
    multiplication and addition. That is the trade.
"""
from __future__ import annotations

from typing import List, Sequence

Complex = complex


def newton_identities(power_sums: Sequence[Complex], d: int) -> List[Complex]:
    """The elementary symmetric polynomials e_1..e_d.

    Newton's identity:
        k · e_k = Σ_{i=1}^{k} (-1)^{i-1} · e_{k-i} · p_i

    with e_0 = 1. The cost is d(d+1)/2 multiplications — O(d²).
    """
    if len(power_sums) != d:
        raise ValueError(f"need {d} power sums, got {len(power_sums)}")

    # e[0] = 1, e[k] = the k-th elementary symmetric polynomial.
    e: List[Complex] = [complex(1.0, 0.0)]
    for k in range(1, d + 1):
        acc = complex(0.0, 0.0)
        for i in range(1, k + 1):
            sign = 1.0 if (i - 1) % 2 == 0 else -1.0
            acc += sign * e[k - i] * power_sums[i - 1]
        e.append(acc / k)
    return e[1:]  # drop e_0


def char_poly_from_newton(power_sums: Sequence[Complex], d: int) -> List[Complex]:
    """The characteristic polynomial coefficients c_1..c_d.

    c_k = (-1)^k · e_k. For a Hermitian ρ, every c_k is real.

    This is the same polynomial Leverrier–Faddeev gives, at O(d²) instead of
    O(d⁴). The differential test proves they agree.
    """
    e = newton_identities(power_sums, d)
    return [((-1.0) ** k) * e[k - 1] for k in range(1, d + 1)]


def spectrum_from_char_poly(coeffs: Sequence[Complex], d: int) -> List[Complex]:
    """The roots of λ^d + c_1 λ^{d-1} + ... + c_d.

    This is a reference implementation using numpy's roots. The circuit does
    not compute roots — it supplies λ as a witness and constrains it by the
    characteristic polynomial. This function is for the differential test and
    for the golden vector.
    """
    import numpy as np

    # numpy.roots wants the leading coefficient first.
    poly = [1.0 + 0j] + [complex(c) for c in coeffs]
    roots = np.roots(poly)
    return [complex(r) for r in roots]


if __name__ == "__main__":
    from harmos.lib.kun.section2_leverrier import (
        leverrier_faddeev,
        power_sums,
    )

    d = 4
    rho_mixed = [[0.25 + 0j if i == j else 0.0 + 0j for j in range(d)]
                 for i in range(d)]

    p = power_sums(rho_mixed, d)
    print(f"power sums: {[f'{z.real:.6f}' for z in p]}")

    e = newton_identities(p, d)
    print(f"elementary symmetric: {[f'{z.real:.10f}' for z in e]}")

    c_newton = char_poly_from_newton(p, d)
    c_faddeev = leverrier_faddeev(rho_mixed, d)

    print(f"Newton coefficients:   {[f'{z.real:.10f}' for z in c_newton]}")
    print(f"Faddeev coefficients:  {[f'{z.real:.10f}' for z in c_faddeev]}")

    agree = all(abs(a - b) < 1e-12 for a, b in zip(c_newton, c_faddeev))
    print(f"AGREE: {agree}")

    roots = spectrum_from_char_poly(c_newton, d)
    print(f"spectrum: {[f'{r.real:.6f}' for r in roots]}")
    print(f"  (should be four 0.25s)")
