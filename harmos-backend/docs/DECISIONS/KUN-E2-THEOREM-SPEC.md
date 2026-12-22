# KUN E2 — Haboeck FRI Theorem Specification (eprint 2022/1216, Dec 2024 rev)
_Canonical logic source: `docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md`._
_Source: `docs/refs/habock_fri_summary_2022_1216.pdf` (sha512 in the
locator register). Author: Ulrich Haboeck, Polygon Labs._
_Status: THEOREM SPECIFIED + MAPPED to the KUN challenge sequence;
residuals: page-image confirmation of Eq (7) constants (a prior-version
typo in Eq (7) was corrected per the source's own footnote — the current
revision's constants are taken as-is, page-image unconfirmed)._
_NO_I300_END_TO_END_FIGURE_ESTABLISHED stands. No ledger number changed._

## Theorem 1 — Correlated agreement (LEMMA 1, the batching side)
Verbatim (full version of [BCI+20], Theorems 6.1 and 6.2): Let RSk =
RSk[F, D] be the Reed-Solomon code over finite field F with defining set
D and rate rho = |D|/|D| (source notation). Given proximity parameter
theta in (0, 1 - rho) and words f_0, ..., f_{N-1} in F^D for which
  |{lambda in F : delta(f_0 + lambda*f_1 + ... + lambda^{N-1}*f_{N-1}, RSk) <= theta}| / |F| > eps,
with eps as in (1)/(2) below, then there exist polynomials p_0, ..., p_{N-1}
in RSk and a set A subseteq D of density |A|/|D| >= 1 - theta on which
f_0, ..., f_{N-1} jointly coincide with p_0, ..., p_{N-1}. In particular
the combination is <= theta-close for EVERY lambda in F.

Error parameter eps, two regimes:
1. Unique decoding, theta in (0, (1-rho)/2):  eps = (N-1) * |D| / |F|.   (1)
2. List decoding, theta in ((1-rho)/2, 1-rho), theta = 1 - rho*sqrt(1 + 1/(2m)), m >= 3:
   eps = (N-1) * (m+12) / (3 * rho^2 * sqrt(7)) * |D|^2 / |F|.           (2)
Linear varieties (f_0 + lambda_1*f_1 + ...): same with (N-1) replaced by 1
([BCI+20] Theorems 4.1 and 5.1).

Key structural fact recorded: in the list-decoding regime |D| occurs
QUADRATICALLY in eps — the field must be significantly larger for the same
soundness. Conjectured ([BGKS20], source Section 5.4): over PRIME fields
RS list-decodes more nicely, up to capacity 1-rho, with |D| occurring only
LINEARLY. KoalaBear is a prime field — the conjecture, if ever proven,
would strengthen KUN's batching term; until then the quadratic regime is
what is proven.

## Theorem 2 — Batched FRI soundness (LEMMA 2, the proximity theorem proper)
Verbatim (= [BCI+20] Theorem 8.3; IDENTICAL to ethSTARK v1.2 Theorem 3 —
cross-recorded with E1-BCI-BATCHED-FRI, same formula, different packaging):
Suppose q_i in F^D, i = 0..L-1, is a batch given by domain-evaluation
oracles. If an adversary passes batched FRI for RSk[F, D] with proximity
parameter theta = 1 - rho*sqrt(1 + 1/(2m)), m >= 3, with probability larger
than
  eps = (L - 1/2) * sum over the commit structure:
        (m+21)/2 * |D0|^2 * (2m+1) * (|D0|+1) * prod_{i=1}^r a_i / |F|
        + (m+21)/2 * |D0|^2 * (2m+1) * (|D0|+1) * prod a_i / (rho * sqrt(|F|))
        + (m+21)/2 * |D0|^2 * (2m+1) * (|D0|+1) * prod a_i / (3 * rho^{3/2})
        + (1 - theta)^s                                                       (7)
then the q_i have correlated agreement with RSk[F, D] on a set of density
at least alpha > sqrt(1 + 1/(2m) * rho)  [source: alpha > 1 + 1/(2m) * rho
in the sqrt-normalized convention].

Split (source's own): eps_C = the first terms (commit phase — correlated-
agreement systematic error collected over batching + reduction rounds);
eps_Q = (1 - theta)^s (query phase — probability s independent samples miss
the non-nice set). Remark 3: linear batching of two functions (L=2) gives
the L - 1/2 term = 3/2; affine batching replaces L - 1/2 by 3/2.

## Protocol mapping to KUN (the graduation-rule obligations)
1. DOMAIN FAMILY: Haboeck's FRI is "a low degree test for functions on an
   FFT domain, i.e. a smooth multiplicative subgroup D of a finite field F."
   KUN's CosetDomain is exactly this shape (multiplicative coset,
   power-of-two). KoalaBear v2(p-1) = 24 caps radix-two domains at 2^24;
   N = 2^20 is at the cap (Amendment 2 domain accounting). QUALIFIES.
2. FOLD MAP: Haboeck Eq (3): p_{i-1}(X) = F_0(X^{a_i}) + X*F_1(X^{a_i}) +
   ... + X^{a_i - 1}*F_{a_i-1}(X^{a_i}), combined with challenge lambda_i.
   KUN's fold chain uses the fiber-equation fold (the C1 stop recorded that
   the raw fold is NOT the RS folding identity). The K6 candidate's fold
   map differs from Haboeck's Eq (3) decomposition — the mapping must
   specify the KUN fiber equation's exact relation to the a_i-decomposition
   before any figure cites Theorem 2. OPEN RESIDUAL (the C1 stop).
3. STOPPING RULE: Haboeck reveals p_r in full length at the last round
   (terminal polynomial). KUN uses a terminal-constant rule. Different
   terminal conditions — recorded, must be reconciled in the fold-map
   residual above.
4. QUERY SAMPLING: Haboeck samples x0 uniform from D0 and projects down
   (x_i = pi_i(x_{i-1})); distributionally equivalent to BCI+20's reverse
   sampling. KUN's query sampling draws idx0 per query from the FS
   transcript — equivalent distribution under the FS oracle model, recorded.
5. CHALLENGE SEQUENCE MAP: Haboeck lambda_i <-$ F per fold round; KUN
   derives fold challenges via FS from SHA-512 domain-separated draws
   (challenge_sites.py). Post-R1: rho/rho_q in F_{p^4} (~123.95 bits),
   alpha in F_{p^4}, fold challenges per the B2 site. The FS-oracle model
   substitutes for Haboeck's uniform-sampling assumption; the substitution
   is the standard FS heuristic, recorded as the security-game boundary.

## Parameter-settlement method (Section 3.5, verbatim method)
For target 2^-lambda: (1) choose max Johnson proximity m >= 3 with
eps_C <= (1/2)*2^-lambda; (2) with that m, choose s with
eps_Q = rho^s * sqrt(1 + 1/(2m))^s <= (1/2)*2^-lambda.
Source examples (base field 2^64, |D0| = 2^12 * rho^-1, L=300 algebraic
batching): 66 bits at rho=2^-5 (m=3, s=29, eps_C ~ 2^-67.21, eps_Q ~
2^-68.33); 112 bits at rho=2^-6 (degree-3 ext, m=1427, s=23); 128-bit
table present. NO 300-bit example in the source — the KUN I300 ledger
extends the same method to the 300-bit target; the method transfers, the
constants must be re-derived at KUN parameters (the budget calculator's
job, not this doc's).

## Scope boundary (interactive / noninteractive / quantum)
- Theorem 1 and Theorem 2 are INTERACTIVE oracle-proof statements. The
  FS-compiled (noninteractive) KUN verifier inherits their bounds only
  under the FS heuristic in the random-oracle model — the standard
  substitution, recorded, not a theorem of the source.
- QUANTUM: nothing here establishes quantum noninteractive forgery
  resistance. Interactive FRI arithmetic never does (founder ruling,
  verbatim). Generic search gives ~2^(s/2) on the query term.
- The eps_C formula constants carry a page-image residual: the source's
  own footnote records a typo correction in Eq (7) from a previous
  version. Current-revision constants taken as-is; page-image
  confirmation open.

## Cross-record consistency
Haboeck Theorem 2 == ethSTARK v1.2 Theorem 3 == [BCI+20] Theorem 8.3.
The E1-BCI-BATCHED-FRI mapping (KUN-E1-THEOREM-MAPPING.md) and this spec
cite the same formula. The V-C calibration rows (alpha_0 = 0.0625153 at
rho=1/16, m=2047; 3.9996 bits/query) are the KUN-parameter instantiation
of Eq (7)'s query term and were reproduced first-hand.

## Residuals (open)
1. Fold-map residual: KUN fiber equation vs Haboeck Eq (3) a_i-decomposition
   (the C1 stop) — must be specified before any figure cites Theorem 2.
2. Terminal-condition reconciliation: KUN terminal-constant vs Haboeck
   terminal-polynomial reveal.
3. Eq (7) constants page-image confirmation (prior-version typo footnote).
4. Prime-field linear-|D| conjecture: unproven; quadratic regime is what
   is proven for KUN.

<!-- KUN-E2-FOLDMAP-RECONCILIATION-BEGIN -->
## Fold-map reconciliation (C1 stop discharged, 2026-12-20)

Code evidence: src/harmos/lib/kun/fri.py (_fold, prove, verify, domain).

### The fold IS the RS folding identity for a_i = 2

KUN fold: _fold(v1, v2, x, alpha) = (v1+v2)/2 + alpha*(v1-v2)/(2x).

Domain: domain(n) = <omega_n>, omega_n = g^((p-1)/n), the smooth
multiplicative subgroup of order n. Pairing index j with j + n/2:
dom[j + n/2] = omega^j * omega^(n/2) = -dom[j], since omega^(n/2)
is the unique order-2 element of the subgroup (= -1 in odd
characteristic). So each fold pair is exactly the fiber {x, -x}
over y = x^2.

Haboeck Eq (3) with a_i = 2: p(X) = F0(X^2) + X*F1(X^2), fold
F'(Y) = F0(Y) + lambda*F1(Y). On the fiber over y:
  f(x)  = F0(y) + x*F1(y)
  f(-x) = F0(y) - x*F1(y)
Solving: F0(y) = (f(x)+f(-x))/2, F1(y) = (f(x)-f(-x))/(2x).
Therefore F'(y) = (f(x)+f(-x))/2 + lambda*(f(x)-f(-x))/(2x),
which is verbatim KUN's _fold with lambda = alpha.

Domain chain: omega_{i+1} = g^((p-1)/(n/2)) = omega_i^2, so
D_{i+1} = <omega_i^2> = {x^2 : x in D_i} = pi(D_i) exactly.
Reduction map pi: x -> x^2 matches Haboeck; ker(pi) = {+1,-1}
= <tau> with tau = -1, matching the source's elaboration.

Orientation: a query at idx >= half lands on -x; the code's swap
restores (f(x), f(-x)) order so the difference term keeps its
sign. The fold value is the same element of D_{i+1} either way.

Challenge: KUN alpha = fs_alpha(i, root_i) (FS/SHA-512); Haboeck
lambda <-$ F uniform. Equivalent distribution under the FS oracle
model (already recorded, E2 spec item 5).

### Terminal condition: full reveal, not terminal-constant

The fold loop stops at len(cur) == 2. The final layer is 2
evaluations on the order-2 domain, which uniquely interpolate the
degree <= 1 terminal polynomial; the verifier checks each query's
fold prediction against final_values[idx % 2]. This is Haboeck's
terminal-polynomial reveal (p_r revealed in full), NOT a terminal
constant. The earlier "terminal-constant rule" record in this spec
is corrected here: it does not match the code.

### Caveats (honest residuals)

1. This reconciles the RAW FRI layer (fri.py). If the C1 stop
   referred to the K6 recursion-layer fold (recursion.py
   verify_inner), that fold needs the same treatment separately;
   not checked in this reconciliation.
2. Field flag: fri.py header states p = 3*2^30 + 1 (2-adicity 30,
   generator 5) — the Harmos field, NOT KoalaBear (2^31 - 2^24 + 1,
   2-adicity 24). The fold identity is field-agnostic so the
   reconciliation holds either way, but the E1 mapping's "KoalaBear
   FriConfig" claim needs a consistency check. Flagged for advisor.
<!-- KUN-E2-FOLDMAP-RECONCILIATION-END -->

<!-- KUN-E2-RECURSION-LAYER-RECONCILIATION-BEGIN -->
## Recursion-layer reconciliation (C1 stop fully discharged, 2026-12-20)

Code evidence: src/harmos/lib/kun/batched_r1cs.py build_cs (line 142),
src/harmos/lib/kun/recursion.py targets_of / prove_inner / verify_inner.

### The recursion layer is the batching layer, not a second fiber fold

The K6-B1 recursion certificate (recursion.py) does NOT re-encode the
fiber fold. The fiber fold identity lives once, in the raw FRI layer
(fri.py, reconciled above). The recursion layer's R1CS (build_cs)
constrains the BATCHING ACCUMULATION over the committed fold chain:

- rhopow chain: rho_q^t for t in [0,T), F_{p^4} schoolbook ext-mul
  with x^4 = x + 5 degree reduction (EXT_C coefficients), base_rp
  region, 16 aux per step in base_raux.
- apow chain: alpha_k^j for j in [0,f), same ext-mul structure,
  base_ap region.
- cb = combined_of(qp, rho_q, T, f): the rho-power-weighted
  combination of the query's fold-chain values.
- nv = targets_of: per-query fold targets — selected values from
  qp.levels[k] at index i //= f per round, terminal target = qp.qfinal
  (the query's own committed terminal value).

This is exactly the Haboeck Theorem 2 / BCI+20 Thm 8.3 batched-FRI
structure: per-query challenge binding (rho_q bound hard to the
query's own chain root + idx0, K6-B1) times the batching accumulation
(Eq 7's per-query term). The C1 stop's "KUN fiber equation vs Haboeck
Eq (3)" mismatch was a category confusion: the fiber equation (raw
layer) and the batching equation (recursion layer) are different
theorems for different layers. Both are now mapped:

- Raw layer fold = Haboeck Eq (3) a_i=2 identity (d83306c).
- Recursion layer = Haboeck Thm 2 / BCI+20 Thm 8.3 batched structure,
  rho_q per-query binding, Eq (7) accumulation.

### Two-layer field split (recorded, evidence-based)

- fri.py (raw FRI commitment layer): p = 3*2^30 + 1 = 3221225473
  (Harmos field, 2-adicity 30), generator 5.
- batched.py (batching/recursion layer): P = 2130706433 (KoalaBear,
  2-adicity 24).
The E1 mapping's KoalaBear citation is correct for the batching layer
where R1's F_{p^4} rho lives. The fold identity is field-agnostic, so
the d83306c reconciliation holds for both fields. The E1 mapping
should state the two-layer split explicitly to prevent re-litigation.

### Residual status after this reconciliation

E2 residuals: 4 -> 1. Remaining: Eq (7) constants page-image
confirmation (advisor's paper copy). Fold-map (raw + recursion),
terminal condition, and challenge-sequence map are all discharged.
<!-- KUN-E2-RECURSION-LAYER-RECONCILIATION-END -->

<!-- E2-EQ7-CORRECTION-BEGIN -->
## Eq (7) constants - CORRECTION from the primary source (E2 residual 1 discharged)

The transcription above reads `(m+21)/2` and lists three separate terms. Reading
the sources in-repo shows that is a glyph error: **`m + 1/2` carries a superscript
`7`**, and the commit-phase term has a common prefactor and TWO field terms.

Three sources, all in docs/refs (sha256s in dev/kun/kun_e2_eq7_sourcing.json):

* BCI+20 (2020-654.pdf), Theorem 8.3:
  numerator `(m + 1/2)^7 . |D(0)|^2 (2m+1)(|D(0)|+1) . prod l(i)` over `2 rho^{3/2} |F|`,
  plus a second field term, plus `alpha^s` with `alpha = rho*sqrt(1 + 1/(2m))`.
* ethSTARK v1.2, Theorem 3 / Eq. (10): same `(m + 1/2)^7` numerator, same two
  field terms, plus `(rho*sqrt(1 + 1/(2m)))^s`.
* Haboeck Theorem 2 / Eq. (7): `(L - 1/2) . (m + 1/2)^7/(3 rho^{3/2}) .
  [ |D0|^2 (2m+1)(|D0|+1) prod a_i . (1/|F| + 1/(rho sqrt|F|)) ] + (1 - theta)^s`.
  Its own footnote thanks Paul Gafni for a prior-version typo in Eq (7) - this is
  the corrected revision.

Why it matters: the **^7 exponent** is what makes eps_C large (BCI+20's own
example uses (2^11)^7). A transcription without it understates the commit-phase
term by seven powers of the proximity parameter's m.

No figure is recomputed here. The budget calculator's `bci20_commit_error` is a
separate engineering form (its t1/t2 already carry a power=7) and is flagged for a
consistency review, not changed in this record.
<!-- E2-EQ7-CORRECTION-END -->
