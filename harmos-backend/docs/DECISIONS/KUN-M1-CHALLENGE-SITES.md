# KUN M1 — shared challenge derivation sites

Canonical logic source: `docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md`.

Advisor sha512 before M1 landing: `dab85e1c02fab3294d4f954ea20946f6edcfdc58cd2529e3dcc86770b0b694a159e9e6cf36203f3dae95a2950152b9e3f817702052c42928f9198cfca6f5e31d`.

## Status

M1 shared challenge derivation module landed. Production Python and Rust
challenge draws now delegate to canonical modules. This closes the structural
root cause of the `alphas_fs` defect class: two independent implementations
of the same named challenge deriving from different inputs.

No production Q300 hash is selected.
The reviewed wide-state hash candidate remains open.
Q300 red gates remain open.
No red gate is flipped.

E3 remains blocked with status `NO_I300_END_TO_END_FIGURE_ESTABLISHED`.
Every future figure must cite verifier version and security game.
Never average or max-pick across V-A/V-B/V-C/V-D.

## Canonical modules

* Python: `src/harmos/lib/kun/challenge_sites.py`
* Rust: `harmos-kun-rs/src/challenge_sites.rs`
* Registry: `dev/kun/challenge_registry.json`

## Delegated wrappers

* `src/harmos/lib/kun/batched.py::_challenge`
* `harmos-kun-rs/src/batched.rs::challenge`
* `harmos-kun-rs/src/recursion.rs::fs_challenge`
* `harmos-kun-rs/src/recursion.rs::expect_alphas`
* `harmos-kun-rs/src/accumulate.rs::fs_alphas`

The Python wrapper delegates to `challenge_sites.challenge` and preserves
`% P` for challenge-discipline inventory compatibility. Rust callers use
`crate::challenge_sites::challenge`, `alpha`, or `alphas`.

## Hard gate

`tests/test_kun_challenge_sites.py` checks:

* Python wrapper delegation;
* Rust module registration;
* Rust wrapper delegation;
* shared `alpha` / `alphas`;
* registry schema;
* byte-identical challenge values against the production Python wrapper;
* canonical advisor render cleanliness;
* Q300 red gates remain red.

`docs/collab/challenge_sites_inventory.json` is regenerated from live source
after M1 delegation so `test_kun_challenge_discipline.py` remains authoritative.

## Q300

Q300 remains advisor-gated by:
- `q300-binding`
- `wide-digest`
- `noninteractive`
- `q300-profile`
- `alternatives`
