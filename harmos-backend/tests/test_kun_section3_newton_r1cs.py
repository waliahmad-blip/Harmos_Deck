"""Tests for the KUN Section 3 Newton-identity R1CS."""
from __future__ import annotations

import importlib.util
import sys
import pathlib

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"


def _load_py():
    for p in _SRC.rglob("*newton_r1cs*.py"):
        spec = importlib.util.spec_from_file_location(p.stem, p)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[p.stem] = mod
        spec.loader.exec_module(mod)
        if hasattr(mod, "build_newton_r1cs"):
            return mod
    raise ImportError("newton R1CS module not found under src/")


nw = _load_py()


def test_counts_at_d7_match_handoff():
    muls, linears = nw.constraint_counts(7)
    assert muls == 7 * 6 // 2
    assert linears == 7
    assert nw.leverrier_faddeev_cost(7) == 2401


def test_counts_at_d9_match_section_82_3():
    muls, _ = nw.constraint_counts(9)
    assert muls == 36


def test_newton_matches_direct_expansion():
    lam = [0.4, 0.3, 0.2, 0.1]
    p = nw.power_sums_from_eigenvalues(lam)
    e_newton = nw.elementary_from_power_sums(p)
    e_direct = nw.elementary_from_eigenvalues(lam)
    for a, b in zip(e_newton, e_direct):
        assert abs(a - b) < 1e-12, f"{a} vs {b}"


def test_witness_verifies_for_valid_input():
    lam = [0.5, 0.3, 0.2]
    p = nw.power_sums_from_eigenvalues(lam)
    e = nw.elementary_from_power_sums(p)
    w = nw.witness_assignment(p, e)
    assert nw.verify_witness(p, e, w)


def test_tampered_e_is_rejected():
    lam = [0.5, 0.3, 0.2]
    p = nw.power_sums_from_eigenvalues(lam)
    e = nw.elementary_from_power_sums(p)
    e[1] += 0.25
    w = nw.witness_assignment(p, e)
    assert not nw.verify_witness(p, e, w)


def test_char_poly_roots_are_the_eigenvalues():
    lam = [0.6, 0.3, 0.1]
    p = nw.power_sums_from_eigenvalues(lam)
    e = nw.elementary_from_power_sums(p)
    coeffs = nw.char_poly_coeffs(e)
    for x in lam:
        v = sum(c * (x ** k) for k, c in enumerate(coeffs))
        assert abs(v) < 1e-12, f"root {x} gives {v}"


def test_d1_is_trivial():
    p = [1.0]
    e = nw.elementary_from_power_sums(p)
    assert abs(e[0] - 1.0) < 1e-12
    muls, linears = nw.constraint_counts(1)
    assert muls == 0
    assert linears == 1


def test_zero_dimension_is_rejected():
    with pytest.raises(ValueError):
        nw.build_newton_r1cs(0)


def test_empty_p_is_rejected():
    with pytest.raises(ValueError):
        nw.elementary_from_power_sums([])


def test_e_length_mismatch_is_rejected():
    with pytest.raises(ValueError):
        nw.witness_assignment([1.0, 0.5], [1.0])
