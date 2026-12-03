# B3 — Final Compression Report (all numbers measured this run)

| | |
|---|---|
| Date | 2026-12-03T12:58:34Z |
| Params | T=4, n0=256, final_size=16, q=8, KoalaBear, SHA-512 |
| Baseline | dev/kun/b3_baseline.json (M1, PROFILED) |

## Measured wire sizes

| scheme | bytes | vs flat |
|---|---|---|
| flat: T separate single-trace proofs, f=2 | 50048 | 1.00x |
| batched f=2 | 12704 | 3.94x |
| batched f=4 (ADOPTED, B3-M3) | 6464 | 7.74x |
| f=4 + 8 inner certificates (full disclosure) | 11472 | 4.36x |
| f=4 + accumulator object (tip + 8 links) | 7048 | 7.10x |

## Verification status (measured this run)

- batched f=4 verifies: True
- chained accumulator over 8 certificates verifies: True (ok)
- accumulator wire parse roundtrip: True
- chain depth: 8 links; tip commits to all of them in order

## Honest reading

- The ADOPTED, shipped compression is batched f=4: 50048 B -> 6464 B (87.1% smaller), floor 124.83 bits preserved (B3-FLOOR-L1.md).
- Full-disclosure certificates EXCEED the outer proof alone: they restate
  the witness. Their value is binding + auditability (FS-bound statements,
  composed floor), not bytes.
- The accumulator object is tiny (tip + links); it aggregates and orders
  the chain but does NOT fold verifier work. Verifier-work compression —
  the actual recursion payoff — is the post-launch accumulation ladder
  (Nova-style folding, design §8).
- Serialized sizes here are exact wire bytes; the M1 profiler's object
  walk counted ints at 8B and is retained only as the baseline artifact.
