"""Constraint-count ratchet for the KUN R1CS.

Pins the exact constraint counts at the canonical dimensions. Any refactor
that silently inflates the circuit fails this gate. The counts are the
handoff's figures plus the Section 5 family:

    Section 2 power sums   d=7, k=2 : 1372 mult,  100 linear
    Section 2 spectral     d=7      : 2842 mult,  197 linear
    Section 3 newton       d=7      :   21 mult,    7 linear
    Section 4 eigenpair    d=7      : 1568 mult,  154 linear
    Section 5 bit          n=64     :   64 mult,   65 linear
    Section 5 limb         n=64,l=8 :   64 mult,   73 linear, 8 limbs
    Section 5 lookup decl  n=64,l=8 :    0 mult,    1 linear, 8 limbs
    Lookup argument        b=4      :   16 mult,   17 linear
    Honest lookup totals   n=64,b=4 :   16 mult,   33 linear, 16 slots

Changing a count here is a deliberate act: update the number, state why in
the commit message, and re-run the differential.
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


ps = _load("*power_sums_r1cs*.py", "build_power_sum_r1cs")
sv = _load("*spectral_verify_r1cs*.py", "build_spectral_r1cs")
nw = _load("*newton_r1cs*.py", "build_newton_r1cs")
ep = _load("*eigenpair_r1cs*.py", "build_eigenpair_r1cs")
rg = _load("*range_r1cs*.py", "build_range_r1cs")
la = _load("*lookup_argument*.py", "build_lookup_argument_r1cs")


# ---------- Section 2 power sums ----------
def test_ratchet_power_sums_d7_k2():
    assert ps.constraint_counts(7, 2) == (1372, 100)


def test_ratchet_power_sums_d7_k3():
    muls, _ = ps.constraint_counts(7, 3)
    assert muls == 2 * 1372


# ---------- Section 2 spectral ----------
def test_ratchet_spectral_d7():
    assert sv.constraint_counts(7) == (2842, 197)


# ---------- Section 3 newton ----------
def test_ratchet_newton_d7():
    assert nw.constraint_counts(7) == (21, 7)


def test_ratchet_newton_d9():
    assert nw.constraint_counts(9)[0] == 36


# ---------- Section 4 eigenpair ----------
def test_ratchet_eigenpair_d7():
    assert ep.constraint_counts(7) == (1568, 154)


# ---------- Section 5 range ----------
def test_ratchet_range_bit_n64():
    assert rg.constraint_counts(64) == (64, 65)


def test_ratchet_range_limb_n64_l8():
    assert rg.limb_constraint_counts(64, 8) == (64, 73, 8)


def test_ratchet_range_lookup_decl_n64_l8():
    assert rg.lookup_constraint_counts(64, 8) == (0, 1, 8)


# ---------- Lookup argument ----------
def test_ratchet_lookup_arg_b4():
    assert la.constraint_counts(4) == (16, 17)


def test_ratchet_lookup_honest_n64_b4():
    assert la.honest_lookup_totals(64, 4) == (16, 33, 16)


def test_ratchet_lookup_honest_n64_b8():
    assert la.honest_lookup_totals(64, 8) == (256, 265, 256)


# ---------- Aggregate: the whole circuit at d=7 ----------
def test_ratchet_total_mult_at_d7():
    total = (
        ps.constraint_counts(7, 2)[0]
        + sv.constraint_counts(7)[0]
        + nw.constraint_counts(7)[0]
        + ep.constraint_counts(7)[0]
    )
    assert total == 1372 + 2842 + 21 + 1568
    assert total == 5803


def test_ratchet_total_linear_at_d7():
    total = (
        ps.constraint_counts(7, 2)[1]
        + sv.constraint_counts(7)[1]
        + nw.constraint_counts(7)[1]
        + ep.constraint_counts(7)[1]
    )
    assert total == 100 + 197 + 7 + 154
    assert total == 458


# ---------- K1 step 2.0: cipher-layer structural invariants ----------
def test_ratchet_blake3_structure():
    from harmos.lib.kun.blake3_reference import IV, MSG_PERM, CHUNK
    assert len(IV) == 8
    assert len(MSG_PERM) == 16
    assert CHUNK == 1024


def test_ratchet_poseidon2_structure():
    from harmos.lib.kun.poseidon2_hb import T, RF_EXT, RP_INT, SBOX_EXP, P
    assert T == 8
    assert RF_EXT == 8
    assert RP_INT == 22
    assert SBOX_EXP == 7
    assert P == 2130706433


# ---------- P3 milestone 2: LogUp membership structural invariants ----------
def test_ratchet_logup_structure():
    from harmos.lib.kun.ml.exp_table import TABLE_SIZE, FRAC_BITS
    from harmos.lib.kun.ml.logup_membership import DEFAULT_ROUNDS
    assert TABLE_SIZE == 10 * 4096 + 1
    assert FRAC_BITS == 12
    assert DEFAULT_ROUNDS == 2


# ---------- P3 milestone 3: sumcheck engine structural invariants ----------
def test_ratchet_sumcheck_engine():
    from harmos.lib.kun.ml.sumcheck import DEGREE, EVALS_PER_ROUND
    from harmos.lib.kun.blake3_reference import (
        DERIVE_KEY_CONTEXT, DERIVE_KEY_MATERIAL, KEYED)
    assert DEGREE == 3
    assert EVALS_PER_ROUND == 4
    assert KEYED == 16 and DERIVE_KEY_CONTEXT == 32 and DERIVE_KEY_MATERIAL == 64
