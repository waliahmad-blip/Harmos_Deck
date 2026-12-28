"""Contract tests for the rung factory: the emitter, the manifest and the gate.

These do not re-run the twelve checks against the real rungs; that is
rung_conformance.py's job. They test the factory's own contracts: the emitter
refuses bad input, the manifest cannot drift from profile_for, and the gate
reports NOT_BUILT rather than PASS when a primitive is missing.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import subprocess

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
BACKEND = REPO / "harmos-backend"
MANIFEST = BACKEND / "dev" / "kun" / "rung_manifest.json"
CONF_PATH = BACKEND / "dev" / "kun" / "rung_conformance.py"
GEN_RUNG = REPO / "harmos-kun-rs" / "target" / "debug" / "gen_rung"
CARGO = pathlib.Path("/home/harmos/.cargo/bin/cargo")
CARGO_MANIFEST = REPO / "harmos-kun-rs" / "Cargo.toml"
PYTHON = BACKEND / ".venv" / "bin" / "python"


def _load_conformance():
    spec = importlib.util.spec_from_file_location("rung_conformance", CONF_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def _run(args, cwd=REPO):
    return subprocess.run(args, capture_output=True, text=True, cwd=str(cwd), timeout=900)


@pytest.fixture(scope="session")
def gen_rung_bin():
    if GEN_RUNG.exists():
        return GEN_RUNG
    if not CARGO.exists():
        pytest.skip("cargo not available and gen_rung not built")
    r = _run([str(CARGO), "build", "--manifest-path", str(CARGO_MANIFEST), "--bin", "gen_rung"])
    if r.returncode != 0:
        pytest.fail("cargo build --bin gen_rung failed: " + r.stderr[-2000:])
    return GEN_RUNG


def _gen(gen_rung_bin, args):
    return _run([str(gen_rung_bin)] + args)

def test_manifest_has_five_registered_rungs():
    rows = _manifest()["rungs"]
    assert [r["q_target"] for r in rows] == [2000, 10000, 20000, 50000, 100000]


def test_manifest_rows_match_profile_for():
    from harmos.lib.kun import profile_scale as ps
    for row in _manifest()["rungs"]:
        p = ps.profile_for(row["q_target"])
        for k in ("q", "n0", "degree", "lanes", "capacity", "squeezes", "out_bits"):
            assert row[k] == p[k], (row["q_target"], k)
        assert abs(row["quantum"] - p["quantum"]) < 1e-9, row["q_target"]


def test_manifest_required_query_cap_is_next_pow2():
    for row in _manifest()["rungs"]:
        want = 1
        while want < row["q"]:
            want <<= 1
        assert row["required_query_cap"] == want, row["q_target"]


def test_manifest_module_names_derive_from_capacity():
    for row in _manifest()["rungs"]:
        assert row["modules"]["digest"] == "wide_digest%d" % row["capacity"]
        assert row["modules"]["merkle"] == "merkle%d" % row["capacity"]


def test_manifest_buildable_flag_matches_global_cap():
    for row in _manifest()["rungs"]:
        want = row["required_query_cap"] <= row["global_query_cap"]
        assert row["buildable_under_global_cap"] is want, row["q_target"]


def test_manifest_on_disk_matches_a_fresh_emit(gen_rung_bin, tmp_path):
    m = tmp_path / "m.json"
    r = _gen(gen_rung_bin, ["--all", "--manifest", str(m), "--write"])
    assert r.returncode == 0, r.stderr
    fresh = json.loads(m.read_text(encoding="utf-8"))
    assert fresh["rungs"] == _manifest()["rungs"]

def test_gen_rung_refuses_a_cap_below_required(gen_rung_bin):
    r = _gen(gen_rung_bin, ["--q", "20000", "--cap", "4096"])
    assert r.returncode == 3, r.stderr
    assert "query_count_exceeds_cap" in r.stderr


def test_gen_rung_refuses_an_unknown_argument(gen_rung_bin):
    r = _gen(gen_rung_bin, ["--nope"])
    assert r.returncode == 2
    assert "unknown argument" in r.stderr


def test_gen_rung_refuses_a_missing_q(gen_rung_bin):
    r = _gen(gen_rung_bin, [])
    assert r.returncode == 2
    assert "--q" in r.stderr


def test_gen_rung_prints_without_writing(gen_rung_bin, tmp_path):
    m = tmp_path / "m.json"
    r = _gen(gen_rung_bin, ["--q", "2000", "--cap", "8192", "--manifest", str(m)])
    assert r.returncode == 0, r.stderr
    assert not m.exists()
    doc = json.loads(r.stdout)
    assert doc["q_target"] == 2000
    assert doc["status"] == "IN DEVELOPMENT"


def test_gen_rung_write_is_idempotent(gen_rung_bin, tmp_path):
    m = tmp_path / "m.json"
    a = _gen(gen_rung_bin, ["--all", "--manifest", str(m), "--write"])
    assert a.returncode == 0, a.stderr
    first = m.read_text(encoding="utf-8")
    b = _gen(gen_rung_bin, ["--all", "--manifest", str(m), "--write"])
    assert b.returncode == 0, b.stderr
    assert m.read_text(encoding="utf-8") == first


def test_gen_rung_refuses_a_manifest_disagreement(gen_rung_bin, tmp_path):
    m = tmp_path / "m.json"
    first = _gen(gen_rung_bin, ["--q", "2000", "--cap", "8192", "--manifest", str(m), "--write"])
    assert first.returncode == 0, first.stderr
    doc = json.loads(m.read_text(encoding="utf-8"))
    doc["rungs"][0]["lanes"] = doc["rungs"][0]["lanes"] + 4
    m.write_text(json.dumps(doc), encoding="utf-8")
    second = _gen(gen_rung_bin, ["--q", "2000", "--cap", "8192", "--manifest", str(m), "--write"])
    assert second.returncode == 5, second.stderr
    assert "disagrees" in second.stderr

def test_conformance_check_count_is_twelve():
    mod = _load_conformance()
    assert len(mod.CHECKS) == 12
    names = [n for n, _ in mod.CHECKS]
    assert names[0].startswith("1 ")
    assert names[-1].startswith("12 ")


def test_conformance_reports_not_built_for_an_unbuilt_rung():
    mod = _load_conformance()
    row = [r for r in _manifest()["rungs"] if r["q_target"] == 20000][0]
    ctx = mod.context(row, {"hash_ids": {}}, False)
    verdict, detail = mod.check_1_cone_full(row, ctx)
    assert verdict == mod.NOT_BUILT
    assert "wide_digest60160" in detail


def test_conformance_passes_cone_for_a_built_rung():
    mod = _load_conformance()
    row = [r for r in _manifest()["rungs"] if r["q_target"] == 2000][0]
    ctx = mod.context(row, {"hash_ids": {}}, False)
    verdict, detail = mod.check_1_cone_full(row, ctx)
    assert verdict == mod.PASS, detail


def test_conformance_ledger_passes_for_every_rung():
    mod = _load_conformance()
    for row in _manifest()["rungs"]:
        verdict, detail = mod.check_6_ledger(row, {})
        assert verdict == mod.PASS, (row["q_target"], detail)


def test_conformance_required_cap_passes_for_every_rung():
    mod = _load_conformance()
    for row in _manifest()["rungs"]:
        verdict, detail = mod.check_7_required_cap(row, {})
        assert verdict == mod.PASS, (row["q_target"], detail)


def test_conformance_ledger_fails_on_a_tampered_row():
    mod = _load_conformance()
    row = dict([r for r in _manifest()["rungs"] if r["q_target"] == 2000][0])
    row["lanes"] = row["lanes"] + 4
    verdict, detail = mod.check_6_ledger(row, {})
    assert verdict == mod.FAIL
    assert "lanes" in detail


def test_conformance_required_cap_fails_on_a_tampered_row():
    mod = _load_conformance()
    row = dict([r for r in _manifest()["rungs"] if r["q_target"] == 2000][0])
    row["required_query_cap"] = row["required_query_cap"] * 2
    verdict, detail = mod.check_7_required_cap(row, {})
    assert verdict == mod.FAIL

def test_conformance_cli_exits_zero_on_the_real_manifest():
    r = _run([str(PYTHON), str(CONF_PATH), "--no-cargo"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert "SUMMARY" in r.stdout


def test_conformance_cli_json_is_parseable():
    r = _run([str(PYTHON), str(CONF_PATH), "--no-cargo", "--json"])
    assert r.returncode == 0, r.stdout + r.stderr
    doc = json.loads(r.stdout)
    assert len(doc["results"]) == 12 * len(_manifest()["rungs"])


def test_conformance_cli_is_deterministic():
    a = _run([str(PYTHON), str(CONF_PATH), "--no-cargo", "--json"])
    b = _run([str(PYTHON), str(CONF_PATH), "--no-cargo", "--json"])
    assert a.stdout == b.stdout


def test_conformance_cli_rejects_a_missing_manifest(tmp_path):
    r = _run([str(PYTHON), str(CONF_PATH), "--manifest", str(tmp_path / "absent.json")])
    assert r.returncode == 2
    assert "no manifest" in r.stdout
