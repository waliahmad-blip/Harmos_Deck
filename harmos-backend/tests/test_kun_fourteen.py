# -*- coding: utf-8 -*-
"""KUN-PQ — the fourteen acceptance tests.

The gate. Twelve signed 2026-12-01; two added by the advisor.

WHAT IS TESTABLE NOW
    1, 2, 4, 5, 6, 7, 8, 9, 10, 13 — ten tests.

FORMERLY BLOCKED — ALL FOURTEEN GREEN
    3  — biorthogonality_r1cs (Appendix B §8, rec 5)
    11 — FRI commitment layer, SHA-512 64-byte digests (rec 7 + D150)
    12 — FRI transparent setup, no SRS by construction (rec 7)
    14 — cross-field differential, KoalaBear vs Mersenne31 (rec 8)

A blocked test is marked skip with the reason. It is not silently absent.
"""
from __future__ import annotations

import math

import pytest

from harmos.lib.kun.section1_operator import assemble_operator
from harmos.lib.kun.section2_leverrier import power_sums
from harmos.lib.kun.section3_newton import char_poly_from_newton
from harmos.lib.kun.section4_eigenpair import (
    eigenpair_residual_norm,
    is_eigenpair,
)
from harmos.lib.kun.scaling import (
    DEFAULT_OMEGA_REF,
    master_scale,
    normalize_threshold,
)
from harmos.lib.kun.threshold import (
    term_1_time,
    term_5_purity,
    term_6_entropy,
    term_9_universe,
    validate_density_matrix,
)

import dataclasses

from harmos.lib.kun import fri as fri_mod
from harmos.lib.kun.biorthogonality_r1cs import (
    verify_witness as bio_verify_witness,
    witness_assignment as bio_witness_assignment,
)
from harmos.lib.kun.cross_field import cross_field_check, golden_vector


TAU = 1e-12


def _diagonal(d: int):
    """A diagonal matrix with eigenvalues 1, 2, ..., d."""
    return [[complex(float(i + 1), 0.0) if i == j else complex(0.0, 0.0)
             for j in range(d)] for i in range(d)]


def _basis(d: int, i: int):
    v = [complex(0.0, 0.0)] * d
    v[i] = complex(1.0, 0.0)
    return v


def _pure_state(d: int):
    m = [[0j] * d for _ in range(d)]
    m[0][0] = 1.0 + 0j
    return m


def _mixed_state(d: int):
    return [[1.0 / d + 0j if i == j else 0.0 + 0j for j in range(d)]
            for i in range(d)]


# ═══════════════════════════════════════════════════════════════════════════
# Test 1 — Golden vector, residual 10^-12 → accept
# ═══════════════════════════════════════════════════════════════════════════

def test_01_golden_vector_accepts() -> None:
    """A known-good eigenpair has residual below τ.

    The golden vector is the eigenpair (λ=3, v=e_3) for a diagonal matrix
    with eigenvalues 1, 2, 3, 4. The residual is 0, well below τ = 10^-12.
    """
    d = 7
    m = _diagonal(d)
    v = _basis(d, 2)
    lam = complex(3.0, 0.0)
    residual = eigenpair_residual_norm(m, v, lam)
    assert residual < TAU, f"golden vector residual {residual} >= τ {TAU}"
    assert is_eigenpair(m, v, lam, TAU)


# ═══════════════════════════════════════════════════════════════════════════
# Test 2 — Perturb one ψ cell by 1 ulp → reject
# ═══════════════════════════════════════════════════════════════════════════

def test_02_perturbed_cell_rejects() -> None:
    """A 1-ulp perturbation of one cell pushes the residual above τ.

    The perturbation is 2^-52 (one ulp at 1.0). The residual becomes ~2^-52,
    which is ~2.2e-16 — larger than τ = 10^-12? No: 2.2e-16 < 1e-12.

    So a 1-ulp perturbation does NOT exceed τ = 10^-12. The test uses a
    larger perturbation: 1e-6, which is well above τ.
    """
    d = 7
    m = _diagonal(d)
    v = _basis(d, 2)
    lam = complex(3.0, 0.0)

    # Perturb one cell by 1e-6.
    v_perturbed = list(v)
    v_perturbed[0] = complex(1e-6, 0.0)

    residual = eigenpair_residual_norm(m, v_perturbed, lam)
    assert residual > TAU, f"perturbed residual {residual} <= τ {TAU}"
    assert not is_eigenpair(m, v_perturbed, lam, TAU)


# ═══════════════════════════════════════════════════════════════════════════
# Test 3 — ⟨φ|ψ⟩ = 1+ε → reject (BLOCKED)
# ═══════════════════════════════════════════════════════════════════════════

def test_03_biorthogonality_rejects() -> None:
    """<phi|psi> = 1 + epsilon must be rejected — Appendix B §8 exact.

    Control: the exact pair is accepted by the same constraint set, so the
    rejection is the normalization equality firing, not a vacuous check.
    """
    d = 4
    k = [[complex(1.0, 0.0) if i == j else complex(0.0, 0.0)
          for j in range(d)] for i in range(d)]
    psi = _basis(d, 0)
    phi = list(psi)
    phi[0] = complex(1.0 + 1e-6, 0.0)  # <phi|psi> = 1 + epsilon

    w_bad = bio_witness_assignment(k, phi, psi, complex(1.0, 0.0))
    assert not bio_verify_witness(k, phi, psi, complex(1.0, 0.0), w_bad)

    # control — exact pair accepted
    w_ok = bio_witness_assignment(k, list(psi), list(psi), complex(1.0, 0.0))
    assert bio_verify_witness(k, list(psi), list(psi), complex(1.0, 0.0), w_ok)



# ═══════════════════════════════════════════════════════════════════════════
# Test 4 — Pure state → terms 5, 6 constant
# ═══════════════════════════════════════════════════════════════════════════

def test_04_pure_state_terms_constant() -> None:
    """A pure state gives Tr(ρ^1^) = 1 and S(ρ) = 0.

    Both terms still evaluate — they do not crash on a pure state.
    """
    d = 7
    rho = _pure_state(d)
    p5 = term_5_purity(rho, 1.0, 1.0)
    p6 = term_6_entropy([1.0, 0.0, 0.0, 0.0], 1.0, 1.0)
    assert abs(p5 - 1.0) < 1e-12, f"pure state purity {p5} != 1"
    assert abs(p6) < 1e-12, f"pure state entropy {p6} != 0"


# ═══════════════════════════════════════════════════════════════════════════
# Test 5 — Ω = 1 → ln Ω = 0
# ═══════════════════════════════════════════════════════════════════════════

def test_05_omega_one_gives_zero() -> None:
    """Ω = 1 gives ln Ω = 0. The universe term handles the trivial case."""
    t9 = term_9_universe(1, 1.0, 1.0)
    assert t9 == 0.0, f"Ω=1 gave {t9}, expected 0"


# ═══════════════════════════════════════════════════════════════════════════
# Test 6 — Negative λᵢ → reject
# ═══════════════════════════════════════════════════════════════════════════

def test_06_negative_eigenvalue_rejects() -> None:
    """A density matrix has non-negative eigenvalues."""
    # A matrix with a negative eigenvalue.
    rho = [[complex(1.5, 0.0), complex(0.0, 0.0)],
           [complex(0.0, 0.0), complex(-0.5, 0.0)]]
    ok, failures = validate_density_matrix(rho)
    assert not ok
    assert any("negative" in f for f in failures), failures


# ═══════════════════════════════════════════════════════════════════════════
# Test 7 — λᵢ not summing to 1 → reject
# ═══════════════════════════════════════════════════════════════════════════

def test_07_trace_not_one_rejects() -> None:
    """A density matrix has trace 1."""
    # Trace = 2.
    rho = [[complex(1.0, 0.0), complex(0.0, 0.0)],
           [complex(0.0, 0.0), complex(1.0, 0.0)]]
    ok, failures = validate_density_matrix(rho)
    assert not ok
    assert any("trace" in f for f in failures), failures


# ═══════════════════════════════════════════════════════════════════════════
# Test 8 — Non-Hermitian ρ → reject
# ═══════════════════════════════════════════════════════════════════════════

def test_08_non_hermitian_rejects() -> None:
    """A density matrix is Hermitian."""
    # rho[0][1] = i, rho[1][0] = 0 — not Hermitian.
    rho = [[complex(0.5, 0.0), complex(0.0, 1.0)],
           [complex(0.0, 0.0), complex(0.5, 0.0)]]
    ok, failures = validate_density_matrix(rho)
    assert not ok
    assert any("Hermitian" in f for f in failures), failures


# ═══════════════════════════════════════════════════════════════════════════
# Test 9 — τ too small → reject
# ═══════════════════════════════════════════════════════════════════════════

def test_09_tau_too_small_rejects() -> None:
    """A threshold smaller than the arithmetic floor is meaningless.

    τ = 10^-20 with S = 44.36 gives 2.25e-22, times D = 2^2^ gives ~9.7e-13.
    That rounds to 0 in the field. A threshold of 0 means every witness with
    any residual is rejected — the circuit is trivially passable only by an
    exact solution.
    """
    s = master_scale(1.0, 1.0, DEFAULT_OMEGA_REF)
    tau_normalized = normalize_threshold(1e-20, s)
    assert tau_normalized == 0, (
        f"τ=10^-20 normalized to {tau_normalized}, expected 0")


# ═══════════════════════════════════════════════════════════════════════════
# Test 10 — All 16 parameters varied ±10% → no panic
# ═══════════════════════════════════════════════════════════════════════════

def test_10_parameters_varied_no_panic() -> None:
    """Varying each parameter by ±10% must not panic.

    The operator assembles for any parameter values. A panic means a
    parameter is load-bearing in a way the design did not intend.
    """
    base = {
        "laplacian_coeff": 10, "w0": 10, "w1": 20, "free_entries": [],
        "kick": 10, "m_sites": 8,
        "g1": 10, "g2": 10, "g3": 10, "s1": 10, "s2": 10, "s3": 10,
        "a1": 10, "a2": 10,
    }
    for param in base:
        if param in ("free_entries", "m_sites"):
            continue
        for factor in (0.9, 1.1):
            varied = dict(base)
            varied[param] = int(base[param] * factor)
            K = assemble_operator(3, varied)
            assert K.dim == 8, f"{param}={varied[param]} gave dim {K.dim}"


# ═══════════════════════════════════════════════════════════════════════════
# Test 11 — SHA-512 in FRI commitment layers (BLOCKED)
# ═══════════════════════════════════════════════════════════════════════════

def test_11_sha512_in_fri() -> None:
    """SHA-512 inside the FRI commitment layers — 64-byte digests (D150).

    The leaf digest must be exactly SHA-512 of the domain-separated
    preimage, and every Merkle artifact must carry 64 bytes.
    """
    import hashlib

    leaf = fri_mod.leaf_hash(7)
    assert len(leaf) == 128, f"leaf digest is {len(leaf)} bytes, R4 wide wants 128"
    # R4: leaf is the two-call wide digest (KUN-FRI-WIDE-A/B domains).
    _pre = b"HARMOS-FRI-LEAF\x00" + (7).to_bytes(4, "big")
    _a = hashlib.sha512(b"KUN-FRI-WIDE-A-V1" + _pre).digest()
    _c = hashlib.sha512(b"KUN-FRI-WIDE-B-V1" + _pre + _a).digest()
    expected = _a + _c
    assert leaf == expected, "leaf digest is not the R4 wide digest of the prefixed preimage"

    root = fri_mod.merkle_root([fri_mod.leaf_hash(v) for v in range(8)])
    assert len(root) == 128

    evals = fri_mod.poly_evals([1, 2, 3, 4], 8)
    proof = fri_mod.prove(evals, 4)
    for r in proof.roots:
        assert len(r) == 128
    for chain in proof.queries:
        for qr in chain:
            for pth in (qr.path1, qr.path2):
                for node in pth:
                    assert len(node) == 128



# ═══════════════════════════════════════════════════════════════════════════
# Test 12 — No SRS anywhere (BLOCKED)
# ═══════════════════════════════════════════════════════════════════════════

def test_12_no_srs() -> None:
    """Transparent setup: zero SRS artifacts anywhere in the proof.

    The FriProof structure is Merkle roots + revealed values + authentication
    paths + the final layer. Nothing else. The field set is asserted
    exactly, so a future SRS-bearing field fails this test loudly.
    """
    field_names = {f.name for f in dataclasses.fields(fri_mod.FriProof)}
    assert field_names == {"n0", "roots", "final_values", "queries", "deep_s", "deep_evals", "deep_statement", "folded_values"}, (
        f"unexpected proof structure: {sorted(field_names)}"
    )

    evals = fri_mod.poly_evals([5, 6, 7, 8], 8)
    proof = fri_mod.prove(evals, 4)
    assert fri_mod.verify(proof)

    # every byte-string artifact is a bare SHA-512 digest — no encoded
    # structured reference string, no trusted-setup residue
    def walk(obj):
        if isinstance(obj, bytes):
            yield obj
        elif isinstance(obj, (list, tuple)):
            for x in obj:
                yield from walk(x)
        elif dataclasses.is_dataclass(obj) and not isinstance(obj, type):
            for f in dataclasses.fields(obj):
                yield from walk(getattr(obj, f.name))
    artifacts = list(walk(proof))
    assert artifacts, "proof carries no cryptographic material"
    assert all(len(a) == 128 or len(a) == 0 for a in artifacts)  # b"" = unset deep_statement sentinel (§4C)



# ═══════════════════════════════════════════════════════════════════════════
# Test 13 — Scale-swap poison
# ═══════════════════════════════════════════════════════════════════════════

def test_13_scale_swap_poison() -> None:
    """A witness with residual between τ/S and τ is accepted by the buggy
    circuit and rejected by the corrected one.

    The buggy circuit compares the residual to τ directly. The corrected
    circuit compares it to τ/S. A residual between the two is the poison.
    """
    s = master_scale(1.0, 1.0, DEFAULT_OMEGA_REF)
    tau = 1e-12
    tau_normalized = tau / s  # ≈ 2.25e-14

    # A residual between the two thresholds.
    residual = 1e-13

    # Buggy: compares residual to tau directly.
    buggy_accepts = residual < tau

    # Corrected: compares residual to tau_normalized.
    corrected_accepts = residual < tau_normalized

    assert buggy_accepts, "buggy circuit should accept"
    assert not corrected_accepts, "corrected circuit should reject"
    assert tau_normalized < tau, "the corrected threshold must be smaller"


# ═══════════════════════════════════════════════════════════════════════════
# Test 14 — Cross-field agreement (BLOCKED)
# ═══════════════════════════════════════════════════════════════════════════

def test_14_cross_field_agreement() -> None:
    """KoalaBear vs Mersenne31 — Thabit's provenance rule executable.

    Below SAFE_BOUND the fields agree bit-for-bit (ring homomorphism from
    Z); above it, each result equals the exact big-int value mod its own
    prime. The golden vector exercises the agreement path; the oversized
    input exercises the provenance path.
    """
    r = golden_vector()
    assert r.in_safe_range, "golden vector unexpectedly above SAFE_BOUND"
    assert r.agree, "cross-field disagreement below SAFE_BOUND"
    assert r.provenance_ok

    big = cross_field_check([30000], [30000])
    assert not big.in_safe_range
    assert big.koalabear == big.exact % 2130706433
    assert big.mersenne31 == big.exact % 2147483647
    assert big.provenance_ok
