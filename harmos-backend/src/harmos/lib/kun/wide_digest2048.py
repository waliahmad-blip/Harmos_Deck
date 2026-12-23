"""HARMOS-W2048: 2560-bit-state sponge digest with capacity 2048 bits.

Why this shape: HARMOS-W1536 delivers EXACTLY 512 quantum bits by BHT
(1536 // 3 = 512) - it meets the target with ZERO margin. Widening the capacity
to 2048 moves the construction-qualified quantum bound to 682 and the classical
collision bound to 1024, i.e. +170 bits of margin on the digest the 512-bit
target rests on:

    generic classical collision  2^1024
    quantum collision (BHT)      2^682     (+170 over the 512 target)
    preimage                     2^2048 classical / 2^1024 Grover

State    : 40 x 64-bit lanes = 2560 bits   (capacity + rate = 2048 + 512)
Rate     : 512 bits (64 bytes absorbed per permutation) - unchanged
Capacity : 2048 bits
Output   : 2048 bits (256 bytes, four squeezes)
Permutation: 12 rounds, each = ten ChaCha-style quarter rounds (40 / 4) + lane
             diffusion + one deterministic round constant. The rotation
             constants (16, 12, 8, 7) and the round-constant generator are
             unchanged from HARMOS-W1536.

LANE DIFFUSION - measured, twice:
  * (j*5 + 3) mod 40 is NOT a bijection (gcd(5, 40) = 5): the map collapses to
    8 sources.
  * every COPRIME multiplier is no better: the unit group (Z/40)* has exponent
    4, so j -> (m*j + c) mod 40 has order 4 for every unit m (7, 9, 11, 13, 17,
    19, 21, 23, 27, 29, 31, 33, 37, 39). The diffusion then resets to the
    identity every 4 rounds and the ten quarter-round groups never fully
    exchange lanes: measured single-bit avalanche was 481 / 2048 bits (23.5%)
    when the multiplier was 7.
  * therefore the diffusion is a ROTATION BY 11 LANES: order 40 mod 40, so the
    groups exchange lanes across the 12 rounds. test_lane_diffusion_order pins
    order >= ROUNDS, and the record carries lane_diffusion_order.
(For W1536 the modulus was 32, where 5 has order 8 - which is why the affine
map was fine there and is not fine at 40.)

SCOPE (S1): Python reference + KAT + record. NOT WIRED: the call-site swap, the
figure table re-open (eps_commit 736 -> 992) and the Rust mirror are separate
landings.
"""
MASK = (1 << 64) - 1
LANES = 40
RATE_LANES = 8
RATE_BYTES = 64
CAPACITY_BITS = 2048
OUT_BYTES = 256
ROUNDS = 12
LANE_SHIFT = 11
HASH_ID = b"HARMOS-W2048-v1"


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
            a = s[i]
            b = s[i + 1]
            c = s[i + 2]
            d = s[i + 3]
            a = (a + b) & M
            q = d ^ a
            d = ((q << 16) | (q >> 48)) & M
            c = (c + d) & M
            q = b ^ c
            b = ((q << 12) | (q >> 52)) & M
            a = (a + b) & M
            q = d ^ a
            d = ((q << 8) | (q >> 56)) & M
            c = (c + d) & M
            q = b ^ c
            b = ((q << 7) | (q >> 57)) & M
            s[i] = a
            s[i + 1] = b
            s[i + 2] = c
            s[i + 3] = d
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


def hash2048(data: bytes, domain: bytes = b"") -> bytes:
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
        "classical_preimage_bits": OUT_BYTES * 8,
        "grover_preimage_bits": OUT_BYTES * 8 // 2,
        "target_quantum_bits": 512,
        "meets_target": (CAPACITY_BITS // 3) >= 512,
        "margin_bits": (CAPACITY_BITS // 3) - 512,
        "kat": {
            "empty_domain_kat": hash2048(b"", b"kat").hex(),
            "abc_domain_kat": hash2048(b"abc", b"kat").hex(),
        },
        "figure_or_gate_change": "none",
        "scope": "S1 Python reference + KAT; NOT yet wired into fri.py / batched_v4.py; figure table not re-opened; Rust mirror pending",
    }
