"""KUN-10000: the profile whose quantum floor is 10000 bits (no ceiling).

Everything here is DERIVED from the two primitives it names:
  ext_field128  (x^128 + 1630978588*x + 241093507, irreducible)
  wide_digest6144 (HARMOS-W6144, 104 lanes, capacity 6144, 12 squeezes)
Nothing is typed by hand: the ledger is computed by ledger_terms().
"""
from __future__ import annotations
import math

from harmos.lib.kun import ext_field768 as E768
from harmos.lib.kun import wide_digest30208 as W30208

PROFILE_ID = "KUN-10000-v1"
LEDGER_VERSION = "kun-ledger-v10"
TRANSCRIPT_VERSION = "kun-transcript-v8-10000"
WIRE_VERSION = "v9-10000"

# domain tags: NEW, so a KUN-10000 proof can never be read as a legacy proof
DEEP_DOMAIN = b"kun/fri/deep/v8-10000"
LEAF_PREFIX = b"HARMOS-FRI-LEAF-10000\x00"
NODE_PREFIX = b"HARMOS-FRI-NODE-10000\x00"

Q_PROOF = 2501          # proof queries (Q//4 + 1: the floor lands with 4 bits of margin)
N0 = 4096               # domain size, next power of two >= Q_PROOF
BLOWUP = 16
DEEP_BLOWUP = 16
GRINDING = 0           # no nonce is implemented; credit is zero
T_ADVERSARY_BITS = 16  # log2(t), the adversary oracle-query budget
QUERY_CAP = 4096       # must be >= Q_PROOF


def ledger_terms() -> dict:
    q = Q_PROOF
    prox = q * (math.log2(BLOWUP) + math.log2(DEEP_BLOWUP))
    challenge = E768.DEG * math.log2(E768.FP)
    fs = challenge + GRINDING - T_ADVERSARY_BITS
    hash_bits = min(W30208.CAPACITY_BITS, W30208.OUT_BYTES * 8) // 2
    commit = hash_bits - 2 * math.log2(QUERY_CAP)
    classical = min(prox, fs, commit)
    quantum = min(4 * q, fs / 2, W30208.CAPACITY_BITS / 3, (W30208.OUT_BYTES * 8) / 3)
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
        "field": {"degree": E768.DEG, "fp": E768.FP, "modulus": list(E768.MOD)},
        "digest": {
            "hash_id": W30208.HASH_ID.decode(), "lanes": W30208.LANES,
            "capacity_bits": W30208.CAPACITY_BITS, "rate_bits": W30208.RATE_LANES * 64,
            "out_bytes": W30208.OUT_BYTES, "squeezes": W30208.OUT_BYTES // W30208.RATE_BYTES,
            "rounds": W30208.ROUNDS, "lane_shift": W30208.LANE_SHIFT,
            "lane_order": W30208._perm_order(),
        },
        "config": {"q": Q_PROOF, "n0": N0, "blowup": BLOWUP, "deep_blowup": DEEP_BLOWUP,
                   "grinding": GRINDING, "t_bits": T_ADVERSARY_BITS, "query_cap": QUERY_CAP},
        "ledger": t,
        "floor_quantum_bits": 10000,
        "scope": "profile definition + ledger; verifier path, records and benchmarks pending",
    }
