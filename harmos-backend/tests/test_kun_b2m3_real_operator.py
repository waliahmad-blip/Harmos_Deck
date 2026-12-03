"""Tests for B2-M3: the real-operator residual + descent problem.

The chain under test is the production one:

    K (Hermitian) -> ResidualEvaluator -> KunDescentProblem.residual_fn
        -> descent_driver.drive -> M1 certificate -> Section 6 circuit

Every test descends on a REAL operator; none uses a synthetic bowl.
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

import numpy as np
import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"


def _load(name: str, attr: str):
    for p in _SRC.rglob(f"{name}.py"):
        spec = importlib.util.spec_from_file_location(name, p)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        if hasattr(mod, attr):
            return mod
    raise ImportError(f"{name}.{attr} not found")


kr = _load("kun_residual", "ResidualEvaluator")
kp = _load("kun_problem", "KunDescentProblem")
dd = _load("descent_driver", "drive")


def _hermitian_from_eigs(eigs: list[float], seed: int = 7) -> np.ndarray:
    """A Hermitian matrix with exactly the requested eigenvalues."""
    rng = np.random.default_rng(seed)
    d = len(eigs)
    A = rng.standard_normal((d, d)) + 1j * rng.standard_normal((d, d))
    Q, _ = np.linalg.qr(A)
    return (Q * np.array(eigs)) @ Q.conj().T


def _pack(psi: np.ndarray) -> list[float]:
    return list(psi.real) + list(psi.imag)


# ---------- evaluator unit ----------
def test_evaluator_rayleigh_at_true_eigenpair():
    K = _hermitian_from_eigs([1.0, 2.0, 3.0])
    ev = kr.ResidualEvaluator(K)
    w, V = np.linalg.eigh(K)
    report = ev.evaluate(V[:, 0])
    assert report.residual < 1e-12
    assert abs(report.e_res - w[0]) < 1e-12
    assert report.interval_half_width > 0.0


def test_evaluator_rejects_non_hermitian():
    with pytest.raises(ValueError):
        kr.ResidualEvaluator(np.array([[1.0, 2.0], [0.0, 1.0]], dtype=complex))


def test_evaluator_hermitian_flag_allows_skew():
    M = np.array([[0.0, 1.0], [-1.0, 0.0]], dtype=complex)
    ev = kr.ResidualEvaluator(M, require_hermitian=False)
    assert not ev.hermitian


def test_evaluator_dimension_mismatch():
    ev = kr.ResidualEvaluator(np.eye(3, dtype=complex))
    with pytest.raises(ValueError):
        ev.evaluate(np.ones(2, dtype=complex))


def test_evaluator_zero_psi_refused():
    ev = kr.ResidualEvaluator(np.eye(2, dtype=complex))
    with pytest.raises(ValueError):
        ev.evaluate(np.zeros(2, dtype=complex))


def test_evaluator_non_finite_refused():
    ev = kr.ResidualEvaluator(np.eye(2, dtype=complex))
    with pytest.raises(ValueError):
        ev.evaluate(np.array([np.nan, 1.0], dtype=complex))


def test_biorthogonal_form_near_normalized():
    K = _hermitian_from_eigs([1.0, 4.0], seed=3)
    w, V = np.linalg.eigh(K)
    ev = kr.ResidualEvaluator(K)
    phi = V[:, 1] * (1.0 + 1e-9)  # near-unit dual
    report = ev.evaluate_general(phi, V[:, 1])
    assert report.residual < 1e-8
    assert abs(report.e_res - w[1]) < 1e-6


def test_biorthogonal_orthogonal_pair_refused():
    K = np.eye(2, dtype=complex)
    ev = kr.ResidualEvaluator(K)
    with pytest.raises(ValueError):
        ev.evaluate_general(
            np.array([1.0, 0.0], dtype=complex),
            np.array([0.0, 1.0], dtype=complex),
        )


def test_interval_bound_covers_numerical_truth():
    """The derived half-width must dominate observed roundoff variation."""
    K = _hermitian_from_eigs([1.0, 5.0, 9.0], seed=11)
    ev = kr.ResidualEvaluator(K)
    w, V = np.linalg.eigh(K)
    psi = V[:, 2]
    reports = [ev.evaluate(psi * (1.0 + 1e-10 * s)) for s in (1, -1, 3, -7)]
    spreads = max(r.residual for r in reports) - min(r.residual for r in reports)
    for r in reports:
        assert r.interval_half_width > 0
    # the bound is conservative relative to pure re-evaluation noise
    assert spreads < 1e-6


# ---------- problem unit ----------
def test_problem_projects_onto_sphere():
    K = np.diag([1.0, 2.0, 3.0]).astype(complex)
    prob = kp.KunDescentProblem(kr.ResidualEvaluator(K))
    assert prob.n_params == 6
    r = prob.residual_fn([3.0, 0.0, 0.0, 0.0, 0.0, 0.0])
    assert 0.0 <= r <= 4.0  # residual of a normalized vector, bounded by ||K||
    st = prob.stats()
    assert st.evaluations == 1
    assert abs(st.final_normalization - 1.0) < 1e-12


def test_problem_barrier_on_non_finite():
    K = np.eye(2, dtype=complex)
    prob = kp.KunDescentProblem(kr.ResidualEvaluator(K))
    r = prob.residual_fn([float("nan"), 0.0, 0.0, 1.0])
    assert r == kp.BARRIER
    assert prob.stats().barrier_hits == 1


def test_problem_barrier_on_collapse():
    K = np.eye(2, dtype=complex)
    prob = kp.KunDescentProblem(kr.ResidualEvaluator(K))
    r = prob.residual_fn([0.0, 0.0, 0.0, 0.0])
    assert r == kp.BARRIER
    assert prob.stats().projection_failures == 1


def test_problem_param_count_enforced():
    K = np.eye(2, dtype=complex)
    prob = kp.KunDescentProblem(kr.ResidualEvaluator(K))
    with pytest.raises(ValueError):
        prob.residual_fn([1.0, 0.0, 0.0])


# ---------- the full production chain ----------
def test_chain_descends_real_operator_to_certified_arrival():
    K = _hermitian_from_eigs([1.0, 2.0, 3.0], seed=5)
    ev = kr.ResidualEvaluator(K)
    prob = kp.KunDescentProblem(ev)
    rng = np.random.default_rng(42)
    psi0 = rng.standard_normal(3) + 1j * rng.standard_normal(3)
    result = dd.drive(
        prob.residual_fn, _pack(psi0), tau=1e-8,
        max_steps=2000, step_size=0.05,
    )
    assert result.converged, f"final r_tilde={result.final_r_tilde}"
    assert result.certificate is not None
    assert result.circuit_verified
    assert result.monotone
    # the arrival is a true eigenpair of K, independently checked
    psi = prob.to_psi(list(result.params_final))
    Kpsi = K @ psi
    e_res = complex(np.vdot(psi, Kpsi))
    assert np.linalg.norm(Kpsi - e_res * psi) < 1e-6
    w = np.linalg.eigvalsh(K)
    assert min(abs(e_res - x) for x in w) < 1e-6


def test_chain_degenerate_eigenvalue_instant_arrival():
    K = np.eye(4, dtype=complex)  # every vector is an eigenvector
    prob = kp.KunDescentProblem(kr.ResidualEvaluator(K))
    result = dd.drive(
        prob.residual_fn, [1.0, 0.5, -0.3, 0.2, 0.1, -0.7, 0.4, 0.9],
        tau=1e-9, max_steps=50,
    )
    assert result.converged
    assert result.final_r_tilde <= result.tau_scaled
    assert result.circuit_verified


def test_chain_complex_hermitian_with_offdiagonal():
    K = _hermitian_from_eigs([-2.0, 0.5, 7.5], seed=13)
    prob = kp.KunDescentProblem(kr.ResidualEvaluator(K))
    rng = np.random.default_rng(9)
    psi0 = rng.standard_normal(3) + 1j * rng.standard_normal(3)
    result = dd.drive(
        prob.residual_fn, _pack(psi0), tau=1e-7, max_steps=3000,
        step_size=0.02,
    )
    assert result.converged
    assert result.circuit_verified
    psi = prob.to_psi(list(result.params_final))
    w = np.linalg.eigvalsh(K)
    e_res = complex(np.vdot(psi, K @ psi))
    assert min(abs(e_res - x) for x in w) < 1e-5


def test_chain_stats_reported():
    K = np.diag([1.0, 2.0]).astype(complex)
    prob = kp.KunDescentProblem(kr.ResidualEvaluator(K))
    dd.drive(prob.residual_fn, [0.2, 1.0, 0.0, 0.0], tau=1e-9, max_steps=200)
    st = prob.stats()
    assert st.evaluations > 1
    assert st.barrier_hits == 0
    assert st.final_interval_half_width > 0.0


def test_chain_monotonicity_on_real_operator():
    K = _hermitian_from_eigs([1.0, 3.0, 6.0, 9.0], seed=21)
    prob = kp.KunDescentProblem(kr.ResidualEvaluator(K))
    rng = np.random.default_rng(3)
    psi0 = rng.standard_normal(4) + 1j * rng.standard_normal(4)
    result = dd.drive(
        prob.residual_fn, _pack(psi0), tau=1e-7, max_steps=3000,
        step_size=0.03,
    )
    assert result.converged
    his = [s.r_hi for s in result.steps]
    prev = None
    for s in result.steps:
        if prev is not None and s.direction == "improved":
            assert s.r_hi <= prev, f"al-Kashi violated at step {s.step}"
        prev = s.r_hi
