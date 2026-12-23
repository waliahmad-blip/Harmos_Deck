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
    assert len(pr.root0) == 192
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


# --- KUN-FL L3: pin this file to the BASE-FIELD v4 entry points ---
# kun_fl_install.ON is now True, so the shipped v4 names (and the batched.py
# wrappers that delegate to them) route to the LIFTED path (element-valued
# fold/combine, rho as an element, wire v5). This file characterises BASE-FIELD
# v4 semantics, so it is pinned to the *_legacy twin.
import sys as _v4_sys
import pytest as _v4_pytest

_V4_PINS = ("batched_prove_v4", "batched_verify_v4", "serialize_v4", "deserialize_v4",
            "_fold", "_combine_ext")


def _v4_targets():
    _g = globals()
    _c = [_v4_sys.modules.get("harmos.lib.kun.batched_v4")]
    for _n in ("B", "_B", "B4", "V4", "batched_v4", "module"):
        _c.append(_g.get(_n))
    for _o in list(_g.values()):
        if hasattr(_o, "serialize_v4_legacy") and hasattr(_o, "batched_prove_v4_legacy"):
            _c.append(_o)
    _seen, _out = set(), []
    for _o in _c:
        if _o is None or id(_o) in _seen:
            continue
        if hasattr(_o, "serialize_v4_legacy"):
            _seen.add(id(_o))
            _out.append(_o)
    return _out


@_v4_pytest.fixture(autouse=True)
def _v4_pin_base_field_legacy(monkeypatch):
    for _o in _v4_targets():
        for _b in _V4_PINS:
            _leg = getattr(_o, _b + "_legacy", None)
            if _leg is not None:
                monkeypatch.setattr(_o, _b, _leg, raising=False)
