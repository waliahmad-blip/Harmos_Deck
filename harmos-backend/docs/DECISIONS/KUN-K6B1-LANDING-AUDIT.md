# KUN K6-B1 LANDING AUDIT

STATUS: GREEN
RUN_TS: `20261210T161349Z`
PREFLIGHT_HEAD: `911bd67`

- PY_COMPILE: `GREEN`
- CARGO_BUILD: `GREEN`
- CARGO_TEST: `GREEN`
- SCOPED_PYTEST: `GREEN`
- FULL_PYTEST: `GREEN`
- UNIFIED_LEDGER: `GREEN`
- ADVISOR_RENDER: `GREEN`

## Wire notes
- chain_roots carries exactly `r` entries.
- duplicate idx0 rejected (`idx_duplicate`).
- q <= n0 enforced.
- terminal chain root off-wire.
- round_roots[0..r-2] profile pinned as documented unbound.

## Advisor source
- `docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md` sha512 `c9cd97c995def098f30a43e703957631cd86f09f2341177a7bc3826c4f3f4915a6c5403eed2489c8d36fcacd1c3471745c4b2d8c94d8a2646647b0933e8a582c`

## Post-commit evidence

- COMMIT_HEAD: `b2aea39`
- STATUS_AFTER_COMMIT: `clean`
- FULL_PYTEST: `6898 passed, 23 skipped, 9 xfailed, 2 xpassed`
- SCOPED_PYTEST: `245 passed, 4 xfailed`
- CARGO_BUILD: `GREEN`
- CARGO_TEST: `GREEN`
- POST_COMMIT_PYTEST: `103 passed`
- POST_COMMIT_CARGO: `GREEN`
- ADVISOR_RENDER: `GREEN` — source spans equal rendered spans, glyph/color
  mismatches 0, uncoloured glyphs 0, table spans containing pipe 0.
- ACTIVE_OLD_LEDGER_REFERENCES: `0` after final evidence cleanup.
- WARNING_POLICY: pytest warning capture remains enabled; warnings are
  displayed by default and can later be controlled with `filterwarnings`,
  `-W`, or `--max-warnings`.

<!-- POST_COMMIT_EVIDENCE_BEGIN -->
## Post-commit evidence

- COMMIT_HEAD: `b2aea39`
- STATUS_AFTER_COMMIT: `clean`
- FULL_PYTEST: `6898 passed, 23 skipped, 9 xfailed, 2 xpassed`
- SCOPED_PYTEST: `245 passed, 4 xfailed`
- CARGO_BUILD: `GREEN`
- CARGO_TEST: `GREEN`
- POST_COMMIT_PYTEST: `103 passed`
- POST_COMMIT_CARGO: `GREEN`
- ADVISOR_RENDER: `GREEN`
- ACTIVE_OLD_LEDGER_REFERENCES: `0`
- M3D_FINAL: red and reverted; no commit; do not rerun.
- WARNING_POLICY: pytest default warning capture retained; no warnings-as-error.
<!-- POST_COMMIT_EVIDENCE_END -->

<!-- M5-D3-LANDED -->
## M5 D3 landed

* final-root-only serialized BatchedProof wire;
* r derived from n0/final_size/f, not len(round_roots);
* Python/Rust serializers and verifiers lockstep;
* `dev/kun/k6b1_expected.json` and `dev/kun/k6_i300_parameters.json` regenerated;
* new wire battery: `tests/test_kun_m5_final_root_wire.py`.
<!-- /M5-D3-LANDED -->

<!-- E1E2E3-LANDED -->
## E1/E2/E3 evidence landed

* source availability and hashes recorded;
* suggested advisor final-file reference resolved as a registry note;
* E3 marked blocked with `NO_I300_END_TO_END_FIGURE_ESTABLISHED`;
* Q300 red gates unchanged;
* version discipline restated.
<!-- /E1E2E3-LANDED -->

<!-- A2-LANDED -->
## A2 wide-digest benchmark landed

* Python/Rust nonrecursive 1,024-bit Merkle benchmark;
* root parity and CLI shape tests;
* benchmark smoke evidence in /tmp;
* Q300 red gates unchanged;
* no production hash selection;
* E3 no-figure status unchanged.
<!-- /A2-LANDED -->

<!-- Q300-CLOSEOUT-LANDED -->
## Q300 closeout dossier landed

* evidence-to-green matrix for all Q300 red gates;
* exact transcript and challenge-site research surface;
* WHIR / STIR / BaseFold equal-security comparison plan;
* executable closeout-doc tests;
* no red gate flipped;
* no end-to-end I300 figure established.
<!-- /Q300-CLOSEOUT-LANDED -->


<!-- Q300-FORMAL-PREP-LANDED-AUDIT -->
## Q300 formal prep landed

* A1 Q300 binding checklist;
* A3 FS reduction applicability matrix;
* A5 alternatives sourcing pipeline;
* E3 figure assembly gate;
* evidence-to-green master matrix;
* no red gate flipped;
* no end-to-end I300 figure established.
<!-- /Q300-FORMAL-PREP-LANDED-AUDIT -->


<!-- A3-LANDED -->
## A3 exact transcript specification landed

* exact M5 serialized transcript order recorded;
* challenge order and domain tags recorded;
* FS reduction applicability register recorded as NOT ESTABLISHED;
* machine-readable transcript_order.json added;
* no red gate flipped;
* no end-to-end I300 figure established.
<!-- /A3-LANDED -->


<!-- E1E2-LANDED -->
## E1/E2 sourced theorem locator landed

* source hashes for FRI, DEEP-FRI, Proximity-Gaps, ethSTARK, and Haboeck refs;
* machine-readable theorem locator register;
* explicit NOT ESTABLISHED parameter-mapping status;
* executable source-hash tests;
* no red gate flipped;
* no end-to-end I300 figure established.
<!-- /E1E2-LANDED -->


<!-- A1A4A5-LANDED -->
## A1/A4/A5 evidence packets landed

* A1 commitment review packet;
* A4 Q300 profile gate;
* A5 equal-security alternatives packet;
* machine-readable evidence gate JSON;
* executable evidence-packet tests;
* no red gate flipped;
* no end-to-end I300 figure established.
<!-- /A1A4A5-LANDED -->


<!-- M6-LANDED -->
## M6 ProofMetadata truthfulness landed

* no fabricated metadata defaults;
* absent canonical provenance fields are not fabricated;
* digest-derived timestamp renamed as a sequence value in code comments;
* canonical digest-of-representation serialization helpers;
* proof-shape validation before hashing;
* executable anti-placeholder tests;
* M3 fan-in graph hard gate enforced with --check;
* no red gate flipped;
* no end-to-end I300 figure established.
<!-- /M6-LANDED -->
