"""Pin HARMOS-W2048: 2560-bit sponge, capacity 2048, output 2048.

HARMOS-W1536 meets the 512-bit quantum target with ZERO margin (1536 // 3 = 512).
W2048 moves the construction-qualified bound to 682 and classical collision to
1024, i.e. +170 bits of margin. If the KAT moves, the digest changed -- that must
be a deliberate, versioned decision (HASH_ID carries the version).
"""
import importlib.util
import json
import pathlib
from harmos.lib.kun import wide_digest1536 as W1536
from harmos.lib.kun import wide_digest2048 as W


def _backend():
    spec = importlib.util.find_spec("harmos.lib.kun.wide_digest2048")
    return pathlib.Path(spec.origin).resolve().parents[4]


def _perm_order():
    p = list(W._LANE_PERM)
    cur = list(range(W.LANES))
    for k in range(1, 5000):
        cur = [p[x] for x in cur]
        if cur == list(range(W.LANES)):
            return k
    return -1


def test_shape_and_margin():
    assert W.LANES == 40 and W.RATE_LANES == 8
    assert W.CAPACITY_BITS == 2048 and W.OUT_BYTES == 256
    assert W.ROUNDS == 12
    r = W.security_record()
    assert r["state_bits"] == 2560
    assert r["classical_collision_bits"] == 1024
    assert r["quantum_collision_bits_bht"] == 682
    assert r["meets_target"] is True
    assert r["margin_bits"] == 170, r["margin_bits"]
    assert r["quantum_collision_bits_bht"] > W1536.security_record()["quantum_collision_bits_bht"]


def test_lane_diffusion_is_a_bijection_and_has_high_order():
    # (j*5 + 3) mod 40 is NOT a bijection (gcd(5,40)=5), and EVERY coprime
    # multiplier is no better: (Z/40)* has exponent 4, so the affine map has
    # order 4 and the diffusion resets every 4 rounds (measured avalanche
    # 481/2048). The diffusion is a rotation by 11 lanes: order 40.
    assert len(set(W._LANE_PERM)) == W.LANES
    order = _perm_order()
    assert order >= W.ROUNDS, "lane map order %d < ROUNDS %d" % (order, W.ROUNDS)
    assert order == 40, order
    r = W.security_record()
    assert r["lane_diffusion_is_bijection"] is True
    assert r["lane_diffusion_order"] == order


def test_output_length_and_determinism():
    a = W.hash2048(b"hello", b"leaf")
    b = W.hash2048(b"hello", b"leaf")
    assert len(a) == 256 and a == b


def test_domain_separation():
    a = W.hash2048(b"hello", b"leaf")
    b = W.hash2048(b"hello", b"node")
    assert a != b


def test_single_bit_avalanche():
    a = W.hash2048(b"hello", b"leaf")
    b = W.hash2048(b"hellp", b"leaf")
    diff = sum(bin(x ^ y).count("1") for x, y in zip(a, b))
    assert diff > 900, diff


def test_it_is_not_w1536():
    assert W.hash2048(b"abc", b"kat") != W1536.hash1536(b"abc", b"kat")


def test_kat_on_disk_matches_code():
    p = _backend() / "dev" / "kun" / "wide_digest2048_record.json"
    disk = json.loads(p.read_text())
    live = W.security_record()
    assert disk["kat"] == live["kat"]
    for k in ("state_bits", "rate_bits", "capacity_bits", "output_bits", "rounds",
              "classical_collision_bits", "quantum_collision_bits_bht", "margin_bits",
              "lane_diffusion_order", "lane_diffusion_is_bijection"):
        assert disk[k] == live[k], k
