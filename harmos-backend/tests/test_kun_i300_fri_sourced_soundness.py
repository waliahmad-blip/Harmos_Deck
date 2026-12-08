"""Sourced FRI soundness — contract tests (turn 24b).

Freezes the honest finding: the PROVEN Theorem 3.3 bound at 33 queries is
~2^-10.8, the repo's 2^-132 convention is the CONJECTURED bound, and the
shortfall is quantified. The test asserts the shortfall so it cannot be
silently upgraded to a claim.
"""
import importlib.util
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent


def _load():
    p = BACKEND / "dev" / "kun" / "k6_i300_fri_sourced_soundness.py"
    spec = importlib.util.spec_from_file_location("k6friso", p)
    M = importlib.util.module_from_spec(spec)
    sys.modules["k6friso"] = M
    spec.loader.exec_module(M)
    return M


def test_delta0_prime_matches_hand_computation():
    M = _load()
    r = M.sourced_fri_soundness(eta=1, log2_n=20, log2_f=30.99, ell=33)
    # (1 - 3/16 - 2/1024)/4, hand-computed
    expected = (1 - 3 / 16 - 2 / 1024.0) / 4
    assert abs(r["delta0_prime"] - expected) < 1e-12


def test_proven_bound_at_33_queries_is_about_11_bits():
    M = _load()
    r = M.sourced_fri_soundness(eta=1, log2_n=20, log2_f=30.99, ell=33)
    assert 10.0 <= r["bits_at_ell_queries"] <= 11.5, (
        f"proven bound moved: {r['bits_at_ell_queries']}")


def test_shortfall_is_quantified_and_flagged_conjecture():
    M = _load()
    cmp = M.repo_convention_vs_proven()
    assert cmp["repo_convention_bits"] == 132.0
    assert "CONJECTURE" in cmp["repo_convention_status"]
    assert 100 < cmp["shortfall_bits"] < 130, (
        f"shortfall shifted: {cmp['shortfall_bits']}")
    assert cmp["proven_queries_for_repo_bits"] > 300


def test_extension_field_fixes_commit_term_and_domain():
    M = _load()
    base = M.sourced_fri_soundness(eta=1, log2_n=24, log2_f=30.99, ell=33)
    ext = M.sourced_fri_soundness(eta=1, log2_n=24,
                                  log2_f=11 * __import__("math").log2(2130706433),
                                  ell=33)
    assert base["domain_condition_met"] is False
    assert ext["domain_condition_met"] is True
    assert ext["commit_term_bits"] > 300, (
        "extension field must make the COMMIT term negligible")
