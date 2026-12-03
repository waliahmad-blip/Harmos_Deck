# B3-M6 — Chained Certificate Accumulation

| | |
|---|---|
| Status | LANDED |
| Date | 2026-12-03 |
| Governs | `harmos.lib.kun.accumulate`, `harmos-kun-rs/src/accumulate.rs` |
| Interacts | B3-RECURSION-DESIGN.md §4 L5 · B3-M5-COMPOSED-FLOOR.md |

## Construction

- `link_0 = H("kun/accum/link/v1\0" || 0^64 || H(stmt_0))`
- `link_i = H("kun/accum/link/v1\0" || link_{i-1} || H(stmt_i))`
- `tip = link_last` — one 64-byte value commits to the whole chain, in order.
- Domain tag + zero genesis prev prevent link/transcript ambiguity (G5).

## Properties (all pinned by tests, both languages)

1. **Cascade:** tampering any statement changes its link AND every later
   link — a verifier holding the tip detects the earliest divergence.
2. **Order:** certificate reordering is rejected (links are chained, not a set).
3. **Witness layer:** witness tampering passes the chain but fails the
   per-certificate constraint check — two independent binding layers.
4. **Wire:** strict parser; count field must equal link count; parse
   roundtrip byte-identical Python<->Rust (differential CLI).

## Honest boundary

Verifier work is O(links) certificate checks. The chain aggregates and
orders; it does NOT fold verifier work. Nova-style folding of the
verifier is the post-launch ladder (design §8). The floor is unchanged:
the chain adds hash-collision terms only, dominated by the existing
SHA-512 terms in B3-M5-COMPOSED-FLOOR.md.
