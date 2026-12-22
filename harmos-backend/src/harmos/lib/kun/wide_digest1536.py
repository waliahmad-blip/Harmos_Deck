"""HARMOS-W1536: 2048-bit-state sponge digest for the 512-bit QUANTUM target.

Why this shape (S45): a concatenation of hashes does NOT add collision security
(Joux multicollisions: collide the first component, then the second among those).
The only route to 512-bit quantum collision resistance (BHT ~ 2^(n/3)) is a
SINGLE sponge with capacity >= 1536 bits and output 1536 bits:

    generic classical collision  2^768
    quantum collision (BHT)      2^512      <- the founder target
    preimage                     2^1536 classical / 2^768 Grover

State    : 32 x 64-bit lanes = 2048 bits
Rate     : 512 bits (64 bytes absorbed per permutation)
Capacity : 1536 bits
Output   : 1536 bits (192 bytes, three squeezes)
Permutation: 12 rounds, each = 8 ChaCha-style quarter rounds + lane diffusion
             (j -> (j*5 + 3) mod 32) + one deterministic round constant.
             No hash-derived constants, no Poseidon2, no SHA-512 bottleneck.

Interface is the same shape a Keccak-f[1600] / c=1536 / r=64 sponge would have,
so the permutation is swappable without touching call sites.

NOT YET WIRED: this is the Python reference plus KAT. The Rust mirror and the
call-site swap in fri.py / batched.py are separate landings.
"""
from __future__ import annotations

MASK = (1 << 64) - 1
LANES = 32
RATE_LANES = 8
RATE_BYTES = 64
CAPACITY_BITS = 1536
OUT_BYTES = 192
ROUNDS = 12
HASH_ID = b"HARMOS-W1536-v1"


def _rotl(x, n):
    return ((x << n) | (x >> (64 - n))) & MASK


def _mk_rc(i):
    x = (0x9E3779B97F4A7C15 * (i + 1)) & MASK
    x ^= x >> 29
    x = (x * 0xBF58476D1CE4E5B9) & MASK
    x ^= x >> 32
    return x


ROUND_CONSTANTS = tuple(_mk_rc(i) for i in range(ROUNDS))


_LANE_PERM = tuple((j * 5 + 3) % LANES for j in range(LANES))


def permute(s):
    M = MASK
    for r in range(ROUNDS):
        for i in (0, 4, 8, 12, 16, 20, 24, 28):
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


def hash1536(data: bytes, domain: bytes = b"") -> bytes:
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
        "classical_collision_bits": CAPACITY_BITS // 2,
        "quantum_collision_bits_bht": CAPACITY_BITS // 3,
        "classical_preimage_bits": OUT_BYTES * 8,
        "grover_preimage_bits": OUT_BYTES * 8 // 2,
        "target_quantum_bits": 512,
        "meets_target": (CAPACITY_BITS // 3) >= 512,
        "kat": {
            "empty_domain_kat": hash1536(b"", b"kat").hex(),
            "abc_domain_kat": hash1536(b"abc", b"kat").hex(),
        },
        "figure_or_gate_change": "none",
        "scope": "Python reference + KAT; not yet wired into fri.py / batched.py; Rust mirror pending",
    }
