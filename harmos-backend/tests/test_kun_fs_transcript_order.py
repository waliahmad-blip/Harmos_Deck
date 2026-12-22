"""1.5 premise: the challenge draws happen in transcript order."""
import importlib.util
import pathlib

TOOL = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "fs_transcript_order_audit.py"
SPEC = importlib.util.spec_from_file_location("fsorder", str(TOOL))
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)


def test_order_audit_passes():
    rec = M.audit()
    assert rec["all_checks_pass"] is True, rec["checks"]
    assert rec["sequence"][0] == "rho_base_ext34"
    assert rec["sequence"].count("rho_q_ext34") == 2
    assert rec["sequence"].count("rho_base_ext34") == 1
    assert rec["sequence"] == rec["expected"], "sequence must match exactly"
    assert rec["sequence"].count("alpha_ext34") == rec["rounds"] * 3


def test_sequence_is_deterministic():
    a = M.observed_order()
    b = M.observed_order()
    assert [e["fn"] for e in a] == [e["fn"] for e in b]


def test_record_on_disk_matches():
    import json
    p = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "fs_transcript_order_audit_record.json"
    disk = json.loads(p.read_text())
    live = M.audit()
    assert disk["sequence"] == live["sequence"]
    assert disk["all_checks_pass"] is True
