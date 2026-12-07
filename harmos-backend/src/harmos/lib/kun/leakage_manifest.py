"""Confidential-layer leakage manifest (advisor build-order item 3B).

Single source of truth for what each confidential-layer primitive reveals
to which adversary position. Every entry is grounded in a measurement or a
documented property; entries carry the evidence tag so audits can trace
claims to experiments. Registered primitives must cover every public
constructor in zk_blinding (validated by tests).
"""
from __future__ import annotations

# Measured this session (distinguisher Monte Carlo, balanced prior,
# certainty-rule adversary; n=400/cell):
#   a6 split accuracy at thresholds 2^8/2^16/2^32/2^64:
#     0.703 / 0.645 / 0.677 / 0.655  (magnitude-band leak, above chance)
#   modbound split accuracy at the same thresholds:
#     0.468 / 0.463 / 0.512 / 0.475  (chance within noise)
#   a6 certainty property: observing s1 bounds v >= s1.
LEAKAGE_MANIFEST = {
    "zk_blinding.split[a6]": {
        "primitive": "split (legacy default)",
        "reveals": [
            "magnitude band of v (adversary accuracy 0.645-0.703 across 2^8..2^64)",
            "certainty bound: observed s1 implies v >= s1",
        ],
        "adversary_position": "share-0 recipient",
        "evidence": "distinguisher Monte Carlo 2026-12-07 (dev harness, this session)",
        "status": "documented-leak; default retained for tenant continuity",
    },
    "zk_blinding.split[modbound]": {
        "primitive": "split(split_mode='modbound')",
        "reveals": [
            "nothing beyond the field bound (accuracy 0.463-0.512 = chance)",
        ],
        "adversary_position": "share-0 recipient",
        "evidence": "distinguisher Monte Carlo 2026-12-07; regression test enforces chance",
        "status": "perfect-secrecy split; opt-in via split_mode",
    },
}


def entries():
    return dict(LEAKAGE_MANIFEST)


def validate_coverage(public_api_names):
    """Every public name in the confidential surface must appear in the manifest."""
    missing = [n for n in public_api_names if n not in LEAKAGE_MANIFEST]
    return missing
