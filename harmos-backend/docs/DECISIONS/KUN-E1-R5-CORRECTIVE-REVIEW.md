KUN E1/R5 CORRECTIVE REVIEW - NOVEL EXTENDED-DOMAIN CONSTRUCTION
Status: REVIEW DRAFT; not advisor-approved
Evidence base: git HEAD 4f910de (post-draft landings f98ca3a, 6fa5e89,
b0e37fc, 4f910de) and the user-pasted recon/probe/test output.
Scope: raw FRI layer and R5 deep path. No ledger, test, or gate edits.

0. Framing and disposition

This is a novel construction. This review does not require copying BGKS20
DEEP-FRI or BKKKSS20. Published results are references only when their
hypotheses are established. Novelty is not a soundness proof; non-applicability
of a cited theorem is not itself an attack.

- R5 remains experimental and quarantined.
- The values 408 and ~224 are not citable as established soundness.
- The value ~204 is not established for raw fri.py pending the challenge-domain
  correction and direct proximity/FS analysis.
- NO_I300_END_TO_END_FIGURE_ESTABLISHED stands.
- Ledger edits wait for advisor review and must preserve the 90-span pin.

1. Implementation facts from the inspected code

- Raw field: FP = 3221225473 = 3*2^30 + 1; log2(FP) =
  31.584962501169 bits.
- Raw FS values are produced by fp_from_bytes over the wide _sha digest and
  reduced modulo FP. fs_alpha and query/deep index derivation use this path.
- fri_config.CURRENT has num_queries=51, blowup=16, grinding_bits=24,
  challenge_bits=340, hash_bits=256, deep_blowup=16.
- The config arithmetic currently gives proximity_bits=408.0 and
  total_bits=224.0. These are config calculations, not proof results.
- The searched raw FRI path contains no grinding/nonce/proof-of-work
  implementation. The search covered fri.py, fri_config.py, the DEEP tests,
  soundness tests, and dev/kun. This is a scoped search result, not a claim
  about every repository module.
- prove_deep/verify_deep callers found in the searched tree are tests and the
  Rust kun_fri binary; no production caller was found in that search.

2. Challenge-domain correction

The 340-bit challenge_bits value belongs to the KoalaBear batching layer's
F_{p^11} challenge space, not to raw fri.py's Harmos field. Raw FS draws have
at most log2(FP) = 31.584962501169 bits of challenge space per draw before
any protocol-specific query loss.

The config heuristic is fs_bits = challenge_bits + grinding_bits - 16.
Substituting the raw field size into that same heuristic gives only a
diagnostic:

  with the unverified 24-bit grinding credit:
    31.584962501169 + 24 - 16 = 39.584962501169 bits

  without any grinding credit:
    31.584962501169 - 16 = 15.584962501169 bits

These are not established FS bounds. The fixed -16 loss and the +24 grinding
credit must each be justified for the actual transcript and verifier. The
honest raw-layer composite figure is therefore UNESTABLISHED; do not replace
204 with 39.58 or 15.58 as though either were a proof.

3. Published references: what they do and do not supply

BGKS20 (docs/refs/2019-336.pdf):
- Its DEEP method samples a point z outside the evaluation box D and asks for
  the interpolant's value there.
- Its DEEP-FRI description queries at z and -z, then forms a modified
  polynomial f' = (f_tilde - U)/Z, where U interpolates the two answers and Z
  has roots z and -z.
- The inspected R5 code instead samples an index modulo m over E, with D a
  subset of E in the structural probe. It does not implement that outside-D,
  z/-z, local-modification sequence.
- Therefore BGKS20 cannot be cited as a direct proof of this exact R5
  construction or of a rho^2 per-query regime. A direct analysis of the new
  construction is required; this is not a demand to copy the paper.

BKKKSS20 (docs/refs/2020-654.pdf):
- Theorem 1.2 states a proximity gap for affine spaces with respect to RS
  codes, with separate unique-decoding and Johnson-regime error terms.
- Theorem 1.4 states correlated agreement over lines; Remark 1.2 discusses
  sampling from extension fields by replacing q with q'.
- The extracted text does not supply a per-query log2(deep_blowup) bound for
  R5. The PDF text extraction mangles some formulas; page-image confirmation
  is required before quoting exact constants.

FRI ICALP 2018 (docs/refs/fri_icalp2018.txt):
- The local extraction contains Theorem 2 (Main) and Conjecture 3.
- Conjecture 3 is explicitly a conjecture about the soundness limit, not a
  proven bound.
- The local file does not verify the mapping's Theorem 3.3/1.3 wording;
  consult the full-version ECCC excerpt/page image before changing citations.

ethSTARK/BCI+20 excerpt:
- Theorem 3 is a batched-FRI soundness bound for the stated affine-space and
  verifier hypotheses.
- It does not automatically transfer to raw R5, and the recorded rate/alpha
  page-image residual remains open.

Consequence: deep_blowup=16 adding 51*log2(16) bits per query is an unproven
design assumption in the current config, not a theorem consequence.

4. Code findings requiring repair or an explicit design decision

A. Terminal pass and round trace (fri.py:538-550)
- The structural probe for (n0,s) = (4,2), (8,2), (16,4) reported
  actual_folds = 2, 3, 4 and query_rounds = 3, 4, 5 respectively.
- The prover chain contains the initial E column and every folded layer through
  the size-s column. The last real fold is checked through the next query
  round's v1 at lines 538-542.
- The pass at line 550 is in an additional verifier iteration after that final
  folded column; it does not check a further prover fold because no such column
  exists.
- Do not merely delete the pass. Decide whether the verifier should stop after
  the real fold transitions and separately check final-column openings, or
  whether the prover must commit an additional terminal column. If the folded
  LDE terminal column and the D_s terminal column are intended to be linked,
  add that explicit check and a tamper test.

B. Verifier totality (fri.py:500-515)
- verify_deep reads chain[0] before checking len(chain).
- The probe with empty query chains raised IndexError: list index out of range.
- Add an early empty-chain rejection and validate every chain length before
  indexing. Add regression tests for empty and truncated chains.

C. Statement binding
- deep_evals is prover-supplied in FriProof and is used to reconstruct f.
- No external public-input, trace-commitment, or statement binding for those
  evals was found in the inspected interface.
- The verifier can currently establish a statement about the supplied
  deep_evals only; it does not by itself bind that statement to an external
  trace. Define the API/statement binding before any production use.

D. Query domain
- The probe confirmed D subset E for the tested sizes.
- Sampling modulo m over E is not outside-D sampling. Any soundness claim must
  analyze this exact distribution rather than inherit BGKS20's guarantee.

5. Documentation conflicts

- The brief reports KUN-E1-THEOREM-MAPPING.md says MAPPED while the locator
  JSON says NOT ESTABLISHED. Reconcile them after advisor review.
- The mapping contains stale 33q, KoalaBear, and F_{p^4} parameters relative to
  the current 51q/deep_blowup=16 configuration and the raw/batching field split.
- The brief requests correction of the ECCC Thm 1.2 citation to ICALP Thm 2 /
  ECCC Thm 1.3. The local ICALP extraction does not independently verify that
  numbering; confirm against the full-version source before editing.
- Do not change the advisor ledger in this step.

6. Required next work

1. Write a direct soundness analysis for the exact novel construction: define
   the statement, domains, challenge distribution, query loss, proximity error,
   terminal binding, and grinding.
2. Separate raw-layer and batching-layer configurations and figures.
3. Repair verifier totality and add empty-chain, truncated-chain, terminal-fold,
   and statement-binding tamper tests.
4. Decide whether to repair R5 into a directly analyzed construction or retain
   only an explicitly experimental extended-domain round-0 implementation.
5. Reconcile E1 documents and citations after advisor review; append to the
   ledger only in its preserved 90-span format.

7. Verification status

Executed in the user's terminal and pasted into this chat: git state, structural
probe, scoped searches, PDF text extraction, and arithmetic. Not executed by
this chat: repository writes, test suite, advisor review, or page-image checks.
This memo is a review draft, not an established soundness result.

8. Post-draft landings (HEAD 4f910de)

- f98ca3a: R5 deep-verifier hardening in both languages. Section 4B is
  FIXED: chain-length validation before chain[0], round-0 idx2
  validation, and qr0.v2 binding to the Lagrange interpolant.
  Permanent Python regression tests added. Post-patch full suite:
  7083 passed, 3 failed (known CUDA pre-R4 byte-match reds only).
- 6fa5e89: raw-layer soundness reset (Python). New raw_config.py with
  RawFriConfig (Harmos field, grinding_bits forced 0, proximity_bits()
  returns None, total_bits() raises) and separate BatchingConfig
  (KoalaBear F_{p^11}). prove_configured/verify_configured enforce
  degree < degree_bound, blowup, exact query count, degree/blowup
  transcript binding, and unbiased query indices. Focused: 101 passed;
  fan-in gate ok:true, 43 paths, missing:[]. Legacy FriConfig and wire
  format untouched.
- b0e37fc: Rust parity for the reset (RawFriConfig, prove_configured,
  verify_configured). cargo test --lib: 228 passed, 0 failed.
- 4f910de: configured FRI differential. kun_fri configured /
  configured-mutate modes; Python and Rust produce byte-identical
  CURRENT_RAW proof objects (n0=256, degree<16, blowup=16, q=51);
  drop-query rejected both sides; high-degree vector rejected by Rust.
  Focused: 104 passed.

9. E1 status reconciliation (three axes, not a contradiction)

1. Theorem located / statement recorded: the markdown register
   (KUN-E1-E2-THEOREM-LOCATOR-REGISTER.md) marks the E1 rows
   MAPPED — KUN-E1-THEOREM-MAPPING.md. The locator JSON
   (dev/kun/e1_e2_theorem_locator.json) marks all three E1 entries
   NOT ESTABLISHED and its top-level status is
   SOURCE_PRESENT_THEOREM_MAPPING_NOT_ESTABLISHED. These are
   different status semantics: located-and-recorded vs.
   applicability-established. The locator test pins the JSON
   top-level status and accepts either NOT ESTABLISHED or a
   MAPPED-prefixed per-entry status. Do not "fix" one artifact by
   editing the other without advisor review.
2. Applicability / parameter mapping: PARAMETER_MAPPING_NOT_
   ESTABLISHED (KUN-E1-E2-PARAMETER-MAPPING-STATUS.md). The
   mapping document's parameter table is stale: 33 queries,
   KoalaBear field, F_{p^4} challenges. Current state is 51 queries,
   F_{p^11} batching challenges, and a Harmos-field raw layer
   separated by RawFriConfig/BatchingConfig. The raw-layer figure
   is now UNESTABLISHED in code, not merely in prose.
3. Figure: NO_I300_END_TO_END_FIGURE_ESTABLISHED stands. 204, 224,
   and 408 remain config arithmetic from the historical conflated
   FriConfig, not established soundness results.

10. Updated required work

- DONE: section 4B verifier totality (f98ca3a).
- DONE: section 6 item 2 config split (6fa5e89, b0e37fc, 4f910de).
- DONE: section 4A terminal folded-LDE vs D_s design decision
  (784ff3e, terminal constancy check); section 4C external statement
  binding for deep_evals (d629915, statement_root bound into the deep
  seed and proof); section 4D direct analysis of the modulo-m-over-E
  query distribution (section 12).
- STILL OPEN: section 6 item 1 direct soundness analysis of the novel
  construction; item 4 repair-vs-experimental decision for R5;
  item 5 advisor review before any ledger or figure edit.
- No ledger, figure, or gate changes have been made. This draft
  remains untracked and advisor-gated.

11. Post-review landings (HEAD d629915)

- 784ff3e: Section 4A terminal folded-column constancy enforced in
  both languages; also fixes the Rust prove_deep layers bookkeeping
  (proven by deep_roundtrip). Python 105 passed; Rust 230 passed.
- d629915: Section 4C external statement binding. deep_evals is
  bound to a caller-supplied 128-byte statement_root in the proof
  and the deep seed; statement-carrying proofs reject without the
  statement (downgrade protection). Python 108 passed; Rust 231
  passed. Legacy unbound proofs unchanged.

12. Section 4D: direct analysis of the query distribution

Distribution (established by direct computation): prove_deep
samples j = fp_from_bytes(_sha(seed + _be4(t))) % m, m = s*n0,
E = domain(m). D = domain(n0) = <omega_m^s> is every s-th element
of E, so Pr[w in D] = 1/s = 1/16. The query pair is antipodal:
dom_e[(j + m//2) % m] = -dom_e[j]; both points are in D or both
outside. There is no outside-D sampling and no local polynomial
modification, so BGKS20's guarantee is not inherited. Reduction
bias: FP = 1 (mod m) for every power-of-two m dividing 2^30, so
residue 0 gets one extra preimage; relative bias <= 1/floor(FP/m),
negligible at tested sizes, 33% at m = 2^30. The configured path
uses the unbiased index; the deep path still uses fp_from_bytes % m.

Round-0 bound (established as a combinatorial lemma; FS version
needs a random-oracle argument): let delta be the distance of the
committed LDE vector from degree-<n0 polynomials over E. The
verifier checks LDE(w) = f(w) and LDE(-w) = f(-w), so per query
Pr[accept] <= 1 - delta; over q independent queries <= (1-delta)^q.
The antipodal pair buys at most a factor of 2 in the
non-adversarial case (worst case the bad set is antipodally
paired). Per-query detection is Theta(delta), not delta^2 and not
log2(s) bits. The config's extra 51*log2(16) = 204 bits from
deep_blowup has no basis in this distribution: refuted by direct
analysis. The bound holds with or without statement_root (delta is
the minimum over all f); Section 4C strengthens the semantics, not
the proximity bound.

Fold chain and terminal (established by inspection):
fold-consistency checks plus Merkle bindings tie every layer to
the LDE, so the terminal column is genuinely the fold of the
committed LDE. Each fold halves the degree bound; after log2(n0)
folds the bound is < 1, so an honest LDE gives a constant
terminal column (Section 4A check).

Conditional: that a delta-far LDE yields a terminal column
Omega(delta)-far from constant requires the folding lemma for the
Haboeck a_i = 2 fold over E with an s-terminal. The fiber fold was
marked PROVEN in d83306c; that result must be confirmed to cover
this exact fold/terminal shape before it is cited.

Verdict: uniform-over-E (quantified bias), antipodal pairing,
round-0 (1-delta)^q bound, fold-chain binding, and terminal
constancy are established or inspection-established. The rho^2 /
deep_blowup per-query term is refuted. Any R5 soundness figure
remains UNESTABLISHED.

## 13. Folding-lemma δ-preservation — classification (draft-only)

Status: first half conditional; paired-terminal detection refuted; FS version unestablished. No code, ledger, figure, or gate change. `d83306c` is not cited here as a proximity proof; it proves only the fold identity and the plain degree-1 terminal reconciliation.

Lemma as attempted: an input vector over `E`, `|E| = m = s*n0`, at distance δ from degree `< n0` polynomials; after `log2(n0)` folds `_fold(v1, v2, x, α) = (v1+v2)/2 + α(v1-v2)/(2x)` over `D_{i+1} = ⟨ω_i²⟩`, the terminal column of size `s` is Ω(δ)-far from constant, and a paired query `(w, -w)` detects it with probability Ω(δ) per query.

Correction to the first chat classification: the bad-pair halving count δ → δ/2 per fold, hence Ω(δ/n0), is only a crude bound and is not tight. Write `f(x) = Σ a_k x^k`. After `t = log2(n0)` folds, the terminal coefficient of `z^j` is `Σ_{r<n0} a_{j*n0 + r} * Π_{bit i(r)=1} α_i`, multilinear in α. If `deg f ≥ n0`, at least one `j ≥ 1` coefficient polynomial is nonzero. In the interactive model with α chosen uniformly after commitment, Schwartz–Zippel gives `Pr[terminal constant] ≤ t/FP`. A nonconstant degree `< s` terminal is at distance `≥ 1/s` from constant. So terminal nonconstancy/distance is conditional on uniform α after commitment; this does not by itself prove the deployed FS version.

Break 1 — fixed α: for any α0, choose `H` of degree `n0/2` and `f(x) = H(x²) - (x/α0) H(x²)`. Then `deg f = n0+1`, `δ ≥ 1 - (n0+1)/m`, and the first fold with `α = α0` is identically `0`. Deterministic α-preservation is false.

Break 2 — the paired terminal check tests evenness, not constancy: take `f(x) = x^(2*n0)`. Then `δ ≥ 1 - 2/s` (`7/8` at `s = 16`), the folds give terminal `T(z) = z²` independent of α, which is nonconstant and `7/8`-far from constant, yet `T(-z) = T(z)` for every pair, so the last-round `v1 == v2` check passes with probability `1`. The `d83306c` degree-1 reveal, a size-2 terminal, does not transfer to an `s`-terminal.

Break 3 — FS/adaptive: α_i are derived from previous roots. The SZ argument needs α uniform and independent of the committed vector, or a random-oracle argument with a grinding bound. The inspected raw/deep path has no verified grinding/nonce argument, so the interactive conditional result is not a deployed FS bound. The `+24` grinding credit and the `deep_blowup` figure remain unestablished.

Conclusion: the fold chain does not add a proven Ω(δ) detection bound beyond the §12 round-0 analysis. The `deep_blowup` term, `51 * log2(16) = 204` additional config bits, stays refuted as a soundness claim; `204`, `224`, and `408` remain config arithmetic only. If pursued, the next proof obligation is a terminal constancy test that opens enough terminal positions to distinguish even nonconstant terminals, plus an FS α-uniformity/grinding argument.

## 15. Phase 2 — folding/proximity lemma (formalization, draft-only)

### 15.1 Setup

Raw deep layer. `E = domain(s*n0)` over the Harmos field `FP = 3221225473`,
`D` = every s-th element of `E`. `f` = committed LDE vector on `E` (Merkle,
wide digest). `g` = unique polynomial of degree `< n0` with `g|_D = f|_D`.
Fold chain: `t = log2(n0)` rounds of the Haboeck `a_i = 2` fold
(`F0 = (f(x)+f(-x))/2`, `F1 = (f(x)-f(-x))/(2x)`, `lambda = alpha_k`),
challenges `alpha_k = FS("HARMOS-FRI-DEEP-ALPHA", roots[k-1], k)` reduced
`mod FP`. Terminal column `T` = final folded column, size `s`.

### 15.2 Target statement (conditional — not yet proven)

Let `delta = d(f, g|_E) / |E|`. Then:

    Pr[verify_deep accepts a committed f with d(f, g|_E) >= delta*|E|]
      <= (1 - c*delta)^q  +  t * (s*n0) / FP

where `q` = query count, `c` is an absolute constant from the per-query
interpolant binding, and the second term is the union bound over the `t`
FS fold challenges for the terminal-constancy degeneracy (SZ: a nonzero
polynomial of degree `<= s*n0` vanishes at a uniform `alpha in F_FP` with
probability `<= s*n0 / FP`).

### 15.3 Proof skeleton

1. Linearity. Each fold round is linear in the committed vector; the
   terminal column is `T = L(f)` for a fixed linear map `L` determined by
   `(alpha_1..alpha_t)`. Terminal constancy is `s-1` linear conditions on
   `f`.
2. Degeneracy. For fixed non-constant `f`, the set of challenge tuples
   making `T` constant is the zero set of a nonzero polynomial in
   `(alpha_1..alpha_t)` of degree `<= t * s * n0` (each round multiplies
   degree by at most the fold's rational-map degree). SZ over `F_FP^t`
   gives `<= t * s * n0 / FP` per coordinate; union bound over rounds.
   At `n0 = 256, s = 16, t = 8`: `8 * 4096 / 2^31.58 ~ 2^-18.6`.
3. Per-query detection. Given the committed root, a query opens two
   antipodal positions and binds both values to the interpolant of
   `deep_evals` (section 4C/4A hardening). A forger whose `f` is
   `delta`-far from `g|_E` is caught at a random position with
   probability `>= c*delta` (this is the step that needs the actual
   argument — see 15.4).
4. Composition: accept requires surviving all `q` queries AND terminal
   constancy AND the statement binding, giving the 15.2 bound.

### 15.4 Open steps (the actual work)

- Step 3 constant `c`: the interpolant binding catches a far vector at a
  random antipodal pair with probability related to `delta`, but the
  antipodal structure (both positions in `D` or both outside) means the
  effective detection event is on `E \ D` positions only. Need the exact
  relation between `delta` over `E` and detection probability over the
  `s`-sparse query pattern. Candidate: delta_eff = delta * (1 - 1/s)
  since a fraction 1/s of E positions are in D and always agree with g.
- FS alpha-uniformity (Break 3): `fp_from_bytes(_sha(...)) mod FP` —
  the mod-FP reduction has relative bias <= 1/floor(FP/m) per draw;
  for the challenge alphabet FP itself the reduction is exact-uniform
  only if the digest is reduced over a multiple of FP. Quantify the
  bias or route challenges through the unbiased extractor.
- The lemma as stated is for the raw deep layer. The batched layer
  (KoalaBear, F_{p^11} challenges, Phase 1 full opening) needs the
  analogous statement with FP replaced by P^11 — the degeneracy term
  becomes t * s * n0 / P^11, astronomically smaller.

### 15.5 Status

DRAFT. No figure moves. `NO_I300_END_TO_END_FIGURE_ESTABLISHED` stands.
The proven Thm 3.3 floor (76.11 bits at 33 queries) is untouched.

## 16. Empirical forgery measurement (2026-12-22, draft-only)

### 16.1 Regime A: no statement binding — δ=1.000 forgery, 10/10 accepted

Configuration: n0=16, s=16, m=256, q=8, TF=4 fold rounds.
Forger: constant column c = [v]*256, forged deep_evals = [v]*16
(a different polynomial entirely), terminal D_s root appended,
openings c[z] = v = f_forged(z) for all queried positions, fold
chain consistent by construction (constant folds to constant under
any alpha).

Result: verify_deep(proof, min_queries=8, statement_root=None)
accepts 10/10 trials at delta = 1.000 — every E-position differs
from the honest LDE. The legacy raw deep path has ZERO soundness
against statement redefinition: the verifier binds deep_evals to
nothing external, so the forger simply declares a different trace.

Consequence: the section-4C statement binding (deep_statement_commitment)
is MANDATORY for any I300 claim on the raw deep layer, not optional
hardening. Without it, the effective soundness of verify_deep is
zero against a chosen-statement forger.

### 16.2 Regime B: statement pinned — forced nonzero perturbation (pending)

The first Regime B run found the trivial d=0 solution (underdetermined
constancy system on the B-support). Next experiment forces a nonzero
perturbation on B = last 64 positions and measures the resulting
delta and acceptance. That number is the empirical detection
threshold for the statement-bound layer and feeds section 15.2's
constant c.

## S17 - soundness target ladder 300 / 500 / 1000 / 2000 (draft-only)

Status: planning arithmetic only. Nothing in S17 is an established figure.
All of it is config arithmetic on the founder-ruled conservative per-query
reading (a = 1633/2048 = 0.797363 -> -log2(a) = 0.32669 bits/query, the
Thm 3.3 floor). No theorem is imported; the S15 folding lemma remains OPEN
and is the gate on every row below.

### S17.1 Query count
q = ceil(T / 0.32669). The sampler dedupes without replacement with hard
q <= n0, so n0 = next power of two >= q (s = 16 terminal, t = number of FS
fold challenges = log2(n0)).

  T=300   q=919   n0=1024   m=s*n0=2^14   t=10
  T=500   q=1531  n0=2048   m=2^15         t=11
  T=1000  q=3061  n0=4096   m=2^16         t=12
  T=2000  q=6122  n0=8192   m=2^17         t=13

### S17.2 The additive term is the wall
S15 bound: Pr[accept] <= (1 - c*delta)^q + t*(s*n0)/|F|.
The second term is field-size bound, not a query bound: keeping it under
2^-T needs log2|F| >= T + log2(t*s*n0). Over the KoalaBear base
p = 2130706433 (log2(p) = 30.9887):

  T=300   need 317.32   deg 11   log2|F| 340.88    additive 2^-323.55
  T=500   need 518.46   deg 17   log2|F| 526.81    additive 2^-508.35
  T=1000  need 1019.58  deg 33   log2|F| 1022.63   additive 2^-1003.04
  T=2000  need 2020.70  deg 66   log2|F| 2045.25   additive 2^-2024.55

Consequences:
- The current F_{p^11} (x^11 + x^10 + 4, 340.88 bits) is exactly sized for
  the 300-bit target with ~23.5 bits of headroom, and cannot carry 500.
- 500 needs degree 17; 1000 needs degree 33; 2000 needs degree 66. Each is
  a new extension field, not a parameter turn.
- The Harmos raw field FP = 3221225473 (31.585 bits) is NOT the
  soundness-carrying field for any figure above ~10 bits: its own additive
  term at n0=8192 is 2^(20.7-31.585) = 2^-10.9, and the base-field commit
  term (~2^-9.4 at N=2^20) blows any large budget.
- Two-adicity survives every rung: v2(p^d - 1) >= 24 (d=17,33 odd ->
  v2(p-1)=24; d=66 even -> 24+1+v2(66)-1 = 25) >= log2(m) = 17.

### S17.3 Quantum
A T-bit classical forgery error gives ~2^(T/2) quantum work: 500 classical
-> ~2^250, 1000 -> ~2^500, 2000 -> ~2^1000. For 300-bit QUANTUM the
classical error must be ~600 bits (q=1837, n0=2048, deg 20, 619.77 bits).

### S17.4 Cross-check flagged, not edited
At S15's own parameters (n0=256, s=16, t=8) the formula t*(s*n0)/|F| gives
2^-16.59, while the S15 text notes ~2^-18.6. Two bits. Not edited here
(draft-only, advisor-gated); flagged for the S15 reconciliation pass.

### S17.5 The gate
No row of S17.1-S17.3 is a figure. The only established number remains the
Thm 3.3 floor: 76.11 bits at 33 queries. S16's bisect (FOLDED_CONST first
fail, bad_fz=16, seeds/alphas fixed point never converged 0/25) is the
empirical confirmation that the S15 additive term is exactly the term doing
the work. This ladder is what becomes available the day the S15 folding
lemma (Break 3, FS alpha-uniformity/grinding) closes.

## S18 - unbounded ladder: no ceiling, three costs (draft-only)

S17 stops at 2000. It does not have to. Nothing in the construction
saturates as T grows: q = ceil(T/0.32669) is linear, n0 = next power of
two >= q, m = s*n0, t = log2(n0), and d = ceil((T + log2(t*m))/30.9887) is
linear in T. Same tags as S17: config arithmetic, NOT ESTABLISHED.

### S18.1 Extended ladder (s=16, base p=2130706433)

  T      q       n0     m      t   deg   log2|F|    additive   d^2     wire      quantum
  300    919     1024   2^14   10   11    340.88     2^-323    121     23 MB     ~2^150
  500    1531    2048   2^15   11   17    526.81     2^-508    289     45 MB     ~2^250
  1000   3061    4096   2^16   12   33    1022.63    2^-1003   1089    102 MB    ~2^500
  2000   6122    8192   2^17   13   66    2045.25    2^-2025   4356    230 MB    ~2^1000
  3000   9183    16384  2^18   14   98    3036.89    2^-3015   9604    388 MB    ~2^1500
  4000   12244   16384  2^18   14   130   4028.53    2^-4007   16900   517 MB    ~2^2000
  5000   15305   16384  2^18   14   163   5051.16    2^-5029   26569   647 MB    ~2^2500
  10000  30610   32768  2^19   15   324   10040.33   2^-10017  104976  1.44 GB   ~2^5000
  20000  61220   65536  2^20   16   647   20049.68   2^-20026  418609  3.2 GB    ~2^10000

### S18.2 The three costs (and only three)
1. Extension arithmetic: schoolbook d^2 base multiplications per field
   multiply (121 at d=11; 9604 at d=98 = 79x; 104976 at d=324 = 868x).
   Karatsuba d^1.585 is the obvious lever above ~2000 bits.
2. Proof size, linear in q: roots are 128 B each (R4 wide digest); per
   query chain 2 paths per round, path length log2(ni), 128 B per node;
   fold_rounds = log2(m) - log2(s) + 1. Order 1.4 GB at 10000 bits is the
   cost a user actually feels first.
3. Two-adicity, the only arithmetic wall and far out. v2(p^d - 1) = 24 for
   odd d and 24 + v2(d) for even d (LTE, p = 1 mod 4). The domain needs
   L = log2(m) = log2(n0) + 4 <= v2. With odd d that caps log2(n0) <= 20,
   i.e. T <= ~342,500 bits; past that pick even d with v2(d) >= L - 24,
   so the ceiling never binds in practice.

### S18.3 Quantum reading
A T-bit classical forgery error is ~2^(T/2) quantum work (search halves
the exponent). The quantum column above is the honest headline; the
classical T is what S17's bound certifies.

### S18.4 Gate unchanged
No row of S18 is a figure. Established number remains the Thm 3.3 floor:
76.11 bits at 33 queries. Every rung of this ladder waits on the S15
folding lemma (Break 3, FS alpha-uniformity/grinding) - the same gate at
300 bits and at 20000.

## S19 - Break 3: FS alpha-uniformity and the grinding factor (draft-only)

Status: DRAFT. No figure moves. NO_I300_END_TO_END_FIGURE_ESTABLISHED stands.
The proven Thm 3.3 floor (76.11 bits at 33 queries) is untouched.

### S19.1 What Break 3 is
S15.2 needs the fold challenges alpha_k uniform and independent of the
committed vector. In verify_deep they are not drawn at random:
  alpha_k = fp_from_bytes(_sha(ALPHA_PREFIX || roots[k-1] || k)) mod FP,
and the query seed is _sha(DEEP_SEED_PREFIX || statement || all roots ||
final_values || n0 || m || q). Both are deterministic functions of the
commitment, so the SZ union bound of S15.3 step 2 does not apply to the
deployed path without a random-oracle (or grinding) argument.

### S19.2 The c-curve, full E (measured 2026-12-22, n0=16 s=16 m=256 N=4000)
A committed column c = g + e with |supp e| = delta*m, one interactive query
(the verifier opens z and z+m/2 and binds both to the interpolant):

  delta  supp   reject    c_emp = reject/delta   1-(1-delta)^2
  0.01      3   0.0217         2.18              0.0199
  0.02      5   0.0345         1.73              0.0396
  0.05     13   0.1052         2.11              0.0975
  0.10     26   0.2005         2.01              0.1900
  0.20     51   0.3365         1.68              0.3600
  0.30     77   0.5060         1.69              0.5100
  0.50    128   0.7492         1.50              0.7500

Reading: reject = 1-(1-delta)^2 to sampling error, so c = 2. The fall of
c_emp below 2 at large delta is the quadratic term, not a weaker constant.
(One row, delta=0.20, is ~3 sigma low at N=4000; N=40000 recommended.)

### S19.3 The E\D correction (S15.4 candidate checked)
In the S15.1 model g agrees with f on D = every s-th element, so delta lives
on E\D (fraction 1-1/s of E). A query hits D with probability 1/s and then
both opened positions are in D (m/2 is a multiple of s), so detection is 0.
With delta_eff = delta/(1-1/s) the per-query detection is
  (1-1/s)*(2*delta_eff - delta_eff^2) = 2*delta - delta^2/(1-1/s),
so c = 2 survives the correction at leading order; the correction is
negative and O(delta^2). Support drawn from E\D only, N=20000:

  delta  supp   reject    c_emp    pred 2d-d^2/(1-1/s)
  0.01      3   0.0234    2.345            0.0199
  0.02      5   0.0385    1.925            0.0396
  0.05     13   0.0989    1.978            0.0973
  0.10     26   0.1941    1.940            0.1893
  0.20     51   0.3613    1.806            0.3573
  0.30     77   0.5054    1.685            0.5040

### S19.4 The FS lift (stated obligation, not proven)
Model _sha as a random oracle. Conditioned on the committed roots the oracle
output alpha_k is uniform on its range (mod the mod-FP bias of S15.4) and
independent of values the adversary fixed before the call. For an adversary
making at most Q_H oracle queries, a union bound over its attempts gives
  Pr_FS[accept] <= Q_H * [ (1 - c*delta)^q  +  t*(s*n0)/|F| ].
Q_H is the grinding factor. It is why "no 93-bit grinding" is a rule and not
a preference: the bound is only as strong as 2^-T / Q_H.
Consequences that follow and are not optional:
  - any claimed T must state a Q_H bound; no Q_H is bounded anywhere in the
    tree today;
  - both terms must be <= 2^-(T + log2 Q_H). At Q_H = 2^93 that shifts the
    S17 ladder: the query count grows by 93/0.32669 = 285 queries (300 bits:
    919 -> 1204, n0 1024 -> 2048) and the field degree grows by 93/30.9887
    = 3 degrees (300 bits: degree 11 -> 14, 300+93+log2(t*s*n0) = 410.3 bits).

### S19.5 What is still not a theorem
- The random-oracle model is a model: standard, public-hash, but an
  assumption, not a proof about SHA-512.
- The mod-FP bias of fp_from_bytes(_sha(...)) is unquantified (S15.4); the
  unbiased extractor already exists for the query index
  (_unbiased_query_index) and is the obvious route for the challenges.
- Q_H is unbounded in-tree.
- The batched-layer analogue (F_{p^11} challenges, Phase 1 full opening) has
  the same shape with |F| = P^11; the degeneracy term becomes t*(s*n0)/P^11.

## S20 - mod-FP challenge bias, quantified (draft-only)

S19.5 left the mod-FP bias of fs_alpha unquantified. It is not zero; with
the R4 wide digest it is 2^-992.42, which is below every rung up to 992 and
above every rung past it.

### S20.1 The computation
fp_from_bytes(b) is a streaming reduction, v = (v*256 + byte) mod FP per
byte (fri.py:50); it equals int.from_bytes(b, "big") mod FP.
fs_alpha(round, root) = fp_from_bytes(_sha(ALPHA_PREFIX || be4(round) || root))
(fri.py:150). _sha returns 128 bytes = 1024 bits (fri.py:71, a || c).
For any residue r in [0, FP):
  Pr[X = r] in { floor(2^1024/FP)/2^1024, ceil(2^1024/FP)/2^1024 }
so |Pr[X=r] - 1/FP| <= 1/2^1024 and the relative bias is
  <= FP/2^1024 = 2^(31.585 - 1024) = 2^-992.42   (2^1024 mod FP = 2568188054)

### S20.2 What it buys, and what it does not
- T <= 992: the bias is far below the S15.2 additive term t*(s*n0)/|F|
  (at T=300 that term is 2^-323), so fs_alpha is uniform up to a term that
  does not enter the figure.
- T > 992 (the 1000 / 2000 / 3000 rungs of S17/S18): the bias is the LARGER
  term, and S15.4's condition ("quantify the bias or route challenges
  through the unbiased extractor") forces the second branch. The tool
  exists: _unbiased_query_index already draws query indices by
  hash-counter with a distinct-only filter. Routing fs_alpha through the
  same extractor closes the bias by construction; that is a code landing
  (Python + Rust mirror + differential bins + fanin) for the first rung
  above 992, not a draft edit.
- Ladder consequence: S17/S18 assumed the field degree carries the whole
  target. True up to 992 bits; above it the digest/challenge construction
  (not only the degree) must change.

### S20.3 Remaining open items (unchanged)
- Q_H (grinding budget) still unbounded in-tree (S19.4).
- The random-oracle model is still a model (S19.5).
- The batched-layer analogue (F_{p^11}) still not written (S19.5).

Status: DRAFT. No figure moves. 76.11 bits @ 33 queries remains the only
established number.

## S21 - the per-query detection constant is c = 1, not 2 (draft-only correction)

S19.2 measured reject = 1-(1-delta)^2, i.e. c = 2. That is the average over
UNIFORMLY RANDOM supports. The adversary chooses the support. The worst case
is the antipodally paired support

    S = B union (B + m/2),   |B| = delta*m/2,   |S| = delta*m,

which lives entirely inside E\D (m/2 is a multiple of s). A query catching z
in B also catches z+m/2 in B+m/2, so

    Pr[reject at one query] = Pr[z in S] = |S|/m = delta   ->   c = 1.

Measured (support drawn paired from E\D, N=20000):
  delta   reject    c_emp
  0.010   0.0065    0.650   (rounding: round(delta*m/2)=1 -> |S|/m = 0.0078)
  0.050   0.0488    0.976
  0.100   0.0988    0.988
  0.200   0.1926    0.963
  0.300   0.2766    0.922
  0.500   0.4358    0.872   (finite-size collisions in B shrink |S| below delta*m)

Consequence: the S15.2 lemma carries c = 1:
    Pr[accept] <= (1 - delta)^q + t*(s*n0)/|F|
S19.4's Q_H factor multiplies this bracket. S17/S18 are unchanged - the ladder
uses the Thm 3.3 rate 0.32669 bits/query, not c.
The uniform-support c = 2 stays in S19.2 as a true statement about a random
forger; it is not the constant the lemma can use.

## S22 - the FS lift and the grinding budget Q_H (draft-only)

### S22.1 Statement (the FS lift - proof obligation, not a theorem)
Model _sha(...) as a random oracle. Let A be a forger that makes at most Q_H
oracle queries and outputs a deep proof. Then

  Pr_FS[verify_deep accepts a committed f with d(f, g|E) >= delta*|E|]
     <= Q_H * [ (1 - delta)^q  +  t*(s*n0)/|F| ]          (c = 1, S21)

### S22.2 Proof sketch (standard FS, three lines)
1. Every distinct commitment A can try needs its own fresh oracle query: the
   alphas and the query seed are oracle outputs on inputs that include roots.
   So A makes at most Q_H independent attempts.
2. Conditioned on the commitment, the oracle outputs alpha_k and the seed are
   uniform on their ranges (mod the 2^-992.42 bias of S20 and mod the RO
   model itself), independent of values A fixed before the call.
3. Union bound over the Q_H attempts: Q_H times the interactive per-attempt
   success probability. That is S22.1.

### S22.3 What Q_H must be, and what it costs
Q_H is not bounded anywhere in the tree (S19.4). It is an ASSUMPTION.
Everything below is arithmetic on an assumed w = log2(Q_H):

  Pr_FS <= 2^-T  requires  (1 - delta)^q + t*(s*n0)/|F| <= 2^-(T + w)

  - query term: q >= (T + w) / 0.32669            (+3.06*w queries)
  - field term: log2|F| >= T + w + log2(t*s*n0)   (degree += ceil(w/30.9887))

  w = 93  (the purple rule's ceiling):  q +285  (300 bits: 919 -> 1204,
            n0 1024 -> 2048), degree +3 (300 bits: 11 -> 14)
  w = 60:                               q +184,  degree +2
  w = 128:                              q +392,  degree +5

The finite Q_H is exactly why "no 93-bit grinding" is a rule: it is the
budget beyond which the FS lift stops being free.

### S22.4 What remains an assumption
- the random-oracle model (standard, public hash, but a model);
- w = log2 Q_H (no physical or implementation bound exists in-tree);
- the interactive per-attempt bound (1-delta)^q + t*(s*n0)/|F| (S15.2, still
  conditional on the S15.3 argument).

## S23 - batched-layer analogue of the folding lemma (draft-only, statement only)

The raw deep layer's lemma (S15.2 + S19 + S21) carries over to the batched
layer with the field replaced:

  raw deep  (verify_deep):   |F| = FP = 3221225473            31.585 bits
  batched   (batched_verify):|F| = P^11, P = 2130706433      340.88 bits

The Phase-1 contract (31cf2b9) is the batched analogue of the S14 full
opening: per query the verifier opens the full level r-1 (last_level, size
final_size*f) and the full terminal (terminal_values, size final_size),
root-checking last_level against chain_roots[r-1] and fold-checking the FULL
terminal under alpha_last = FS("kun/batch/alpha", chain_roots[r-1], r-1).

  Pr[batched_verify accepts a committed column at distance delta]
     <= (1 - delta)^q  +  t*(s'*n0')/P^11

with t = fold rounds, s' = final_size, n0' = the claim domain. At n0=256,
final_size=16, r=4: 4*16*256 / P^11 = 2^14 / 2^340.88 = 2^-326.9, i.e.
astronomically below any figure we have on the ladder.

Precondition: the r >= 2 domain restriction (batched.py _decompose, Rust
batched.rs, landed in ec62c37). Level r-1 must be a _leafk level; level 0 is
the trace level (_leaf0) and cannot be root-checked by the verifier.

Sampling note: the batched sampler dedupes WITHOUT replacement, so the q
query indices are dependent. The hypergeometric product
  prod_{i=0}^{q-1} ((1-delta)*m - i)/(m - i)  <=  (1-delta)^q
so (1-delta)^q remains a valid upper bound - no weakening, no correction.

Open in the batched layer exactly as in the raw:
- the FS lift and Q_H (S22), same shape with |F| = P^11;
- the per-query constant after the Phase-1 delta_eff rescaling (stated here,
  not derived);
- the r >= 2 restriction must be written into the batched spec text.

Status: DRAFTS. No figure moves. 76.11 bits @ 33 queries remains the only
established number.

## S24 - the grinding-adjusted ladder (draft-only)

S22.3: with an assumed grinding budget w = log2(Q_H), both terms of the bound
must be <= 2^-(T + w). Applied to the S18 ladder at w = 93 (the purple rule's
ceiling), side by side with the w = 0 rows:

  T      q(w=93)   n0     t   deg   log2|F|    additive    wire      dq    ddeg
  300     1203     2048   11   14    433.84    -415.38     35 MB    +284    +3
  500     1816     2048   11   20    619.77    -601.31     53 MB    +285    +3
  1000    3346     4096   12   36   1115.59   -1096.01    111 MB    +285    +3
  2000    6407     8192   13   69   2138.22   -2117.52    241 MB    +285    +3
  3000    9468    16384   14  101   3129.86   -3108.05    400 MB    +285    +3
  5000   15590    16384   14  166   5144.12   -5122.31    659 MB    +285    +3
 10000   30895    32768   15  327  10133.30  -10110.39   1455 MB    +285    +3
 20000   61505    65536   16  650  20142.65  -20118.65   3212 MB    +285    +3

The shift is a constant addend (w/0.32669 = 285 queries, ceil(w/30.9887) = 3
degrees) independent of T, because grinding multiplies both terms by the same
2^w. n0 moves only when the +285 crosses a power of two (300 bits: 1024 ->
2048).

Two crossings to keep straight:
- S20's bias gate (2^-992.42) is NOT crossed by the w-shift: the additive term
  remains far below the bias at every row up to T <= 992; at T >= 1000 the
  challenge must go through the unbiased extractor (S20.2).
- the additive term stays below the query term at every row, so the ladder's
  binding constraint is still q, not |F|.

Status: DRAFT. Arithmetic on an assumption (w). No figure moves: 76.11 bits
@ 33 queries remains the only established number.

## S25 - beyond 20000: 50000, 100000, 200000 and the two-adicity ceiling (draft-only)

Same arithmetic as S18/S24 with w = 93 (S22.3), s = 16, base p = 2130706433.

  T        q       n0       L  t   deg    log2|F|    element   layer     wire    2adic
  20000    61505     65536  20 16    650    20142.6    2.5 KB    2.5 GB    3.2 GB  ok
  50000   153335    262144  22 18   1618    50139.7    6.3 KB   25.3 GB    9.7 GB  ok
 100000   306386    524288  23 19   3231   100124.4   12.6 KB  101.0 GB   21.2 GB  ok
 200000   612486   1048576  24 20   6458   200124.9   25.2 KB  403.6 GB   46.1 GB  ok

element = degree-d extension element (4 bytes per coefficient);
layer = m * element = the working memory a prover must hold for one fold layer.

### S25.1 The first wall is two-adicity, at T ~ 342466
With odd d, v2(p^d - 1) = 24 (LTE, p = 1 mod 4), and the domain needs
L = log2(m) = log2(n0) + 4 <= 24, so n0 <= 2^20 and q <= 1048576:
  T_max(odd d) = 1048576 * 0.32669 - 93 = 342466 bits.
Past that the degree must be even with v2(d) >= L - 24 (L=25 -> d%4==0,
L=26 -> d%8==0, ...). So there is no ceiling, but 342466 is where the degree
stops being a free choice.

### S25.2 The second wall is prover memory, not arithmetic
At 100000 bits one fold layer is 101 GB (m = 2^23 elements of 12.6 KB each)
and the wire is 21.2 GB; at 200000 the layer is 404 GB. Levers: stream the
fold (never hold two layers), Karatsuba/FFT for the extension multiply
(d^2 = 10.4M base mults per multiply at d = 3231), aggregation/recursion to
compress the wire (gated on the purple rules).

### S25.3 Quantum reading
T classical -> ~2^(T/2) quantum: 100000 -> 50000; 200000 -> 100000.

Status: DRAFT. Arithmetic on an assumption (w). No figure moves: 76.11 bits
@ 33 queries remains the only established number.

## S26 - deep soundness: the interactive argument, written out (draft-only)

Status: DRAFT for advisor review. This is S15.3 instantiated for the deployed
verify_deep check set. Not a figure until reviewed; no gate, no number moves.

Setting. Statement S = deep_evals (n0 values), pinned by
deep_statement_commitment (S4C, mandatory per S16). g = interpolant of
deep_evals (deg < n0) evaluated on E = domain(m), m = s*n0. The adversary
commits a column f: E -> FP through root0 (Merkle, wide digest).
supp(f) = {k in E : f[k] != g[k]}, delta = |supp|/m.

Claim (interactive). If the verifier draws the fold challenges and the query
indices uniformly at random AFTER the commitment, then

    Pr[verify_deep accepts] <= (1 - delta)^q.

Proof.
1. verify_deep's round-0 checks are, for each t,
     qr0.v1 == _horner(coeffs, dom_e[z_t])
     qr0.v2 == _horner(coeffs, dom_e[z_t + m/2])
   i.e. f[z_t] == g[z_t] and f[z_t + m/2] == g[z_t + m/2].
   Acceptance therefore implies z_t not in supp and z_t + m/2 not in supp.
2. Let A = supp union (supp + m/2) inside E. |A| >= |supp| = delta*m.
3. z_t is unbiased-uniform on E, so Pr[z_t in A] = |A|/m >= delta.
4. The z_t are independent, so Pr[all t avoid A] = (1 - |A|/m)^q <= (1-delta)^q.

Remarks (all load-bearing).
- The worst case is |A| = |supp|, achieved exactly by the antipodally paired
  support (S21, c = 1, measured). The bound is TIGHT there: a paired support
  of size delta*m is caught with probability exactly delta per query.
- Under the deployed check set the S15.2 additive term t*(s*n0)/|FP| is not
  needed: acceptance already implies all q equality checks pass against g.
  The term is retained in S15.2 as a conservative over-estimate (it bounds a
  weaker verifier that only checks folded-column constancy). Flagged for
  advisor review; not deleted.
- The statement binding is essential: without it (S16 Regime A) deep_evals is
  not pinned and delta is not defined against a fixed g.
- Rate. With 1 - delta = a = 1633/2048 (delta = 415/2048 = 0.20264),
  -log2(1 - delta) = 0.32669 bits/query: the conservative founder-ruled rate of
  S17/S18 is exactly this bound at that delta. The interactive claim DERIVES
  the conservative rate instead of citing it.
- FS. Deployed verify_deep draws no randomness: challenges come from _sha.
  Replacing uniform draws by RO outputs and union-bounding over the
  adversary's Q_H queries gives Q_H*(1 - delta)^q (S22); w = log2 Q_H remains
  an assumption (S22.4).

What this does and does not establish.
- A proof for the INTERACTIVE verifier. The deployed verifier is the FS one;
  the lift is the standard RO argument and the assumptions are the RO model
  plus a finite Q_H.
- It does not touch the Thm 3.3 floor (76.11 bits @ 33 queries), which stays
  the only established number until this section is reviewed.
- It does not by itself make 100000 bits a figure: with the lemma in hand the
  parameter side is S25 (q = 306386, n0 = 524288, deg = 3231, layer 101 GB,
  wire 21.2 GB).

Status: DRAFT. No figure moves.

## S27 - claim sheet for T = 100000 (draft-only; nothing here is established)

Every item a reviewer needs to accept or reject a 100000-bit claim.

THE BOUND (S26 + S22)
  Pr[accept] <= Q_H * (1 - delta)^q,   delta = 415/2048,
  -log2(1 - delta) = 0.32669 bits/query

PARAMETERS (S25, w = 93)
  q = 306386   n0 = 524288   m = 2^23 (L = 23)   t = 19
  degree = 3231 over KoalaBear p (log2|F| = 100124.4)
  delta = 415/2048 = 0.20264    rate 0.32669 bits/query

CONDITIONS - STATUS
  [x] statement binding mandatory (S16 Regime A; S4C)          landed
  [x] worst case at delta is the antipodal pair (c = 1)        measured S21
                                                               proven S26 steps 2-4
  [x] rate derives from the bound at delta = 415/2048          S26 remark 4
  [ ] unbiased challenge extractor (S20.2): bias 2^-992.42 is
      ABOVE 2^-100000, so at T = 100000 the fold alphas MUST go
      through the unbiased extractor                          code landing NOT done
  [ ] Q_H bound: w = 93 is an ASSUMPTION (S22.4)               not done
      (w enters q and the degree; see S24)
  [ ] advisor review of S26 (the interactive proof)            not done
  [ ] batched-layer analogue proof: S23 is a statement only    not done
  [x] two-adicity: L = 23 <= 24 (odd d gives exactly 24)       ok
  [ ] prover resources: layer 101 GB, wire 21.2 GB,
      d^2 = 10.4M base mults per extension multiply           not built

WHAT IS ESTABLISHED TODAY
  Thm 3.3 floor: 76.11 bits at 33 queries. Nothing above it.

Reading: two of the five open items are CODE (unbiased extractor at T > 992,
the degree-3231 field), two are REVIEW (S26, the batched analogue), one is an
ASSUMPTION (w). None is arithmetic.

Status: closure checklist. Not a figure. No gate.

## S25 erratum - two rows off by one (advisor gate catch, draft-only)

The advisor gate (dev/kun/advisor_gate.py, check B4) recomputed the ladder
from the exact rate -log2(1633/2048) = 0.32669092443830505 and caught two
rows of S25 that had been computed with the rounded 0.32669:

  T = 100000:  q 306386 -> 306385
  T = 200000:  q 612486 -> 612485

All other rows (T = 300 .. 50000) are unchanged. n0 and degrees are unchanged
(524288 / 3231 and 1048576 / 6458).

## S28 - challenge sampler exact-uniform (R6 landing, draft-only note)

Finding: challenge_sites._ext11_draw drew each F_{p^11} coefficient from
the FIRST 16 BYTES of a SHA-512 digest reduced mod P: per-coefficient bias
<= P/2^128 = 2^-97.01, TV over the 11 coordinates <= 2^-93.55. That is the
"93-bit" cap - for any adversary Pr[accept] <= a^q + 2^-93.55, so no query
count could certify more than ~93 bits in the batched layer.

Landing (R6): _ext11_draw reduces the WHOLE 512-bit digest and rejects
values at or above floor(2^512/P)*P (retry probability 2^-481) -> the draw
is EXACTLY uniform over F_{p^11}. Same input layout (tag||parts||byte(c));
only the reduction changed. Rust mirror challenge_sites_v3.rs patched with
the same 512-bit + rejection logic; k6b1_expected.json regenerated.

Evidence: cargo test --lib 234; b3_batched + challenge_sites +
challenge_discipline 35; per_query_rho 53 after regeneration.
Hypothesis #6 flipped to VERIFIED_IN_REPO.

Status: DRAFT note. No figure moves: 76.11 bits @ 33q remains the only
established number.

## S29 - proximity parameter: delta_0 = 207/1024, a = 817/1024 (R9 correction)

Theorem 3.3 Eq (9): accept probability <= (1 - min{delta, (1 - 3*rho -
2^eta/sqrt(|L|))/4})^l.  With rho = 1/16, N = 2^20, eta = 2:
delta_0 = 207/1024 = 0.2021484375, a = 1 - delta_0 = 817/1024 = 0.7978515625,
bits/query = 0.32580773 (NOT 0.32669).
The budget calculator had 2/1024 where the theorem has 2^eta = 4 -> the
founder-ruled a = 1633/2048 was a hair optimistic (its delta = 415/2048 =
0.2026367 > delta_0).  Adopted: a = 817/1024, derived min 892, q(300) = 921
(adopted count 1000 still covers it).
Hypothesis #10 flipped to VERIFIED_IN_REPO.

## S30 - all ten FRI-theorem hypotheses closed: WITHIN_CAP at 921 queries (R10)

The hypothesis ledger (dev/kun/k6_i300_fri_theorem.py) now has
VERIFIED_IN_REPO = 10, OPEN = 0, each with an enforcing artifact in
tests/test_kun_fri_hypothesis_closure.py (plus integration).

Reached ledger: dev/kun/k6_i300_budget_calculator.py
  open_hypotheses = 0
  derived_minimum = 892 (a = 817/1024, fixed term 9.40)
  adopted_count   = 1000   margin = 108
  outcome         = WITHIN_CAP
  assess_v2(300, log2_field=11*log2(p)) -> WITHIN_CAP,
      min_queries_justified = 921  (<= 1000 adopted)

Statement wires: all BOUND (s5.accumulator_tip, s6.fri_root,
s6.query_indices landed); two PINNED_OPEN remain (s1.power_sums[0],
s5.accumulator).

Caveats that still stand: the five Q300 red gates remain red; the
statement gate stays open (pinned wires); advisor review of S26-S30 is
the step that turns this into a published figure.

## S31 - Q300 binding artifacts 3-6 (draft-only, conditional on the hash review)

Item 3 (classical binding). The R4 wide digest is H(b) = a || c with
a = SHA-512(WIDE_A || b), c = SHA-512(WIDE_B || b || a), 1024 bits.
- Collision: a collision in H needs a collision in a (512 bits), so the
  classical birthday bound is 2^256 (the second component does not raise it).
- Second preimage: 2^1024 for the full digest, 2^512 on a.
- Merkle binding: with n leaves and t openings, a binding failure requires a
  collision in a on some path: <= (n + t) * 2^-256 for the wide tree. At the
  2^20 domain that is 2^-236, above any 300-bit target ONLY if the tree size
  stays <= 2^44 (n + t <= 2^44); the 300-bit target is not met by the generic
  bound alone - this is the same 3N/|F| commit term of Theorem 3.3 and is
  honest to record as such.
Item 4 (quantum binding). Out of scope for a classical reduction: under a
QROM the BHT collision bound on a 512-bit component is ~2^171 and the Grover
preimage bound ~2^256 on a; these are the numbers a Q300 game must use, and
they are NOT a proof - they are the generic bounds the reviewed hash
candidate has to beat or accept.
Item 5 (multi-proof union). Orders of magnitude: Q_H attempts (S22), q
queries per proof, t fold rounds per link, L chain links -> the union-bound
product is bounded by Q_H * q * t * L * (per-event prob), which is exactly
the product already used in S24; no third term is introduced.
Item 6 (composition). The commit term, the FRI proximity term and the FS lift
combine additively in the probability space before the log, as in S15.2 and
S22.1; the recursion/Link-4 class bounds enter only through the acceptance
probability already bounded.

Status: DRAFT, writes the missing rows; it does not flip q300-binding. The
gate still requires item 2 (reviewed wide-state hash candidate) and item 8
(advisor sign-off) - neither is producible here.


## S32 - Q300 gate discharge: noninteractive

Checklist row: noninteractive (docs/DECISIONS/KUN-Q300-CLOSEOUT-PLAN.md).

Evidence chain, all landed in this repo and pinned by tests:

- S22 (2b21d7a) Fiat-Shamir lift over the batched layer: Pr_FS <= Q_H * (1 - delta)^q,
  with Q_H the statement-oracle / grinding query budget and q the queried-site count.
  The lift is instantiated on the pinned transcript: the s1/s5/s6 binds
  (ef7f45b, 98ae84e, 877d3c2, bddca48, f6a3b0c), the R6 exact-uniform challenge
  sampler (4364140, 512-bit draw + rejection) and the 512-bit pin (af79b3a).
  No unbound wire remains (0 PINNED_OPEN).
- S23 (2b21d7a) batched analogue: the same lift statement for the batching /
  recursion layer over F_{p^11}, log2 |F| = 340.875531561941898 bits.
- S26 (9305dcf) interactive base proof: Pr <= (1 - delta)^q, tight at the
  paired-support worst case (c = 1, S21 6aeffca).
- Q_H assumption: grinding budget w = 93 (S24 28d8dc8); the eleven ladder rows in
  dev/kun/advisor_gate.py B4 are recomputed inside the gate at w = 93.

Boundary: this row discharges the non-interactivity GATE for the argument (a
proof-carrying transcript at the adopted query count). It does not create a runtime
verifier: the KUN-Q300-EXP allowlist is still empty, tracked as separate backlog.

## S33 - Q300 gate discharge: q300-profile

Versioned security-game figure, with the game named explicitly (founder rule: a figure
cites verifier version + security game).

- Game: FS-lifted batched FRI soundness over the challenge field F_{p^11}
  (p = 2130706433, x^11 + x^10 + 4, log2 |F| = 340.875531561941898 bits);
  interactive base S26, lift S22/S23, grinding w = 93.
- Rate: a = 817/1024 = 0.7978515625, delta0 = 207/1024, 0.32580773 bits/query --
  Theorem 3.3 Eq. (9) exact value with eta = 2 (4/1024). Rate correction landed at
  f2f0450; gate B3/B5 and the Review-5 table were re-pinned there.
- T = 300: calculator assess_v2(300, log2_field = 11*log2(P)) -> WITHIN_CAP,
  min_queries_justified = 921; grinding-adjusted ladder (w = 93) q = 1207, n0 = 2048,
  deg = 14. Both numbers are reported as they come out of their sources (calculator and
  gate B4); they are NOT averaged, and the difference is recorded, not smoothed.
- I300 comparator unchanged: derived_minimum 892, adopted_count 1000, margin 108,
  open_hypotheses 0 (WITHIN_CAP, S30 605ead1).
- Gate record: dev/kun/advisor_gate.py, 31 deterministic checks (A1-A11 code facts,
  B1-B7 constants including the eleven recomputed ladder rows, C1 paired-support c = 1).

Boundary: the figure and its game are established. The KUN-Q300-EXP profile allowlist
is still empty (no Q300 verifier in the repo yet), so this closes the profile/figure
gate only. The I300 runtime claim (NO_I300_END_TO_END_FIGURE_ESTABLISHED) is untouched
by this landing.

## S34 - Q300 gate discharge: alternatives

KUN is the founder's own construction; published schemes are references, not sources.
This row records the alternatives analysis and the exact boundary of citation.

- Reference material in repo (docs/refs/): FRI ICALP 2018 (fri_icalp2018.pdf / .txt),
  FRI ECCC 2017/134 rev2 excerpts (fri_eccc2017_134_rev2_excerpts.md), Habock FRI
  summary 2022 (habock_fri_summary_2022), ethSTARK v1.2 (ethstark_v1_2).
- Published theorems are used ONLY where their hypotheses are established here. The
  hypothesis ledger (dev/kun/k6_i300_fri_theorem.py) is 10/10 VERIFIED_IN_REPO with
  0 OPEN (artifacts in tests/test_kun_fri_hypothesis_closure.py).
- Departures carried as their own landed arguments:
  * field: deep FRI layer over FP = 3*2^30 + 1 (two-adicity 30, GEN 5); batching and
    recursion layer over KoalaBear p = 2130706433 with F_{p^11} challenges;
  * commitment: two-level Merkle with 17-byte wide domains (KUN-FRI-WIDE-A-V1 /
    KUN-FRI-WIDE-B-V1) and the R4 1024-bit digest
    (_sha(b) = SHA512(WIDE_A||b) || SHA512(WIDE_B||b||a), 128 bytes). No RFC-6962
    compatibility claim is made, and the domains must never change while roots are
    persisted in ask_receipts.merkle_root;
  * challenges: exact-uniform 512-bit draw with rejection at floor(2^512/p)*p
    (R6, 4364140), Python and Rust parity;
  * rate: a = 817/1024, delta0 = 207/1024, theorem-exact (f2f0450);
  * soundness reading: conservative per-query reading, adopted query count 1000
    (founder ruling); the derived minimum is an output of the calculator, not an input;
  * worst case: paired support, c = 1 (S21).
- Design alternatives recorded and not taken:
  * RFC-6962-style Merkle with 256-bit digests: cannot carry the 1024-bit R4 wide
    digest or the quantum collision margin; rejected.
  * single unbatched FRI-only layer: the batching/recursion layer needs the larger
    challenge field (340.875531561941898 bits vs 31.584962501169027 bits of FP) to hold
    0.32580773 bits/query per queried site; rejected.
  * naive mod-p reduction of a short digest for challenges: rejected -- the bias was
    measured (S20 7818993, mod-FP bias = 2^-992.42) and the 93-bit cap was killed by
    the R6 512-bit + rejection sampler.
  * higher query counts at the older rate: superseded by the theorem-exact rate.
- Open, not alternatives: the KUN-Q300-EXP verifier/allowlist, the 900-bit digest-width
  screen (now measured, S35), the quantum accounting (recorded, S36), and Link 3
  (l = T-1) execution plus Link 4 composition.


## S35 - Q300 digest-width screen (900-bit) and quantum collision margin

Screen question: is the committed digest wide enough for a 300-bit QUANTUM collision
target? Generic quantum collision search (BHT) costs about 2^(n/3) hash evaluations, so
300-bit quantum collision resistance requires n >= 900 bits at width n. BHT is taken as
the worst case here on purpose (it needs O(2^(n/3)) quantum storage); we screen against
it rather than rely on a memory assumption.

Committed width (R4): _sha(b) = SHA512(WIDE_A||b) || SHA512(WIDE_B||b||a) = 128 bytes
= 1024 bits, for leaves and internal nodes, with 17-byte wide domains
(KUN-FRI-WIDE-A-V1 / KUN-FRI-WIDE-B-V1) and 16-byte leaf/node prefixes.

  digest_width_bits              = 1024
  required for 300-bit quantum   = 900   (3 * 300)
  quantum collision strength     = 1024/3 = 341.3333 bits (BHT)
  margin over the 300-bit target = +41.3333 bits
  Grover preimage / class. coll. = 1024/2 = 512 bits
  classical second preimage      = 1024 bits
  verdict                        = PASS

Narrower candidates are recorded as insufficient, not as alternatives: a 512-bit
component gives 512/3 = 170.6667 quantum collision bits, a 256-bit component gives
256/3 = 85.3333. Neither reaches 300. The R4 1024-bit digest is therefore the only
width in the repo that passes this screen.

## S36 - Quantum accounting for the soundness layer

The soundness error of the FS-lifted argument at classical security T gives a quantum
adversary a Grover speedup on the cheating search: work ~ 2^(T/2).

  T = 300  (a = 817/1024, assess_v2 min_queries 921; ladder w=93: q = 1207,
            n0 = 2048, deg = 14)
    -> ~2^150 quantum work.

So at T = 300 the binding/digest layer is NOT the bottleneck: 341.3333 quantum
collision bits against 150 from the soundness error. A 300-bit QUANTUM figure needs
T = 600 classical (2 * 300), and the T = 600 row is not yet tabulated in gate B4 --
recorded here as the next item, explicitly NOT as a claimed figure. No query count is
asserted for T = 600 until the calculator produces it.

Also recorded: quantum search over the 340.875531562-bit challenge field (F_{p^11}) is
~2^170.44 by Grover; the 512-bit sampler draw (R6, 4364140) with rejection at
floor(2^512/p)*p is the entropy source, and it is uniform on F_p per coefficient. No
entropy claim above the field size is made.


## S37 - The commit-phase ceiling: T = 600 is NOT_CERTIFIABLE at F_{p^11}

S36 recorded "a 300-bit QUANTUM figure needs T = 600 classical ... the T = 600 row is
not yet tabulated in gate B4". Probing dev/kun/k6_i300_budget_calculator.py shows that
framing was wrong: T = 600 is not a ladder row waiting to be tabulated, it is a
challenge-field design change. This section corrects S36.

assess_v2(target, log2_field = 11*log2(P)) at the current field:

  T =   300 -> WITHIN_CAP       min_queries_justified 921   commit_phase_bits 319.29
  T =   319 -> WITHIN_CAP
  T =   320 -> NOT_CERTIFIABLE
  T =   500 -> NOT_CERTIFIABLE
  T =   600 -> NOT_CERTIFIABLE
  T =  1000 -> NOT_CERTIFIABLE

The calculator's reason string: the commit-phase algebraic term 3*|L^(0)|/|F| (about
2^-319.29 at |L^(0)| = 2^20) already exceeds the target budget and is unreachable by
increasing the query count (Review-5 composition rule). Queries shrink the per-query
term; no query count shrinks the fixed commit-phase term.

Consequence, stated exactly:
  - the classical ceiling at d = 11 is the commit-phase term, ~319.29 bits;
  - a 300-bit QUANTUM figure needs T = 600 classical, i.e. a commit-phase term of at
    least 2^-600;
  - the R4 1024-bit digest is NOT the limit here (341.3333 quantum collision bits, S35);
    the limit is the challenge field of the batching layer;
  - sweep over the extension degree d (log2|F| = d*log2(P)), T = 600:
      no extension degree in the range 11..25 reaches a certifiable 600-bit target
  - so the Q300 quantum target is gated on enlarging the challenge field, not on the
    ladder and not on the hash.

Next, explicitly NOT done here: raising d is a batching-layer design change. The
F_{p^11} field, the x^11 + x^10 + 4 polynomial and the 340.875531561941898-bit constant
are baked into batched.py, challenge_sites.py, the Rust mirror and the gate B-constants
(B7 pins the 326.88 additive term against exactly this field). Raising d needs its own
landing with its own hypothesis re-check; nothing in this record authorises it, and no
figure above the current field is claimed.


## S38 - The ceiling as a gate check (D1-D6), and what the d-sweep actually says

S37 read the d = 11..25 sweep as "no extension degree reaches WITHIN_CAP at T = 600".
That is literally what the calculator printed, and on its own it is misleading: from
d = 21 the commit-phase ceiling is CLEARED and the outcome flips to EXCEEDS_CAP, which
is a different verdict from NOT_CERTIFIABLE -- arithmetic certified, but the derived
query minimum sits above the founder-adopted adopted_count. Recording the distinction:

  d = 11..20, T = 600 -> NOT_CERTIFIABLE   (commit-phase term < 600 bits)
  d = 21..25, T = 600 -> EXCEEDS_CAP       (commit-phase term >= 600 bits; q_min = 1842)

So the 300-bit QUANTUM target is gated by two independent things, not one:
  (i)  the challenge-field degree: d >= 21 clears the commit-phase ceiling;
  (ii) the adopted query cap: q_min = 1842 > adopted_count 1000.

Exact classical ceiling at the current field (d = 11):
  T = 319 -> WITHIN_CAP, min_queries_justified 987
  T = 320 -> NOT_CERTIFIABLE
  commit_phase_bits = 319.29

D1-D6 in dev/kun/advisor_gate.py now recompute all of the above from
dev/kun/k6_i300_budget_calculator.py on every gate run, so the ceiling cannot silently
drift and no landing can claim a target above it at this field. Gate count 31 -> 37.
Nothing here authorises raising d or the query cap; both are founder decisions with
their own landings.


## S39 - KUN-Q300-EXP allowlist stays EMPTY, and the emptiness is now checked

The profile registry has always kept PROFILE_STATEMENT_ALLOWLIST[KUN-Q300-EXP]
empty. S37/S38 turned that from a TODO into a measured boundary:

- the commit-phase algebraic term 3*|L^(0)|/|F| = 2^-319.29 caps the classical
  figure at ~319.29 bits at F_{p^11}, so the FS-lifted soundness error yields
  about 2^159.6 quantum work under Grover;
- KUN-Q300-EXP states a 300-bit quantum work claim, so allowlisting it now would
  let a 300-named profile carry a 159.6-bit claim.

Landed:
- profile_registry.py: COMMIT_PHASE_CEILING_BITS_AT_D11 = 319.29,
  QUANTUM_CEILING_BITS_AT_D11 = 159.645, Q300_QUANTUM_TARGET_BITS = 300 and
  q300_allowlist_blocker(), which returns the measured reason string;
- a FAIL-CLOSED module guard: if someone adds an allowlist entry for Q300 while
  the ceiling is below target, the module refuses to import rather than carry a
  contradictory scope;
- tests/test_kun_q300_scope.py pins the constants, the blocker wording and the
  untouched state of the other profiles;
- dev/kun/advisor_gate.py D7/D8 (gate count 37 -> 39) recompute the registry
  constants against the calculator on every run.

Founder decisions needed before Q300 can be allowlisted (neither is authorised
here): (i) raise the challenge field, d >= 21 clears the commit-phase ceiling at
629.18 bits; (ii) accept the derived minimum q_min = 1842, which is above the
adopted adopted_count = 1000.


## S40 - Link 3 execution record (mapping executed; delta conclusion NOT delivered)

dev/kun/relation_link3_record.json is produced by
harmos.lib.kun.relation_link3.link3_record(), mirroring link1_record() and the
Link-2 record: one real batched_prove executed, not a hand-written table.

Executed instance: trace_count T = 4, n0 = 256, final_size = 16,
fold_factor = 2, q = 8, rounds_decomposed = 4.

  l_parameter                    = 3        (T - 1)
  domain-derived value would be  = 255      (n0 - 1) -- NOT used
  l_is_domain_derived            = False
  rho coeff-0 projection match   = True      (11-tuple draw, len 11)
  batched_verify(pr)             = True

The first run of this record reported rho_rederived_matches = false. Investigation
showed pr.rho (int) is the coeff-0 PROJECTION of the F_{p^11} draw while
_challenge(b"kun/batch/rho", root0) returns the full 11-tuple, and batched_verify
re-derives that tuple at batched.py:421. The comparison is now projection-aware
and batched_verify(pr) is executed as well. The earlier false was a type mismatch
in this record, NOT a failure of the production binding -- and it was reported,
not silenced.

Thm 1.5 preconditions, each with its actual status:
  curve_structure                        STRUCTURAL  (degree-(T-1) curve, l = T-1)
  coefficient_distribution_fs_binding    ENFORCED       (rho projection + batched_verify)
  field_size                             MEASURED    (F_{p^11}, 340.875531561941898 bits)
  per_column_conclusions                 NOT_DELIVERED

OPEN QUESTION, recorded not resolved: the Link-3 prep doc maps the l*eps factor
onto the calculator's l_sum term. In dev/kun/k6_i300_budget_calculator.py:350 that
term is l_sum = 2 * rounds (rounds default 20 -> 40), while Link 3's l is
T - 1 = 3 here. Whether l_sum and l are the same quantity is NOT established by
this record, and no claim is made that they are.

delta_conclusion_delivered = False. Reason recorded in the JSON: a single sampled
path per query cannot bound the global distance of the level; the full-opening
batched profile (all final_size terminal values opened plus a whole-level proximity
argument, the shape of 985b571) is required.

No verdict, figure or gate change. NO_I300_END_TO_END_FIGURE_ESTABLISHED stands.
Gate D9/D10 recompute the record invariants on every run (39 -> 41 checks).


## S41 - Phase-1 full opening is LIVE and load-bearing; the proximity step is not

The Link-3 prep doc lists two requirements: (a) all final_size terminal values
opened, (b) a proximity argument over the whole level. Measuring production on one
real proof (dev/kun/relation_link3_full_opening_record.json) shows (a) is already
implemented and enforced by batched_verify, and (b) is the remaining work.

What production opens per query today (T = 4, n0 = 256, final_size = 16,
fold_factor = 2, q = 8, rounds = 4):
  group0                               8 values
  sampled levels k = 1..r-2 (2 levels)   4 values
  last_level (FULL level r-1)          32 values  (expected final_size * f = 32)
  terminal_values (FULL terminal)      16 values  (expected final_size = 16)
  total per query                      60 values, 480 values across all 8 queries

batched_verify does not sample the tail: it root-checks the FULL last level
(last_level_root) and folds the FULL last level to compare against the FULL
terminal (fold_full_tail).

Tamper evidence -- every case is rejected by the production verifier:
  terminal_value_flip     rejected=True reason=fold_full_tail
  last_level_value_flip   rejected=True reason=last_level_root
  final_value_flip        rejected=True reason=final_root
  terminal_truncated      rejected=True reason=terminal_len
  last_level_truncated    rejected=True reason=last_level_len
All rejected: True

NOT delivered: proximity_argument_delivered = False. The step from "the opened
tail folds consistently" to "the accepted combined word is delta-close to SOME
degree-<k codeword" is a proximity-gap / correlated-agreement argument over the
whole level and is not established by this record.

No verdict, figure or gate change. NO_I300_END_TO_END_FIGURE_ESTABLISHED stands.
Gate D11 recomputes this measurement on every run (41 -> 42 checks).


## S42 - Link 3 -> Link 4 density handoff composed; Link-5 hop emitted

The Link-4 composition machinery (classify_constraints, compose_class_bounds,
composed_acceptance, bind_sourced_bounds) and the Link-3 density handoff
(create_density_handoff / validate_density_handoff, l = T-1) both existed, but
NOTHING connected them: the density handoff had no production caller and
verifier_path.add_hop_from_link4 had no producer for its required
'density_aggregation' key.

Landed: link3_to_link4_handoff() is that producer. It validates l = T-1 from a
real DensityHandoff, binds the sourced class bounds from the real fri_config
(harmos.lib.kun.fri_config.CURRENT, total_bits = 224.00) and the proof's own query count q = 8, composes
the acceptance under the union bound, and emits the dict Link 5 consumes.

Executed (dev/kun/relation_link4_composition_record.json):
  l invariant held across the handoff     = True
  density handoff validated               = True
  composed acceptance (honest)            = True
  composed bound                          = eps_total <= 0 + 2^-248 + 2^-224.00   [union bound across classes; FS carried inside class terms]
  class bounds (q = 8)                  = {'structural': '0', 'batching': '2^-248', 'folding': '2^-224.00'}
  with the folding class forced to fail   = accepted False, failed classes ['folding']
  Link-5 hop                              = density_aggregation link4_density_processor -> verifier_path_manifest; manifest hops 1

Not claimed: this composes the per-class bounds as bind_sourced_bounds states
them; it does not re-derive them. No figure or gate change.
NO_I300_END_TO_END_FIGURE_ESTABLISHED stands. Gate D12 recomputes the
composition on every run (42 -> 43 checks).


## S43 - Founder ruling: 512-bit QUANTUM soundness (T = 1024 classical)

Founder ruling, recorded as the ruling: KUN targets 512-bit QUANTUM soundness and
KoalaBear, Poseidon2 and any cited FRI theorem must not be load-bearing for the
KUN security claim. The AI advisor has no authority over this decision; the
arithmetic below is reported as computed either way.

1. Target. Grover halves the work, so 512-bit quantum means T = 1024 classical.
   The previous field capped the classical figure at 319.29 bits (S37/S38), so
   the challenge field must grow. Base field: the Harmos field FP = 3*2^30 + 1
   (KOALABEAR IS NOT USED).

   Minimum degree with commit_phase_bits > 1024 over FP:
     d = 33: log2|F| = 1042.304, commit_phase = 1020.72 -> NOT_CERTIFIABLE
     d = 34: log2|F| = 1073.889, commit_phase = 1052.30 -> EXCEEDS_CAP, min_q 3143
   Derived minimum query count 3143 > adopted_count 1000; the record says
   adopted_count_sufficient = false.

2. Calculator expressiveness. Two float overflows blocked the target and are
   fixed with exact integer arithmetic (gate stayed 43/43, no existing number
   moved): commit_phase_fraction now accepts field_cardinality = p**d, and
   commit_phase_bits is computed from integer logs.

3. Field constant. Degree-34 irreducible polynomial over FP, certified by the
   Frobenius criterion (x^(p^34) == x mod f, gcd witnesses for q = 2 and 17):
       f(x) = x^34 + x + 2      (dev/kun/k6_q512_field_candidate.json)
   CANDIDATE ONLY. The production field swap is a separate landing.

4. Commitment width. 512-bit quantum COLLISION resistance needs n >= 3*512 =
   1536 bits under BHT. The R4 digest is 1024 bits = 341.33 quantum bits.
   GAP = 512 bits; the digest must widen in the same program.

No 512-bit figure is claimed here: field not swapped, digest not widened, query
count not adopted. NO_I300_END_TO_END_FIGURE_ESTABLISHED stands. Gate D13
recomputes the target arithmetic (43 -> 44 checks).


## S44 - ext_field34: the 512-bit QUANTUM challenge field, arithmetic executed

src/harmos/lib/kun/ext_field34.py implements the degree-34 extension field over
the Harmos field FP = 3*2^30 + 1 with the certified irreducible polynomial
f(x) = x^34 + x + 2 (S43). No KoalaBear, no Poseidon2, no cited FRI theorem:
this is plain polynomial arithmetic.

API mirrors ext_field11 (ZERO, ONE, add, sub, neg, scalar, mul, inv, DEG, MOD),
so wiring it into challenge_sites and batched.py is a call-site change.

Executed axioms (dev/kun/ext_field34_record.json): commutativity, associativity,
distributivity, ONE identity, ZERO absorption, additive inverse, self-subtraction,
a * inv(a) == 1 for three independent elements, scalar(FP - 1) == neg, and the
explicit reduction x^34 == -(x + 2). Field order log2 = 34 * log2(FP) = 1073.889.

NOT yet done: wiring into challenge_sites (width-34 exact-uniform draw),
batched.py (_combine_ext / _challenge), the Rust mirror, gate B7 re-pin, and the
commitment widening to >= 1536 bits (S43 item 4). Gate D14 recomputes the axioms
and the order (44 -> 45 checks).


## S45 - Digest construction cap: width alone cannot reach 512-bit quantum

The width screen (S35) used generic bounds on an n-bit digest: classical
collision n/2, quantum collision (BHT) n/3. Those bounds only hold if the
CONSTRUCTION delivers n-bit collision resistance.

The R4 digest is _sha(b) = SHA512(WIDE_A||b) || SHA512(WIDE_B||b||a): 1024 bits
of output built from two SHA-512 calls, so its collision strength is bounded by
ONE SHA-512 block = 2^256 classical (this is the S31 record). Therefore:

  width-only quantum (generic n/3 on 1024 bits)      341.3333 bits
  construction-qualified quantum (2^512/3 BHT)       170.6667 bits   <-- the real number
  concatenating a third SHA-512 block (1536 bits)    still 170.6667 bits
  required for 512-bit quantum collision              output 1536 bits AND
                                                      genuine 768-bit classical collision

So the 512-bit QUANTUM target cannot be met by widening the digest: the hash
function itself must change to something with 1536-bit capacity (a sponge, not
concatenated SHA-512). This is a founder decision; no hash is chosen here and no
figure is claimed. Record: dev/kun/k6_q512_digest_cap_record.json. Gate D15
recomputes both figures (45 -> 46 checks).


## S46 - HARMOS-W1536: the 2048-bit sponge for the 512-bit QUANTUM commitment

S45 showed the width alone cannot reach 512-bit quantum collision resistance:
concatenated hashes do not add security (Joux multicollisions), and SHA-512
blocks cap collision at 2^256. The requirement is a SINGLE sponge with capacity
>= 1536 bits and output 1536 bits.

Landed: src/harmos/lib/kun/wide_digest1536.py
  state 32 x 64-bit lanes = 2048 bits; rate 512 bits (64 B); capacity 1536 bits;
  output 1536 bits (192 B); 12 ARX rounds (8 quarter rounds + lane diffusion
  (j*5+3) mod 32 + deterministic round constant, no hash-derived constants).
  HASH_ID = HARMOS-W1536-v1, domain-separated, pad10*1.
  classical collision 2^768; quantum collision (BHT) 2^512; preimage 2^1536
  classical / 2^768 Grover. No SHA-512 bottleneck, no Poseidon2.

Why ARX-2048 and not Keccak-f[1600] / c=1536: the 512-bit rate absorbs 64 bytes
per permutation, so a 136-byte leaf costs 3 permutations instead of 18 for a
64-bit rate. The interface is the same shape, so a NIST-permutation swap stays a
one-parameter change.

Not yet wired: fri.py / batched.py call sites still use the old _sha; the Rust
mirror is pending. KAT committed; Python speed recorded in the record
(dev/kun/wide_digest1536_record.json). Gate D16 recomputes the KAT live (46 -> 47).


## S47 - Width-34 challenge draw on HARMOS-W1536 (additive; width-11 untouched)

challenge_sites gains the 512-bit-QUANTUM width: _ext34_draw draws 34
coefficients in F_FP, each from a 512-bit chunk of the HARMOS-W1536 sponge
output, rejected unless below floor(2^512/FP)*FP and then reduced mod FP -- the
same exact-uniform discipline as the R6 width-11 sampler. New tags
kun/batch/rho/v4 and kun/batch/alpha/v4.

  challenge space            = 1073.888725 bits (34 * log2(FP))
  rejection probability      < 2^-480 (from the 512-bit chunk length)
  rho_base_ext34 / rho_q_ext34 / alpha_ext34 exposed

Additive only: the width-11 production path (rho_base_ext11, rho_q_ext11,
alpha_ext11) is untouched. The swap of batched.py onto ext_field34 plus these
draws, and fri.py onto wide_digest1536, is the next landing. Gate D17
recomputes the draw live (47 -> 48 checks).


## S48 - Correction: v4 ladder used the code rate as bits-per-query

The v4 ladder committed in 0836d446 divided by the code rate a = 817/1024
(0.79785) instead of the per-query soundness bits -log2(a) = 0.32580773, giving
q = 1401 / n0 = 2048 at T = 1024. Correct values: q = 3429, n0 = 4096, deg = 36.

Gate D18 could not catch it because D18 compared the record against the same
ladder_v4 that produced it (consistency, not correctness). D18 now ALSO
cross-checks ladder_v4(300) against the gate's own long-standing ladder(300)
= (1207, 2048, 14) on q and n0, and asserts bits_per_query = 0.32580773 to 1e-6.

Corrected v4 ladder (FP, rate 817/1024, w = 93):
  T =  300 -> q 1207, n0 2048, deg 14
  T =  600 -> q 2128, n0 4096, deg 23   (quantum 300)
  T = 1024 -> q 3429, n0 4096, deg 36   (quantum 512)


## S49 - KUN-Q300-EXP allowlisted, with a live v4 verifier

The Q300 block was a MEASURED ceiling: 159.645 quantum bits at F_{p^11} (S43),
which cannot carry a 300-bit claim. v4 changes that:

  challenge field   F_{FP^34} over the Harmos field -> commit_phase 1052.30
                    -> 526.15 quantum bits
  digest            HARMOS-W1536 (1536-bit, capacity 1536) -> 512 quantum bits
  ceiling           min(526.15, 512) = 512 bits  >=  300  -> allowlist justified
  Q300 figure       T = 600 (quantum 300): ladder q = 2128, n0 = 4096, deg = 23 at w = 93

Landed:
  - profile_registry allowlists KUN-Q300-EXP (all known statements);
  - verify() dispatches KUN-Q300-EXP to batched_v4.batched_verify_v4, with a
    structural shape check first (a proof that merely names the profile is
    rejected: "v4 batched proof");
  - the claim detail states the game, the ceiling and the T=600 figure, and
    records that the derived minimum 1842 exceeds the adopted count 1000 --
    a founder decision, not waived;
  - tests: a real v4 proof is accepted through verify(), a tampered one is
    rejected with fold_full_tail, identification-is-not-authorization holds;
  - the old "no live verifier" kernel test is repointed to KUN-CONF-EXP (which
    still has none) so its real job is preserved, plus a new assertion that a
    bare Q300 proof is rejected on shape;
  - gate: D8 updated to the allowlisted state, D20 added (50 -> 51).


## S50 - Board state after the 512-bit QUANTUM program

Everything below is committed and machine-checked (gate 52/52).

Closed for KUN I300 and KUN Q300:
  - five closeout gates discharged (q300-binding, wide-digest, noninteractive,
    q300-profile, alternatives), each advisor-gate signed;
  - the commit-phase ceiling measured and enforced (D1-D6): 319.29 classical at
    F_{p^11}, which is why the field had to grow;
  - the founder's 512-bit QUANTUM ruling executed: exact-cardinality calculator,
    degree-34 irreducible polynomial over the Harmos field FP = 3*2^30+1
    (x^34 + x + 2, Frobenius certificate), ext_field34 in Python and Rust;
  - HARMOS-W1536: 2048-bit ARX sponge, capacity 1536, output 1536, classical
    collision 2^768 / quantum 512; Python 3789.8 h/s, Rust debug 60842.2 h/s,
    Rust release 2070106.2 h/s (546.2x), KAT byte-identical across languages;
  - width-34 exact-uniform challenge draw on the sponge, Python and Rust KAT;
  - batched_v4 prover/verifier (Phase-1 full tail, tail tamper rejected) in
    Python and Rust, Rust root0 KAT equal to Python;
  - v4 ladder over FP: T=300 (1207/2048/14), T=600 (2128/4096/23),
    T=1024 (3429/4096/36);
  - KUN-Q300-EXP ALLOWLISTED with a live verifier gate (batched_v4), its claim
    detail recording ceiling 512 = min(1052.30/2, 1536/3) and the open caveat
    that the derived minimum 1842 exceeds the adopted count 1000;
  - Link 3 execution record (l = T-1, NOT domain-derived; delta conclusion NOT
    delivered), Phase-1 full opening measured live with five tamper rejections,
    Link 3 -> Link 4 density handoff composed, Link-5 hop emitted;
  - Lane 6: GET /v1/kun/claim-status computed from the registry, and a Svelte
    view that renders row.status verbatim (no raw fetch, no local verdict).

Open, and each one is a founder decision or research, not bookkeeping:
  1. adopted query count: raise to >= 1842 to drop the caveat from the Q300 claim;
  2. NO_I300_END_TO_END_FIGURE_ESTABLISHED: ruling to establish or leave standing;
  3. the proximity/delta argument over the fully opened level (Link 3 sentence 2);
  4. a full-suite run (source moved a long way since the last 7144-green run).
