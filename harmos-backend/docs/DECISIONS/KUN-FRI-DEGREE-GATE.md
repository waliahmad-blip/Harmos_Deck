# KUN-FRI-DEGREE-GATE — verifier-first degree audit (Advisor Review-5 D2)

Status: SCAFFOLD. The gate answers "what degree claim does an ACCEPTING
verifier enforce, with what error?" — not "what degree did the honest
prover produce?"

## Per-layer degree ledger (initial, static-analysis pass)

| Layer | Domain D_i | Committed object | Fold equation | Expected next dim | Verifier check | Degree claim |
|---|---|---|---|---|---|---|
| 0 (columns) | L_0 = n0 (integer 1024 in the benchmark fixture; PARAMETER, not fixed) | `_leaf0(col)` per column j — T column commitments | TBD below | TBD | path auth only | **OPEN — column commitments assert NO degree by themselves** |
| 1..r (folds) | halving per fold_factor=2 | `_leafk(v)` per value | see equation below | TBD | `_verify_path` + level value checks | **OPEN** |
| terminal | final_size | `_leafk(final_values)` | — | — | final-values check | **OPEN — terminal check trace required** |

## Fold equation (verbatim from batched.py, static read this turn)
(fold region not auto-located — manual read queued)

## Classification (advisor D1 — column index j vs evaluation point x)

PENDING the equation read above. The classification decides:
- across-columns only -> STOP C1 as direct FRI transfer; open a K6
  low-degree-test candidate (advisor's "useful result, not a failed audit")
- across-points (fiber/weights/domain-map/terminal enforced) -> seek the
  closest proved analysis of this exact batched protocol
- both -> separate the batching lemma from the proximity lemma

## Gate artifacts (per Review-5 D2 table — all OPEN)

1. Per-layer degree ledger: INITIATED (this document)
2. Terminal check trace: OPEN
3. Independent small-domain oracle (interpolate committed words at a tiny
   domain, fixtures at k_i-1 and k_i): OPEN — includes the advisor's
   full-opening reference mode for tiny public fixtures
4. Statement-to-code implication (falsity -> distance): OPEN — this is
   where the calculator's delta is earned

## Graduation rule (Review-5 next-commit directive)

No bit figure graduates from "theorem example" to "KUN verifier bound"
without BOTH a degree-gate artifact ID and a distance-implication ID.
Enforced by tests/test_kun_i300_claim_graduation.py.

## Review-6 R2 — two additional prerequisite rows (turn 28)

| New row | Required artifact | Acceptance criterion | Status |
|---|---|---|---|
| **Representation and fold identity** | For each layer: what a stored value represents, the map from index to domain point, the two parent indices, their field coordinates, the child coordinate, and the verifier's equation. | Derive degree reduction for ALL polynomials in the declared degree range; cross-check with constant, X, and degree-boundary fixtures. | OPEN — the P(X)=X fixture (turn 28, dev/kun/k6_fold_fixture_results.json) is the first artifact |
| **Column-to-first-fold linkage** | Trace one value from each statement-bound column, through its authenticated leaf, into the first object whose RS proximity is claimed; record batching coefficients, sampling order, consuming equation. | Independent reviewer identifies which column claim ceases to be checked if the linkage is removed. | OPEN |

## Terminal sanity check (Review-6) — ANSWER SLOT

Question: at the 256-point fixture (k_0=16, rate 1/16), four folds give
16->8->4->2->1. The terminal domain has 16 points but the terminal
polynomial must have degree <1 (CONSTANT). Which verifier check enforces
that constant terminal claim?

ANSWER (turn 29, from the batched_verify dump — push-8, lines 277-347):

The verifier enforces, on the terminal layer:
  (a) len(final_values) == final_size          ("final_size")
  (b) all values in [0, P)                     ("final_range")
  (c) final_root == Merkle root of the terminal values ("final_root")
  (d) per-query fold_final: each query chain's last fold output equals
      final_values[i] for i < final_size       ("fold_final")

There is NO check that the terminal word is CONSTANT (degree < 1).
Per the advisor's criterion — "only the 16 entries have valid
authentication paths" — the degree gate REMAINS OPEN on the terminal row.

Additionally recorded: the verifier's per-level check is value-consistency
(expected == next-level value at the folded index) plus Merkle path
authentication. No representation-changing equation is enforced anywhere
on the accepting path — consistent with the R1 addendum's C1-stop verdict.

