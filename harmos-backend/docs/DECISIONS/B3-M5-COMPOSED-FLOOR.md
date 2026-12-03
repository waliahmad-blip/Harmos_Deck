# B3-M5 — Composed Floor for One-Level Recursion

| | |
|---|---|
| Status | LANDED with B3-M5 |
| Date | 2026-12-03 |
| Governs | `harmos.lib.kun.recursion`, `harmos-kun-rs/src/recursion.rs` |
| Interacts | KUN-SOUNDNESS.md (124.83-bit floor) · B3-FLOOR-L1.md · design §5 |

## Composition

| Layer | Claim | Soundness term |
|---|---|---|
| Outer (batched FRI, B3-M2/M3) | fold chain binds committed traces | 124.83 bits (B3-FLOOR-L1, unchanged) |
| Bridge | inner statement hash binds outer roots + final values | SHA-512: 2^256 classical / ~2^170.7 quantum (BHT) |
| Inner (fold-chain R1CS) | witness satisfies all algebraic constraints | deterministic check over the FS-bound witness — no sampling gap |

Union bound: eps_total = eps_outer + eps_bridge. The bridge term is a
hash-collision term, strictly dominated by the outer floor's hash terms,
so **the composed floor remains 124.83 bits.**

## Binding discipline

- The statement carries the outer roots and final values; the inner
  alphas are re-derived from those roots by the verifier (FS), so a
  certificate cannot be transplanted onto a different outer proof.
- rho, combined values, and fold targets are re-checked against the
  witness — the statement cannot diverge from the witness it ships.

## Honest boundaries

1. The inner check is deterministic over the disclosed witness: verifier
   work is O(|constraints|) per certificate. Verifier-work compression is
   M6's accumulation loop — this milestone lands the scaffold and the
   floor, not the verifier savings.
2. Recursion proves verifier compliance; it adds no strength to the
   original statement beyond what the outer FRI already proved.
3. Certificate sizes are measured per test run against the outer proof;
   no projected numbers appear anywhere in this document.
