# B3-M3 — Folding Factor Decision (measured)

| | |
|---|---|
| Date | 2026-12-19T22:32:55Z |
| Params | T=4 traces, n0=256, final_size=16, q=8, KoalaBear, SHA-512 |
| Interacts | B3-RECURSION-DESIGN.md §4 L2 · B3-FLOOR-L1.md |

## Measured serialized proof sizes

| fold factor | rounds | bytes | verifies | note |
|---|---|---|---|---|
| 2 | 4 | 14724 | yes | |
| 4 | 2 | 7588 | yes | |
| 8 | — | — | — | invalid for these params (n0/final_size must be a power of fold_factor) |

## Wire format

- v2: `fold_factor` is an explicit serialized field (4B, after `q`).
- Range-path authentication replaces single-leaf paths on folded levels:
  the verifier folds the f contiguous leaves itself, so each level's path
  costs log2(N_k) - log2(f) entries.

## VERDICT: adopt fold_factor=4 — measured 7588 B vs 14724 B at f=2 (48.5% smaller)

- 2 folding rounds at f=4 (vs 4 at f=2).
- Default stays 2 this milestone: the M2 differential contract and every
  existing caller are untouched; the default flip rides with M4, where the
  verifier arithmetization pins the chosen factor into the circuit.
- Soundness: fold algebra is unchanged for every factor (alpha_k uniform,
  transcript-bound); B3-FLOOR-L1.md applies verbatim — no floor impact.
- Both Python and Rust serialize the winning factor byte-identically
  (differential tests pin f=2 and f=4).
