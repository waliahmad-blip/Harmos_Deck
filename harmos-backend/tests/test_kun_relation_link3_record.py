"""Pin the Link-3 execution record (S40).

The delta conclusion is NOT delivered by the sampled profile; the record says
so in machine-readable form. If this goes red, do NOT fix it by claiming the
delta conclusion -- fix the record or the code.
"""
import json
import pathlib

from harmos.lib.kun.relation_link3 import link3_record


def test_l_is_trace_count_minus_one_and_not_domain_derived():
    r = link3_record()
    assert r["l_parameter"] == r["trace_count"] - 1
    assert r["l_equals_T_minus_1"] is True
    assert r["l_is_domain_derived"] is False
    assert r["l_parameter"] != r["domain_size"] - 1


def test_rho_projection_is_re_derived_and_batched_verify_agrees():
    r = link3_record()
    assert r["rho_rederived_matches"] is True
    assert r["rho_ext11_draw_len"] == 11
    assert r["batched_verify_ok"] is True
    assert r["preconditions"]["coefficient_distribution_fs_binding"]["status"] == "ENFORCED"


def test_delta_conclusion_is_explicitly_not_delivered():
    r = link3_record()
    assert r["delta_conclusion_delivered"] is False
    assert "full-opening" in r["delta_conclusion_reason"]
    assert r["figure_or_gate_change"] == "none"


def test_committed_record_on_disk_matches_the_code():
    p = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "relation_link3_record.json"
    assert p.exists()
    disk = json.loads(p.read_text())
    live = link3_record()
    for key in ("trace_count", "domain_size", "l_parameter", "l_equals_T_minus_1",
                "l_is_domain_derived", "rho_rederived_matches", "rho_ext11_draw_len",
                "batched_verify_ok", "delta_conclusion_delivered",
                "figure_or_gate_change", "calculator_l_sum_at_bci20_defaults", "instance"):
        assert disk[key] == live[key], key
    assert disk["preconditions"] == live["preconditions"]
