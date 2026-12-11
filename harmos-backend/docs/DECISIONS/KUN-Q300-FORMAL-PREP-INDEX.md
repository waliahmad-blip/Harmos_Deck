# KUN Q300 formal prep — landed index

Canonical logic source: `docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md`.

Advisor sha512 before formal prep landing: `dab85e1c02fab3294d4f954ea20946f6edcfdc58cd2529e3dcc86770b0b694a159e9e6cf36203f3dae95a2950152b9e3f817702052c42928f9198cfca6f5e31d`.

Generated from `/tmp/q300_formal_prep` at `2026-12-11T10:43:29Z`.

## Status

NO_I300_END_TO_END_FIGURE_ESTABLISHED

Every future figure must cite verifier version and security game.
Never average or max-pick across V-A/V-B/V-C/V-D.

No production Q300 hash is selected. The reviewed wide-state hash candidate remains open.
Q300 red gates remain open. No red gate is flipped.

This packet is research preparation. It does not start a Q300 profile, does not
select a production Q300 hash, does not prove quantum work, and does not
establish an end-to-end I300 or Q300 figure.

## Documents

- `KUN-Q300-A1-BINDING-CHECKLIST.md` sha512 `cdb756b740355b8770883b6cda5cacbc25505b044382ab134f0b837fd6ebb355d0494e0ab17e965d8b945aedab0d440d1e74662dceca6c781147b7622b2d21dc`
- `KUN-Q300-A3-FS-REDUCTION-MATRIX.md` sha512 `5880ca59284f76e3b7820c8560a518c4a38d8424637f3cb265f3b45adaa8f663dbea76c6f4a5968a438db81515ab83aa1dfb303889faf32f6045c985224d0ec0`
- `KUN-Q300-A5-ALTERNATIVES-PIPELINE.md` sha512 `fcc461e95e809df5f03d66bd5112df625575c9e839b2de6d91f885329af0cd3f1132525a6392258cd9c09976a10b62440ce93bc6498508c79e75339ba7c54bff`
- `KUN-Q300-E3-FIGURE-ASSEMBLY-GATE.md` sha512 `33d8d89683eb874ce05e892b07a9ec4cb762b72db89f473e89d3214baa3f98a71ffc5b36218b5b2b9a68657cfed587efa744a7e6238025e328336c4ab1c7204c`
- `KUN-Q300-EVIDENCE-TO-GREEN-MATRIX.md` sha512 `acc2c595c22ff6dd840ef31d9bde951d2d446f44c50b7ffe131b2660b7a3d05221bf2cceb4c19f09c9fd3ba3f1d44afdc0937b2d95040b376dbafc7f1003a0c2`

## M1 dependency

M1 shared challenge derivation sites are landed at commit `5d72e02`.
The formal prep packet assumes:

- Python and Rust `challenge_sites` modules exist;
- `dev/kun/challenge_registry.json` exists;
- `docs/collab/challenge_sites_inventory.json` matches live source;
- challenge-site registry tests are green.

## Q300

Q300 remains advisor-gated by:
- `q300-binding`
- `wide-digest`
- `noninteractive`
- `q300-profile`
- `alternatives`


<!-- A3-EXACT-TRANSCRIPT-LANDED -->
## A3 exact transcript landed

The exact transcript specification and FS reduction applicability register
are now linked from the Q300 formal prep packet. They do not discharge A3,
A1, A5, E1, E2, or E3. No end-to-end I300 figure is established.
<!-- /A3-EXACT-TRANSCRIPT-LANDED -->


<!-- E1E2-THEOREM-LOCATOR-FORMAL-PREP -->
## E1/E2 sourced theorem locator landed

The E1/E2 sourced theorem locator register and parameter-mapping status are
now linked from the Q300 formal prep packet. They do not discharge E1, E2,
E3, A1, A3, or A5. No end-to-end I300 figure is established.
<!-- /E1E2-THEOREM-LOCATOR-FORMAL-PREP -->


<!-- A1A4A5-PACKETS-FORMAL-PREP -->
## A1/A4/A5 evidence packets landed

The refreshed A1, A4, and A5 evidence packets are linked from the Q300 formal
prep packet. They do not discharge A1, A4, A5, E1, E2, or E3. No end-to-end
I300 figure is established.
<!-- /A1A4A5-PACKETS-FORMAL-PREP -->


<!-- M6-METADATA-FORMAL-PREP -->
## M6 ProofMetadata truthfulness landed

M6 removes fabricated metadata defaults and simplified serialization language
from proof aggregation. It does not discharge A1, A4, A5, E1, E2, or E3.
No end-to-end I300 figure is established.
<!-- /M6-METADATA-FORMAL-PREP -->
