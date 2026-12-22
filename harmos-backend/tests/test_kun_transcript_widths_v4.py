"""Pin the v4 transcript block against the CODE it describes."""
import json
import pathlib

from harmos.lib.kun import batched_v4 as V
from harmos.lib.kun import challenge_sites as CS
from harmos.lib.kun import ext_field34 as E
from harmos.lib.kun.wide_digest1536 import OUT_BYTES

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
    assert v4["digest"]["root_bytes"] == OUT_BYTES == 192
    assert v4["digest"]["capacity_bits"] == 1536


def test_v4_wire_magic_matches_batched_v4():
    assert _v4()["wire_magic"] == V.MAGIC_V4.decode("latin-1")


def test_v3_block_is_untouched():
    d = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    tags = [c["tag"] for c in d["challenge_order"]]
    assert "kun/batch/rho" in tags and "kun/batch/alpha" in tags
    assert "v4" not in [c["tag"] for c in d["challenge_order"]]
