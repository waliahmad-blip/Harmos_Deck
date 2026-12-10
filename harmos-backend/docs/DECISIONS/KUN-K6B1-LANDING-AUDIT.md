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
