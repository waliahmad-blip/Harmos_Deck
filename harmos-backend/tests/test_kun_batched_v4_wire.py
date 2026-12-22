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
