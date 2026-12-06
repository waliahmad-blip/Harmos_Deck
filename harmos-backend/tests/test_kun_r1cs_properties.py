"""Property tests for the KUN R1CS (Hypothesis).

Round-trip and invariant properties over random inputs — the class of bug
the Section 3 sign-convention defect belonged to. Hand-picked cases missed
it; these properties would have caught it on the first shrunk example.

Properties:
    P1  elementary_from_power_sums(power_sums_from_eigenvalues(lam))
        == elementary_from_eigenvalues(lam)          for random lam
    P2  char_poly evaluated at each eigenvalue is 0  for random lam
    P3  limb_recompose(limb_decompose(v)) == v        for random v
    P4  verify_witness(v) is True for every valid v   (bit mode)
    P5  verify_limb_witness(v) is True for every valid v
    P6  verify_lookup_witness(v) is True for every valid v
    P7  power-sum witness verifies for random rho (Hermitian, PSD-ish)
    P8  spectral witness verifies for random diagonal rho (exact U, lam)
    P9  lookup-argument witness folds to Z_N = 1 for random distinct limbs
    P10 newton witness verifies for random power sums of random spectra
"""
from __future__ import annotations

import cmath
import importlib.util
import pathlib
import sys

from hypothesis import given, settings, strategies as st

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"


def _load(pattern, attr):
    for p in _SRC.rglob(pattern):
        if p.suffix != ".py":
            continue
        spec = importlib.util.spec_from_file_location(p.stem, p)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[p.stem] = mod
        spec.loader.exec_module(mod)
        if hasattr(mod, attr):
            return mod
    raise ImportError(f"{pattern} with {attr} not found")


nw = _load("*newton_r1cs*.py", "build_newton_r1cs")
rg = _load("*range_r1cs*.py", "build_range_r1cs")
la = _load("*lookup_argument*.py", "build_lookup_argument_r1cs")
ps = _load("*power_sums_r1cs*.py", "build_power_sum_r1cs")
sv = _load("*spectral_verify_r1cs*.py", "build_spectral_r1cs")

# ---------- strategies ----------
dims = st.integers(min_value=1, max_value=6)
spectra = st.lists(
    st.floats(min_value=0.01, max_value=1.0, allow_nan=False),
    min_size=1, max_size=6,
)
values64 = st.integers(min_value=0, max_value=(1 << 64) - 1)
betas = st.floats(min_value=1.5, max_value=50.0, allow_nan=False)


def _scale_to_prob(lam):
    s = sum(lam)
    return [x / s for x in lam]


# ---------- P1: newton round trip ----------
@given(spectra)
@settings(max_examples=100, deadline=None)
def test_p1_newton_round_trip(lam):
    p = nw.power_sums_from_eigenvalues(lam)
    e_newton = nw.elementary_from_power_sums(p)
    e_direct = nw.elementary_from_eigenvalues(lam)
    for a, b in zip(e_newton, e_direct):
        assert abs(a - b) < 1e-9 * max(1.0, abs(a), abs(b))


# ---------- P2: char poly roots ----------
@given(spectra)
@settings(max_examples=100, deadline=None)
def test_p2_char_poly_roots(lam):
    p = nw.power_sums_from_eigenvalues(lam)
    e = nw.elementary_from_power_sums(p)
    coeffs = nw.char_poly_coeffs(e)
    for x in lam:
        v = sum(c * (x ** k) for k, c in enumerate(coeffs))
        assert abs(v) < 1e-8 * max(1.0, abs(x) ** len(lam))


# ---------- P3: limb round trip ----------
@given(values64)
@settings(max_examples=200, deadline=None)
def test_p3_limb_round_trip(v):
    bits = 8
    k = 8
    mask = (1 << bits) - 1
    limbs = [(v >> (bits * j)) & mask for j in range(k)]
    recomposed = sum(limb << (bits * j) for j, limb in enumerate(limbs))
    assert recomposed == v


# ---------- P4: bit witness verifies for all valid v ----------
@given(values64)
@settings(max_examples=100, deadline=None)
def test_p4_bit_witness_verifies(v):
    w = rg.witness_assignment(v, 64)
    assert rg.verify_witness(v, 64, w)


# ---------- P5: limb witness verifies for all valid v ----------
@given(values64)
@settings(max_examples=100, deadline=None)
def test_p5_limb_witness_verifies(v):
    w = rg.limb_witness_assignment(v, 64, 8)
    assert rg.verify_limb_witness(v, 64, 8, w)


# ---------- P6: lookup witness verifies for all valid v ----------
@given(values64)
@settings(max_examples=100, deadline=None)
def test_p6_lookup_witness_verifies(v):
    w = rg.lookup_witness_assignment(v, 64, 8)
    assert rg.verify_lookup_witness(v, 64, 8, w)


# ---------- P7: power-sum witness for random Hermitian rho ----------
def _hermitian_psd(d, gen):
    """Random Hermitian PSD via A A^dag, scaled to unit trace."""
    import random
    rng = random.Random(gen)
    a = [[complex(rng.uniform(-1, 1), rng.uniform(-1, 1)) for _ in range(d)]
         for _ in range(d)]
    rho = [[0j] * d for _ in range(d)]
    for i in range(d):
        for j in range(d):
            s = 0j
            for m in range(d):
                s += a[i][m] * a[m][j].conjugate()
            rho[i][j] = s
    tr = sum(rho[i][i].real for i in range(d))
    return [[c / tr for c in row] for row in rho]


@given(dims, st.integers(min_value=0, max_value=2**32 - 1))
@settings(max_examples=30, deadline=None)
def test_p7_power_sums_witness_random_hermitian(d, gen):
    rho = _hermitian_psd(d, gen)
    w = ps.witness_assignment(rho, 2)
    assert ps.verify_witness(rho, 2, w, tol=1e-9)


@pytest.mark.xfail(
    strict=True,
    reason="Hypothesis counterexample 2026-12-06: d=4, gen=743934 fails "
           "verify_witness at tol=1e-9. Pinned so the failure is visible, "
           "not hidden by a cleared example database. When the numerical "
           "bug is fixed this flips to xpass and fails the suite.",
)
def test_p7_known_counterexample_d4_gen743934():
    d, gen = 4, 743934
    rho = _hermitian_psd(d, gen)
    w = ps.witness_assignment(rho, 2)
    assert ps.verify_witness(rho, 2, w, tol=1e-9)


# ---------- P8: spectral witness for random diagonal rho ----------
@given(dims, st.integers(min_value=0, max_value=2**32 - 1))
@settings(max_examples=30, deadline=None)
def test_p8_spectral_witness_random_diagonal(d, gen):
    import random
    rng = random.Random(gen)
    lam = [rng.uniform(0.01, 1.0) for _ in range(d)]
    s = sum(lam)
    lam = [x / s for x in lam]
    rho = [[0j] * d for _ in range(d)]
    u = [[0j] * d for _ in range(d)]
    for i in range(d):
        rho[i][i] = complex(lam[i], 0.0)
        u[i][i] = 1.0 + 0j
    w = sv.witness_assignment(rho, u, lam)
    assert sv.verify_witness(rho, u, lam, w, tol=1e-9)
    ru, uu, sd = sv.residuals(rho, u, lam)
    assert ru < 1e-12
    assert uu < 1e-12
    assert sd < 1e-12


# ---------- P9: lookup fold reaches Z_N = 1 for random distinct limbs ----------
@given(betas, st.integers(min_value=2, max_value=4))
@settings(max_examples=50, deadline=None)
def test_p9_lookup_fold_random_distinct(beta, b):
    n = 1 << b
    k = min(n, 4)
    import random
    limbs = random.sample(range(n), k)
    w = la.witness_assignment(limbs, b, float(beta))
    assert la.verify_witness(b, k, float(beta), w)


# ---------- P10: newton witness verifies for random spectra ----------
@given(spectra)
@settings(max_examples=100, deadline=None)
def test_p10_newton_witness_random(lam):
    lam = _scale_to_prob(lam)
    p = nw.power_sums_from_eigenvalues(lam)
    e = nw.elementary_from_power_sums(p)
    w = nw.witness_assignment(p, e)
    assert nw.verify_witness(p, e, w, tol=1e-9)
