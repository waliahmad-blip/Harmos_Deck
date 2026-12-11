# KUN A4 — Q300 profile gate

Canonical logic source: `docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md`.

## Status

KUN_Q300_EXP_PROFILE_NOT_ESTABLISHED

NO_I300_END_TO_END_FIGURE_ESTABLISHED

Every future figure must cite verifier version and security game.
Never average or max-pick across V-A/V-B/V-C/V-D.

No production Q300 hash is selected.
The reviewed wide-state hash candidate remains open.
Q300 red gates remain open.
No red gate is flipped.

This is a research and evidence-gate packet. It does not prove quantum work,
does not prove noninteractive security, does not select a production Q300
hash, does not start a Q300 profile, and does not establish an end-to-end
I300 or Q300 figure.

Every future landing block must call dev/kun/fanin_gate.py with --check and
record the computed fan-in graph it used.


## Dependencies

A4 cannot start until these gates have evidence:

| Gate | Required evidence | Status |
|---|---|---|
| `q300-binding` | reviewed Q300 commitment and quantum argument | OPEN |
| `wide-digest` | reviewed production wide-state hash candidate | OPEN |
| `noninteractive` | exact transcript, FS reduction, quantum reduction | OPEN |
| `alternatives` | equal-security WHIR/STIR/BaseFold comparison | OPEN |
| E1/E2/E3 | sourced theorem mapping and I300 figure assembly, if any | NOT ESTABLISHED |

## Required A4 profile fields

* exact Q300 profile parameters;
* transcript version;
* commitment version;
* field version;
* query count;
* security game;
* noninteractive reduction;
* quantum reduction;
* work estimate;
* full profile registry entry;
* advisor review.

## Hard rule

A Q300 profile is not a code-only artifact.
No red gate `q300-profile` flip is allowed until A1 and A3 are discharged and
the full profile has a versioned security-game figure.

## Q300

Q300 remains advisor-gated by:
- `q300-binding`
- `wide-digest`
- `noninteractive`
- `q300-profile`
- `alternatives`
