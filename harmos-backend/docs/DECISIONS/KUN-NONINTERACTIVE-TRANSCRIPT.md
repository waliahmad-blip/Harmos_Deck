# KUN A3 — exact noninteractive transcript specification

Canonical logic source: `docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md`.

Advisor sha512 before A3 landing: `8b5783acb262caee2a18c611cd31525850b9041364edcd4391e4b805a2bbae60b344e4f7f8f584d84ae81f0757b3be206ac26dd67f9b665b5492723011897ffc`.

## Status

This document records the exact production transcript order and challenge
derivation sites. It is a specification artifact, not a soundness theorem.

It does not prove a CMS19-style theorem applies to KUN.
It does not establish a noninteractive forgery probability.
It does not establish quantum work.
It does not start a Q300 profile.

NO_I300_END_TO_END_FIGURE_ESTABLISHED

Every future figure must cite verifier version and security game.
Never average or max-pick across V-A/V-B/V-C/V-D.

No production Q300 hash is selected. The reviewed wide-state hash candidate remains open.
Q300 red gates remain open. No red gate is flipped.

## M5 serialized transcript order

The M5 final-root-only BatchedProof serializer emits the following fields in
order:

1. `trace_count` as 4-byte big-endian integer.
2. `n0` as 4-byte big-endian integer.
3. `final_size` as 4-byte big-endian integer.
4. `q` as 4-byte big-endian integer.
5. `fold_factor` as 4-byte big-endian integer.
6. `root0` as 128 bytes (R4 wide digest).
7. `rho` as 16-byte big-endian integer.
8. query-chain section length as 4-byte big-endian integer.
9. for each query:
   - `chain_roots.length` as 4-byte big-endian integer;
   - `chain_roots` as exactly `r` roots of 128 bytes each (R4 wide digest);
   - `last_level.length` as 4-byte big-endian integer;
   - `last_level` as `final_size * fold_factor` values of 16 bytes each (full level r-1);
   - `terminal_values.length` as 4-byte big-endian integer;
   - `terminal_values` as `final_size` values of 16 bytes each (full terminal, fold-checked).
10. final-root section length as 4-byte big-endian integer.
11. exactly one final root as 128 bytes for honest proofs (R4 wide digest).
12. `final_values.length` as 4-byte big-endian integer.
13. `final_values` as 4-byte little-endian words.
14. query-detail section length as 4-byte big-endian integer.
15. for each query:
   - `idx0` as 4-byte big-endian integer;
   - `group0.length`;
   - each group length and its field words;
   - `path0.length` and each `(side, sibling)`;
   - `levels.length`;
   - each level's values and Merkle path.

`r` is not on the wire. Verifiers derive it from `n0`, `final_size`, and
`fold_factor` by decomposition.

## Challenge derivation order

The M1 shared derivation modules define the production FS challenge roles:

* `rho_base = FS("kun/batch/rho", root0)`.
* `rho_q = FS("kun/batch/rho", root0, idx0_be32)`.
* `alpha_k = FS("kun/batch/alpha", chain_roots[k], k_be32)` for `k = 0..r-1`.

Production FS primitive is a SHA-512 128-bit draw mod P over concatenated
domain-separated byte parts. No Poseidon2 challenge role is introduced.

Python and Rust canonical modules:

* `src/harmos/lib/kun/challenge_sites.py`
* `harmos-kun-rs/src/challenge_sites.rs`

Hard registry:

* `dev/kun/challenge_registry.json`
* `docs/collab/challenge_sites_inventory.json`
* `tests/test_kun_challenge_sites.py`
* `tests/test_kun_challenge_discipline.py`

## Recursion statement order

`Statement.canonical()` emits:

1. statement tag;
2. `final_size`, `T`, `f`, `r` as 4-byte big-endian integers;
3. `rho` as 16-byte big-endian integer;
4. `alphas`, `cb`, `nv` as field words;
5. `outer_roots`;
6. `final_values`;
7. `chain_roots`;
8. `idx0` as 4-byte big-endian integer.

The recursion verifier binds `chain_roots[0] == outer_roots[0]`, recomputes
base rho from `outer_roots[0]`, recomputes `rho_q` from `chain_roots[0]` and
`idx0`, and requires the witness rho variable to equal `rho_q`.

## M3 hard gate

Every future landing block must call dev/kun/fanin_gate.py with --check and
record the computed fan-in graph it used. No future landing block may rely
only on a hand-written scoped test list.

## Q300

Q300 remains advisor-gated by:
- `q300-binding`
- `wide-digest`
- `noninteractive`
- `q300-profile`
- `alternatives`


<!-- E1E2-A3-RELATION-BEGIN -->
## E1/E2 sourced theorem locator relation

The E1/E2 sourced theorem locator register does not alter the exact A3
transcript specification or the FS reduction applicability register.
No noninteractive forgery probability is established.
<!-- E1E2-A3-RELATION-END -->
