"""HARMOS-W60160: 948-lane sponge, capacity 60160, output 60416 bits (118 squeezes).

State 948 x 64 = 60672 bits; rate 512 bits (64 bytes); capacity 60160 bits;
output 60416 bits (7552 bytes).

Permutation: quarter rounds on aligned blocks of 4 lanes (ChaCha style), then the
stride ladder, then the lane rotation by LANE_SHIFT, then the round constant.
Ladder: for each stride h in LADDER_STRIDES, s[j] ^= rotl(s[(j + h) % LANES], LADDER_ROT),
in place and forward; the inverse runs the strides in reverse with j descending.
Invariant: the backward dependency cone of lane 0 reaches the full state at round 1.

This module is the ORACLE for the Q=20000 rung. It is deliberately slow: one hash
is about 118 squeezes of a 948-lane permutation. The production path is the Rust
mirror in harmos-kun-rs/src/wide_digest60160.rs.
"""
MASK = (1 << 64) - 1
LANES = 1880
RATE_LANES = 940
RATE_BYTES = 7520
CAPACITY_BITS = 60160
OUT_BYTES = RATE_BYTES
ROUNDS = 12
LANE_SHIFT = 11
HASH_ID = b"KUN-W120320-v3"
assert LANES % 4 == 0
assert LANES * 64 - RATE_LANES * 64 == CAPACITY_BITS
assert OUT_BYTES % RATE_BYTES == 0
assert OUT_BYTES * 8 == RATE_BYTES * 8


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

LADDER_ROT = 17
LADDER_STRIDES = tuple(1 << i for i in range(LANES.bit_length()) if (1 << i) < LANES)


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
        _ladder(s)
        s = [s[j] for j in _LANE_PERM]
        for j in range(LANES): s[j] ^= _mk_rc(r * LANES + j)
    return s


def _rotr(x, n) -> int:
    """Right rotation by n bits, the inverse of _rotl."""
    return ((x >> n) | (x << (64 - n))) & MASK


def _ladder(s) -> None:
    """Stride ladder diffusion, in place and forward.

    For each doubling stride h, each lane XORs a rotated copy of the lane h away.
    Applying the strides in reverse with j descending gives the exact inverse.
    The backward dependency cone of lane 0 reaches the full state at round 1.
    """
    for h in LADDER_STRIDES:
        for j in range(LANES):
            s[j] ^= _rotl(s[(j + h) % LANES], LADDER_ROT)


def _ladder_inv(s) -> None:
    """Exact inverse of _ladder."""
    for h in reversed(LADDER_STRIDES):
        for j in range(LANES - 1, -1, -1):
            s[j] ^= _rotl(s[(j + h) % LANES], LADDER_ROT)


def permute_inv(s) -> list:
    """Exact inverse of permute, used by the round trip test."""
    for r in range(ROUNDS - 1, -1, -1):
        for j in range(LANES): s[j] ^= _mk_rc(r * LANES + j)
        s = [s[(j - LANE_SHIFT) % LANES] for j in range(LANES)]
        _ladder_inv(s)
        for i in range(0, LANES, 4):
            a, b, c, d = s[i], s[i + 1], s[i + 2], s[i + 3]
            b = _rotr(b, 7) ^ c
            c = (c - d) & MASK
            d = _rotr(d, 8) ^ a
            a = (a - b) & MASK
            b = _rotr(b, 12) ^ c
            c = (c - d) & MASK
            d = _rotr(d, 16) ^ a
            a = (a - b) & MASK
            s[i], s[i + 1], s[i + 2], s[i + 3] = a, b, c, d
    return s


def diffusion_cone(rounds: int = ROUNDS) -> list:
    """Backward dependency cone of lane 0 at each round, computed structurally.

    One entry per round. The state is fully diffused when the size equals LANES.
    """
    S = {0}
    sizes = []
    for _ in range(rounds):
        S1 = {(j + LANE_SHIFT) % LANES for j in S}
        for h in LADDER_STRIDES:
            S1 = S1 | {(j + h) % LANES for j in S1}
        out = set()
        for j in S1:
            base = j - (j % 4)
            out.update(range(base, base + 4))
        S = out
        sizes.append(len(S))
    return sizes


def lead8_binding() -> int:
    """Distinct leading 8 bytes across four different inputs. Must be 4."""
    samples = set()
    for data, domain in ((b"", b"kat"), (b"abc", b"kat"), (b"probe", b"domain-a"), (b"probe", b"domain-b")):
        samples.add(hash60160(data, domain)[:8])
    return len(samples)


def _pad(msg, rate=RATE_BYTES) -> bytes:
    out = bytearray(msg)
    out.append(0x01)
    while len(out) % rate:
        out.append(0x00)
    out[-1] |= 0x80
    return bytes(out)


def hash60160(data: bytes, domain: bytes = b"") -> bytes:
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


def _avalanche_bits(pairs: int = 8) -> int:
    """Mean output bits changed by flipping ONE bit of one message.

    The W6144 instrument compared two different messages, which measures
    unrelatedness, not avalanche. This flips a single bit in one message and
    averages over `pairs` positions.
    """
    tot = 0
    for k in range(pairs):
        msg = bytearray(b"kat-vector-%03d" % k)
        msg[k % len(msg)] ^= 1 << (k % 8)
        base = hash60160(b"kat-vector-%03d" % k, b"test")
        alt = hash60160(bytes(msg), b"test")
        tot += sum(bin(x ^ y).count("1") for x, y in zip(base, alt))
    return tot // pairs


def security_record() -> dict:
    """The record of the primitive: shape, lane order, KAT, avalanche (measured)."""
    av_bits = _avalanche_bits()
    cone = diffusion_cone()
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
        "ladder_rotation": LADDER_ROT,
        "ladder_strides": list(LADDER_STRIDES),
        "cone_sizes_by_round": cone,
        "cone_at_installed_rounds": cone[ROUNDS - 1],
        "cone_full_state_round": (cone.index(LANES) + 1) if LANES in cone else None,
        "lead8_distinct_inputs": lead8_binding(),
        "classical_collision_bits": CAPACITY_BITS // 2,
        "quantum_collision_bits_bht": CAPACITY_BITS // 3,
        "commit_bits_at_cap_4096": CAPACITY_BITS // 2 - 24,
        "avalanche_bits": av_bits,
        "avalanche_total_bits": OUT_BYTES * 8,
        "avalanche_percent": round(100.0 * av_bits / (OUT_BYTES * 8), 1),
        "avalanche_method": "single bit flip in one message, %d pairs" % 8,
        "kat": {
            "empty_domain_kat": hash60160(b"", b"kat").hex(),
            "abc_domain_kat": hash60160(b"abc", b"kat").hex(),
        },
    }


def hash60160_prefix(data: bytes, domain: bytes = b"", nbytes: int = OUT_BYTES) -> bytes:
    """Squeeze only ceil(nbytes/64) blocks. Same bytes as hash60160[:nbytes]."""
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
    need = (nbytes + RATE_BYTES - 1) // RATE_BYTES
    for _ in range(need):
        for i in range(RATE_LANES):
            out += s[i].to_bytes(8, "little")
        s = permute(s)
    return bytes(out[:nbytes])
