"""Pin the v4 wire format: round-trip, tamper-after-deserialize, truncation."""
import pathlib

from harmos.lib.kun import batched_v4 as V

P = V.P


def _proof():
    traces = [[(t + 1) * (i * i % 97) % P for i in range(64)] for t in range(2)]
    return V.batched_prove_v4(traces, n0=64, final_size=8, q=2, fold_factor=2)


def test_roundtrip_verifies_and_keeps_roots():
    pr = _proof()
    blob = V.serialize_v4(pr)
    back = V.deserialize_v4(blob)
    ok, why = V.batched_verify_v4(back)
    assert ok is True and why == "ok"
    assert back.root0 == pr.root0 and len(back.root0) == 192
    assert V.serialize_v4(back) == blob


def test_tamper_after_deserialize_is_rejected():
    pr = _proof()
    back = V.deserialize_v4(V.serialize_v4(pr))
    back.queries[0].terminal_values[0] = (back.queries[0].terminal_values[0] + 1) % P
    ok, why = V.batched_verify_v4(back)
    assert ok is False and why == "fold_full_tail"


def test_truncation_and_bad_magic_are_rejected():
    blob = V.serialize_v4(_proof())
    for bad in (blob[:-1], b"XXXX" + blob[4:]):
        try:
            V.deserialize_v4(bad)
            assert False, "should have raised"
        except ValueError:
            pass


def test_kat_on_disk_matches_live_serialization():
    p = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "batched_v4_wire_kat.hex"
    assert p.read_text().strip() == V.serialize_v4(_proof()).hex()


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
