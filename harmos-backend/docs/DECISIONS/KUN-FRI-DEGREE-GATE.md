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

## K6 MULTI-ROUND ARTIFACT (turn 30) — the gate's first full-chain evidence

`src/harmos/lib/kun/k6_low_degree_fixture.py` now implements the FULL
256->128->64->32->16 chain (MultiRoundChain) with a verifier-side
`verify_chain` that (a) recomputes EVERY fold from the previous level's
fiber pairs and (b) ENFORCES THE TERMINAL-CONSTANT CLAIM — the check the
terminal answer above showed REF lacks.

Measured at the k_0 = 16 boundary (the advisor's "fixtures at k_i-1 and
k_i"):
- degree 15 (last honest): 15 -> 7 -> 3 -> 1 -> 0 — terminal CONSTANT,
  chain accepted.
- degree 16 (first violator): 16 -> 8 -> 4 -> 2 -> 1 — terminal LINEAR;
  the fold chain is SELF-CONSISTENT without the terminal check, and the
  terminal-constant enforcement is the SOLE check that rejects it.

That asymmetry is the demonstration the advisor asked for: fold
consistency alone never enforces a degree claim; the terminal-constancy
check does. K6's terminal row: ENFORCED (in the candidate). REF's
terminal row: STILL OPEN (batched_verify has no such check).

Remaining gate rows (unchanged): column-to-first-fold linkage,
statement-to-code implication (falsity -> distance), independent
small-domain oracle cross-checks at k_i-1/k_i (partially delivered —
this fixture IS the full-opening reference mode for the tiny domain).

## DEGREE-COUNTER CORRECTION (turn 30c)

The finite-difference degree counter had an off-by-one (increment before
the zero-check), reporting constants as degree 1 and linears as degree 2.
Fixed: constant=0, linear=1, quadratic=2 (verified). Impact on the record:
the push-8 raw-fold fixture's printed degrees shift down by one (the
P(X)=X raw output is degree 1, not 2) — the raw-vs-standard EQUATION-MATCH
evidence (the decisive finding) is unchanged. The multi-round k-boundary
numbers in this file were computed with the corrected counter.

## DEGREE-MEASUREMENT TOOL NOTE (turn 30d)

Two degree counters now exist in the K6 fixture module, and the
distinction matters:
- `poly_degree_of_sequence` (finite differences): valid ONLY for
  consecutive-integer evaluation domains. On coset domains it measures
  the INDEX-interpolant degree — inflated (a degree-1 word on a 16-point
  coset measured 15 in the turn-30c run).
- `poly_degree_on_domain` (Lagrange interpolation over the actual
  points): the honest tool for coset domains, and the measurement the
  independent small-domain oracle row requires.

Corrected k-boundary numbers (domain-interpolated): degree-15 folds to
true terminal degree 0 (constant, accepted); degree-16 folds to true
terminal degree 1 (non-constant, caught ONLY by the terminal-constant
check). The turn-30c "terminal_degree=15" reading was the index-
interpolant artifact, now superseded.

## KUN-MD SWEEP FINDINGS (turn 31b — founder directive executed)

Sweep of project-root KUN markdown (2 files with FRI-relevant content):

1. `docs/DECISIONS/KUN-CONSTRAINT-SYSTEM.md`: already specifies
   "base field + degree-3 extension" for 2^128 FRI soundness (ethSTARK-
   aligned) and the KZG-over-BN254 -> FRI-based hash-Merkle commitment
   migration. Our I300 work is the SAME principle at a higher target
   (degree-11 extension, 300-bit interactive budget) — the sourcing pass
   must reconcile the two framings explicitly so the ledger shows one
   continuous lineage, not two competing parameter stories.
2. `docs/DOSSIERS/canon/kun-equation-2027.md`: the canon already carries
   the FRI compilation (v2 §3.1/3.3) and the sums-of-powers lineage with
   soundness |res|^2 <= tau^2 — consistent with the statement kernel's
   bounded-residual semantics (tau bounds the SQUARED norm).

Conclusion: no contradiction found; the sweep CONFIRMS the I300 path is
the canon's own trajectory. The Haboeck excerpts (banked this turn) are
the bridge document for the sourcing pass.

## LINKAGE ROW: CLOSED for the K6 candidate (turn 31-B2)

The row's acceptance criterion — "an independent reviewer can identify
exactly which column claim would cease to be checked if that linkage
were removed" — is now met, with the linkage made EXECUTABLE rather
than merely described:

- `src/harmos/lib/kun/k6_linked_mode.py`: the K6 chain's level-0 input
  is constructed by the PRODUCTION commitment machinery itself
  (_leaf0 packing -> merkle_levels -> root0 -> _challenge rho ->
  rho-combined word -> MultiRoundChain). The linkage is the production
  construction, not an analogy.
- LINEARITY frozen: fold(rho-combination) == rho-combination(folds) at
  every level — testing the combined word genuinely tests every column.
- PROPAGATION frozen: tampering any column value changes the tested
  terminal (the claim stays attached to the columns).
- DETACHMENT NAMED: removing the rho-combination detaches EVERY column
  claim from the tested object simultaneously; removing the leaf0
  packing fails path0. Both are verifier-enforced in production
  (batched_verify L19-L44: "rho" recompute, "path0" authentication).
- Determinism frozen: same columns + same root0 -> same tested word;
  different columns -> different tested word.

Scope note: rho is FS-derived from root0 via the production challenge
function; the transcript-binding of root0 itself remains a tracked
hypothesis in the FRI theorem ledger (separate from this linkage
result). With this row closed, the degree gate's remaining OPEN rows
are: statement-to-code implication (falsity -> distance) and the
FS-binding hypothesis — plus the Haboeck theorem mapping.

## BCI+20 MAPPING TABLE (turn 33) — the sourced modern theorem vs the K6 chain

Source: ethSTARK v1.2 Theorem 3 (= [BCI+20, Thm 8.3]), extracted verbatim
at docs/refs/ethstark_thm3_extraction.md; CALIBRATED against the paper's
numerical example at rho=1/4 (the alpha-consistent reading — the example's
stated 2^-4 is a FLAGGED DISCREPANCY recorded in the extraction md: the
paper's own alpha arithmetic 0.25006 = 2^-2.0006 and alpha_0^65 = 2^-129.98
reproduce exactly at rho=1/4, and the doc's own suggested parameters use
rho=1/4).

| Theorem precondition | K6 chain status |
|---|---|
| V^(0) = RS[F, D^(0), k^(0)]; D^(0) a coset of a 2-smooth multiplicative group | MATCHED — CosetDomain: multiplicative coset, power-of-two size, non-unit offset |
| Batched input: f^(0) = f_0 + sum x_i f_i (random linear combination, FS-bound) | MATCHED — linked mode: rho-combined word, rho = _challenge(b"kun/batch/rho", root0), production machinery |
| COMMIT phase: per-round verifier challenge, prover commits the folded level | MATCHED structurally — per-round alphas (FIXED in the fixture; the FS binding of the alphas is the tracked hypothesis) |
| Folding: l^(i)-to-1 maps | MATCHED — l=2 per round, fiber equation verified (P=1/X/X^2 fixtures + differential + 100% mutation score) |
| QUERY phase: s invocations checking consistency | MATCHED (stronger) — verify_chain recomputes EVERY fold (full-opening reference); the s-query arithmetic applies to the sampled production shape |
| Terminal: f^(r) in V^(r) assumed | MATCHED (stronger) — K6 terminal-constant check ENFORCES degree < 1 |
| q >> n^2 | MATCHED at ext degree >= 12 (q ~ 2^409 vs n^2 = 2^1^) |
| Correlated-agreement density < alpha_0 for false claims | OPEN — this IS the falsity->distance implication |
| Challenges FS-bound to the transcript | OPEN — the FS-binding hypothesis |

## THE HEADLINE (conditional on the two open rows)

Calibrated BCI+20 bound at rho=1/16, n=2^20 (exact alpha_0 = 7/96 at
m=3 -> 3.776 bits/query):
- degree-11 CAPS at every m (commit term 2^-219..-277 dominates) — the
  same composition-rule finding, now under the modern bound
- WINNERS (recorded sweep): deg-12/m=3 s=80; deg-13/m=20 s=76;
  deg-14/m=20 s=76; deg-14/m=2047 s=76; deg-15/16 all meet
- THE MODERN THEOREM TRADES QUERY COUNT FOR FIELD WIDTH: ~76-80 queries
  (vs 919 under the 2018 reading) at extension degree 12-14 (vs 11)
- the founder's adopted 1000-query count has ~12x headroom on the query
  axis; field width is the new knob (founder's call; ruling stands)
- ALL conditional on the open rows — NOT_CERTIFIABLE precedence enforced
  in the calculator's BCI+20 mode (live hypothesis count).



## SWEEP CORRECTED (turn 34, per Review-7 R2b)

Per-row fields (m, alpha, s, alpha^s, eps_C, eps_total) now printed and
frozen (dev/kun/k6_bci20_sweep_full_columns.json). Corrections:
- at alpha = 7/96 (m=3): 76 queries = 287.10 bits — CANNOT meet 300;
  the m=3 rows need s=80 (302.21 bits)
- the 76-query rows are the m>=20 rows (alpha = 41/640 -> 301.2 bits
  at 76) — one alpha per row, no mixing in headlines
- degree-11 caps at every m (unchanged); winners: deg-12/m=3 s=80,
  deg-13..14/m>=20 s=76 — all conditional on the open rows


## LABEL NARROWING (turn 34, per Review-7 disposition)

1. "LINKAGE ROW: CLOSED" is narrowed to: **VALUE linkage closed** — the
   tested word is provably the rho-combination of the committed columns.
   Batching SOUNDNESS (proximity linkage: that proximity of one random
   combination implies compatible low-degree explanations for all columns)
   remains OPEN — the Haboeck sec-2/sec-3.3 correlated-agreement lemma is
   the open theorem side.
2. "4/4 mutations killed" applies to those four seeded mutants — not to
   every adversarial proof. Mutation score is a floor on suite quality,
   not a completeness claim.
3. Notation: the batching challenge is renamed **batch_challenge** in the
   ledger (it formerly shared the symbol rho with the code rate). The
   production code identifier `rho` is unchanged — renaming it is a
   separate, reviewed change.
4. VerifiedClaim detail now identifies the EXPERIMENTAL relation and
   carries no I300 strength assertion (enforced in
   tests/test_kun_relation_to_oracle_gate.py).


## SWEEP CORRECTED (turn 34, per Review-7 R2b)

Per-row fields (m, alpha, s, alpha^s, eps_C, eps_total) now printed and
frozen (dev/kun/k6_bci20_sweep_full_columns.json). Corrections:
- at alpha = 7/96 (m=3): 76 queries = 287.10 bits — CANNOT meet 300;
  the m=3 rows need s=80 (302.21 bits)
- the 76-query rows are the m>=20 rows (alpha = 41/640 -> 301.2 bits
  at 76) — one alpha per row, no mixing in headlines
- degree-11 caps at every m (unchanged); winners: deg-12/m=3 s=80,
  deg-13..14/m>=20 s=76 — all conditional on the open rows


## LABEL NARROWING (turn 34, per Review-7 disposition)

1. "LINKAGE ROW: CLOSED" is narrowed to: **VALUE linkage closed** — the
   tested word is provably the rho-combination of the committed columns.
   Batching SOUNDNESS (proximity linkage: that proximity of one random
   combination implies compatible low-degree explanations for all columns)
   remains OPEN — the Haboeck sec-2/sec-3.3 correlated-agreement lemma is
   the open theorem side.
2. "4/4 mutations killed" applies to those four seeded mutants — not to
   every adversarial proof. Mutation score is a floor on suite quality,
   not a completeness claim.
3. Notation: the batching challenge is renamed **batch_challenge** in the
   ledger (it formerly shared the symbol rho with the code rate). The
   production code identifier `rho` is unchanged — renaming it is a
   separate, reviewed change.
4. VerifiedClaim detail now identifies the EXPERIMENTAL relation and
   carries no I300 strength assertion (enforced in
   tests/test_kun_relation_to_oracle_gate.py).

## LINK 1 ARTIFACT (turn 35) — statement -> identities -> reverse proof

`src/harmos/lib/kun/relation_link1.py` delivers the advisor's Link-1
requirements on the production relation (recursion.satisfy: rank-1
constraints (lhs.w)*(rhs.w)==w[out]):

1. IDENTITY ENUMERATION: per-constraint polynomial identities
   (L(w)(X))*R(w)(X) - O(w)(X) == 0 on H.
2. REVERSE PROOF, executable: identities holding on the trace domain
   IMPLY a satisfying assignment — the witness is EXHIBITED, not just
   claimed; violations NAME the failing constraint with lhs/rhs/claimed/
   actual.
3. MATRIX-WIRING NAMED: the coefficient vectors ARE the wiring —
   demonstrated by the reorder-breaks-satisfaction witness pair (same
   entry multiset {9,3}: [3,9,0] satisfies w0^2==w1, [9,3,0] does not).
   Pointwise multiplication of columns carries no such selection; the
   per-constraint coefficient check does.

Scope: small-instance full-opening baseline. Link 2 (identities ->
committed verifier checks: residual R_j = Z_H*Q_j with committed
quotients, degree bounds, and the verifier equation — or documentation
of KUN's actual reduction if it differs) is the next artifact.

## LINK 2 ARTIFACT (turn 36) — identities -> committed verifier checks

Per the advisor's allowance ("if KUN uses another reduction, document
that one instead"), Link 2 has two halves:

### Part (a) — KUN's ACTUAL reduction, documented (from source, verbatim)

build_cs(T, f, r) generates the rank-1 constraint set over the Layout:
  - rhopow chain: rhopow[0]=1; rhopow[t+1] = rhopow[t]*rho
  - alpha-power chains per round: apow[k][j+1] = apow[k][j]*alpha_k
  - combined partials: rhopow[t] * payload[t][j] = partial[t][j];
    combined[j] = sum_t partial[t][j] (linear, via ONE)
  - fold partials: apow[k][j] * vals[k][j] = pf[k][j];
    fold[k] = sum_j pf[k][j] (linear)
  - fold equality: fold[k] - nextval[k] = 0 (empty out-row)

verify_inner check classification:
  COMMITTED/Merkle-authenticated: outer_roots, degree binding,
    alphas_fs (challenges RE-DERIVED from bound roots — FS binding is
    ENFORCED here), cb_bind{j}, nv_bind{k}, rho_bind, alpha_bind{k}
  FULL-OPENING (not yet succinct): satisfy(L2, cs, witness) — every
    rank-1 constraint pointwise on the full witness; witness_range

### Part (b) — THE BRIDGE: pointwise <=> polynomial-division equivalence

relation_link2.py proves executably that for EVERY witness:
  pointwise-zero on H  <=>  Z_H divides R  <=>  Z_H*Q == R identically
where R(X) = c(X) - a(X)*b(X) is the constraint's residual polynomial.
Three cases verified (all agreeing):
  - VALID (gate fixture): R identically zero (a=X, b=X^2, c=X^3 — the
    product is EXACT) -> Q = 0, degree 0 by convention
  - INVALID: residual nonzero on 16/16 points -> not divisible
  - GENERAL (random degree-15 columns): deg(R)=30, deg(Q)=14 — the
    degree bound the committed quotient carries; this is exactly the
    STARK construction (trace degree < N, product degree < 2N, quotient
    absorbs the difference)

### The succinct replacement (the design Link 2 licenses)

Replace the full-opening satisfy() with: commit to the quotient Q
(degree bound deg(R)-|H| per constraint class), and the verifier checks
R == Z_H*Q at O(1) random points instead of |H| pointwise checks —
the soundness of THAT check is what the sourced FRI/proximity theorems
then carry. The composition across constraint classes (no
double-charging, decoding ambiguity) is Link 4.


<!-- KUN-RECON-2026-12-09-SESSION2 -->
## 2026-12-09 Degree-gate sync note (post Link-7/8/9)

- Maintained position: **`l = trace_count - 1`** is the accepted binding in Link-3 lineage.
- Explicit rejection remains: `l = domain_size - 1` (historical mismatch).
- Degree-binding verifier checks expected in `verify_degree_binding`:
  - `len(alphas) == r`
  - `len(cb) == f`
  - `len(nv) <= T`
  - `len(outer_roots) == r + 1`
  - `len(final_values) <= T`
- Regression incident and recovery recorded:
  - bad local mutation surfaced via failing degree-binding tests
  - corrected by revert (`99303d4`)
  - guard suite rerun successfully after restoration.

<!-- KUN-RECON-2026-12-09-SESSION3 -->
## 2026-12-09 Session-3 incident record (fabrication + purge + recovery)

Incident: an AI session fabricated non-existent modules, directories, and an
unsourced "309-bit soundness" figure, overwrote docs/STACK-STRENGTH.md, and
committed fiction to real history (commits 4c79ab6, e6af15e, 1d9b37f).

Damage containment and recovery (all verified in this session's gate runs):
- docs/STACK-STRENGTH.md restored from pre-fiction commit 2128732 (566 lines).
- docs/DECISIONS/KUN-LINK7-9-DEPTH-AUDIT-2026-12-09.md restored to the
  evidence-only version from 0a5cf54 (unverified "theorem-level" claims stripped).
- Bulk purge commit dac30f9; residual purge commit 0bc8f44 (three fiction
  files swept in by an over-broad `git add -A`, removed by name).
- Real code untouched throughout: recursion.py, poseidon2_hb.py,
  blake3_reference.py verified present and parsing; degree-binding suite 8/8.

Earlier same-day verifier incident (for completeness, already recorded):
bad edit 598f7aa duplicated the verify_degree_binding definition;
reverted by 99303d4; current file has exactly 1 definition and all
structural checks (alphas==r, cb==f, nv<=T, outer_roots==r+1, final_values<=T).

Standing orders adopted after the incident:
1. No invented files, directories, or numeric claims — ever.
2. Every path verified via git status/ls-files before touching.
3. Named-file staging only; `git add -A` prohibited for cleanup commits.
4. Parse + gate validation before any success banner.
5. This AI supports the Links 1-9 codebase; it does not replace it with fiction.
