"""KUN-20000: the profile whose quantum floor is 20000 bits (no ceiling).

Everything here is DERIVED from the primitives it names:
  wide_digest60160 (HARMOS-W60160, 948 lanes, capacity 60160, 118 squeezes)
  the extension field of degree 1536 over FP = 3221225473 (NOT BUILT YET)

The ledger uses the REQUIRED degree from profile_scale, not the admissible field
degree. That is the conservative choice: a smaller degree gives a smaller FS
term, so the published figure cannot be inflated by the field choice. The gap
between required and admissible is recorded here, not hidden.
"""
from __future__ import annotations
import math

from harmos.lib.kun import profile_scale as PS
from harmos.lib.kun import wide_digest60160 as W60160

PROFILE_ID = "KUN-20000-v1"
LEDGER_VERSION = "kun-ledger-v2"
TRANSCRIPT_VERSION = "kun-transcript-v5-20000"
WIRE_VERSION = "v6-20000"

DEEP_DOMAIN = b"kun/fri/deep/v9-20000"
LEAF_PREFIX = b"HARMOS-FRI-LEAF-20000\x00"
NODE_PREFIX = b"HARMOS-FRI-NODE-20000\x00"

Q_PROOF = 5001
N0 = 8192
BLOWUP = 16
DEEP_BLOWUP = 16
GRINDING = 0
T_ADVERSARY_BITS = 16
QUERY_CAP = 8192

FIELD_FP = 3221225473
FIELD_MODULE = None

_P = PS.profile_for(20000)
FIELD_DEGREE_REQUIRED = _P["degree"]


def _admissible(required: int, fp: int) -> int:
    """Smallest divisor of fp-1 that is divisible by 4 and at least required."""
    n = fp - 1
    best = -1
    for base in (1, 3):
        d = base
        while d <= n:
            if n % d == 0 and d % 4 == 0 and d >= required:
                if best < 0 or d < best:
                    best = d
            d *= 2
    return best


FIELD_DEGREE_ADMISSIBLE = _admissible(FIELD_DEGREE_REQUIRED, FIELD_FP)

assert _P["q"] == Q_PROOF
assert _P["n0"] == N0
assert _P["lanes"] == W60160.LANES
assert _P["capacity"] == W60160.CAPACITY_BITS
assert _P["squeezes"] == W60160.OUT_BYTES // W60160.RATE_BYTES
assert FIELD_DEGREE_ADMISSIBLE >= FIELD_DEGREE_REQUIRED


def ledger_terms() -> dict:
    q = Q_PROOF
    prox = q * (math.log2(BLOWUP) + math.log2(DEEP_BLOWUP))
    challenge = FIELD_DEGREE_REQUIRED * math.log2(FIELD_FP)
    fs = challenge + GRINDING - T_ADVERSARY_BITS
    hash_bits = min(W60160.CAPACITY_BITS, W60160.OUT_BYTES * 8) // 2
    commit = hash_bits - 2 * math.log2(QUERY_CAP)
    classical = min(prox, fs, commit)
    quantum = min(4 * q, fs / 2, W60160.CAPACITY_BITS / 3, (W60160.OUT_BYTES * 8) / 3)
    return {
        "prox": prox, "challenge_bits": challenge, "fs": fs,
        "hash_bits": hash_bits, "commit": commit,
        "classical": classical, "quantum": quantum,
    }


def record() -> dict:
    t = ledger_terms()
    return {
        "profile_id": PROFILE_ID,
        "ledger_version": LEDGER_VERSION,
        "transcript_version": TRANSCRIPT_VERSION,
        "wire_version": WIRE_VERSION,
        "field": {
            "degree_required": FIELD_DEGREE_REQUIRED,
            "degree_admissible": FIELD_DEGREE_ADMISSIBLE,
            "fp": FIELD_FP,
            "module": FIELD_MODULE,
        },
        "digest": {
            "hash_id": W60160.HASH_ID.decode(), "lanes": W60160.LANES,
            "capacity_bits": W60160.CAPACITY_BITS, "rate_bits": W60160.RATE_LANES * 64,
            "out_bytes": W60160.OUT_BYTES, "squeezes": W60160.OUT_BYTES // W60160.RATE_BYTES,
            "rounds": W60160.ROUNDS, "lane_shift": W60160.LANE_SHIFT,
            "lane_order": W60160._perm_order(),
        },
        "config": {"q": Q_PROOF, "n0": N0, "blowup": BLOWUP, "deep_blowup": DEEP_BLOWUP,
                   "grinding": GRINDING, "t_bits": T_ADVERSARY_BITS, "query_cap": QUERY_CAP},
        "ledger": t,
        "floor_quantum_bits": 20000,
        "scope": "profile definition + ledger; field module, verifier path, records and benchmarks pending",
    }
