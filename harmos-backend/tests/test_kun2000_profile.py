"""KUN-2000: the profile record must equal what the module computes.

Floor 2000 quantum bits, no ceiling. Nothing here is typed: the ledger is computed.
"""
import json
import pathlib

from harmos.lib.kun import profile_kun2000 as P
from harmos.lib.kun import wide_digest6144 as W6144
from harmos.lib.kun import ext_field128 as E128

REC = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "kun2000_profile_record.json"


def test_record_on_disk_matches_module():
    assert json.loads(REC.read_text()) == P.record()


def test_quantum_floor_is_met():
    t = P.ledger_terms()
    assert t["quantum"] >= 2000, t
    assert t["quantum"] == 2004.0, t


def test_classical_ledger():
    t = P.ledger_terms()
    assert t["prox"] == 4008.0
    assert abs(t["fs"] - 4026.8752001496355) < 1e-9
    assert t["commit"] == 3048.0
    assert t["classical"] == 3048.0


def test_digest_shape():
    assert W6144.LANES == 104
    assert W6144.CAPACITY_BITS == 6144
    assert W6144.OUT_BYTES == 768
    assert W6144.OUT_BYTES // W6144.RATE_BYTES == 12
    assert W6144._perm_order() == 104
    assert W6144.LANE_SHIFT == 11          # gcd(11, 104) = 1; 13 would be wrong


def test_field_is_trinomial_and_degree_128():
    assert E128.DEG == 128
    assert all(m == 0 for m in E128.MOD[2:128])
    assert E128.MOD[0] == 241093507 and E128.MOD[1] == 1630978588


def test_domain_tags_are_new_and_disjoint_from_legacy():
    legacy = {b"kun/fri/deep/v4", b"HARMOS-FRI-LEAF\x00", b"HARMOS-FRI-NODE\x00"}
    mine = {P.DEEP_DOMAIN, P.LEAF_PREFIX, P.NODE_PREFIX}
    assert mine.isdisjoint(legacy), mine & legacy
