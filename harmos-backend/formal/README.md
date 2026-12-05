# Harmos Formal Verification (K3)

## What is proven

### Lean 4 (`formal/lean/`)

| Theorem | Statement | Status |
|---|---|---|
| `P_prime` | 2130706433 is prime | proven (native_decide) |
| `F_card` | \|F\| = P | proven |
| `fold_completeness` | if both originals satisfy, the folded satisfies for every r | proven |
| `fold_soundness` | if i1 satisfies and the folded satisfies at r ≠ 0, i2 satisfies | proven |
| `badChallenges_eq_singleton` | the only bad challenge is r = 0 | proven |
| `badChallenges_card_le_one` | at most 1 bad challenge | proven |
| `fold_chain_error` | over N-1 folds (N ≤ 8), error < 2^-28 | proven |

### EasyCrypt (`formal/easycrypt/`)

| Lemma | Statement | Status |
|---|---|---|
| `fold_complete` | the fold is complete | proven (ring) |
| `fold_sound` | the fold is sound at r ≠ 0 | proven (smt) |
| `challenge_deterministic` | the FS challenge is deterministic | axiom |
| `challenge_binding` | the FS challenge is bound to the transcript | axiom |

## What is assumed

- The hash function (BLAKE3) is collision-resistant — a computational
  assumption, not a theorem.
- The Fiat-Shamir transform is secure in the random oracle model — a
  standard assumption.
- The FRI soundness (124.83 bits) is the outer proof's claim, not
  re-proven here.

## How to check

```bash
cd formal/lean
lake exe cache get
lake build

cd ../easycrypt
easycrypt check kun_fold.ec kun_transcript.ec
The bridge
formal/lean/Harmos/Kun/Bridge.lean asserts the same test vectors as
tests/test_kun_formal_bridge.py. Both are checked independently, so a
divergence in either the formalization or the implementation is caught.
