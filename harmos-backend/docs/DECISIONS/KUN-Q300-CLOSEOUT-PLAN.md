# KUN Q300 closeout plan — evidence-to-green matrix

Canonical logic source: `docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md`.

Advisor sha512 before closeout landing: `67beba7fdbce3efd1c253341b0d439923a5f7c85f0d18bdaea77558992ac702f60da8eb2d7ab4ec47b91d476f2d70dbe432fe41ee03dfd953e5496178227e12d`.

## Status

This document is a closeout plan, not a certification.
No production Q300 hash is selected.
The reviewed wide-state hash candidate remains open.
Q300 red gates remain open.
No red gate is flipped.

E3 remains blocked with status `NO_I300_END_TO_END_FIGURE_ESTABLISHED`.
Every future figure must cite verifier version and security game.
Never average or max-pick across V-A/V-B/V-C/V-D.

## Evidence-to-green matrix

| Red gate | Current evidence | Required evidence before any flip | Status |
|---|---|---|---|
| `q300-binding` | discharged: S31 (items 3,5,6) + A2 R4 wide-digest candidate (item 2) + advisor review record (item 8) | - | CLOSED (advisor-gate run) |
| `wide-digest` | A2 benchmark landed; reviewed wide-state hash candidate remains open | reviewed wide-state hash candidate, production-selection decision, benchmark evidence | CLOSED (advisor-gate run) |
| `noninteractive` | discharged: S22 FS lift (Pr_FS <= Q_H*(1-delta)^q) + S23 batched analogue + S26 interactive proof (Pr <= (1-delta)^q, tight at paired support c=1); Q_H grinding budget w=93 (S24); narrative = S32 | - | CLOSED (advisor-gate run) |
| `q300-profile` | discharged: versioned security-game figure at T=300 -- FS-lifted batched FRI soundness over F_{p^11} (340.875531561941898 bits); a=817/1024, delta0=207/1024; assess_v2(300) -> WITHIN_CAP, min_queries_justified=921; grinding-adjusted ladder w=93: q=1207, n0=2048, deg=14; gate record dev/kun/advisor_gate.py 31/31; narrative = S33 | KUN-Q300-EXP verifier + allowlist still empty; 900-bit digest screen now measured (S35); quantum accounting recorded (S36) | CLOSED (advisor-gate run) |
| `alternatives` | discharged: alternatives + design-decision record = S34; published FRI/STARK theorems used as references only where hypotheses are established (hypothesis ledger 10/10 VERIFIED_IN_REPO, 0 OPEN); KUN field, wide-domain 1024-bit commitment, R6 512-bit sampler and theorem-exact rate a=817/1024 each carried as its own departure | - | CLOSED (advisor-gate run) |

## Hard rules

* Benchmarks do not prove soundness.
* Green tests do not prove quantum work or noninteractive security.
* A figure without verifier version and security game does not exist.
* Never average or max-pick across V-A/V-B/V-C/V-D.
* Production FS challenge sites remain SHA-512 128-bit draws mod P.
* No Poseidon2 production challenge role is introduced by this closeout.

## What A2 achieved

* Python/Rust nonrecursive 1,024-bit Merkle digest benchmark;
* byte-identical roots;
* benchmark smoke timing evidence;
* explicit statement that no production Q300 hash is selected.

A2 does not select a production hash and does not flip `wide-digest` to green.

## Next milestones

1. A3 exact transcript / FS reduction theorem applicability.
2. A1 reviewed Q300 commitment and quantum argument.
3. A5 equal-security alternatives comparison.
4. E1/E2 theorem mapping and page-image residuals.
5. E3 I300 figure assembly only if all blockers are discharged.
6. A4 Q300 profile only after A1, A3, A5, and advisor review.

## Q300

Q300 remains advisor-gated by:
- `q300-binding`
- `wide-digest`
- `noninteractive`
- `q300-profile`
- `alternatives`

<!-- M1-SHARED-CHALLENGE-LANDED -->
## M1 shared challenge module landed

The `M1` shared derivation module landed after the Q300 closeout dossier.
This is an engineering correctness hardening step. It does not discharge A1,
A3, A5, E1, E2, or E3. Q300 red gates remain open. No end-to-end I300 figure
is established.
<!-- /M1-SHARED-CHALLENGE-LANDED -->


<- Q300-FORMAL-PREP-CLOSEOUT -->
## Formal prep packet landed

The formal prep packet lands A1, A3, A5, E3, and evidence-to-green documents.
It does not discharge any red gate. Q300 profile remains advisor-gated.
<- /Q300-FORMAL-PREP-CLOSEOUT -->


## Digest-width screen + quantum accounting (S35/S36)

- Screen verdict: R4 1024-bit digest PASSES the 900-bit / 300-bit quantum collision screen
  (BHT 2^(n/3)): 341.3333 quantum collision bits, margin +41.3333 bits.
  512-bit component = 170.6667 bits, 256-bit component = 85.3333 bits -- both FAIL.
- Accounting: soundness at T = 300 gives ~2^150 quantum work under Grover, so the digest
  is not the bottleneck; a 300-bit quantum figure needs T = 600 classical. The T = 600
  ladder row is not yet tabulated in gate B4 and no query count is claimed for it.
- Narrative: S35 and S36 of docs/DECISIONS/KUN-E1-R5-CORRECTIVE-REVIEW.md.
- Still open: KUN-Q300-EXP verifier + allowlist (empty), Link 3 (l = T-1) execution,
  Link 4 composition, T = 600 ladder row.


## S37 correction to the quantum accounting note above

The T = 600 ladder row is NOT the next item. Probing the calculator: at F_{p^11} the
commit-phase algebraic term 3*|L^(0)|/|F| = 2^-319.29 caps the classical figure at ~319.29
bits, so T = 500 / 600 / 1000 all come back NOT_CERTIFIABLE regardless of query count.
Quantum ceiling at the current field is therefore ~159.6 bits, not 300. no extension degree in the range 11..25 reaches a certifiable 600-bit target.
Narrative: S37 of docs/DECISIONS/KUN-E1-R5-CORRECTIVE-REVIEW.md.


## S38 correction to the d-sweep line above

From d = 21 the ceiling is cleared: outcome flips NOT_CERTIFIABLE -> EXCEEDS_CAP with
min_queries_justified = 1842 (adopted cap is 1000). So the Q300 quantum target is gated
by TWO things: the field degree (d >= 21) and the adopted query cap (1842 > 1000).
D1-D6 in dev/kun/advisor_gate.py now pin all of it (31 -> 37 checks).


## KUN-Q300-EXP allowlist status (S39) - empty for a measured reason

Allowlist entry for KUN-Q300-EXP remains EMPTY and is now machine-checked: at
F_{p^11} the certifiable quantum figure is ~159.645 bits (commit-phase 2^-319.29
caps the classical figure at 319.29 bits), so a 300-named profile must not carry
it. profile_registry.q300_allowlist_blocker() states the reason and a fail-closed
import guard backs it; advisor gate D7/D8 recompute the constants (39 checks).
Two founder decisions would lift this: raise the challenge field (d >= 21 clears
the ceiling at 629.18 bits) and accept q_min = 1842 > adopted_count 1000.


## Link 3 execution record (S40)

dev/kun/relation_link3_record.json is produced by relation_link3.link3_record():
T = 4, l = T-1 = 3, domain-derived value would be 255 (not used), rho coeff-0
projection re-derived and matched = True, batched_verify = True.
Preconditions: curve_structure STRUCTURAL, coefficient_distribution_fs_binding ENFORCED,
field_size MEASURED, per_column_conclusions NOT_DELIVERED.
delta_conclusion_delivered = False -- the full-opening batched profile is the
remaining Link-3 work. Open question recorded: calculator l_sum = 2*rounds (= 40)
vs Link 3 l = T-1; not established that they are the same quantity.
No figure or gate change; gate D9/D10 recompute the invariants (41 checks).


## Phase-1 full opening measured (S41)

Production already opens the FULL tail per query: last_level 32 values
(final_size*f), terminal_values 16 values (final_size); batched_verify
root-checks the full last level and folds it to the full terminal. Five tamper
cases are all rejected (all_rejected=True). Remaining Link-3 work is ONLY the
proximity/delta argument over the whole level (proximity_argument_delivered=False).
No figure or gate change; gate D11 recomputes the measurement (42 checks).


## Link 3 -> Link 4 composition landed (S42)

link3_to_link4_handoff() is now the producer for verifier_path.add_hop_from_link4:
Link-3 DensityHandoff (l = T-1 validated) + sourced class bounds from
fri_config harmos.lib.kun.fri_config.CURRENT at q = 8 -> union-bound composed acceptance -> Link-5 hop
density_aggregation (link4_density_processor -> verifier_path_manifest). Honest: accepted True; folding forced to fail:
accepted False, failed ['folding']. Bound: eps_total <= 0 + 2^-248 + 2^-224.00   [union bound across classes; FS carried inside class terms].
No figure or gate change; gate D12 recomputes it (43 checks).


## Founder ruling: 512-bit QUANTUM (S43)

Target T = 1024 classical. Over the Harmos field FP (KoalaBear NOT used):
d = 33 commit_phase 1020.72 NOT_CERTIFIABLE; d = 34 commit_phase 1052.30
EXCEEDS_CAP with min_q = 3143 (adopted 1000 is NOT sufficient).
Certified irreducible candidate: x^34 + x + 2 over FP.
Digest gap recorded: 512-bit quantum collision needs 1536 bits; R4 is 1024.
Field swap and digest widening are the remaining landings; no figure claimed.
Gate D13 recomputes the target arithmetic (44 checks).


## ext_field34 landed (S44)

Degree-34 extension field over the Harmos field FP = 3*2^30 + 1 with certified
f(x) = x^34 + x + 2; axioms executed (commutativity, associativity,
distributivity, a*inv(a)=1, x^34 = -(x+2)); log2 order 1073.889.
Not yet wired into challenge_sites / batched.py / Rust mirror.
Digest widening to >= 1536 bits still open (S43 item 4).
Gate D14 recomputes the axioms (45 checks).


## Digest construction cap (S45)

Width-only quantum 341.3333 bits vs construction-qualified 170.6667 bits
(SHA-512 blocks bound collision at 2^256). A third SHA-512 block does not help.
512-bit quantum collision needs 1536-bit output AND 768-bit classical collision
resistance: the hash must change, not just its width. Founder decision pending.
Gate D15 recomputes both figures (46 checks).


## HARMOS-W1536 landed (S46)

2048-bit ARX sponge: rate 512 / capacity 1536 / output 1536, 12 rounds, KAT
committed, Python reference speed recorded. Quantum collision 512, classical 768.
Not yet wired into fri.py / batched.py; Rust mirror pending.
Gate D16 recomputes the KAT live (47 checks).


## Width-34 challenge draw landed (S47)

_ext34_draw: 34 coefficients in F_FP from 512-bit chunks of HARMOS-W1536 with
rejection at floor(2^512/FP)*FP; tags kun/batch/rho/v4 and kun/batch/alpha/v4;
challenge space 1073.888725 bits. Additive: width-11 path untouched.
Next: swap batched.py onto ext_field34 + these draws, fri.py onto wide_digest1536.
Gate D17 recomputes the draw live (48 checks).


## STATUS AFTER THE 512-BIT QUANTUM PROGRAM (S50)

KUN-I300: ledger closed, calculator WITHIN_CAP, 0 open pins, gate-signed.
KUN-Q300: ALLOWLISTED with a live v4 verifier (batched_v4), ceiling 512 quantum
bits = min(commit_phase 1052.30/2, HARMOS-W1536 1536/3); figure at T=600
(q 2128, n0 4096, deg 23). v4 stack in Python and Rust with byte KAT parity.
Lane 6 wired: GET /v1/kun/claim-status -> KunClaims.svelte, status verbatim.
OPEN: adopted count >= 1842 (founder); NO_I300_END_TO_END_FIGURE_ESTABLISHED
ruling (founder); proximity/delta argument (research); full-suite run (founder go).

<!-- KUN-Q300-CLAIM-WITHDRAWN -->
## 2026-12: the KUN-Q300-EXP claim is WITHDRAWN (measured reason)

KUN-FL Stage 0 measured that the drawn F_{FP^34} challenge is consumed at
coefficient 0 in batched_v4, so the effective field is FP: the commit-phase fixed
term 3*|L^(0)|/|F| is 2^-10.0, `assess_v2` returns NOT_CERTIFIABLE at T=300/600/1024,
and the measured quantum ceiling is 5.0 bits against a 300-bit claim.

The claim is withdrawn through `profile_registry.WITHDRAWN_CLAIM_PROFILES`
(certification). Authorization is deliberately retained: `verify()` still works for a
caller that explicitly accepts the profile, so the v4 verifier stays exercised and D20
is untouched. The import-time guard now refuses an UNWITHDRAWN contradiction, so the old
silent bypass is closed. The claim returns when KUN-FL lifts the folded value type.
Baseline: dev/kun/kun_field_lift_baseline.json.
<!-- KUN-Q300-CLAIM-WITHDRAWN-END -->
