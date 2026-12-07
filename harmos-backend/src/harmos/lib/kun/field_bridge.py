"""Field bridge between the kun constraint prime (integration.P) and the
FRI folding prime (fri.FP) — Lane B, turn 8.

Live probe verdict (turns 6-7): DISTINCT primes.
    integration.P = 2130706433
    fri.FP        = 3221225473
Same INTEGER below P represents identically in both fields, but arithmetic
diverges ((a+b) mod P != (a+b) mod FP). Every P<->FP crossing in prover or
verifier code MUST route through this module so the audit has one door.

  - lift_p_to_fp(v): lossless (P < FP — every P-element fits canonically).
  - reduce_fp_to_p(w): w mod P with the CRT-gap wrap HAZARD documented;
    callers must guarantee P-boundedness upstream.
  - bridge_consistent(v): roundtrip auditor used by tests + debug paths.
  - crt_gap_size(): count of FP-elements with no lossless P-image.
"""
from __future__ import annotations

import importlib


def _primes():
    I = importlib.import_module("harmos.lib.kun.integration")
    F = importlib.import_module("harmos.lib.kun.fri")
    return I.P, F.FP


def lift_p_to_fp(v: int) -> int:
    P, FP = _primes()
    if not 0 <= v < P:
        raise ValueError(f"lift_p_to_fp: {v} is not a canonical P-element")
    return v


def reduce_fp_to_p(w: int) -> int:
    P, FP = _primes()
    if not 0 <= w < FP:
        raise ValueError(f"reduce_fp_to_p: {w} is not a canonical FP-element")
    return w % P


def bridge_consistent(v: int) -> bool:
    P, FP = _primes()
    if not 0 <= v < P:
        return False
    return reduce_fp_to_p(lift_p_to_fp(v)) == v


def crt_gap_size() -> int:
    P, FP = _primes()
    return FP - P
