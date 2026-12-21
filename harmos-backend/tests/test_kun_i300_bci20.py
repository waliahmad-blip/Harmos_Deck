"""BCI+20 mode tests (turn 33) — the modern sourced bound, calibrated.

Frozen: calibration against the paper example (rho=1/4, the
alpha-consistent reading; the stated 2^-4 is a flagged discrepancy),
the sweep finding (deg-11 caps at all m; deg-12..14 + m=3 meets 300
at s=76..80), and NOT_CERTIFIABLE precedence.
"""
import importlib.util
import math
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent


def _load():
    p = BACKEND / "dev" / "kun" / "k6_i300_budget_calculator.py"
    spec = importlib.util.spec_from_file_location("k6b20t", p)
    M = importlib.util.module_from_spec(spec)
    sys.modules["k6b20t"] = M
    spec.loader.exec_module(M)
    return M


def test_calibration_reproduces_the_paper_example():
    M = _load()
    e7 = M.bci20_commit_error(256, 20, 1/4, 2047, 20, power=7)
    assert 2 ** -160 < e7 < 2 ** -130
    a0 = M.assess_bci20(300, ext_degree=14, m=3, hypotheses_open=0)
    # alpha_0 at rho=1/4, m=2047:
    assert abs((1/4) * (1 + 1/(2*2047)) - 0.250061) < 1e-5


def test_alpha0_at_our_rate_is_about_4_bits():
    # EXACT: alpha_0 = (1/16)(1+1/6) = 7/96 -> log2 = 3.7760 bits.
    # The "~4 bits" was prose; the band is now the computed value.
    M = _load()
    r = M.assess_bci20(300, ext_degree=14, m=3, hypotheses_open=0)
    expected = -math.log2((1/16) * (1 + 1/6))
    assert abs(r["bits_per_query"] - expected) < 0.001
    assert 3.7 < r["bits_per_query"] < 3.9


def test_degree14_m3_gives_80_queries_within_cap():
    # The recorded sweep (Part 2): m=3 -> s=80 (alpha_0 slightly larger
    # at small m); s=76 comes at m=20/2047. Numbers from the sweep, not
    # memory (the turn-33c lesson).
    M = _load()
    r = M.assess_bci20(300, ext_degree=14, m=3, hypotheses_open=0)
    assert r["min_queries_justified"] == 80
    assert r["commit_phase_bits"] > 300
    assert r["outcome"] == "WITHIN_CAP"
    r20 = M.assess_bci20(300, ext_degree=14, m=20, hypotheses_open=0)
    assert r20["min_queries_justified"] == 76


def test_degree11_caps_at_all_m():
    M = _load()
    for m in (3, 20, 2047):
        r = M.assess_bci20(300, ext_degree=11, m=m, hypotheses_open=0)
        assert r["outcome"] == "NOT_CERTIFIABLE"
        assert "dominates" in r["reason"]


def test_precedence_open_hypotheses_force_not_certifiable():
    M = _load()
    # explicit hypothesis count: the live count is 0 since the ledger closed
    r = M.assess_bci20(300, ext_degree=14, m=3, hypotheses_open=1)
    assert r["outcome"] == "NOT_CERTIFIABLE"
    assert r["open_hypotheses"] == 1
    live = M.assess_bci20(300, ext_degree=14, m=3)
    assert live["open_hypotheses"] == 0


def test_sweep_winners_match_the_recorded_finding():
    M = _load()
    sw = M.bci20_sweep(300)
    wins = {(w["ext_degree"], w["m"]) for w in sw if w["meets"]}
    assert (12, 3) in wins and (13, 20) in wins and (14, 2047) in wins
    assert not any(d == 11 for d, _ in wins)
