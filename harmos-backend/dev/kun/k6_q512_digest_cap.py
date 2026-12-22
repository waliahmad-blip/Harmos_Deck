"""Digest-construction cap for the 512-bit QUANTUM target (S45).

The width screen (S35) uses generic bounds on an n-bit digest: classical
collision n/2, quantum collision (BHT) n/3. Those bounds are only achievable if
the CONSTRUCTION actually delivers n-bit collision resistance.

The R4 digest is _sha(b) = SHA512(WIDE_A||b) || SHA512(WIDE_B||b||a): 1024 bits
of output built from two SHA-512 calls, so its collision strength is bounded by
ONE SHA-512 block = 2^256 classical (this is the S31 record, 2^256 collision /
2^1024 second preimage). Chaining more SHA-512 blocks does not raise it.

This module computes both figures so the gap is explicit.
"""
from __future__ import annotations


def digest_cap_record(n_bits: int = 1024,
                      classical_collision_bits: int = 256,
                      target_quantum_bits: int = 512) -> dict:
    width_only_quantum = n_bits / 3.0
    width_only_classical = n_bits / 2.0
    eff_bits = 2 * classical_collision_bits
    construction_quantum = eff_bits / 3.0
    required_effect_bits = 3 * target_quantum_bits
    required_classical_collision = required_effect_bits // 2
    return {
        "r4_construction": ("_sha(b) = SHA512(WIDE_A||b) || SHA512(WIDE_B||b||a); "
                            "1024-bit output, bounded by one SHA-512 block"),
        "r4_output_bits": n_bits,
        "r4_classical_collision_bits": classical_collision_bits,
        "width_only_quantum_bits": round(width_only_quantum, 4),
        "width_only_classical_bits": round(width_only_classical, 4),
        "effective_bits_for_bht": eff_bits,
        "construction_qualified_quantum_bits": round(construction_quantum, 4),
        "target_quantum_bits": target_quantum_bits,
        "gap_bits": round(target_quantum_bits - construction_quantum, 4),
        "chained_sha512_1536_still": {
            "output_bits": 1536,
            "classical_collision_bits": classical_collision_bits,
            "quantum_bits": round(construction_quantum, 4),
            "note": "concatenating a third SHA-512 block does NOT help: the "
                    "bottleneck is one SHA-512 block",
        },
        "required_for_target": {
            "output_bits": required_effect_bits,
            "classical_collision_bits": required_classical_collision,
            "note": "needs a hash with genuine 768-bit classical collision "
                    "resistance (1536-bit capacity), not SHA-512 blocks",
        },
        "figure_or_gate_change": "none",
        "scope": "digest-construction cap only; the hash choice is a founder decision",
    }
