"""KUN profile generator: given a quantum floor Q, compute the parameters.

2000 quantum bits is the FLOOR. There is no upper limit: the generator takes any Q.
    quantum = min(4q, (FS - L)/2, min(C, n)/3)
Constraints for target Q (L = 0, grinding = 0, t = 2^16):
    q      >= Q/4                       (4q >= Q)
    d      >= (2Q + 16) / log2(FP)      (FS = d*log2(FP) - 16 >= 2Q)
    lanes  >= (3Q + 512)/64, rounded to a multiple of 4   (capacity = lanes*64 - 512)
    n      >= 3Q                        (output >= 3Q)
    n0      = next power of two >= q
QUERY_CAP must be >= q (it is a verifier-enforced ceiling, not a constant of nature).
"""
from __future__ import annotations
import math

FP = 3221225473
LOG2_FP = math.log2(FP)


def next_pow2(n: int) -> int:
    """The smallest power of two at or above n."""
    p = 1
    while p < n:
        p *= 2
    return p


def profile_for(Q: int, grinding: int = 0, L: float = 0.0, query_cap: int = 4096) -> dict:
    """The parameters of a rung from its quantum floor Q. Every value is computed from Q and the field; nothing is typed."""
    q = Q // 4 + 1          # +1 query: the floor lands with 4 bits of margin, never exactly on it
    d = math.ceil((2 * Q + 16 + 2 * L) / LOG2_FP)
    # rate-inclusive balanced rule: rate_lanes*64 >= 3Q, lanes = 2*rate_lanes (c = r)
    rate_lanes = math.ceil(3 * Q / 64)
    rate_lanes += (-rate_lanes) % 4
    lanes = 2 * rate_lanes
    rate_bits = rate_lanes * 64
    capacity = rate_bits
    squeezes = math.ceil(3 * Q / rate_bits)
    out_bits = squeezes * rate_bits
    n0 = next_pow2(q)
    prox = 8.0 * q
    challenge = d * LOG2_FP
    fs = challenge + grinding - 16
    hash_bits = min(capacity, out_bits) // 2
    return {
        "Q": Q, "q": q, "n0": n0, "degree": d, "lanes": lanes,
        "capacity": capacity, "squeezes": squeezes, "out_bits": out_bits, "rate_bits": rate_bits,
        "prox": prox, "challenge": challenge, "fs": fs,
        "hash_bits": hash_bits, "commit_minus_24": hash_bits - 2 * math.log2(query_cap),
        "quantum": min(4 * q, (fs - L) / 2, capacity / 3),
    }
