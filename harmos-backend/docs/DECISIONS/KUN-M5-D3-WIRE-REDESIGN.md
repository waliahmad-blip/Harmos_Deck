# KUN M5 — D3 final-root-only wire redesign

Canonical logic source:
`docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md` (sha512 `c9cd97c995def098f30a43e703957631cd86f09f2341177a7bc3826c4f3f4915a6c5403eed2489c8d36fcacd1c3471745c4b2d8c94d8a2646647b0933e8a582c`).

## Change

`BatchedProof` wire no longer carries `round_roots[0..r-2]`. The round-root
section now carries exactly one final root for honest proofs. The round count
`r` is not added as a new wire field; verifiers derive it deterministically
from `n0`, `final_size`, and `fold_factor` via the existing decomposition
routine.

Python and Rust verifiers both:

* derive `r` from the domain shape;
* reject duplicate `idx0`;
* bind only `round_roots[-1]` through the `final_root` check;
* verify per-query fold chains against `qp.chain_roots`;
* keep the K6-B1/M4 hard rho_q binding intact.

## Honest in-memory scope

The in-memory `round_roots` list remains the full global commitment chain for
local auxiliary consumers such as Link-7 reproduction, recursion statement
construction, and parameter extraction. This milestone is a **wire** redesign:
unbound roots are removed from serialized proofs and are no longer trusted by
verifiers. There is no Python BatchedProof deserializer that reconstructs the
full global chain from the wire.

A proof object carrying only the final root is accepted by `batched_verify`,
because `r` is shape-derived and no verifier check uses `len(round_roots)` as
the round count. This is pinned by
`tests/test_kun_m5_final_root_wire.py::test_final_root_only_object_still_verifies`.

## Why derive instead of explicit r

* `n0`, `final_size`, and `f` are already canonical wire fields.
* A separate `r` would create a second source of truth.
* Derivation preserves domain-shape validation.
* It avoids an attacker-controlled round count.
* It reduces proof bytes without changing the soundness claim.

## Gate policy

The deterministic unit gate explicitly excludes `tests/test_identity_funnel.py`
and `tests/test_synod_live.py`, which require `HARMOS_BAZAR_SIGNER_SEED` and
are live/external. Pytest warnings remain non-fatal by default.
`--disable-warnings` hides only the warning summary; it does not disable
warning capture.

## Q300

This does not close Q300 reds. Advisor tags `q300-binding`, `wide-digest`,
`noninteractive`, `q300-profile`, and `alternatives` remain open.

<!-- E1E2E3-AFTER-M5-BEGIN -->
## E1/E2/E3 follow-up

M5 is consumed by the KUN300 evidence path as a wire-truthfulness step.
It does not discharge E1/E2 theorem sourcing and does not establish an
end-to-end I300 figure.
<!-- E1E2E3-AFTER-M5-END -->
