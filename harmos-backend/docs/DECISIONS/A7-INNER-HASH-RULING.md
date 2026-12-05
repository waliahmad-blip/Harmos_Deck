# A7 INNER-HASH RULING — Poseidon2 in-circuit, Blake3 native

**Status:** FOUNDER RULING, 2026-12-05. Supersedes founder ruling B (2026-12-03).
**Authority:** STACK-STRENGTH.md §6.2/§6.3/§6.4 ("A7 decides"), K1 design §6.
**Owner:** founder (one owner per decision, §97).

## The ruling

Poseidon2 is the in-circuit inner hash for the KUN recursive verifier and
the ZKML adaptation. Blake3 remains the native transcript/commitment layer
outside the circuit (`transcript.py`).

## Why

Blake3 is a binary hash. In a prime-field R1CS every 32-bit add needs
range-check constraints, every XOR needs bit-decomposition, every rotation
needs rewiring: ~7,840 constraints per 64-byte compression.

Poseidon2 is field-native. x^7 S-box = ~4 mults; linear layers are native:
~1,032 constraints per 64 bytes.

Poseidon2 is ~7.6x cheaper in-circuit. The A7's first pass measured native
hash speed (where Blake3's SIMD ARX wins) and got the constraint ratio
backwards. The corrected axis — in-circuit constraint count — decides for
Poseidon2.

## What this changes

- The folding layer's default transcript is `TranscriptP2` (`integration.py`).
- The ZKML circuit's inner hash is Poseidon2 (P3).
- Blake3 stays: `transcript.py`, the native commitment layer, the seal layer.

## The gate

Poseidon2 as inner hash is CANDIDATE until the R1CS gadget test passes
(§111: ADOPTED requires a passing test). Named gate: the in-circuit
Poseidon2 gadget, constraint count pinned in the ratchet.

## What does not change

- The outer commitment layer stays SHA-512 (D150).
- The soundness floor stays 124.83 bits.
- The FRI field stays FP = 3*2^1^+1; the inner hash lives on KoalaBear.
