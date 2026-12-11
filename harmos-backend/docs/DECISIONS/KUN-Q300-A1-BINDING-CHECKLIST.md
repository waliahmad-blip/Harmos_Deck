# KUN A1 — Q300 commitment and quantum argument checklist

Generated read-only from `/tmp` artifacts while M1 runs. This is a research checklist, not a theorem and not a repo change.

Canonical logic source: `docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md`.

## Status

The advisor red gate `q300-binding` remains open.
No reviewed Q300 commitment or quantum argument is established here.
No production Q300 hash is selected.
The reviewed wide-state hash candidate remains open.
No red gate is flipped.

E3 remains blocked with status `NO_I300_END_TO_END_FIGURE_ESTABLISHED`.
Every future figure must cite verifier version and security game.
Never average or max-pick across V-A/V-B/V-C/V-D.

## Evidence already available

* A2 landed a Python/Rust 1,024-bit Merkle digest benchmark with root parity.
* A2 benchmark smoke evidence is recorded in `/tmp/a2_wide_digest_bash_final/a2_benchmark_smoke.json`.
* A2 smoke JSON was not available in `/tmp`; benchmark evidence must be re-read from the A2 tail.
* A2 does not select a production hash and does not flip `wide-digest`.

## Required formal artifacts before `q300-binding` can be considered discharged

1. **Commitment definition**: Exact Q300 commitment construction, domain tags, digest width, tree rule, odd-node promotion, and verifier parsing.
1. **Hash candidate review**: Reviewed wide-state hash candidate; security model; mode/instance; domain separation; implementation parity.
1. **Classical binding**: Collision resistance, second-preimage resistance, and Merkle binding statement with exact failure probability.
1. **Quantum binding**: Quantum query model, QROM assumptions if any, collision/preimage bounds under quantum adversaries, and reduction to hash primitive.
1. **Multi-proof / multi-query**: Union-bound treatment over queries, rounds, chain links, and repeated commitments.
1. **Composition**: How commitment failure composes with FRI proximity, FS, recursion, and Link-4 class bounds without adding an unjustified third term.
1. **Versioning**: Verifier version, security game, CURRENT parameters, query count, and exact soundness-ledger row.
1. **Advisor review**: Advisor sign-off that the Q300 commitment argument is sufficient for the stated game.

## Do not claim

* Do not claim Q300 security from benchmark timing.
* Do not claim Q300 security from green pytest/cargo gates.
* Do not claim quantum work from digest width alone.
* Do not claim a production hash selection from A2.
* Do not claim a final figure without verifier version and security game.

## Q300

Q300 remains advisor-gated by:
- `q300-binding`
- `wide-digest`
- `noninteractive`
- `q300-profile`
- `alternatives`


<!-- A1-COMMITMENT-PACKET-LANDED -->
## A1 commitment review packet landed

The refreshed A1 commitment review packet records evidence available from A2
and the formal artifacts still required before any `q300-binding` flip.
No production Q300 hash is selected. Q300 red gates remain open.
<!-- /A1-COMMITMENT-PACKET-LANDED -->
