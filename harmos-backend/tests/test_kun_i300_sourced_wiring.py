"""I300 sourced-wiring contract tests (turn 23).

Freezes the honest assembly: three categories with provenance, the
algebraic term exceeding 300 bits on its own, the two named gaps present,
and the provisional status never upgraded to a security claim.
"""
import importlib.util
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent


def _load_wiring():
    p = BACKEND / "dev" / "kun" / "k6_i300_sourced_wiring.py"
    spec = importlib.util.spec_from_file_location("k6wire_test", p)
    M = importlib.util.module_from_spec(spec)
    sys.modules["k6wire_test"] = M
    spec.loader.exec_module(M)
    return M


def test_three_categories_present_with_provenance():
    M = _load_wiring()
    r = M.provisional_assessment()
    cats = r["categories"]
    assert set(cats) == {"algebraic_reduction", "fri_proximity",
                         "other_interactive_events"}
    for name, c in cats.items():
        assert c.get("provenance") or c.get("base_provenance") or \
               c.get("grinding_provenance"), f"{name} lacks provenance"


def test_algebraic_term_exceeds_300_bits_individually():
    M = _load_wiring()
    r = M.provisional_assessment(300)
    alg = r["categories"]["algebraic_reduction"]
    assert alg["individually_meets_target"] is True
    assert alg["union_over_events_bits"] >= 300.0
    # the headroom claim: ~324.88 per check
    assert 320.0 <= alg["per_check_bits"] <= 330.0


def test_provisional_report_names_both_remaining_gaps():
    M = _load_wiring()
    r = M.provisional_assessment()
    gaps = r["assembly"]["remaining_gaps"]
    joined = " ".join(gaps)
    assert "fri_proximity" in joined or "ECCC" in joined
    assert "fiat_shamir" in joined or "fiat-shamir" in joined.lower()


def test_status_is_honest_provisional():
    M = _load_wiring()
    r = M.provisional_assessment()
    assert "provisional" in r["status"]
    assert "not a security proof" in r["status"]
    assert r["assembly"]["gate_verdict"].startswith("I300 figure CANNOT")


def test_wiring_pulls_from_the_gate_closing_scaffold():
    M = _load_wiring()
    thm = M._load_theorem12()
    t = thm.sourced_transcription()
    assert t.gate_can_close(), (
        "wiring must rest on the gate-closing sourced transcription")
    assert len(t.sourced()) == len(t.constants)
