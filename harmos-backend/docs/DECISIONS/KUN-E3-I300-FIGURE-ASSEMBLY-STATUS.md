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
