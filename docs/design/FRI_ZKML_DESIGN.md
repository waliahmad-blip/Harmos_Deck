# FRI zkML design — conservation circuit first

Status: DESIGN. Nothing is built. Tag: [Advanced Cryptography — Specialist Review Required].

## Why
The platform needs a post-quantum-sound proof system for conservation claims.
EZKL was deleted (D15) because it used KZG over BN254, a pairing-based
commitment that is not post-quantum. The replacement is FRI/STARK.

## Ruled constraints (founder)
- FRI + Fiat-Shamir, SHA-512 inner (D162).
- Raw proofs are never Groth16-wrapped.
- SHA3/Keccak inner is permitted.
- The conservation circuit is the first circuit.
- KUN-PQ is the founder's own system; this design does not redesign it.

## First deliverable: the conservation circuit
A small circuit that proves a conservation invariant (inputs sum to outputs)
over integer arithmetic. It tests the FRI pipeline end to end before any
zkML model is quantized.

## Open, to resolve before the build
- The exact field and the FRI parameters (rate, blowup, number of rounds).
- The commitment scheme for the trace (Merkle over the field, SHA-512).
- The verifier's memory and time budget.
- Whether the first circuit is a STARK or a bare FRI commitment.

## Not claimed
- No zkML model is quantized yet.
- No proof of a real model's inference exists.
- The conservation circuit is a pipeline test, not a production proof.
