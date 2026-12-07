"""Contract tests for the comparison gadget.

Pin: the sizing theorem (2^(K+1) < p), the constraint topology, all
boundary behaviours (below / equal / above / zero / max-gap), the
wraparound-impossibility fraud case, tamper rejection, booleanity, and
the honest bridge from the residual row.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent


def _load(name, relpath):
    spec = importlib.util.spec_from_file_location(name, BACKEND_ROOT / relpath)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def cg():
    return _load("k6_i300_compare_gadget", "dev/kun/k6_i300_compare_gadget.py")


@pytest.fixture(scope="module")
def lb():
    return _load("lb_cg", "dev/kun/k6_i300_lambda_binding.py")


@pytest.fixture(scope="module")
def rr():
    return _load("rr_cg", "dev/kun/k6_i300_residual_r1cs.py")


# ----------------------------------------------------------------------
# The sizing theorem.
# ----------------------------------------------------------------------

def test_sizing_theorem_holds(cg):
    assert (1 << (cg.K_BITS + 1)) < cg.KOALABEAR_P


def test_k_is_24(cg):
    assert cg.K_BITS == 24
    assert cg.VALUE_MAX == 1 << 24


def test_koalabear_prime_pinned(cg):
    assert cg.KOALABEAR_P == 2**31 - 2**24 + 1


# ----------------------------------------------------------------------
# Topology.
# ----------------------------------------------------------------------

def test_constraint_count_is_3k_plus_3(cg):
    # 3 reconstructions + diff_definition + 3K booleanity.
    assert len(cg.build_constraints()) == 3 * cg.K_BITS + 4


def test_variable_count_is_4_plus_3k(cg):
    assert cg.NUM_VARS == 4 + 3 * cg.K_BITS


def test_constraint_labels_are_distinct(cg):
    labels = [c.label for c in cg.build_constraints()]
    assert len(labels) == len(set(labels))
    for needle in ("sigma_reconstruct", "tau_reconstruct",
                   "diff_definition", "diff_reconstruct", "bool_s0",
                   "bool_d23"):
        assert needle in labels


# ----------------------------------------------------------------------
# Boundary behaviours.
# ----------------------------------------------------------------------

def test_below_accepts(cg):
    ok, why, _ = cg.try_build_witness(5, 10)
    assert ok and why == "ok"


def test_boundary_equality_accepts(cg):
    ok, why, _ = cg.try_build_witness(10, 10)
    assert ok and why == "ok"


def test_above_rejects(cg):
    ok, why, _ = cg.try_build_witness(11, 10)
    assert not ok


def test_zero_against_zero_accepts(cg):
    ok, why, _ = cg.try_build_witness(0, 0)
    assert ok and why == "ok"


def test_max_gap_rejects(cg):
    ok, _why, _ = cg.try_build_witness(cg.VALUE_MAX - 1, 0)
    assert not ok


def test_one_against_max_accepts(cg):
    ok, why, _ = cg.try_build_witness(1, cg.VALUE_MAX - 1)
    assert ok and why == "ok"


def test_out_of_domain_sigma_refused_at_build(cg):
    with pytest.raises(ValueError):
        cg.build_witness(cg.VALUE_MAX, 0)


def test_out_of_domain_tau_refused_at_build(cg):
    with pytest.raises(ValueError):
        cg.build_witness(0, cg.VALUE_MAX + 5)


# ----------------------------------------------------------------------
# Fraud and tamper.
# ----------------------------------------------------------------------

def test_wraparound_alias_cannot_false_accept(cg):
    """The heart of the sizing theorem: even adversarial bits cannot
    accept sigma > tau, because the alias d = tau - sigma + p needs
    sigma - tau > p - 2^K > 2^K. Exercise the widest legal gap."""
    sigma = cg.VALUE_MAX - 1
    tau = 0
    ok, _why, _ = cg.try_build_witness(sigma, tau)
    assert not ok


def test_forged_diff_bits_fail_reconstruction(cg):
    w = cg.build_witness(5, 10)
    # Corrupt d-bit 3 and compensate nowhere: reconstruction must fail.
    w[cg.IDX_D_BITS + 3] ^= 1
    ok, why = cg.satisfy(w)
    assert not ok and why == "diff_reconstruct"


def test_forged_sigma_bit_fails_reconstruction(cg):
    w = cg.build_witness(5, 10)
    w[cg.IDX_S_BITS + 2] ^= 1
    ok, why = cg.satisfy(w)
    assert not ok and why == "sigma_reconstruct"


def test_non_boolean_bit_fails(cg):
    w = cg.build_witness(5, 10)
    w[cg.IDX_T_BITS + 7] = 2
    ok, why = cg.satisfy(w)
    # tau_reconstruct precedes booleanity in constraint order.
    assert not ok and why == "tau_reconstruct"


def test_non_one_constant_fails(cg):
    w = cg.build_witness(5, 10)
    w[cg.IDX_ONE] = 9
    ok, why = cg.satisfy(w)
    assert not ok and why == "one_not_one"


def test_wrong_length_fails(cg):
    w = cg.build_witness(5, 10)[:-1]
    ok, why = cg.satisfy(w)
    assert not ok and why == "witness_len"


def test_tampered_diff_cell_fails(cg):
    w = cg.build_witness(5, 10)
    w[cg.IDX_DIFF] = (w[cg.IDX_DIFF] + 1) % cg.KOALABEAR_P
    ok, why = cg.satisfy(w)
    # diff_definition precedes diff_reconstruct.
    assert not ok and why == "diff_definition"


# ----------------------------------------------------------------------
# Bridge from the residual row.
# ----------------------------------------------------------------------

def test_to_base_checked_accepts_base_field_values(cg, lb):
    assert cg.to_base_checked(lb.ext(42)) == 42


def test_to_base_checked_refuses_extension_magnitude(cg, lb):
    hi = lb.ext_from_coeffs([1, 1] + [0] * 9)
    with pytest.raises(ValueError):
        cg.to_base_checked(hi)


def test_end_to_end_eigenvector_zero_sigma_accepts_any_tau(cg, lb, rr):
    l1 = lb.ext(4)
    l2 = lb.ext(9)
    tr = lb.ext_add(l1, l2)
    det = lb.ext_mul(l1, l2)
    M = (lb.EXT_ZERO, lb.ext_neg(det), lb.EXT_ONE, tr)
    v = rr.eigenvector_for(M, l1)
    sigma_ext = rr.residual_sigma(M, l1, v)
    sigma = cg.to_base_checked(sigma_ext)          # 0 for a true eigenvector
    assert sigma == 0
    for tau in (0, 1, cg.VALUE_MAX - 1):
        ok, why, _ = cg.try_build_witness(sigma, tau)
        assert ok and why == "ok"


def test_end_to_end_noneigenvector_boundary(cg, lb, rr):
    l1 = lb.ext(4)
    l2 = lb.ext(9)
    tr = lb.ext_add(l1, l2)
    det = lb.ext_mul(l1, l2)
    M = (lb.EXT_ZERO, lb.ext_neg(det), lb.EXT_ONE, tr)
    v = rr.eigenvector_for(M, l1)
    sigma = cg.to_base_checked(rr.residual_sigma(M, l2, v))
    assert sigma > 0
    ok_tight, _, _ = cg.try_build_witness(sigma, sigma - 1)
    ok_equal, _, _ = cg.try_build_witness(sigma, sigma)
    ok_loose, _, _ = cg.try_build_witness(sigma, sigma + 1)
    assert not ok_tight and ok_equal and ok_loose


def test_gadget_agrees_with_reference_comparison(cg):
    import random
    rng = random.Random(20261207)
    for _ in range(50):
        s = rng.randrange(0, cg.VALUE_MAX)
        t = rng.randrange(0, cg.VALUE_MAX)
        ok, _why, _ = cg.try_build_witness(s, t)
        assert ok == (s <= t), f"gadget/reference disagreement at {s},{t}"


# ----------------------------------------------------------------------
# Obligations and report.
# ----------------------------------------------------------------------

def test_open_obligations_declared(cg):
    joined = " ".join(cg.OPEN_OBLIGATIONS)
    for needle in ("projection", "size K", "deploy", "bit-cost"):
        assert needle in joined


def test_rejected_design_documented(cg):
    src = Path(cg.__file__).read_text(encoding="utf-8")
    assert "REJECTED" in src
    assert "slack" in src


def test_report_renders(cg):
    text = cg.report()
    assert "equality-accepting" in text
    assert "K = 24" in text
