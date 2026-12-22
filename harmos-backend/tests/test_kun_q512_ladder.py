"""Pin the v4 ladder over FP at the 512-bit QUANTUM target."""
import importlib.util
import json
import pathlib

_L = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "k6_q512_ladder.py"
_SPEC = importlib.util.spec_from_file_location("lad_t", str(_L))
_M = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_M)


def test_ladder_is_self_consistent():
    q, n0, d = _M.ladder_v4(1024)
    assert n0 >= q and (n0 & (n0 - 1)) == 0
    assert d >= 1


def test_record_rows_present():
    rec = _M.ladder_record()
    for k in ("300", "600", "1024"):
        assert k in rec["rows"]
    r = rec["rows"]["1024"]
    assert r["quantum_bits"] == 512.0
    q, n0, d = _M.ladder_v4(1024)
    assert (r["q"], r["n0"], r["deg"]) == (q, n0, d)


def test_record_on_disk_matches_code():
    p = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "k6_q512_ladder_record.json"
    disk = json.loads(p.read_text())
    assert disk["rows"] == _M.ladder_record()["rows"]


def test_cross_check_against_gate_ladder():
    # The gate ladder at T=300 (KoalaBear field) is (1207, 2048, 14).
    # q and n0 depend only on the rate, so the v4 ladder MUST reproduce them.
    q, n0, _ = _M.ladder_v4(300)
    assert (q, n0) == (1207, 2048)
    assert abs(_M.BITS_PER_QUERY - 0.32580773) < 1e-6
