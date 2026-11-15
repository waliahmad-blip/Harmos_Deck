> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# ADR-0001 — Proof system

Date: 2026-11-08
Status: ACCEPTED for the current circuit. Revisit before the first anchored root.
Deciders: founder. Recorded by: engineering.
Ledger: D77, C4, D75, D79, D80, D81, D95.

Four decisions, in the order they constrain each other. **Most properties come
from the bottom layer**, which is why commitment is decided last and matters most.

---

## 1 · Proof system — halo2

Chosen because EZKL compiles ONNX to halo2 and the circuit already exists.

What it inherited that was never chosen: everything in decisions 2–4.

---

## 2 · Arithmetisation — PLONKish, fixed-point over a prime field

Consequence: the statement is expressed at a fixed scale. `input_scale: 8`,
`param_scale: 8`, `lookup_range: [-32768, 32768]`, so the representable magnitude
is **±128 units**. Recorded as F23 and D78. A conservation claim over ±128
cannot describe a large flow, and the range appears in no other document.

---

## 3 · Protocol — KZG, universal, updatable setup

Consequence: a structured reference string is required **by the verifier**.
`ezkl_engine.py:588` passes `srs_path`, so verification cannot proceed without
it.

- The reference string is 16,777,476 B = 2^19 G1 points.
- The circuit is `logrows: 17`, so 2^17 points suffice: 4,194,304 B.
- The artifact cap is 8,388,608 B, so the current file exceeds it by **exactly
  2.0×**, while the correct-size file would fit with room to spare (D81).
- `srs_provenance_id` is `unattested`. HARMOS ran no ceremony. The transcript
  entry the file derives from is not established (WIRE_FORMAT §13 item 1).

---

## 4 · Commitment — KZG over BN254

**This is the decision. Halo2 was incidental.**

| Property | Comes from this choice |
|---|---|
| Trusted setup required | yes — and it is unattested |
| Post-quantum | **no** — discrete log and pairings fall to Shor |
| Verifier needs 16.7 MB | yes |
| Artifact cap conflict | yes |
| Proof size 18 KB | yes |

One line would have prevented T20, T21, the SRS provenance item and D67 §5:

> KZG over BN254 — discrete-log based, not post-quantum, trusted setup unattested.

---

## Consequences accepted

1. The conservation proof is **verifiable computation, not zero-knowledge**.
   `input_visibility` and `output_visibility` are `Public` (F22, D75).
2. It carries **no post-quantum claim**. It is quarantined so it cannot weaken
   the receipt layer's PQ claim (C2).
3. `check_mode: UNSAFE` is a soundness relaxation. Either recompile in `SAFE` and
   re-pin the vk digest, or record it as accepted scope. **Undecided** (D79).
4. The statement is scale 2^8, two-input. The three-flow model that covers fees
   is IN BUILD (T21).

---

## Options considered and why not taken

| Option | Why not |
|---|---|
| Groth16 | circuit-specific setup, same classical assumption, smaller proof — no benefit here |
| FRI / STIR | transparent and PQ, but 40–200 KB proofs and the on-chain column does not apply to HARMOS |
| STARK + Groth16 wrapper | **the trap.** The wrapper reintroduces a curve and destroys the PQ property |
| Lattice (LatticeFold, Ajtai) | architecturally the right answer — one assumption family instead of two — but research-stage in 2026 |
| **Recompute and attest** | strongest option for a 38-row circuit over public data. Recorded as D80 Option A, **not taken** |

---

## Not applicable to HARMOS

- **On-chain verification.** HARMOS has no on-chain verifier. The Bitcoin
  footprint is an OP_RETURN hash. Any constraint set copied from a rollup that
  requires cheap on-chain verification eliminates every post-quantum option
  before analysis begins.
- **Recursion.** One batch per day. No aggregation, no proof composition.

Recorded so no future session invents the requirement.

---

## What would change this decision

| Trigger | Action |
|---|---|
| A lattice proof system reaches audited production | re-evaluate; it collapses to one assumption family |
| The proof is required to hide its inputs | KZG-PLONK cannot; requires a different system |
| The circuit grows past 2^17 rows | the SRS question changes entirely |
| An audited statement of `check_mode` is unsatisfiable | recompile and re-pin |

## Revisit deadline

**Before the first anchored root.** After it, the SRS digest is inside receipts
and the proof system cannot change without invalidating every verification.