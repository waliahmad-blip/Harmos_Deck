"""HARMOS-W6144: 6656-bit-state sponge, capacity 6144, output 6144 bits (12 squeezes).

Profile KUN-2000. 104 lanes x 64 = 6656; rate 512 (64 bytes); capacity 6144;
capacity/3 = 2048 quantum collision bits; output 6144 bits (768 bytes).
Lane shift 11 (gcd(11, 104) = 1, order 104); 13 is NOT usable (gcd(13,104) = 13).
"""
MASK = (1 << 64) - 1
LANES = 104
RATE_LANES = 8
RATE_BYTES = 64
CAPACITY_BITS = 6144
OUT_BYTES = 768
ROUNDS = 12
LANE_SHIFT = 11
HASH_ID = b"HARMOS-W6144-v1"
assert LANES % 4 == 0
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


def _perm_order():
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


def _pad(msg, rate=RATE_BYTES):
    out = bytearray(msg)
    out.append(0x01)
    while len(out) % rate:
        out.append(0x00)
    out[-1] |= 0x80
    return bytes(out)


def hash6144(data: bytes, domain: bytes = b"") -> bytes:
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
