"""Pin the Link 3 -> Link 4 density handoff composition (S42).

Closes the missing producer for verifier_path.add_hop_from_link4 and checks the
l = T-1 invariant across the handoff. If this goes red, do not relax it.
"""
import json
import pathlib

from harmos.lib.kun.relation_link4 import link4_composition_record


def test_record_executes_and_finds_the_fri_config():
    r = link4_composition_record()
    assert r["fri_config_found"] is True
    assert r["batched_verify"]["ok"] is True
    assert r["fri_config_total_bits"] > 0


def test_l_invariant_and_validation_survive_the_handoff():
    r = link4_composition_record()
    assert r["l_invariant_held"] is True
    assert r["density_handoff_validated"] is True
    da = r["handoff_ok"]["density_aggregation"]
    assert da["l_parameter"] == da["trace_count"] - 1


def test_composition_accepts_honest_and_rejects_failed_class():
    r = link4_composition_record()
    assert r["handoff_ok"]["accepted"] is True
    assert r["handoff_ok"]["failed_classes"] == []
    assert r["handoff_with_folding_failed"]["accepted"] is False
    assert r["handoff_with_folding_failed"]["failed_classes"] == ["folding"]
    assert "union bound" in r["handoff_ok"]["bound_expression"]


def test_link5_hop_is_emitted_from_the_composed_output():
    r = link4_composition_record()
    hop = r["verifier_path_hop"]
    assert hop["source_module"] == "link4_density_processor"
    assert hop["target_module"] == "verifier_path_manifest"
    assert hop["manifest_hops"] == 1


def test_committed_record_on_disk_matches_the_code():
    p = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "relation_link4_composition_record.json"
    assert p.exists()
    disk = json.loads(p.read_text())
    live = link4_composition_record()
    for key in ("fri_config_found", "fri_config_source", "fri_config_total_bits",
                "instance", "batched_verify", "handoff_ok",
                "handoff_with_folding_failed", "verifier_path_hop",
                "l_invariant_held", "density_handoff_validated"):
        assert disk[key] == live[key], key
