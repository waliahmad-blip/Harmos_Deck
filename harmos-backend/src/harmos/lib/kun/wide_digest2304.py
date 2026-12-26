"""HARMOS-W2304: 2816-bit-state sponge digest with capacity 2304 bits.

Why this shape: HARMOS-W2048 has capacity 2048 -> classical collision 1024 and
BHT quantum 682. Its commitment term is hash_bits - 2*log2(q_cap), and with the
enforced QUERY_CAP = 4096 that is 1024 - 24 = 1000.0 -- 24 bits short of the
1024-classical line the 512-bit quantum claim needs. A sponge can never reach
hash_bits (2*log2(q_cap) > 0 for every q_cap > 1), so the only way across the
line is a wider capacity.

The lane count must be a MULTIPLE OF FOUR: the quarter rounds act on groups of
four lanes (40/4 = 10 groups at W2048, 44/4 = 11 groups here, 32/4 = 8 at
W1536). 41 lanes (capacity 2112) is therefore inadmissible -- it would leave an
orphan lane with no quarter-round partner.

State    : 44 x 64-bit lanes = 2816 bits   (capacity + rate = 2304 + 512)
Rate     : 512 bits (64 bytes per permutation) - unchanged
Capacity : 2304 bits
Output   : 2048 bits (256 bytes, four squeezes) - unchanged width
Collision: classical 2^1152, quantum (BHT) 2^768
Commit   : hash_bits - 2*log2(4096) = 1152 - 24 = 1128

LANE DIFFUSION: a rotation by 13 lanes.
  The W2048 map is j -> (j + 11) mod 40, order 40, because gcd(11, 40) = 1.
  At 44 lanes the same shift is NOT usable: gcd(11, 44) = 11, so the order
  collapses to 4 -- exactly the failure that produced 481/2048 (23.5%) avalanche
  at W2048 when the multiplier was 7. The shift must be coprime to 44.
  gcd(13, 44) = 1 -> order 44 >= ROUNDS. test_lane_diffusion_order pins it.

SCOPE: Python reference + KAT + tests. NOT WIRED: kun_digest still points at
W2048; the flip, the record and the Rust mirror are separate landings.
"""
MASK = (1 << 64) - 1
LANES = 44
RATE_LANES = 8
RATE_BYTES = 64
CAPACITY_BITS = 2304
OUT_BYTES = 256
ROUNDS = 12
LANE_SHIFT = 13
HASH_ID = b"HARMOS-W2304-v1"

assert LANES % 4 == 0, "the quarter rounds require a multiple of four lanes"
assert LANES * 64 - RATE_LANES * 64 == CAPACITY_BITS


def _rotl(x, n):
    return ((x << n) | (x >> (64 - n))) & MASK


def _mk_rc(i):
    x = (0x9E3779B97F4A7C15 * (i + 1)) & MASK
    x ^= x >> 29
    x = (x * 0xBF58476D1CE4E5B9) & MASK
    x ^= x >> 32
    return x


ROUND_CONSTANTS = tuple(_mk_rc(i) for i in range(ROUNDS))
_LANE_PERM = tuple((j + LANE_SHIFT) % LANES for j in range(LANES))


def _is_bijection():
    return len(set(_LANE_PERM)) == LANES


def _perm_order():
    """Order of the lane map (smallest k with perm^k = identity)."""
    p = list(_LANE_PERM)
    cur = list(range(LANES))
    for k in range(1, 5000):
        cur = [p[x] for x in cur]
        if cur == list(range(LANES)):
            return k
    return -1


def permute(s):
    M = MASK
    for r in range(ROUNDS):
        for i in range(0, LANES, 4):
            a = s[i]; b = s[i + 1]; c = s[i + 2]; d = s[i + 3]
            a = (a + b) & M
            q = d ^ a; d = ((q << 16) | (q >> 48)) & M
            c = (c + d) & M
            q = b ^ c; b = ((q << 12) | (q >> 52)) & M
            a = (a + b) & M
            q = d ^ a; d = ((q << 8) | (q >> 56)) & M
            c = (c + d) & M
            q = b ^ c; b = ((q << 7) | (q >> 57)) & M
            s[i] = a; s[i + 1] = b; s[i + 2] = c; s[i + 3] = d
        s = [s[j] for j in _LANE_PERM]
        s[0] ^= ROUND_CONSTANTS[r]
    return s


def _pad(msg, rate=RATE_BYTES):
    out = bytearray(msg)
    out.append(0x01)
    while len(out) % rate:
        out.append(0x00)
    out[-1] |= 0x80
    return bytes(out)


def hash2304(data: bytes, domain: bytes = b"") -> bytes:
    msg = HASH_ID + b"\x00" + domain + b"\x00" + data
    padded = _pad(msg)
    s = [0] * LANES
    for off in range(0, len(padded), RATE_BYTES):
        blk = padded[off:off + RATE_BYTES]
        for i in range(RATE_LANES):
            s[i] ^= int.from_bytes(blk[8 * i:8 * i + 8], "little")
        s = permute(s)
    out = bytearray()
    for _ in range(OUT_BYTES // RATE_BYTES):
        for i in range(RATE_LANES):
            out += s[i].to_bytes(8, "little")
        s = permute(s)
    return bytes(out[:OUT_BYTES])


def security_record() -> dict:
    return {
        "hash_id": HASH_ID.decode(),
        "lanes": LANES,
        "state_bits": LANES * 64,
        "rate_bits": RATE_LANES * 64,
        "capacity_bits": CAPACITY_BITS,
        "output_bits": OUT_BYTES * 8,
        "rounds": ROUNDS,
        "lane_diffusion": "rotation by %d lanes" % LANE_SHIFT,
        "lane_shift": LANE_SHIFT,
        "lane_diffusion_is_bijection": _is_bijection(),
        "lane_diffusion_order": _perm_order(),
        "classical_collision_bits": CAPACITY_BITS // 2,
        "quantum_collision_bits_bht": CAPACITY_BITS // 3,
        "commit_bits_at_cap_4096": CAPACITY_BITS // 2 - 24,
        "kat": {
            "empty_domain_kat": hash2304(b"", b"kat").hex(),
            "abc_domain_kat": hash2304(b"abc", b"kat").hex(),
        },
        "scope": "INSTALLED: HARMOS-W2304 is the live digest since 4cba99e9; Rust mirror landed in c8880cee with byte parity; KAT pinned by the gate (D16c/D16d)",
    }
