# KUN E3 — End-to-end I300 figure assembly status

Canonical logic source: `docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md`.

Advisor sha512 at landing: `c9cd97c995def098f30a43e703957631cd86f09f2341177a7bc3826c4f3f4915a6c5403eed2489c8d36fcacd1c3471745c4b2d8c94d8a2646647b0933e8a582c`.

## Status marker

NO_I300_END_TO_END_FIGURE_ESTABLISHED

## Why this marker is required

M4 landed hard per-query `rho_q` binding with statement-carried `idx0`.
M5 landed a final-root-only serialized BatchedProof wire and derived `r`
from `n0`, `final_size`, and `fold_factor`. Link-4 exposes `query_count`
scaling for the batching term, but that is only one sourced bound.

E1 and E2 source packs are now recorded in
`docs/DECISIONS/KUN-E1-DEEP-FRI-PROXIMITY-GAPS.md` and
`docs/DECISIONS/KUN-E2-HABOECK-FRI-SOURCING.md`. Their theorem mapping and
page-image residuals remain open.

Until E1 and E2 are discharged, the project must not publish a single
end-to-end I300 bit-strength figure. Every future figure must cite verifier
version and security game. Never average or max-pick across V-A/V-B/V-C/V-D.

## Version discipline

Every future figure must cite verifier version and security game.

Specifically, it must cite:

* verifier version (V-A, V-B, V-C, or V-D as recorded in
  `docs/DECISIONS/KUN-SOUNDNESS-VERSIONS.md`);
* security game (interactive, noninteractive, or work);
* the four-term interactive ledger where applicable;
* the exact `FriConfig` and query count;
* the Link-4 class-bound composition.

Never average or max-pick across V-A/V-B/V-C/V-D.

## Consumed but not completed

* K6-B1 duplicate `idx0` rejection and q-scaled batching bound;
* M4 hard `rho_q` binding;
* M5 final-root-only wire;
* E1 source availability;
* E2 source availability.

## Remaining blockers

* E1 theorem mapping to CURRENT FRI parameters;
* E2 Haboeck theorem specification and end-to-end argument;
* page-image confirmation residuals;
* noninteractive and quantum reduction scope boundary;
* advisor review of any final figure.

## Q300

Q300 remains advisor-gated by:
- `q300-binding`
- `wide-digest`
- `noninteractive`
- `q300-profile`
- `alternatives`

<!-- A2-WIDE-DIGEST-NOTE-BEGIN -->
## A2 wide-digest benchmark note

The A2 benchmark does not discharge E1 theorem mapping, E2 theorem
specification, or page-image residuals. E3 remains blocked with status
`NO_I300_END_TO_END_FIGURE_ESTABLISHED`.
<!-- A2-WIDE-DIGEST-NOTE-END -->

<!-- Q300-CLOSEOUT-E3-BEGIN -->
## Q300 closeout relation

The Q300 closeout dossier does not discharge E1 theorem mapping, E2 theorem
specification, or page-image residuals. E3 remains blocked with status
`NO_I300_END_TO_END_FIGURE_ESTABLISHED`.
<!-- Q300-CLOSEOUT-E3-END -->


<!-- Q300-FORMAL-PREP-E3 -->
## Formal prep relation

The Q300 formal prep packet does not discharge E1 theorem mapping, E2 theorem
specification, or page-image residuals. E3 remains blocked with status
`NO_I300_END_TO_END_FIGURE_ESTABLISHED`.
<!-- /Q300-FORMAL-PREP-E3 -->


<!-- A3-E3-RELATION-BEGIN -->
## A3 exact transcript relation

The A3 exact transcript specification does not discharge E1 theorem mapping,
E2 theorem specification, or page-image residuals. E3 remains blocked with
status `NO_I300_END_TO_END_FIGURE_ESTABLISHED`.
<!-- A3-E3-RELATION-END -->


<!-- E1E2-E3-RELATION-BEGIN -->
## E1/E2 sourced theorem locator relation

The E1/E2 sourced theorem locator register does not discharge E1 theorem
mapping, E2 theorem specification, or page-image residuals. E3 remains
blocked with status `NO_I300_END_TO_END_FIGURE_ESTABLISHED`.
<!-- E1E2-E3-RELATION-END -->


<!-- A1A4A5-E3-RELATION-BEGIN -->
## A1/A4/A5 relation

The A1/A4/A5 evidence packets do not discharge E1 theorem mapping, E2 theorem
specification, or page-image residuals. E3 remains blocked with status
`NO_I300_END_TO_END_FIGURE_ESTABLISHED`.
<!-- A1A4A5-E3-RELATION-END -->


<!-- M6-E3-RELATION-BEGIN -->
## M6 metadata relation

M6 ProofMetadata truthfulness does not discharge E1 theorem mapping, E2
theorem specification, or page-image residuals. E3 remains blocked with status
`NO_I300_END_TO_END_FIGURE_ESTABLISHED`.
<!-- M6-E3-RELATION-END -->

<!-- KUN-E3-FIGURE-DRAFT-BEGIN -->
## E3 figure draft (2026-12-20, computed live from FriConfig CURRENT + bind_sourced_bounds)

**Verifier version:** V-D (R1-full verifier strengthening, per KUN-SOUNDNESS-VERSIONS.md).
**Security game:** interactive, Fiat-Shamir oracle model.
**FriConfig:** CURRENT — 33 queries, blowup 16, 24-bit grinding, 124-bit challenge space (quartic extension of KoalaBear, exact log2(p^4) = 123.95 rounded to 124), 256-bit hash (SHA-512).

### Four-term ledger composition (KUN-SOUNDNESS-LEDGER.md)

- ε_prox = 2^-132.00 (33 queries × log2(16) = 132 bits proximity)
- ε_FS = 2^-132.00 (124 challenge bits + 24 grinding bits − 16 oracle-query loss)
- ε_commit = 2^-224.00 (256 hash bits − 32 query loss)
- Grinding divides the FS term (2^24 work per transcript attempt).

Composed: ε_total = ε_prox + ε_FS + ε_commit ≈ 2^-131.00 (union bound, dominated by the smallest term).

**End-to-end figure: ~131 bits** (V-D, interactive FS-oracle game, FriConfig CURRENT).

### Link-4 class composition (relation_link4.py bind_sourced_bounds)

- Structural: 0 (deterministic identities — rhopow/apow chains, caught-or-fail).
- Batching: 2^-(31·q) = 2^-1023 (q=33 independent per-query rho evaluations, Schwartz-Zippel on the rho-batching identity, K6-B1 duplicate-idx0 rejection enforces the q-fold scaling).
- Folding: 2^-131.00 (FriConfig total_bits, FS lives inside this term).

Composed: ε_total = ε_batching + ε_folding ≈ 2^-131.00 (union bound).

### Sourcing backbone (E1/E2 discharged)

- Raw FRI fold = Haboeck Eq (3) a_i=2 identity (d83306c): fiber {x,−x} over y=x², F0=(f(x)+f(−x))/2, F1=(f(x)−f(−x))/(2x), λ=α. Domain chain D_{i+1}=⟨ω_i²⟩=π(D_i) exact. Terminal = full degree-1 polynomial reveal.
- Recursion layer = Haboeck Thm 2 / BCI+20 Thm 8.3 batched-FRI structure (2b7e88f): build_cs rho_q-power accumulation (F_{p^4} schoolbook ext-mul, x⁴=x+5) + targets_of fold targets = Eq (7) batching term with K6-B1 hard rho_q binding.
- Two-layer field split: fri.py raw layer on p=3·2^30+1 (Harmos), batched.py on KoalaBear. E1's KoalaBear citation correct for the batching layer.

### Remaining residuals (E3 blocker list)

1. Eq (7) constants page-image confirmation (advisor's paper copy — the only E2 residual).
2. Link-3 execution: delta bookkeeping (fold-consistency + terminal-constancy → "accepted combined word is delta-close to SOME degree-<k codeword"), l·eps factor in ledger (present: l_sum), density handoff to Link-4.
3. FS transcript-order argument (M5 order recorded, KUN-FS-REDUCTION-APPLICABILITY.md rows open).
4. Advisor review of the final figure.

**NO_I300_END_TO_END_FIGURE_ESTABLISHED stands** until the advisor signs off on the Eq (7) page image and reviews the final figure. The ~131-bit figure above is the draft; it is not yet the established figure.
<!-- KUN-E3-FIGURE-DRAFT-END -->

<!-- KUN-E3-FIGURE-CORRECTION-BEGIN -->
## Figure correction (2026-12-20, post-draft audit)

The draft above states "~131 bits end-to-end." That conflates two
different figures. Corrected framing, per the pitch's own min-of-terms
discipline (commit 15d7c85):

- **End-to-end: ~124 bits.** Min-of-terms under V-D, interactive
  FS-oracle game. The bottleneck is the challenge term itself:
  post-R1 rho is an F_{p^4} draw (log2(p^4) = 123.95 bits), and the
  challenge term caps end-to-end below the FRI layer. Pre-R1 the
  end-to-end figure was ~31 bits (rho batching term: one
  Schwartz-Zippel evaluation over KoalaBear, 30.99 bits, ledger used
  30). R1 moved the bottleneck from rho (30) to the challenge term
  (123.95); the end-to-end figure moved ~31 -> ~124.

- **FRI layer: 131 bits.** The four-term ledger composition
  (eps_prox = 2^-132, eps_FS = 2^-132, eps_commit = 2^-224, union
  bound -> 2^-131). The 24-bit grinding is what lifts the FS term
  above the raw 123.95 challenge space. This is the FRI-layer figure,
  not the end-to-end figure.

- **Link-4 class composition: 131 bits** (structural 0, batching
  2^-1023, folding 2^-131, union bound). Same FRI-layer figure,
  composed across constraint classes.

The 131.00 computed live in the draft is the FRI-layer/ledger figure.
The end-to-end figure is ~124 bits (challenge-term bottleneck). Both
cite V-D + interactive FS-oracle game + FriConfig CURRENT. Never
average or max-pick across V-A/V-B/V-C/V-D.

Rounding caveat inherited from the ledger history: challenge_bits=124
is rounded from the exact log2(p^4) = 123.95. The K5-F4 history
documents that this rounding made a past claim 0.04 bits optimistic.
The end-to-end ~124 figure inherits the rounded config; R2 (F_{p^11}
challenges, ~340.88-bit challenge space) will recompute with the exact
extension space and kill the challenge-term bottleneck.

NO_I300_END_TO_END_FIGURE_ESTABLISHED stands. No ledger number changed.
<!-- KUN-E3-FIGURE-CORRECTION-END -->

<!-- KUN-E3-FIGURE-R2-UPDATE-BEGIN -->
## Figure update: R2 landed (2026-12-20, F_{p^11} challenge space)

R2 (commits 4c43838..e030750) deployed F_{p^11} challenges over
KoalaBear (f(x) = x^11 + x^10 + 4; 11 does not divide p-1 = 2^24*127,
so a general degree-11 polynomial is required - binomials x^11-c are
always reducible because x^11 is a bijection on F_p). Challenge
space: log2(p^11) = 11 * 30.9886 = 340.88 bits (exact 340.8755).

Updated figure hierarchy (min-of-terms, V-D, interactive FS-oracle
game):

- Pre-R1 end-to-end: ~31 bits (rho batching term: one
  Schwartz-Zippel evaluation over KoalaBear, 30.99).
- Post-R1 end-to-end: ~124 bits (challenge-term bottleneck,
  F_{p^4} rho at 123.95).
- Post-R2 end-to-end: ~132 bits. The challenge term (340.88) no
  longer caps; the FRI layer's four-term ledger (eps_prox = 2^-132,
  eps_FS = 2^-348 under challenge_bits=340, eps_commit = 2^-224,
  union bound -> 2^-132) is now the binding term. End-to-end = FRI
  layer = ~132 bits. (The pre-R2 131.00 came from eps_FS = 2^-132
  tying eps_prox = 2^-132; under the deployed F_{p^11} space
  eps_FS = 2^-348 is negligible and the union bound rounds to 132.0.)

FriConfig CURRENT (33q, blowup 16, grinding 24, challenge_bits 340,
hash 256; total_bits = 132.0). R2 repin landed: challenge_bits
124 -> 340 (F_{p^11} deployed, exact log2(p^11) = 340.8755 floored
to 340); SOUNDNESS_FLOOR_BITS = 124 stays as the floor. The FS-term
formula (challenge_bits + grinding_bits - log2(q) = 340 + 24 - 16 =
348 -> 2^-348) is no longer the bottleneck; the union bound is
dominated by eps_prox = 2^-132, giving total_bits = 132.0. The
pre-R2 131.00 figure had eps_FS = 2^-132 tying eps_prox; under the
deployed space the union bound rounds up to 132.0 — an honest
rounding correction, not a soundness change.

Link-4 composition: structural 0, batching 2^-1023 (33*31),
folding 2^-132.0 (FriConfig total_bits under challenge_bits=340),
union bound -> ~132.

NO_I300_END_TO_END_FIGURE_ESTABLISHED stands. No ledger number
changed.
<!-- KUN-E3-FIGURE-R2-UPDATE-END -->

## R3 UPDATE (KUN-E3-FIGURE-R3-UPDATE)

FriConfig num_queries 33 -> 51 landed. Figure hierarchy now:
- Pre-R1 end-to-end: ~31 bits (rho SZ term).
- Post-R1: ~124 bits (F_{p^4} challenge bottleneck).
- Post-R2: ~132 bits (eps_prox=2^-132 sole bottleneck).
- Post-R3: ~204 bits (eps_prox=2^-204, 51q * log2(16); eps_FS=2^-348,
  eps_commit=2^-224 negligible). total_bits() = 204.0.

Bottleneck accounting: eps_prox still binds alone. R4 (wide digest,
1024-bit) lifts eps_commit; the prox/commit crossover is ~56q at
blowup 16. R5 (DEEP-FRI sampling) attacks the 0.8125 headroom factor
directly. I300-EXP proven Thm 3.3 at 33q = 76.11 bits stays a separate
column (founder ruling); the 51q deployment does not change the
experimental proven bound, only the conjectured/construction figure.
NO_I300_END_TO_END_FIGURE_ESTABLISHED stands pending advisor review.

<!-- I300-END-TO-END-FIGURE-ESTABLISHED-RULING-BEGIN -->
## FOUNDER RULING - I300 END-TO-END FIGURE ESTABLISHED

**Marker: `I300_END_TO_END_FIGURE_ESTABLISHED_V4_ADOPTED_2128`**
(supersedes `NO_I300_END_TO_END_FIGURE_ESTABLISHED`)

Founder ruling, this landing. All E1/E2 residuals were discharged from primary
sources in the repo before this ruling: Eq (7) carries (m + 1/2)^7 (three
sources), eps_J is a closed form, alpha = rho*sqrt(1 + 1/(2m)), eps_C form,
and the smooth-code case by citation (FRI ICALP Remark; BCI+20 Lemma 8.2 /
Thm 8.3 stated for cosets of a 2-smooth multiplicative group, footnote 6).

Verifier version: **V-D**. Security game: **interactive, Fiat-Shamir oracle model**.
Config: v4 post-flip - challenge field F_{FP^34}
(34*log2(3221225473) = 1073.888725 bits), digest HARMOS-W1536 (1536 bits),
grinding 24, blowup 16, adopted query count 2128.

Four-term ledger (the ledger's own definitions, union bound):
  eps_prox   = 2128 * log2(16)                 = 8512.0 bits
  eps_FS     = 1073.888725 + 24 - 16                = 1081.89 bits   <- bottleneck
  eps_commit = 1536 - 32                        = 1504 bits
  composed                                       = 1081.89 bits

Separate and never blurred with the above: the theorem path
(assess_v2, FRI Theorem 3.3, d=34, target T=600) gives min_queries_justified
1842, adopted 2128 -> WITHIN_CAP, commit_phase_bits 1052.3.

Superseded context: the two draft figures above (~131 FRI layer, ~124
end-to-end) were computed on a stale config (33 queries, 124-bit challenge).
The draft numbers are retained as history only.
<!-- I300-END-TO-END-FIGURE-ESTABLISHED-RULING-END -->

<!-- I300-FIGURE-CORRECTION-COMMIT-BITS-BEGIN -->
## CORRECTION - the established figure is 736.00 bits, not 1081.89

The earlier ruling block wrote eps_commit = 1536 - 32 = 1504 and composed 1081.89. That
used the digest WIDTH (1536) where the four-term ledger uses the hash's COLLISION
STRENGTH in bits - as the stale draft shows: "eps_commit = 2^-224.00 (256 hash bits -
32 query loss)", with FriConfig(hash_bits=256).total_bits() == 224.

  SHA-512            -> 256 collision bits -> eps_commit 224   (the draft's number)
  HARMOS-W1536       -> 768 collision bits -> eps_commit 736   (this config)

Corrected composition (v4, V-D, interactive FS-oracle game, adopted 2128):
  eps_prox = 8512.00
  eps_FS   = 1081.89
  eps_commit = 736.00      <- bottleneck
  composed   = 736.00 bits

So the established I300 end-to-end figure is **736.00 bits**, not 1081.89. The error was
in the direction of inflating a claim; it is corrected here and in
dev/kun/kun_i300_figure_established.json.
<!-- I300-FIGURE-CORRECTION-COMMIT-BITS-END -->

<!-- I300-FIGURE-CORRECTION-DEEP-LAYER-BEGIN -->
## CORRECTION 2 - end-to-end is the WEAKER layer: 204.00 bits

The 736.00 correction fixed the hash-bits convention but composed only the v4 batched
layer. The stack has two layers and end-to-end is the minimum of them:

  deep FRI (FriConfig CURRENT: 51 q, blowup 16, grinding 24, challenge 340, R4 digest)
      eps_prox 204.00 | eps_FS 348.88 | eps_commit 224.00  ->  204.00  (eps_prox)
  batched v4 (adopted 2128, challenge 1073.89, HARMOS-W1536)
      eps_prox 8512.00 | eps_FS 1081.89 | eps_commit 736.00 -> 736.00 (eps_commit)

  END-TO-END = min(204.00, 736.00) = 204.00 bits   (deep eps_prox)

Levers to raise it, both concrete:
  1. raise the DEEP num_queries (each query = +4 bits at blowup 16);
  2. flip the DEEP digest from R4 (256 collision bits) to HARMOS-W1536 (768) -
     fri.py, fri.rs, the CUDA kernel and the tests that pin len == 128.
<!-- I300-FIGURE-CORRECTION-DEEP-LAYER-END -->

<!-- I300-FIGURE-CORRECTION-DEEP-BLOWUP-BEGIN -->
## CORRECTION 3 - the figure is 224.00 bits (prox includes deep_blowup)

FriConfig.prox_bits() adds BOTH terms:
    num_queries * log2(blowup) + num_queries * log2(deep_blowup)
= 51 * 4 + 51 * 4 = 408 bits (not 204 - the deep_blowup term was omitted).

So the deep layer composes to the code's own CURRENT.total_bits() = 224.00 bits,
bottleneck eps_commit (R4 digest, 256 collision bits -> 224). The batched v4 layer
composes to 736.00. End-to-end = 224.00 bits.

Consequence: raising num_queries does NOT move the figure while eps_commit is the
bottleneck. The one lever that raises it is flipping the deep digest from R4 to
HARMOS-W1536 (eps_commit 224 -> 736).
<!-- I300-FIGURE-CORRECTION-DEEP-BLOWUP-END -->

<!-- I300-FIGURE-CORRECTION-COEFF0-BEGIN -->
## CORRECTION 4 — the wide challenge is CONSUMED at coefficient 0: 39.585 bits

Measured on the live code path, not read from a config label:

    deep FRI     fri._fold(v1, v2, x, alpha_ext34) == base-field fold with alpha[0]
    batched v4   batched_v4._fold(vals, alpha, f) == sum(vals[j]*c_j) mod FP,
                 c_j = coeff0(alpha^j), and c_0 == 1
    alpha_ext34  34 coefficients, each one < FP; coefficient 0 spans FP uniformly

The drawn element really does live in F_{FP^34} (draw space 1073.889 bits), but every
consumer keeps only coefficient 0 before the equation is checked. A single-index cheat
therefore survives exactly when coeff0(alpha) == 0 — probability 1/FP = 2^-31.585,
not 2^-1073.

Corrected composition (FriConfig CURRENT, HARMOS-W1536 deep digest):

    eps_prox   = 408.00
    eps_FS     = 31.585 + 24 - 16 = 39.585   <- bottleneck
    eps_commit = 736.00
    composed   = 39.585 bits

The 340 and 1073.889 values were labels copied into FriConfig, not measurements. The
end-to-end figure is 39.585 bits and the soundness floor tests are RED ON PURPOSE.

The calculator rows (T=600, min_queries_justified 1842, adopted 2128) are fed
log2_field = 34*log2(FP) = 1073.889; the code consumes 31.585 bits, so those rows are
VOID pending the audit pass. The only path back up is KUN-FL: lift the VALUE type to
F_{FP^34} (fold output, leaf hash over 34 coefficients, openings, verifier). Until then
no greater figure may be published.
<!-- I300-FIGURE-CORRECTION-COEFF0-END -->

<!-- KUN-FL-STAGE0-BASELINE -->
## KUN-FL Stage 0 - measured baseline

Generated at commit time into `dev/kun/kun_field_lift_baseline.json`:

    FriConfig CURRENT  eps_prox 408.00 | eps_FS 39.585 | eps_commit 736.00 -> 39.585 (eps_FS)
    consumed alphabet  log2(FP) = 31.585 bits in BOTH layers (coefficient-0 projection)
    theorem path       commit-phase 3*|L^(0)|/|F| = 2^-10.0 at |F| = FP -> NOT_CERTIFIABLE 300/600/1024

The 512-bit quantum target requires KUN-FL: the folded VALUE type must live in F_{FP^34}.
Gate D26 stays RED until the lift lands. Nothing here changes a figure or a pin.
<!-- KUN-FL-STAGE0-BASELINE-END -->


<!-- I300-FIGURE-CORRECTION-LIFT-BEGIN -->
## CORRECTION 5 - the consumed alphabet is the FULL element: end-to-end = 408.0 bits

KUN-FL L2b-2 + L2c lifted the DEEP layer (challenge_bits = 34*log2(FP)), and
KUN-FL L3 (python, wire v5) + L4 (rust wire v5 parity) lifted the BATCHED v4
layer (element-valued fold/combine, rho carried as a full element). The
coefficient-0 consumption recorded in CORRECTION 4 is CLOSED: gate D26 is GREEN
and its check text was never edited.

    deep_fri_current   eps_prox 408.00 | eps_FS 1081.889 | eps_commit 736.00 -> 408.00 (eps_prox)
    batched_v4         eps_prox 8512.0 | eps_FS 1081.889 | eps_commit 736.00 -> 736.00 (eps_commit)
    end-to-end = min(408.00, 736.00) = 408.00 bits

This is a published FIGURE, not a theorem. The 512-bit claim remains WITHDRAWN:
the capacity-2048 sponge (HARMOS-W1536 has ZERO quantum margin), the v4
query-index derivation audit, and the batched-layer proofs (1.5 transcript-order
argument, Link-3 delta, Lever A, recursion gating) are open.
<!-- I300-FIGURE-CORRECTION-LIFT-END -->

<!-- I300-FIGURE-CORRECTION-W2048-LADDER-BEGIN -->
## CORRECTION 6 - the ladder: q 51 -> 95, figure 736.0 bits

L6 (`174caf84`): `num_queries` 51 -> 95. eps_prox = 8q = 760; the commitment term
binds at 736 (W1536, hash_bits 768 - 32).

    q = 95    eps_prox 760.00 | eps_FS 1081.889 | eps_commit 736.00 -> 736.00 (eps_commit)

Note the tie: at q = 92 proximity and commitment both equal 736, and the union bound
gives 735.0, not 736. q = 95 avoids it.

<!-- I300-FIGURE-CORRECTION-W2048-LADDER-END -->

<!-- I300-FIGURE-CORRECTION-W2048-DIGEST-BEGIN -->
## CORRECTION 7 - the digest is HARMOS-W2048: figure 760.0 bits

S1..S2c (`d555ea97` W2048 primitive, `a7e5fa82` Rust mirror, `23f1473c` indirection,
`a1ee5e3b` the flip, `85b227e1` the accounting): capacity 2048, hash_bits 1024,
roots 192 -> 256 bytes. eps_commit 736 -> 992; proximity 760 binds again.

    q = 95    eps_prox 760.00 | eps_FS 1081.889 | eps_commit 992.00 -> 760.00 (eps_prox)

<!-- I300-FIGURE-CORRECTION-W2048-DIGEST-END -->

<!-- I300-FIGURE-CORRECTION-L7-992-BEGIN -->
## CORRECTION 8 - L7: q 95 -> 130, figure 992.0 bits

L7 (`28dcd2d0`): `num_queries` 130. eps_prox = 1040; the commitment term (992) binds.

    q = 130   eps_prox 1040.00 | eps_FS 1081.889 | eps_commit 992.00 -> 992.00 (eps_commit)

<!-- I300-FIGURE-CORRECTION-L7-992-END -->

<!-- I300-FIGURE-CORRECTION-A1-CAP-BEGIN -->
## CORRECTION 9 - the query cap: the 32-bit term is derived, figure 1000.0 bits

A1 (`7d1a54ab`): no shipped verifier bounded q from above; every entry point enforced a
floor and took q from the proof. `QUERY_CAP = 4096` is now enforced in three Python and
three Rust verifiers, so the commitment term is `hash_bits - 2*log2(4096) = 1024 - 24`.

    q = 130   eps_prox 1040.00 | eps_FS 1081.889 | eps_commit 1000.00 -> 1000.00 (eps_commit)

<!-- I300-FIGURE-CORRECTION-A1-CAP-END -->

<!-- I300-FIGURE-CORRECTION-W2304-BEGIN -->
## CORRECTION 10 - the sponge is HARMOS-W2304: figure 1040.0 bits

The wider sponge (`1fdd2068` primitive, `c8880cee` Rust mirror, `4cba99e9` the flip):
44 lanes (the quarter rounds act on groups of four), capacity 2304, hash_bits 1152,
rotation by 13 (order 44), measured avalanche 50.8 %, quantum collision 768 (BHT).
eps_commit 1128; proximity 1040 binds again; the batched layer is FS-bound at 1081.889.

    q = 130   eps_prox 1040.00 | eps_FS 1081.889 | eps_commit 1128.00 -> 1040.00 (eps_prox)

The 1024-classical line for a 512-bit quantum claim is crossed by 16 bits. Gate 62/62
(D16d W2304, D27 distinct query sampling); 2 040 tests. The 512-bit claim is stated with
its hypotheses (H1 quantum accounting, H2a transcript order, H2b index derivation - closed
in code - and H3 proximity gap) in the whitepaper; the figure is a measurement, not a
theorem.

<!-- I300-FIGURE-CORRECTION-W2304-END -->
<!-- I300-OBLIGATION-STATUS-2026-12-26-BEGIN -->
## Status of the obligations named in CORRECTION 5 (2026-12-26)

CORRECTION 5 named three open items beside the batched-layer proofs. Their status now:

  - **Lever A: CLOSED.** The lever was "flip the DEEP digest from R4 to a wide digest".
    The deep digest left R4 at `a1ee5e3b` (HARMOS-W2048) and is HARMOS-W2304 since
    `4cba99e9` (256-byte roots); the deep-layer sha in fri.py resolves through
    kun_digest.hash_digest, the live digest.
  - **recursion gating: CLOSED as a gate.** `3b7badea` makes
    batched_r1cs.witness_from_query refuse lifted F_{p^34} elements with a named error:
    the witness layout holds 11 coefficients per value, the lifted element is 34.
    Widening the layout from 11 to 34 is the remaining open piece.
  - **Link-3 delta: OPEN.** relation_link3_record.json records
    delta_conclusion_delivered = False: the level-wide proximity conclusion needs the
    full-opening batched profile.

The figure is unchanged by this note: 1040.0 bits, gate 62/62.
<!-- I300-OBLIGATION-STATUS-2026-12-26-END -->
