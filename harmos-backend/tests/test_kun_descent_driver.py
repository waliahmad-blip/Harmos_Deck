"""Tests for the B2-M2 descent driver."""
from __future__ import annotations

import importlib.util
import pathlib
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"


def _load_py():
    for p in _SRC.rglob("*descent_driver*.py"):
        if p.suffix != ".py":
            continue
        spec = importlib.util.spec_from_file_location(p.stem, p)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[p.stem] = mod
        spec.loader.exec_module(mod)
        if hasattr(mod, "drive"):
            return mod
    raise ImportError("descent_driver module not found")


dd = _load_py()


def _quadratic_bowl(center, weight=10.0):
    """Residual = weight * sum (p_i - center_i)^2 — smooth, convex."""
    def fn(params):
        return weight * sum((p - c) ** 2 for p, c in zip(params, center))
    return fn


def test_converges_on_simple_bowl():
    fn = _quadratic_bowl([0.5, 0.5])
    result = dd.drive(fn, [0.0, 0.0], tau=1e-6, max_steps=500)
    assert result.converged
    assert result.certificate is not None
    assert result.circuit_verified
    assert result.monotone


def test_arrival_certificate_balances():
    fn = _quadratic_bowl([0.3], weight=4.0)
    result = dd.drive(fn, [0.9], tau=1e-4, max_steps=500)
    assert result.converged
    delta = result.tau_scaled - result.final_r_tilde
    assert delta >= 0
    assert result.certificate.poly[0] == float(delta)


def test_monotone_interval_shrinkage():
    fn = _quadratic_bowl([1.0, 2.0, 3.0])
    result = dd.drive(fn, [0.0, 0.0, 0.0], tau=1e-5, max_steps=800)
    his = [s.r_hi for s in result.steps]
    improving = [s for s in result.steps if s.direction == "improved"]
    # every improving step's r_hi must not exceed the previous step's
    prev = None
    for s in result.steps:
        if prev is not None and s.direction == "improved":
            assert s.r_hi <= prev, f"al-Kashi violated at step {s.step}"
        prev = s.r_hi
    assert len(improving) > 3


def test_plateau_recorded_honestly():
    # a flat function: immediate plateau, honest non-convergence
    result = dd.drive(lambda p: 5.0, [0.0], tau=1e-6, max_steps=20)
    assert not result.converged
    assert result.certificate is None
    assert any(s.direction == "plateau" for s in result.steps)


def test_max_steps_exhaustion_is_honest():
    fn = _quadratic_bowl([10.0, 10.0], weight=100.0)
    result = dd.drive(fn, [0.0, 0.0], tau=1e-9, max_steps=5)
    assert not result.converged
    assert result.certificate is None
    assert len(result.steps) <= 6  # initial + 5


def test_negative_residual_refused():
    with pytest.raises(ValueError):
        dd.drive(lambda p: -1.0, [0.0], tau=1e-3, max_steps=5)


def test_bad_params_refused():
    with pytest.raises(ValueError):
        dd.drive(lambda p: 1.0, [0.0], tau=0.0, max_steps=5)


def test_step_records_carry_the_gap():
    """The muqabala residue: every step records its interval width."""
    fn = _quadratic_bowl([0.5])
    result = dd.drive(fn, [0.0], tau=1e-5, max_steps=300)
    for s in result.steps:
        assert s.r_hi >= s.r_lo
        assert s.r_hi >= s.r_tilde >= s.r_lo - 1


def test_integration_with_composition_residual():
    """Feed the composition chain's residual shape through the driver."""
    # residual = squared distance to the known spectrum point
    lam_target = 0.4
    fn = lambda p: (p[0] - lam_target) ** 2
    result = dd.drive(fn, [0.9], tau=1e-8, max_steps=1000, step_size=0.01)
    assert result.converged
    assert result.circuit_verified
    assert abs(result.params_final[0] - lam_target) < 1e-3
