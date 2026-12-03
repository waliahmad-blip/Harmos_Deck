"""Tests for B2-M5: the ZK-blinded Section 6 prover/verifier."""
from __future__ import annotations

import dataclasses
import importlib.util
import json
import pathlib
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"


def _load(name: str, attr: str):
    cached = sys.modules.get(name)
    if cached is not None and hasattr(cached, attr):
        return cached
    for p in _SRC.rglob(f"{name}.py"):
        spec = importlib.util.spec_from_file_location(name, p)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        if hasattr(mod, attr):
            return mod
    raise ImportError(f"{name}.{attr} not found")


bp = _load("blinded_prover", "prove_section6")
_sos = _load("section6_sos_r1cs", "certificate_witness")
certificate_witness = _sos.certificate_witness
witness_assignment = _sos.witness_assignment
dd = _load("descent_driver", "drive")

NONCE = b"session-2026-12-03-alpha"


def _valid_witness():
    return certificate_witness(1_000_000, 999_937, 4, 0)  # delta = 63


# ---------- happy paths ----------
def test_full_mode_proof_verifies():
    proof = bp.prove_section6(_valid_witness(), 4, 0, NONCE, mode="full")
    result = bp.verify_section6(proof)
    assert result.ok, result.reasons


def test_sampled_mode_proof_verifies():
    proof = bp.prove_section6(_valid_witness(), 4, 0, NONCE, mode="sampled")
    result = bp.verify_section6(proof)
    assert result.ok, result.reasons


def test_sampled_opens_subset_and_full_opens_all():
    sampled = bp.prove_section6(_valid_witness(), 4, 0, NONCE, mode="sampled")
    full = bp.prove_section6(_valid_witness(), 4, 0, NONCE, mode="full")
    assert 0 < len(sampled.opened) < 4
    assert len(full.opened) == 4


def test_negative_product_factors_handled():
    # delta = 39 = 36 + 9 + (2 * -3)
    w = witness_assignment(100, 61, [6, 3, 0, 0], [2], [-3])
    proof = bp.prove_section6(w, 4, 1, NONCE, mode="full")
    result = bp.verify_section6(proof)
    assert result.ok, result.reasons


def test_zero_delta_works():
    w = certificate_witness(500, 500, 4, 0)  # delta = 0
    proof = bp.prove_section6(w, 4, 0, NONCE, mode="full")
    assert bp.verify_section6(proof).ok


# ---------- tamper detection ----------
def test_tampered_share_rejected():
    proof = bp.prove_section6(_valid_witness(), 4, 0, NONCE, mode="full")
    broken = dataclasses.replace(
        proof, share1={**proof.share1, "s_0": proof.share1["s_0"] + 7}
    )
    result = bp.verify_section6(broken)
    assert not result.ok
    assert any("gate" in r or "linear" in r for r in result.reasons)


def test_dropped_opened_gate_rejected():
    proof = bp.prove_section6(_valid_witness(), 4, 0, NONCE, mode="sampled")
    trimmed = dataclasses.replace(proof, opened=proof.opened[1:])
    result = bp.verify_section6(trimmed)
    assert not result.ok
    assert any("cherry-picking" in r for r in result.reasons)


def test_added_phantom_gate_rejected():
    proof = bp.prove_section6(_valid_witness(), 4, 0, NONCE, mode="sampled")
    padded = dataclasses.replace(
        proof, opened=tuple(sorted(set(proof.opened) | {3}))
    )
    result = bp.verify_section6(padded)
    assert not result.ok


def test_wrong_nonce_rejected():
    proof = bp.prove_section6(_valid_witness(), 4, 0, NONCE, mode="full")
    relabeled = dataclasses.replace(
        proof, nonce_hex=b"session-2026-12-03-beta".hex()
    )
    result = bp.verify_section6(relabeled)
    assert not result.ok


def test_corrupted_commitment_rejected():
    proof = bp.prove_section6(_valid_witness(), 4, 0, NONCE, mode="full")
    corrupted = dataclasses.replace(
        proof, commitment=bytes(b ^ 0xFF for b in proof.commitment)
    )
    result = bp.verify_section6(corrupted)
    assert not result.ok
    assert any("commitment" in r for r in result.reasons)


def test_statement_inconsistency_rejected():
    proof = bp.prove_section6(_valid_witness(), 4, 0, NONCE, mode="full")
    lied = dataclasses.replace(proof, delta=proof.delta + 1)
    result = bp.verify_section6(lied)
    assert not result.ok
    assert any("delta" in r for r in result.reasons)


def test_invalid_witness_refused_before_blinding():
    w = _valid_witness()
    w["t_sq_0"] += 1  # break the square relation
    with pytest.raises(ValueError):
        bp.prove_section6(w, 4, 0, NONCE, mode="full")


def test_bad_mode_refused():
    with pytest.raises(ValueError):
        bp.prove_section6(_valid_witness(), 4, 0, NONCE, mode="zk-all-the-way")


def test_empty_nonce_refused():
    with pytest.raises(ValueError):
        bp.prove_section6(_valid_witness(), 4, 0, b"", mode="full")


# ---------- privacy ----------
def test_published_view_omits_share2():
    proof = bp.prove_section6(_valid_witness(), 4, 0, NONCE, mode="sampled")
    published = proof.published_view()
    blob = json.dumps(published, sort_keys=True)
    assert "share2" not in published
    assert "share2" not in blob
    # the statement IS public — it must be present
    assert published["statement"]["tau"] == proof.tau


def test_shares_differ_across_sessions():
    """Same witness, different nonces -> different share1 (FS freshness)."""
    w = _valid_witness()
    p1 = bp.prove_section6(w, 4, 0, b"nonce-one", mode="full")
    p2 = bp.prove_section6(w, 4, 0, b"nonce-two", mode="full")
    assert p1.share1 != p2.share1 or p1.commitment != p2.commitment


def test_share_reconstruction_matches_witness():
    w = _valid_witness()
    proof = bp.prove_section6(w, 4, 0, NONCE, mode="full")
    for var in proof.share1:
        assert proof.share1[var] + proof.share2[var] == w[var]


# ---------- integration with the descent ----------
def test_descent_arrival_blinds_and_verifies():
    fn = lambda p: 10.0 * sum((x - 0.5) ** 2 for x in p)
    result = dd.drive(fn, [0.0, 0.0], tau=1e-5, max_steps=500)
    assert result.converged
    w = certificate_witness(result.tau_scaled, result.final_r_tilde, 4, 0)
    proof = bp.prove_section6(w, 4, 0, b"descent-arrival", mode="full")
    vr = bp.verify_section6(proof)
    assert vr.ok, vr.reasons
    assert proof.tau == result.tau_scaled
    assert proof.r_tilde == result.final_r_tilde


def test_field_bound_guard_on_absurd_values():
    # Build the huge witness DIRECTLY via witness_assignment —
    # certificate_witness would call four_square(10**460), an
    # astronomical lexicographic search (the 15-minute hang).
    # huge = 10^230; its square t_sq_0 = 10^460 exceeds FIELD_BOUND
    # (2^251 ~ 7.2e75), so split_vector must refuse.
    huge = 10 ** 230
    w = witness_assignment(10 ** 460, 0, [huge, 0, 0, 0], [], [])
    with pytest.raises(ValueError):
        bp.prove_section6(w, 4, 0, NONCE, mode="full")
