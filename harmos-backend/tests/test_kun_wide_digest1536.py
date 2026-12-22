"""Pin HARMOS-W1536: 2048-bit sponge, capacity 1536, output 1536.

If the KAT moves, the digest changed -- that must be a deliberate, versioned
decision (HASH_ID carries the version). Never silently re-pin.
"""
import json
import pathlib

from harmos.lib.kun import wide_digest1536 as W


def test_shape_and_target():
    assert W.LANES == 32 and W.RATE_LANES == 8
    assert W.CAPACITY_BITS == 1536 and W.OUT_BYTES == 192
    assert W.ROUNDS == 12
    r = W.security_record()
    assert r["classical_collision_bits"] == 768
    assert r["quantum_collision_bits_bht"] == 512
    assert r["meets_target"] is True


def test_output_length_and_determinism():
    a = W.hash1536(b"hello", b"leaf")
    b = W.hash1536(b"hello", b"leaf")
    assert len(a) == 192 and a == b


def test_domain_separation():
    a = W.hash1536(b"hello", b"leaf")
    b = W.hash1536(b"hello", b"node")
    assert a != b


def test_single_bit_avalanche():
    a = W.hash1536(b"hello", b"leaf")
    b = W.hash1536(b"hellp", b"leaf")
    diff = sum(bin(x ^ y).count("1") for x, y in zip(a, b))
    assert diff > 700, diff


def test_kat_on_disk_matches_code():
    p = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "wide_digest1536_record.json"
    disk = json.loads(p.read_text())
    live = W.security_record()
    assert disk["kat"] == live["kat"]
    for k in ("state_bits", "rate_bits", "capacity_bits", "output_bits",
              "rounds", "classical_collision_bits", "quantum_collision_bits_bht"):
        assert disk[k] == live[k], k
