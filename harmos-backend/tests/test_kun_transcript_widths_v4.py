"""Pin the v4 transcript block against the CODE it describes."""
import json
import pathlib

from harmos.lib.kun import batched_v4 as V
from harmos.lib.kun import challenge_sites as CS
from harmos.lib.kun import ext_field34 as E
from harmos.lib.kun.wide_digest2304 import OUT_BYTES

JSON_PATH = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "transcript_order.json"


def _v4():
    return json.loads(JSON_PATH.read_text(encoding="utf-8"))["v4"]


def test_v4_tags_match_challenge_sites():
    roles = {c["role"]: c for c in _v4()["challenge_order"]}
    assert roles["rho_base"]["tag"] == CS.TAG_RHO_EXT34.decode()
    assert roles["rho_q"]["tag"] == CS.TAG_RHO_EXT34.decode()
    assert roles["alpha_k"]["tag"] == CS.TAG_ALPHA_EXT34.decode()
    assert all(c["width"] == 34 for c in _v4()["challenge_order"])


def test_v4_field_and_digest_match_code():
    v4 = _v4()
    assert v4["field"]["fp"] == E.FP == 3221225473
    assert v4["field"]["degree"] == E.DEG == 34
    assert v4["digest"]["root_bytes"] == OUT_BYTES == 256
    assert v4["digest"]["capacity_bits"] == 2304


def test_v4_wire_magic_matches_batched_v4():
    assert _v4()["wire_magic"] == V.MAGIC_V4.decode("latin-1")


def test_v3_block_is_untouched():
    d = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    tags = [c["tag"] for c in d["challenge_order"]]
    assert "kun/batch/rho" in tags and "kun/batch/alpha" in tags
    assert "v4" not in [c["tag"] for c in d["challenge_order"]]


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
