# KUN FS challenge-site registry — the `alphas_fs` detector

_Recorded 2026-12-10. Produced by `dev/kun/integrity_harness.py` PART B.
Companion to `docs/DECISIONS/KUN-CHALLENGE-DISCIPLINE.md` and
`docs/collab/challenge_sites_inventory.json`._

## 1. Why this exists

The K6-B1 `alphas_fs` defect was **not a logic error**. It was two
independent implementations of the same named quantity — "the fold alphas" —
deriving it from different inputs, with no shared function and no test
comparing them:

* `recursion.alphas_of(pr, qp)` derived from `qp.chain_roots`
* `recursion.verify_inner` derived from `s.outer_roots`

Every honest certificate was rejected. Seven of ten baseline failures.

The same shape is latent in `batched_r1cs.witness_from_query`, which carries
**three** alpha derivations (`chain_roots` / caller-supplied / `outer_roots`).

## 2. Measured registry (2026-12-10)

* Python challenge sites: **15**
* Rust challenge sites: **10**
* Distinct domain tags: **2** (`kun/batch/alpha`, `kun/batch/rho`)

### 2.1 `kun/batch/alpha` — 14 sites, 9 enclosing functions

| Role | Site | Input |
|---|---|---|
| prover | `batched.py:253` `batched_prove` | `roots[-1]` (global chain) |
| prover | `batched.py:278` `batched_prove` | `chain_roots_q[-1]` (per-query chain) |
| **verifier** | `batched.py:334` `batched_verify` | `roots[k]` (global) — **dead, removed by K6-B1** |
| verifier | `batched.py:376` `batched_verify` | `qp.chain_roots[k]` (per-query) |
| prover | `batched_r1cs.py:212` `witness_from_query` | `chain_roots[k]` |
| prover | `batched_r1cs.py:224` `witness_from_query` | `roots[k]` — **third fallback branch** |
| prover | `recursion.py:100` `alphas_of` | `roots[k]` (= `chain_roots` when present) |
| **verifier** | `recursion.py:199` `verify_inner` | `s.outer_roots[k]` — **THE DEFECT** |
| test | `recursion.rs:252` `fixture` | `roots[k]` |
| prover | `accumulate.rs:111` `fs_alphas` | `roots[k]` |
| prover | `batched.rs:323` `prove` | `roots.last()` |
| prover | `batched.rs:366` `prove` | `chain_roots_q.last()` |
| verifier | `batched.rs:516` `verify` | `qp.chain_roots[k]` |
| **verifier** | `recursion.rs:198` `verify_inner` | `s.outer_roots[k]` — **THE DEFECT (Rust)** |

**Cross-role divergence confirmed.** No prover shape matches any verifier
shape for this tag. `recursion.py:199` and `recursion.rs:198` are the two
lines the K6-B1 landing block patches.

### 2.2 `kun/batch/rho` — 11 sites, 7 enclosing functions

| Role | Site | Arity |
|---|---|---|
| prover | `batched.py:243` `batched_prove` | 2-arg (base rho) |
| prover | `batched.py:268` `batched_prove` | 3-arg (per-query rho_q) |
| verifier | `batched.py:328` `batched_verify` | 2-arg |
| verifier | `batched.py:345` `batched_verify` | 3-arg |
| prover | `batched_r1cs.py:202` `witness_from_query` | 3-arg |
| other | `k6_linked_mode.py:50` `build_linked_chain` | 2-arg |
| prover | `recursion.py:160` `prove_inner` | 3-arg |
| prover/verifier | `batched.rs:306/346/449/478` | 2-arg and 3-arg |

**Arity split under one tag.** The 2-arg base rho and the 3-arg per-query
rho_q share the domain tag `kun/batch/rho` and differ only in arity. This is
**not** a collision — `root0` is a fixed 64 bytes, so
`H(tag || root0)` and `H(tag || root0 || idx0_be32)` are unambiguous
concatenations. It is, however, a **discipline item**: two distinct
challenges under one tag is exactly what
`KUN-CHALLENGE-DISCIPLINE.md` exists to govern, and it should be recorded
there explicitly rather than left implicit.

## 3. Honest limitation of the detector

PART B compares **normalised text, not semantics**. It has false positives:

* `roots[-1]` at round `k` and `roots[k]` are semantically identical (the
  prover's `roots` has `k+1` entries at that point) but textually different.
  The harness maps `[-1]` to `[k]` to reduce this, but the general case is
  not solvable textually.
* Legitimate role differences (base rho vs per-query rho_q) look like
  divergence.

**Therefore PART B is a DETECTOR, not a gate.** A hard gate requires a
**declared canonical form per tag per role** — which is mechanism M1.

## 4. M1 — the fix that makes the class impossible

Approved by the founder 2026-12-10. To land AFTER K6-B1 is green.

New module `src/harmos/lib/kun/challenge_sites.py` exposing exactly:
rho_base(root0) -> int # 2-arg, tag kun/batch/rho
rho_q(root0, idx0) -> int # 3-arg, tag kun/batch/rho
alpha_qk(chain_roots, k) -> list[int] # tag kun/batch/alpha

Both provers and both verifiers, in **both languages**, call these and
nothing else. The registry then becomes enforceable: every site must resolve
to one of three functions, and a test asserts the site count per tag.

Sequenced after K6-B1 because the K6-B1 block already patches the affected
lines with verified anchors; bolting a refactor into it would invalidate them.

## 5. How to reproduce
python dev/kun/integrity_harness.py --touch src/harmos/lib/kun/batched.py --touch src/harmos/lib/kun/recursion.py --touch src/harmos/lib/kun/batched_r1cs.py

Reports land in `/tmp/kun_integrity/`. With `--registry
dev/kun/challenge_registry.json` the declared-form gate activates; that file
does not exist yet (it is M1's deliverable).

<!-- M4-HARD-RHO-BINDING-BEGIN -->
## M4 addendum

The 3-argument `kun/batch/rho` challenge is now hard-bound by `verify_inner` to
a statement-carried canonical `idx0`. The 2-argument base rho remains bound to
`outer_roots[0]`. The former chain-consistency fallback is retired.
<!-- M4-HARD-RHO-BINDING-END -->

<!-- M1-SHARED-CHALLENGE-BEGIN -->
## M1 addendum — shared derivation module landed

Python and Rust production FS challenge draws now delegate to
`challenge_sites` modules. The registry file is
`dev/kun/challenge_registry.json`. The hard gate is
`tests/test_kun_challenge_sites.py`. No Q300 red gate is flipped.
<!-- M1-SHARED-CHALLENGE-END -->
