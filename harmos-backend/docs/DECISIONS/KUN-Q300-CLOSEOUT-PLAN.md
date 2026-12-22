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
| `noninteractive` | transcript/challenge-site inventory recorded | exact transcript, CMS19-style FS theorem applicability, quantum reduction scope, advisor review | OPEN |
| `q300-profile` | no full Q300 profile | depends on `q300-binding` + `noninteractive` + versioned security-game figure | OPEN |
| `alternatives` | comparison skeleton | WHIR / STIR / BaseFold primary sources, equal-security normalization, benchmarks, advisor review | OPEN |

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
