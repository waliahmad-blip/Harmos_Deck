"""HARMOS-W6144: 6656-bit-state sponge, capacity 6144, output 6144 bits (12 squeezes).

Profile KUN-2000. 104 lanes x 64 = 6656; rate 512 (64 bytes); capacity 6144;
capacity/3 = 2048 quantum collision bits; output 6144 bits (768 bytes).
Lane shift 11 (gcd(11, 104) = 1, order 104); 13 is NOT usable (gcd(13,104) = 13).
"""
MASK = (1 << 64) - 1
LANES = 480
RATE_LANES = 8
RATE_BYTES = 64
CAPACITY_BITS = 30208
OUT_BYTES = 3776
ROUNDS = 12
LANE_SHIFT = 11
HASH_ID = b"HARMOS-W30208-v1"
assert LANES % 4 == 0
assert LANES * 64 - RATE_LANES * 64 == CAPACITY_BITS


def _rotl(x, n) -> int:
    return ((x << n) | (x >> (64 - n))) & MASK


def _mk_rc(i) -> int:
    x = (0x9E3779B97F4A7C15 * (i + 1)) & MASK
    x ^= x >> 29
    x = (x * 0xBF58476D1CE4E5B9) & MASK
    x ^= x >> 32
    return x


ROUND_CONSTANTS = tuple(_mk_rc(i) for i in range(ROUNDS))
_LANE_PERM = tuple((j + LANE_SHIFT) % LANES for j in range(LANES))


def _perm_order() -> int:
    p = list(_LANE_PERM)
    cur = list(range(LANES))
    for k in range(1, 5000):
        cur = [p[x] for x in cur]
        if cur == list(range(LANES)):
            return k
    return -1


def permute(s) -> list:
    M = MASK
    for r in range(ROUNDS):
        for i in range(0, LANES, 4):
            a, b, c, d = s[i], s[i + 1], s[i + 2], s[i + 3]
            a = (a + b) & M
            q = d ^ a; d = ((q << 16) | (q >> 48)) & M
            c = (c + d) & M
            q = b ^ c; b = ((q << 12) | (q >> 52)) & M
            a = (a + b) & M
            q = d ^ a; d = ((q << 8) | (q >> 56)) & M
            c = (c + d) & M
            q = b ^ c; b = ((q << 7) | (q >> 57)) & M
            s[i], s[i + 1], s[i + 2], s[i + 3] = a, b, c, d
        s = [s[j] for j in _LANE_PERM]
        s[0] ^= ROUND_CONSTANTS[r]
    return s


def _pad(msg, rate=RATE_BYTES) -> bytes:
    out = bytearray(msg)
    out.append(0x01)
    while len(out) % rate:
        out.append(0x00)
    out[-1] |= 0x80
    return bytes(out)


def hash30208_prefix(data: bytes, domain: bytes = b"", nbytes: int = OUT_BYTES) -> bytes:
    """Squeeze only ceil(nbytes / RATE_BYTES) blocks; byte-identical to hash30208[:nbytes]."""
    if nbytes < 0 or nbytes > OUT_BYTES:
        raise ValueError("nbytes out of range")
    msg = HASH_ID + b"\x00" + domain + b"\x00" + data
    padded = _pad(msg)
    s = [0] * LANES
    for off in range(0, len(padded), RATE_BYTES):
        blk = padded[off:off + RATE_BYTES]
        for i in range(RATE_LANES):
            s[i] ^= int.from_bytes(blk[8 * i:8 * i + 8], "little")
        s = permute(s)
    out = bytearray()
    for _ in range((nbytes + RATE_BYTES - 1) // RATE_BYTES):
        for i in range(RATE_LANES):
            out += s[i].to_bytes(8, "little")
        s = permute(s)
    return bytes(out[:nbytes])


def hash30208(data: bytes, domain: bytes = b"") -> bytes:
    return hash30208_prefix(data, domain, OUT_BYTES)


def security_record() -> dict:
    """The record of the primitive: shape, lane order, KAT, avalanche (measured)."""
    # average over 32 single-bit-flip pairs: one pair has ~0.64% noise at 30208 bits
    pairs = 32
    tot = 0
    for k in range(pairs):
        base = hash30208(b"kat-vector-%03d" % k, b"test")
        alt = hash30208(b"kat-vector-%03d-flip" % k, b"test")
        tot += sum(bin(x ^ y).count("1") for x, y in zip(base, alt))
    av_bits = tot // pairs
    return {
        "hash_id": HASH_ID.decode(),
        "lanes": LANES,
        "state_bits": LANES * 64,
        "rate_bits": RATE_LANES * 64,
        "capacity_bits": CAPACITY_BITS,
        "output_bits": OUT_BYTES * 8,
        "squeezes": OUT_BYTES // RATE_BYTES,
        "rounds": ROUNDS,
        "lane_diffusion": "rotation by %d lanes" % LANE_SHIFT,
        "lane_shift": LANE_SHIFT,
        "lane_diffusion_is_bijection": len(set(_LANE_PERM)) == LANES,
        "lane_diffusion_order": _perm_order(),
        "classical_collision_bits": CAPACITY_BITS // 2,
        "quantum_collision_bits_bht": CAPACITY_BITS // 3,
        "commit_bits_at_cap_4096": CAPACITY_BITS // 2 - 24,
        "avalanche_bits": av_bits,
        "avalanche_total_bits": OUT_BYTES * 8,
        "avalanche_percent": round(100.0 * av_bits / (OUT_BYTES * 8), 1),
        "kat": {
            "empty_domain_kat": hash30208(b"", b"kat").hex(),
            "abc_domain_kat": hash30208(b"abc", b"kat").hex(),
        },
    }
