"""Pin the v4 (512-bit quantum) batched path.

v4 = ext_field34 over the Harmos field + width-34 draws + HARMOS-W1536.
The v3 path is untouched; this test only drives v4.
"""
import copy
import json
import pathlib

from harmos.lib.kun import batched_v4 as V

P = V.P
T, N0, FS, Q, F = 2, 64, 8, 2, 2


def _proof():
    traces = [[(t + 1) * (i * i % 97) % P for i in range(N0)] for t in range(T)]
    return V.batched_prove_v4(traces, n0=N0, final_size=FS, q=Q, fold_factor=F)


def test_roundtrip_verifies():
    pr = _proof()
    ok, why = V.batched_verify_v4(pr)
    assert ok is True and why == "ok"
    assert len(pr.root0) == 192          # HARMOS-W1536 digest width
    assert len(pr.queries) == Q


def test_tail_tamper_is_rejected():
    pr = _proof()
    bad = copy.deepcopy(pr)
    bad.queries[0].terminal_values[0] = (bad.queries[0].terminal_values[0] + 1) % P
    ok, why = V.batched_verify_v4(bad)
    assert ok is False and why == "fold_full_tail"
    bad2 = copy.deepcopy(pr)
    bad2.queries[0].last_level[0] = (bad2.queries[0].last_level[0] + 1) % P
    ok2, why2 = V.batched_verify_v4(bad2)
    assert ok2 is False and why2 == "last_level_root"


def test_rho_is_the_coeff0_projection_of_the_width34_draw():
    pr = _proof()
    ext = V._challenge(b"kun/batch/rho", pr.root0)
    assert len(ext) == 34
    assert ext[0] == pr.rho


def test_record_on_disk_matches():
    p = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "batched_v4_record.json"
    rec = json.loads(p.read_text())
    assert rec["honest_verify"]["ok"] is True
    assert rec["tamper"]["terminal_flip"]["why"] == "fold_full_tail"
    assert rec["tamper"]["last_level_flip"]["why"] == "last_level_root"
