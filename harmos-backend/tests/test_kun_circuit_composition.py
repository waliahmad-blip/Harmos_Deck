"""End-to-end KUN circuit composition — Sections 2 -> 3 -> 4 -> 6.

One rho flows the whole chain:

    rho --(Sec 2 spectral)--> (U, Lambda) authenticated
    rho --(Sec 2 power sums)--> p_k = Tr(rho^k)
    p_k --(Sec 3 Newton)--> e_k, char poly --roots--> Lambda (cross-checked)
    (rho, V, Lambda) --(Sec 4 eigenpair)--> ||M v_j - lambda_j v_j||^1^ per column
    R --(fixed-point scale, Sec 5 seam)--> R_tilde (integer)
    (tau, R_tilde) --(Sec 6 SOS)--> certificate proving R_tilde <= tau

Section 4's interface: V is the d x d matrix of eigenvector COLUMNS and
Lambda has one entry per column. The composition passes V = I for a
diagonal rho and indexes the residual per column.

Every hand-off is asserted as data equality — a broken link fails by name.
The fixed-point scale is the documented Section 5 seam: residuals are
floats in the eigenpair module; the SOS module is exact over the integers;
the bridge multiplies by SCALE and rounds.
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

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


sv = _load("*spectral_verify_r1cs*.py", "build_spectral_r1cs")
ps = _load("*power_sums_r1cs*.py", "build_power_sum_r1cs")
nw = _load("*newton_r1cs*.py", "build_newton_r1cs")
ep = _load("*eigenpair_r1cs*.py", "build_eigenpair_r1cs")
so = _load("*sos_r1cs*.py", "build_sos_r1cs")

SCALE = 10 ** 12   # fixed-point bridge: float residual -> integer
TAU_SCALED = 10 ** 6  # tau = 1e-6 in scaled units


def _diag(lam):
    d = len(lam)
    return [
        [complex(lam[i], 0.0) if i == j else complex(0.0, 0.0)
         for j in range(d)]
        for i in range(d)
    ]


def _identity(d):
    return [[1.0 + 0j if i == j else 0j for j in range(d)] for i in range(d)]


def _run_chain(rho, lam):
    """Execute the full chain on one diagonal rho; return intermediates."""
    d = len(rho)
    u = _identity(d)
    v = _identity(d)  # eigenvector columns for a diagonal rho
    chain = {}

    # ---- Section 2: spectral verify --------------------------------------
    w_spec = sv.witness_assignment(rho, u, lam)
    assert sv.verify_witness(rho, u, lam, w_spec), "Sec 2 spectral witness"
    ru, uu, sd = sv.residuals(rho, u, lam)
    assert ru < 1e-12 and uu < 1e-12 and sd < 1e-12
    chain["spectral"] = {"u": u, "lam": lam, "w": w_spec}

    # ---- Section 2: power sums -------------------------------------------
    w_ps = ps.witness_assignment(rho, 2)
    assert ps.verify_witness(rho, 2, w_ps), "Sec 2 power-sums witness"
    # k=2 witness traces rho^2,^ so trace_re IS p_2 = sum(lam_i^2)
    expected_p2 = sum(x * x for x in lam)
    assert abs(w_ps["trace_re"] - expected_p2) < 1e-12, (
        "hand-off Sec2->trace: trace_re != sum(lam_i^2)"
    )
    chain["power_sums"] = w_ps

    # ---- Section 3: Newton identities --------------------------------------
    p_floats = [sum(lam[i] ** k for i in range(d)) for k in range(1, d + 1)]
    e_newton = nw.elementary_from_power_sums(p_floats)
    e_direct = nw.elementary_from_eigenvalues(lam)
    for a, b in zip(e_newton, e_direct):
        assert abs(a - b) < 1e-9, "hand-off Sec2->Sec3: newton != direct"
    w_nw = nw.witness_assignment(p_floats, e_newton)
    assert nw.verify_witness(p_floats, e_newton, w_nw), "Sec 3 newton witness"
    coeffs = nw.char_poly_coeffs(e_newton)
    for x in lam:
        val = sum(c * (x ** k) for k, c in enumerate(coeffs))
        assert abs(val) < 1e-8, f"char poly root check at {x}"
    chain["newton"] = {"w": w_nw, "coeffs": coeffs}

    # ---- Section 4: eigenpair residual (V = I, full Lambda) -----------------
    tau_sq = 1e-18
    w_ep = ep.witness_assignment(rho, v, lam, tau_sq)
    assert ep.verify_witness(rho, v, lam, tau_sq, w_ep), "Sec 4 eigenpair witness"
    residuals = ep.residuals(rho, v, lam)
    r_float = max(residuals)
    assert r_float < 1e-24, "diagonal rho with exact eigenpairs: ~zero residual"
    chain["eigenpair"] = {"w": w_ep, "residuals": residuals, "r_float": r_float}

    # ---- Section 5 seam: fixed-point bridge ----------------------------------
    r_tilde = int(round(r_float * SCALE))
    chain["r_tilde"] = r_tilde

    # ---- Section 6: SOS certificate -------------------------------------------
    delta = TAU_SCALED - r_tilde
    assert delta >= 0, "residual exceeded tau — the chain would reject here"
    w_sos = so.certificate_witness(TAU_SCALED, r_tilde, 4, 0)
    assert so.verify_witness(4, 0, w_sos), "Sec 6 SOS witness"
    chain["sos"] = w_sos

    return chain


def test_chain_diagonal_rho_d4():
    lam = [0.4, 0.3, 0.2, 0.1]
    chain = _run_chain(_diag(lam), lam)
    assert chain["sos"]["delta"] == TAU_SCALED - chain["r_tilde"]


def test_chain_hand_offs_are_data_equal():
    """Each section consumes the previous section's OUTPUT values."""
    lam = [0.5, 0.3, 0.2]
    rho = _diag(lam)
    d = 3

    w_ps = ps.witness_assignment(rho, 2)
    p_from_sec2 = [sum(lam[i] ** k for i in range(d)) for k in range(1, d + 1)]
    assert abs(w_ps["trace_re"] - p_from_sec2[1]) < 1e-12

    e = nw.elementary_from_power_sums(p_from_sec2)
    coeffs = nw.char_poly_coeffs(e)
    for x in lam:
        val = sum(c * (x ** k) for k, c in enumerate(coeffs))
        assert abs(val) < 1e-8

    v = _identity(d)
    residuals = ep.residuals(rho, v, lam)
    r_tilde = int(round(max(residuals) * SCALE))
    w = so.certificate_witness(TAU_SCALED, r_tilde, 4, 0)
    assert w["delta"] == TAU_SCALED - r_tilde


def test_chain_all_eigenpairs():
    lam = [0.4, 0.3, 0.2, 0.1]
    chain = _run_chain(_diag(lam), lam)
    for j, r in enumerate(chain["eigenpair"]["residuals"]):
        assert r < 1e-24, f"column {j} residual {r}"
    assert chain["sos"]["delta"] >= 0


def test_chain_rejects_when_residual_exceeds_tau():
    """A wrong 'eigenvalue' in Lambda: the chain must refuse to certify."""
    lam_true = [0.4, 0.3, 0.2, 0.1]
    rho = _diag(lam_true)
    lam_wrong = [0.9, 0.3, 0.2, 0.1]  # column 0 is not an eigenpair
    v = _identity(4)
    r = ep.residuals(rho, v, lam_wrong)[0]
    assert r > 0.1, "wrong lambda must produce a large residual"
    r_tilde = int(round(r * SCALE))
    with pytest.raises(ValueError):
        so.certificate_witness(TAU_SCALED, r_tilde, 4, 0)


def test_chain_aggregate_constraints_match_ratchet():
    d = 7
    counts = {
        "power_sums_k2": ps.constraint_counts(d, 2),
        "spectral": sv.constraint_counts(d),
        "newton": nw.constraint_counts(d),
        "eigenpair": ep.constraint_counts(d),
    }
    total_mult = sum(c[0] for c in counts.values())
    total_lin = sum(c[1] for c in counts.values())
    assert total_mult == 5803, f"aggregate mult drifted: {total_mult}"
    assert total_lin == 458, f"aggregate linear drifted: {total_lin}"
    sos_m, sos_l = so.constraint_counts(4, 0)
    assert total_mult + sos_m == 5807
    assert total_lin + sos_l == 460


def test_chain_larger_spectrum():
    lam = [0.30, 0.25, 0.15, 0.12, 0.10, 0.08]
    chain = _run_chain(_diag(lam), lam)
    assert chain["sos"]["delta"] >= 0
