# KUN E3 — final I300 figure assembly gate

Generated read-only from `/tmp` artifacts while M1 runs. This is a gate checklist, not a figure.

Canonical logic source: `docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md`.

## Status marker: `NO_I300_END_TO_END_FIGURE_ESTABLISHED`

Every future figure must cite verifier version and security game.
Never average or max-pick across V-A/V-B/V-C/V-D.

## Engineering prerequisites already landed

* K6-B1 per-query rho and duplicate idx0 rejection.
* M4 hard rho_q binding with statement-carried idx0.
* M5 final-root-only serialized BatchedProof wire.
* M1 shared challenge derivation modules in progress / pending terminal tail.
* A2 1,024-bit wide-digest benchmark landed.
* E1/E2 source-availability docs and hashes landed.
* Q300 closeout evidence-to-green matrix landed.

## Remaining formal blockers

- E1 DEEP-FRI / Proximity-Gaps theorem mapping to CURRENT parameters.
- E2 Haboeck theorem specification and end-to-end argument.
- Page-image confirmation for formula-form and rate/alpha residuals.
- A3 exact transcript and FS reduction theorem applicability.
- A1 reviewed Q300 commitment and quantum argument.
- A5 equal-security alternatives comparison.
- Advisor review of the final composed figure.

## Required fields in any future figure

- `verifier version V-A/V-B/V-C/V-D`
- `security game: interactive / noninteractive / work`
- `exact FriConfig`
- `query count`
- `four-term interactive ledger where applicable`
- `Link-4 class-bound composition`
- `batching q-scaled bound enforcement by duplicate idx0 rejection`
- `commitment binding assumptions`
- `FS reduction assumptions`
- `quantum reduction assumptions if quantum work is quoted`

## Explicitly forbidden

* averaging or max-picking figures across versions,
* quoting 131 bits alone while batching is a looser composed term,
* quoting q*31 bits without verifier-side distinctness enforcement,
* quoting any figure without security game and version.

## Q300
Q300 remains advisor-gated by:
- `q300-binding`
- `wide-digest`
- `noninteractive`
- `q300-profile`
- `alternatives`
