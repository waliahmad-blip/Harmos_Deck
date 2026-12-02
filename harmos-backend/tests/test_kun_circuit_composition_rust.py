"""Rust-side composition mirror — the chain through the Rust CLIs.

The Python composition test (test_kun_circuit_composition.py) proves the
chain end to end in Python. This file drives the SAME chain through the
Rust differential CLIs and asserts every hand-off value matches the Python
chain's — the composition is proven in both languages, not just mirrored
in one.

Chain (identical to the Python twin):

    rho --(kun_spectral_verify_r1cs residual)--> (ru, uu, sd)
    rho --(kun_power_sum_r1cs trace)-----------> trace = p_2 = sum lam^2
    lam --(kun_newton_r1cs fromlam)------------> p_k
    p_k --(kun_newton_r1cs elementary)---------> e_k
    (rho, V=I, lam) --(kun_eigenpair_r1cs)---> per-column residuals
    max residual --(SCALE seam)----------------> r_tilde
    (tau, r_tilde) --(kun_sos_r1cs cert)-------> accept

The Python side of every comparison is the composition module's own chain
values, imported here so the two files cannot drift apart silently.
"""
from __future__ import annotations

import importlib.util
import os
import pathlib
import subprocess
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

SCALE = 10 ** 12
TAU_SCALED = 10 ** 6


def _rust_bin(name):
    for sub in ("debug", "release"):
        p = _ROOT.parent / "harmos-kun-rs" / "target" / sub / name
        if p.is_file() and os.access(p, os.X_OK):
            return p
    return None


BINS = {
    "power": _rust_bin("kun_power_sum_r1cs"),
    "spectral": _rust_bin("kun_spectral_verify_r1cs"),
    "newton": _rust_bin("kun_newton_r1cs"),
    "eigenpair": _rust_bin("kun_eigenpair_r1cs"),
    "sos": _rust_bin("kun_sos_r1cs"),
}


def _needs(name):
    return pytest.mark.skipif(
        BINS[name] is None, reason=f"{name} CLI not built"
    )


def _run(exe, *args):
    """exe is the full path to the CLI binary (tests pass BINS[name][0])."""
    return subprocess.run(
        [str(exe)] + [str(a) for a in args],
        capture_output=True, text=True, check=True,
    ).stdout.split()


def _diag(lam):
    d = len(lam)
    return [
        [complex(lam[i], 0.0) if i == j else complex(0.0, 0.0)
         for j in range(d)]
        for i in range(d)
    ]


def _identity(d):
    return [[1.0 + 0j if i == j else 0j for j in range(d)] for i in range(d)]


def _flatten(m):
    out = []
    for row in m:
        for c in row:
            out.extend([repr(c.real), repr(c.imag)])
    return out


CASES = [
    [0.4, 0.3, 0.2, 0.1],
    [0.5, 0.3, 0.2],
    [0.30, 0.25, 0.15, 0.12, 0.10, 0.08],
]


@pytest.mark.parametrize("lam", CASES)
@_needs("spectral")
def test_rust_chain_spectral_handoff(lam):
    d = len(lam)
    rho = _diag(lam)
    u = _identity(d)
    args = [str(BINS["spectral"]), "residual", str(d)]
    args += _flatten(rho)
    args += _flatten(u)
    args += [repr(x) for x in lam]
    out = _run(*args)
    rust_ru, rust_uu, rust_sd = (float(x) for x in out)
    py_ru, py_uu, py_sd = sv.residuals(rho, u, lam)
    assert abs(rust_ru - py_ru) < 1e-12
    assert abs(rust_uu - py_uu) < 1e-12
    assert abs(rust_sd - py_sd) < 1e-12
    # the chain's acceptance predicate holds on both sides
    assert rust_ru < 1e-12 and py_ru < 1e-12


@pytest.mark.parametrize("lam", CASES)
@_needs("power")
def test_rust_chain_power_sums_handoff(lam):
    d = len(lam)
    rho = _diag(lam)
    args = [str(BINS["power"]), "trace", str(d), "2"]
    args += _flatten(rho)
    out = _run(*args)
    rust_re, rust_im = float(out[0]), float(out[1])
    w = ps.witness_assignment(rho, 2)
    # the chain hand-off: trace of rho^2 IS p_2 = sum(lam_i^2)
    expected_p2 = sum(x * x for x in lam)
    assert abs(rust_re - expected_p2) < 1e-12
    assert abs(rust_re - w["trace_re"]) < 1e-12
    assert abs(rust_im) < 1e-12


@pytest.mark.parametrize("lam", CASES)
@_needs("newton")
def test_rust_chain_newton_handoff(lam):
    d = len(lam)
    # fromlam: Rust derives the power sums from the spectrum
    out = _run(str(BINS["newton"]), "fromlam", *[repr(x) for x in lam])
    rust_p = [float(x) for x in out]
    py_p = [sum(lam[i] ** k for i in range(d)) for k in range(1, d + 1)]
    for a, b in zip(rust_p, py_p):
        assert abs(a - b) < 1e-12
    # elementary: Rust derives e_k from THOSE power sums — the chain input
    out = _run(str(BINS["newton"]), "elementary", *[repr(x) for x in rust_p])
    rust_e = [float(x) for x in out]
    py_e = nw.elementary_from_power_sums(py_p)
    for a, b in zip(rust_e, py_e):
        assert abs(a - b) < 1e-9
    # closing the loop: char poly from the shared e_k vanishes at lam
    coeffs = nw.char_poly_coeffs(py_e)
    for x in lam:
        val = sum(c * (x ** k) for k, c in enumerate(coeffs))
        assert abs(val) < 1e-8


@pytest.mark.parametrize("lam", CASES)
@_needs("eigenpair")
def test_rust_chain_eigenpair_handoff(lam):
    d = len(lam)
    rho = _diag(lam)
    v = _identity(d)
    args = [str(BINS["eigenpair"]), "residual", str(d)]
    args += _flatten(rho)
    args += _flatten(v)
    args += [repr(x) for x in lam]
    out = _run(*args)
    rust_r = [float(x) for x in out]
    py_r = ep.residuals(rho, v, lam)
    for a, b in zip(rust_r, py_r):
        assert abs(a - b) < 1e-12
        assert a < 1e-24  # exact eigenpairs: ~zero residual, both sides


@pytest.mark.parametrize("lam", CASES)
@_needs("eigenpair")
@_needs("sos")
def test_rust_chain_full_composition(lam):
    """The complete chain through Rust CLIs, certified by the Rust SOS."""
    d = len(lam)
    rho = _diag(lam)
    v = _identity(d)

    # Sec 4 through Rust
    args = [str(BINS["eigenpair"]), "residual", str(d)]
    args += _flatten(rho)
    args += _flatten(v)
    args += [repr(x) for x in lam]
    rust_r = [float(x) for x in _run(*args)]
    r_float = max(rust_r)

    # Sec 5 seam
    r_tilde = int(round(r_float * SCALE))

    # Sec 6 through Rust: the certificate must accept
    out = _run(
        str(BINS["sos"]), "cert", str(TAU_SCALED), str(r_tilde), "4", "0"
    )
    assert out == ["1"], f"Rust SOS refused the chain's residual: {r_tilde}"

    # and the Python SOS agrees on the same delta
    w = so.certificate_witness(TAU_SCALED, r_tilde, 4, 0)
    assert w["delta"] == TAU_SCALED - r_tilde
    assert so.verify_witness(4, 0, w)


@_needs("sos")
def test_rust_chain_rejects_wrong_eigenvalue():
    """The negative path, through Rust: a wrong lambda must be refused."""
    lam_true = [0.4, 0.3, 0.2, 0.1]
    rho = _diag(lam_true)
    v = _identity(4)
    lam_wrong = [0.9, 0.3, 0.2, 0.1]
    args = [str(BINS["eigenpair"]), "residual", "4"]
    args += _flatten(rho)
    args += _flatten(v)
    args += [repr(x) for x in lam_wrong]
    rust_r = [float(x) for x in _run(*args)]
    r_tilde = int(round(max(rust_r) * SCALE))
    out = _run(str(BINS["sos"]), "cert", str(TAU_SCALED), str(r_tilde), "4", "0")
    assert out == ["0"], "Rust SOS accepted a residual above tau"
    with pytest.raises(ValueError):
        so.certificate_witness(TAU_SCALED, r_tilde, 4, 0)
