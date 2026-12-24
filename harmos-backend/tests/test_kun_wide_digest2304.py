"""HARMOS-W2304: 44 lanes, capacity 2304, rotation by 13."""
import math
from harmos.lib.kun import wide_digest2304 as W


def test_shape():
    assert W.LANES == 44 and W.LANES % 4 == 0
    assert W.LANES * 64 == 2816
    assert W.CAPACITY_BITS == 2304
    assert W.CAPACITY_BITS // 2 == 1152
    assert W.CAPACITY_BITS // 3 == 768
    assert W.OUT_BYTES == 256
    assert W.ROUNDS == 12


def test_lane_map_is_a_bijection_with_order_at_least_rounds():
    assert math.gcd(W.LANE_SHIFT, W.LANES) == 1
    assert W._is_bijection()
    assert W._perm_order() == W.LANES >= W.ROUNDS


def test_the_11_lane_shift_is_forbidden_at_44():
    # gcd(11, 44) = 11 -> order 4: the exact failure class of the rejected W2048 map
    p = [(j + 11) % 44 for j in range(44)]
    cur = list(range(44)); k = 0
    for _ in range(100):
        cur = [p[x] for x in cur]; k += 1
        if cur == list(range(44)): break
    assert k == 4 and k < W.ROUNDS


def test_output_is_256_bytes_and_distinct_from_w2048():
    from harmos.lib.kun import wide_digest2048 as W2
    a = W.hash2304(b"abc", b"kat"); b = W.hash2304(b"", b"kat")
    assert len(a) == 256 and a != b
    assert a != W2.hash2048(b"abc", b"kat")


def test_avalanche_is_near_half():
    base = W.hash2304(b"kat-vector-000", b"test")
    flipped = W.hash2304(b"kat-vector-001", b"test")
    diff = sum(bin(x ^ y).count("1") for x, y in zip(base, flipped))
    assert diff > 2048 * 0.35, diff
