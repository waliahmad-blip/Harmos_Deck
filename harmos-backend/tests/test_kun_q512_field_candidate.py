"""Pin the 512-bit QUANTUM candidate record (S43).

512-bit quantum => T = 1024 classical => commit_phase_bits > 1024 => d >= 34 over
the Harmos field FP (KoalaBear is not used). The R4 digest is 512 bits short for
512-bit quantum COLLISION resistance (BHT n/3 => n >= 1536).
"""
import importlib.util
import json
import math
import pathlib

_CALC = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "k6_i300_budget_calculator.py"
_SPEC = importlib.util.spec_from_file_location("budget_calc_t", str(_CALC))
_M = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_M)

FP = 3221225473
T = 1024


def _rec():
    p = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "k6_q512_field_candidate.json"
    return json.loads(p.read_text())


def test_polynomial_shape_and_certificate():
    r = _rec()
    poly = r["polynomial_ascending"]
    assert len(poly) == 35
    assert poly[34] == 1 and poly[1] == 1 and poly[0] == 2
    assert all(r["certificate"].values())
    assert r["degree"] == 34
    assert r["base_field"].startswith("Harmos FP")


def test_minimum_degree_over_FP_at_T1024():
    r33 = _M.assess_v2(T, log2_field=33 * math.log2(FP), field_cardinality=FP ** 33)
    r34 = _M.assess_v2(T, log2_field=34 * math.log2(FP), field_cardinality=FP ** 34)
    assert r33["outcome"] == "NOT_CERTIFIABLE"
    assert abs(float(r34["commit_phase_bits"]) - 1052.30) < 0.05
    assert r34["min_queries_justified"] == 3143
    assert r34["outcome"] == "EXCEEDS_CAP"
    assert _rec()["min_degree_clearing_commit_phase"] == 34
    assert _rec()["derived_min_queries"] == 3143


def test_adopted_count_is_not_sufficient_and_says_so():
    r = _rec()
    assert r["adopted_count"] == 1000
    assert r["adopted_count_sufficient"] is False
    assert r["derived_min_queries"] > r["adopted_count"]


def test_digest_gap_is_recorded_not_hidden():
    d = _rec()["digest_requirement"]
    assert d["required_bits"] == 1536
    assert d["r4_digest_bits"] == 1024
    assert d["gap_bits"] == 512
    assert abs(d["r4_quantum_collision_bits"] - 341.3333) < 0.001


def test_no_koalabear_in_the_candidate():
    txt = json.dumps(_rec())
    assert "Harmos FP" in txt
    assert "KoalaBear NOT used" in txt
