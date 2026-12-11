# KUN E1/E2 — parameter-mapping status

Canonical logic source: `docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md`.

## Status

PARAMETER_MAPPING_NOT_ESTABLISHED

NO_I300_END_TO_END_FIGURE_ESTABLISHED

Every future figure must cite verifier version and security game.
Never average or max-pick across V-A/V-B/V-C/V-D.

No production Q300 hash is selected. The reviewed wide-state hash candidate remains open.
Q300 red gates remain open. No red gate is flipped.

This is a source-locator and evidence-status artifact. It does not prove
theorem applicability, does not establish parameter mapping, does not publish
an end-to-end I300 figure, does not establish a Q300 profile, and does not
start a production Q300 hash selection.

Every future landing block must call dev/kun/fanin_gate.py with --check and
record the computed fan-in graph it used.


## Mapping matrix

| Axis | Current status | Required source | Required KUN evidence |
|---|---|---|---|
| CURRENT FriConfig extraction | RECORDED | `dev/kun/k6_i300_parameters.json` | exact field, rate, query count, extension, and verifier version |
| DEEP-FRI soundness-bound mapping | NOT ESTABLISHED | `docs/refs/2019-336.pdf` | exact theorem statement and hypotheses |
| Proximity-Gaps mapping | NOT ESTABLISHED | `docs/refs/2020-654.pdf` | exact proximity ledger row and application statement |
| ethSTARK Theorem 3 mapping | NOT ESTABLISHED | `docs/refs/ethstark_thm3_extraction.md` | exact batched-FRI assumptions and KUN fold path |
| Haboeck theorem specification | NOT ESTABLISHED | `docs/refs/habock_fri_summary_2022_1216.pdf` | exact theorem statement, assumptions, and challenge-sequence map |
| Page-image residuals | NOT ESTABLISHED | ECCC / ICALP / rate record refs | advisor/browser confirmation |
| E3 figure assembly | BLOCKED | all above | versioned figure with security game |

## Hard rule

No numeric term in `KUN-SOUNDNESS-LEDGER.md` is changed by source
availability alone. No E3 figure is published until E1 and E2 mapping
residuals are discharged and advisor review is recorded.

## Q300

Q300 remains advisor-gated by:
- `q300-binding`
- `wide-digest`
- `noninteractive`
- `q300-profile`
- `alternatives`
