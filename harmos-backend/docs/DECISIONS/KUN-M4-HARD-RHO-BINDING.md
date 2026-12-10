# KUN M4 — hard K6-B1 rho_q binding

Landed from clean KUN300/I300 path after `2d291d4`.

Canonical logic source:
`docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md` (sha512 `c9cd97c995def098f30a43e703957631cd86f09f2341177a7bc3826c4f3f4915a6c5403eed2489c8d36fcacd1c3471745c4b2d8c94d8a2646647b0933e8a582c`).

## Change

`Statement` now carries canonical `idx0`. `verify_inner` recomputes the
per-query batching challenge as
rho_q = FS("kun/batch/rho", chain_roots[0], idx0_be32)

and requires the witness rho variable to equal that value. The statement
`rho` field remains the base challenge
rho = FS("kun/batch/rho", outer_roots[0])

and is checked separately (`rho_outer`). `chain_roots[0] == outer_roots[0]`
is checked (`chain_base`). `idx0` is constrained to a valid domain position
and uint32 range in `verify_degree_binding`.

Python and Rust both append `idx0` after `chain_roots` in statement canonical
format. Rust deserialization parses it, and Rust test fixtures reconstruct
witnesses under the FS-derived rho_q. `kun_recur_diff` parity is pinned by
`tests/test_kun_k6b1_hard_rho_binding.py`.

## Gate policy

M4B was green on py_compile, cargo build, cargo test, and scoped pytest, but
red on full pytest only because two known live/external tests failed due to
`HARMOS_BAZAR_SIGNER_SEED is not set`. M4C uses the deterministic unit gate
with explicit `--ignore` for those two tests. This is recorded, not hidden.

The generated parameter artifact `dev/kun/k6_i300_parameters.json` is
regenerated after M4 source changes and staged with the commit, because the
parameter scan sees the new canonical idx0 shift literal.

Pytest automatically captures and displays warnings by default. Warnings are
non-fatal unless `-W error`, `filterwarnings`, warning marks, or
`--max-warnings` are configured. `--disable-warnings` hides only the summary;
it does not disable warning capture. Warnings-as-errors is not enabled.

## Honest scope

This does not close Q300 reds. Advisor tags `q300-binding`, `wide-digest`,
`noninteractive`, `q300-profile`, and `alternatives` remain open. This is an
I300/K6 correctness hardening step, not a quantum reduction claim.

<!-- E1E2E3-AFTER-M4-BEGIN -->
## E1/E2/E3 follow-up

M4 is consumed by the KUN300 evidence path as a K6 correctness hardening
step. It does not discharge E1/E2 theorem sourcing and does not establish
an end-to-end I300 figure.
<!-- E1E2E3-AFTER-M4-END -->
