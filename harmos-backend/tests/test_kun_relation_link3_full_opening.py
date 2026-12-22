"""Pin the Phase-1 full-opening measurement (S41).

The full terminal opening is LIVE and LOAD-BEARING (tamper cases rejected).
The proximity/delta conclusion is NOT delivered. If a tamper case ever passes,
that is a soundness regression -- do not relax the test.
"""
import json
import pathlib

from harmos.lib.kun.relation_link3 import full_opening_record


def test_honest_proof_verifies():
    r = full_opening_record()
    assert r["honest_verify"]["ok"] is True
    assert r["honest_verify"]["why"] == "ok"


def test_per_query_opening_is_the_full_tail():
    r = full_opening_record()
    pq = r["per_query_opening"]
    assert pq["terminal_values"] == pq["expected_terminal_values"]
    assert pq["last_level_values"] == pq["expected_last_level_values"]
    assert pq["sampled_levels"] == pq["rounds"] - 2


def test_every_tamper_case_is_rejected():
    r = full_opening_record()
    assert r["all_tamper_cases_rejected"] is True
    for name, c in r["tamper_cases"].items():
        assert c["rejected"] is True, name
    assert r["tamper_cases"]["terminal_value_flip"]["reason"] == "fold_full_tail"
    assert r["tamper_cases"]["last_level_value_flip"]["reason"] == "last_level_root"


def test_proximity_argument_is_explicitly_not_delivered():
    r = full_opening_record()
    assert r["proximity_argument_delivered"] is False
    assert "proximity" in r["proximity_argument_reason"].lower()
    assert r["figure_or_gate_change"] == "none"


def test_committed_record_on_disk_matches_the_code():
    p = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "relation_link3_full_opening_record.json"
    assert p.exists()
    disk = json.loads(p.read_text())
    live = full_opening_record()
    for key in ("instance", "honest_verify", "full_terminal_opening_live",
                "per_query_opening", "tamper_cases", "all_tamper_cases_rejected",
                "proximity_argument_delivered", "figure_or_gate_change"):
        assert disk[key] == live[key], key
