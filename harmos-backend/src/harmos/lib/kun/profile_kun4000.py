"""KUN-4000: the profile whose quantum floor is 4000 bits (no ceiling).

Everything here is DERIVED from the two primitives it names:
  ext_field128  (x^128 + 1630978588*x + 241093507, irreducible)
  wide_digest6144 (HARMOS-W6144, 104 lanes, capacity 6144, 12 squeezes)
Nothing is typed by hand: the ledger is computed by ledger_terms().
"""
from __future__ import annotations
import math

from harmos.lib.kun import ext_field254 as E254
from harmos.lib.kun import wide_digest12032 as W12032

PROFILE_ID = "KUN-4000-v1"
LEDGER_VERSION = "kun-ledger-v4"
TRANSCRIPT_VERSION = "kun-transcript-v6-4000"
WIRE_VERSION = "v7-4000"

# domain tags: NEW, so a KUN-4000 proof can never be read as a legacy proof
DEEP_DOMAIN = b"kun/fri/deep/v6-4000"
LEAF_PREFIX = b"HARMOS-FRI-LEAF-4000\x00"
NODE_PREFIX = b"HARMOS-FRI-NODE-4000\x00"

Q_PROOF = 1001          # proof queries (Q//4 + 1: the floor lands with 4 bits of margin)
N0 = 1024               # domain size, next power of two >= Q_PROOF
BLOWUP = 16
DEEP_BLOWUP = 16
GRINDING = 0           # no nonce is implemented; credit is zero
T_ADVERSARY_BITS = 16  # log2(t), the adversary oracle-query budget
QUERY_CAP = 1024       # must be >= Q_PROOF


def ledger_terms() -> dict:
    q = Q_PROOF
    prox = q * (math.log2(BLOWUP) + math.log2(DEEP_BLOWUP))
    challenge = E254.DEG * math.log2(E254.FP)
    fs = challenge + GRINDING - T_ADVERSARY_BITS
    hash_bits = min(W12032.CAPACITY_BITS, W12032.OUT_BYTES * 8) // 2
    commit = hash_bits - 2 * math.log2(QUERY_CAP)
    classical = min(prox, fs, commit)
    quantum = min(4 * q, fs / 2, W12032.CAPACITY_BITS / 3, (W12032.OUT_BYTES * 8) / 3)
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
        "field": {"degree": E254.DEG, "fp": E254.FP, "modulus": list(E254.MOD)},
        "digest": {
            "hash_id": W12032.HASH_ID.decode(), "lanes": W12032.LANES,
            "capacity_bits": W12032.CAPACITY_BITS, "rate_bits": W12032.RATE_LANES * 64,
            "out_bytes": W12032.OUT_BYTES, "squeezes": W12032.OUT_BYTES // W12032.RATE_BYTES,
            "rounds": W12032.ROUNDS, "lane_shift": W12032.LANE_SHIFT,
            "lane_order": W12032._perm_order(),
        },
        "config": {"q": Q_PROOF, "n0": N0, "blowup": BLOWUP, "deep_blowup": DEEP_BLOWUP,
                   "grinding": GRINDING, "t_bits": T_ADVERSARY_BITS, "query_cap": QUERY_CAP},
        "ledger": t,
        "floor_quantum_bits": 4000,
        "scope": "profile definition + ledger; verifier path, records and benchmarks pending",
    }
