"""3.4: the seeded harness must be deterministic and match the c-curve."""
import importlib.util
import json
import pathlib

TOOL = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "k6_seeded_harness.py"
SPEC = importlib.util.spec_from_file_location("seeded_harness", str(TOOL))
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)


def test_two_runs_are_bit_identical():
    a = M.paired_support_curve()
    b = M.paired_support_curve()
    assert a == b, "seeded harness must be deterministic"


def test_different_seed_changes_the_numbers():
    a = M.paired_support_curve(seed=13)
    c = M.paired_support_curve(seed=99)
    assert a["rejection_by_delta"] != c["rejection_by_delta"]


def test_rejection_tracks_delta_within_003():
    a = M.paired_support_curve()
    for k, v in a["rejection_by_delta"].items():
        assert abs(float(k) - v) < 0.03, (k, v)


def test_record_on_disk_matches_the_harness():
    p = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "k6_seeded_harness_record.json"
    disk = json.loads(p.read_text())
    live = M.paired_support_curve()
    assert disk["rejection_by_delta"] == live["rejection_by_delta"]
    assert disk["two_runs_bit_identical"] is True
