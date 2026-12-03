# B3 — Measured Baseline & Compression Projections

| | |
|---|---|
| Generated | 2026-12-03T11:14:29Z |
| Source | `dev/kun/b3_baseline.json` |
| Mode | PROFILED |

## Measured proof (flat FRI)

- type: `FriProof`
- total (estimated): **5208 bytes** — ints at 8B, conservative
- components:

| component | bytes | pct |
|---|---|---|
| `queries` | 4992 | 95.9% |
| `roots` | 192 | 3.7% |
| `final_values` | 16 | 0.3% |
| `n0` | 8 | 0.2% |

### Role classification

| role | bytes |
|---|---|
| final_poly | 16 |
| other | 5192 |

Verify round-trip: `None` ok=False

## Projections (PROJECTIONS, not measurements)

### L1 — multi-trace batching

| trace count T | shared before | shared after | kappa overhead | total after | saved vs flat |
|---|---|---|---|---|---|
| 2 | 0 | 0 | 32 | 5240 | -32 |
| 4 | 0 | 0 | 64 | 5272 | -64 |
| 8 | 0 | 0 | 128 | 5336 | -128 |

### L2 — folding factor 2 -> 4

- rounds: 4 -> 2
- commitments after: 0
- auth paths after: 0
- openings after (leaf doubles): 0
- total after: **5208** (saved 0)

## Honest boundaries

- Projections assume the role classification above is exhaustive;
  the M2/M3 gates re-measure, never trust these numbers.
- L1's kappa overhead is counted in the floor recomputation
(design §5) before any batching code merges.
- Ints at 8B overstate KoalaBear elements (4B); ratios, not
absolute bytes, are the decision inputs.

