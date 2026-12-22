"""Pin the 3.6 resource-budget record (structure + generous sanity bounds)."""
import json
import pathlib

REC = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "v4_resource_budget_record.json"


def _r():
    return json.loads(REC.read_text(encoding="utf-8"))


def test_structure_and_sanity():
    r = _r()
    u = r["python_unit_costs"]
    assert 0 < u["ext_field34_mul_us"] < 20000
    assert 0 < u["hash1536_136B_us"] < 20000
    pv = r["python_prove_verify"]
    assert pv["verify_ok"] is True and pv["verify_why"] == "ok"
    assert pv["prove_ms"] > 0 and pv["verify_ms"] > 0
    assert r["wire_bytes_64_leaves"] > 1000


def test_rust_number_is_cited_not_remeasured():
    r = _r()
    c = r["rust_release_cited"]
    assert c["hashes_per_second"] == 2070106.2
    assert "wide_digest1536_record.json" in c["source"]


def test_scaling_note_forbids_reading_it_as_a_ladder_run():
    r = _r()
    assert "not a ladder-sized run" in r["scaling_note"]
