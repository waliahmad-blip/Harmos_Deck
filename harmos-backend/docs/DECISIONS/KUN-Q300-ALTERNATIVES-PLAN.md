# KUN A5 — alternatives equal-security comparison plan

Canonical logic source: `docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md`.

## Status

The advisor red gate `alternatives` remains open. WHIR, STIR, and BaseFold
have not been compared at equal justified security in this repository.

No equal-security figure is established. No new I300 or Q300 figure is
established. E3 remains blocked with status
`NO_I300_END_TO_END_FIGURE_ESTABLISHED`.

## Hard rules

* Compare only at equal justified security and equal application statement.
* Do not average or max-pick across V-A/V-B/V-C/V-D.
* Every future figure must cite verifier version and security game.
* Separate interactive, noninteractive, and work quantities.
* Separate ZK-capable and non-ZK constructions.
* Do not compare a proof-size benchmark to a soundness proof.

## Comparison matrix to fill from primary sources

| Axis | KUN current | WHIR | STIR | BaseFold | Required source |
|---|---|---|---|---|---|
| Statement | application R1CS + fold chain + KUN verifier | unspecified | unspecified | unspecified | theorem statement |
| Field | KoalaBear / degree-11 extension where used | unspecified | unspecified | unspecified | field section |
| Rate | CURRENT FriConfig | unspecified | unspecified | unspecified | parameter table |
| Queries | 33 current / 1000 research profile | unspecified | unspecified | unspecified | query complexity theorem |
| Prover cost | measured KUN benchmarks only | unspecified | unspecified | unspecified | prover complexity theorem |
| Verifier cost | measured KUN benchmarks only | unspecified | unspecified | unspecified | verifier complexity theorem |
| Commitment | SHA-512 Merkle / final-root-only M5 wire | unspecified | unspecified | unspecified | commitment construction |
| FS model | interactive FS-oracle ledger | unspecified | unspecified | unspecified | transcript theorem |
| Noninteractive security | not established | unspecified | unspecified | unspecified | FS reduction / QROM proof |
| Quantum work | not established | unspecified | unspecified | unspecified | quantum analysis |
| ZK | confidential layer open | unspecified | unspecified | unspecified | ZK section |
| Implementation | Python + Rust reference | unspecified | unspecified | unspecified | benchmark harness |

## Required sourcing work

1. Fetch and hash WHIR, STIR, and BaseFold primary sources.
2. Extract exact theorem statements and parameter assumptions.
3. Normalize to the same security game and failure probability.
4. Normalize to the same application statement and field constraints.
5. Measure proof size and verifier work on the same fixture class.
6. Publish a table with explicit `NOT ESTABLISHED` cells where sourcing is missing.

## Q300

Q300 remains advisor-gated by:
- `q300-binding`
- `wide-digest`
- `noninteractive`
- `q300-profile`
- `alternatives`
