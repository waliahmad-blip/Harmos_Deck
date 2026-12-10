# KUN K6-B1 verifier hardening

Landed by M3B. Executable pins live in
`tests/test_kun_k6b1_verifier_hardening.py`.

## Enforced now

* duplicate `idx0` rejected with `idx_duplicate` (Python + Rust);
* `q < 1` and `q > n0` raise instead of hanging;
* `chain_roots` carries exactly `r` roots; the terminal unopened root is off-wire;
* malformed Merkle side bytes rejected; `SIDE_P` promotion is an explicit no-op;
* `round_roots` binding profile pinned: only `round_roots[r-1]` is bound by `final_root`;
* recursion `chain_roots[0]` is bound to `outer_roots[0]` (`chain_base`);
* Rust `verify_inner` matches Python's per-query rho chain-consistency fallback;
* Rust doctest LaTeX de-indented; `cargo test` green;
* unified security boundary ledger replaces the two old ledger files;
* D97 `dt` founder slot removed as dead code; its vacuous test replaced;
* advisor status spans fixed for table rendering and all raw glyphs wrapped.

## Honest scope

Hard rho_q binding to `idx0` is NOT landed in this milestone. `verify_inner`
currently enforces chain consistency for the witness rho variable, not the
full FS recomputation from a statement-carried `idx0`. That remains the next
K6-B1 recursion hardening item.
