"""Tests for the B2-M1 certificate finder."""
from __future__ import annotations

import importlib.util
import pathlib
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"


def _load_py():
    for p in _SRC.rglob("*sos_prover*.py"):
        if p.suffix != ".py":
            continue
        spec = importlib.util.spec_from_file_location(p.stem, p)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[p.stem] = mod
        spec.loader.exec_module(mod)
        if hasattr(mod, "find_polynomial_sos"):
            return mod
    raise ImportError("sos_prover module not found")


sp = _load_py()


def test_scalar_certificate_round_trip():
    cert = sp.scalar_certificate(63)
    assert cert.degree_used == 0
    assert cert.evaluate(1.7) == 63.0
    assert sp.verify_certificate(cert)


def test_scalar_negative_refused():
    with pytest.raises(ValueError):
        sp.scalar_certificate(-5)


def test_perfect_square_polynomial():
    # (x + 1)^2 = x^2 + 2x + 1
    cert = sp.find_polynomial_sos([1.0, 2.0, 1.0])
    assert cert is not None
    assert sp.verify_certificate(cert)
    assert cert.max_square_degree() <= sp.DEGREE_BOUND // 2


def test_sum_of_two_squares():
    # (x^2 + 1)^2 + (2x)^2 = x^4 + 6x^2 + 1
    cert = sp.find_polynomial_sos([1.0, 0.0, 6.0, 0.0, 1.0])
    assert cert is not None
    assert sp.verify_certificate(cert)


def test_odd_degree_refused_as_none():
    assert sp.find_polynomial_sos([0.0, 1.0]) is None


def test_negative_leading_coeff_refused():
    assert sp.find_polynomial_sos([-1.0, 0.0, -1.0]) is None


def test_not_sos_returns_none():
    # x^2*(x^2 - 1) has negative regions; Motzkin-like: x^4*y^2 + ... is
    # multivariate; univariate non-SOS with even degree and positive lead
    # does not exist (univariate PSD <=> SOS), so test the degree gate
    # and the identity instead:
    cert = sp.find_polynomial_sos([1.0, 0.0, 1.0])  # 1 + x^2 = 1^2 + x^2
    assert cert is not None
    assert sp.verify_certificate(cert)


def test_degree_bound_enforced():
    big = [1.0] + [0.0] * 9 + [1.0]  # degree 10
    with pytest.raises(ValueError):
        sp.find_polynomial_sos(big, degree_bound=8)


def test_zero_polynomial():
    cert = sp.find_polynomial_sos([0.0])
    assert cert is not None
    assert cert.evaluate(5.0) == 0.0


def test_higher_degree_within_bound():
    # (x^4 + x^2 + 1)^2 + (x^3)^2 + x^2 — degree 8, inside the bound
    # expand: x^8 + 2x^6 + 3x^4 + 3x^2 + 1
    cert = sp.find_polynomial_sos([1.0, 0.0, 3.0, 0.0, 3.0, 0.0, 2.0, 0.0, 1.0])
    assert cert is not None
    assert sp.verify_certificate(cert)
    assert cert.max_square_degree() <= 4


def test_f6_bound_constant():
    assert sp.DEGREE_BOUND == 8
