# KUN integrity harness — fan-in, challenge registry, ownership

_Recorded 2026-12-10. Tool: `dev/kun/integrity_harness.py` (untracked,
deliberately NOT under `tests/` so pytest never collects it and it can never
turn a green gate red)._

## 1. Why it exists

The K6-B1 handoff failed in a specific, repeatable way: the predecessor ran
the tests they *thought* were relevant and recorded `B3_BATTERY: GREEN`, while
`tests/test_kun_b3_recursion.py` and `tests/test_kun_recursion_induction.py`
— both of which import `batched` — were failing with `alphas_fs`.

Two questions must be answered **mechanically**, not by judgement:

1. *If I touch module X, which tests must I run?*
2. *Is the same named challenge derived from the same inputs everywhere?*

## 2. PART A — module to test fan-in (WORKS)

AST import graph over `src/` plus every `tests/*.py`, including
`importlib` / `spec_from_file_location` string targets.

Measured 2026-12-10:

| Touch | Transitive closure | Fan-in tests |
|---|---|---|
| `src/harmos/lib/kun/batched.py` | 1 module | **12** |
| `src/harmos/lib/kun/recursion.py` | 5 modules | **32** |
| `src/harmos/lib/kun/batched_r1cs.py` | 4 modules | **30** |

The `batched.py` list **contains both files the predecessor skipped**:
tests/test_kun_b3_recursion.py
tests/test_kun_recursion_induction.py

**Stated limitation:** 65 test files import no indexed source module (mostly
`sys.path` manipulation and computed dynamic loads). They appear as "orphan
tests" and the graph cannot see them. `test_kun_circuit_composition.py` is
one of them and has 26 `rho` hits, so it very likely touches `batched`
invisibly. **Fan-in is a FLOOR, not a ceiling.** Widening the detector is
queued.

## 3. PART B — challenge-site registry (DETECTOR, not yet a gate)

See `docs/DECISIONS/KUN-CHALLENGE-SITE-REGISTRY.md` for the full table and
the honest false-positive analysis. Summary: 15 Python + 10 Rust sites,
2 tags, **cross-role divergence confirmed on `kun/batch/alpha`** — the
`alphas_fs` defect caught with no tests and no running code.

## 4. PART C — prover/verifier pairs (SCOPED, fixed 2026-12-10)

The first version scanned the whole app and produced noise
(`_validate_billing_payload`, `_check_seal_quota`, …). It is now scoped to
`src/harmos/lib/kun/` and to real prover/verifier pairs. **No PART C numbers
are published until the scoped version has been run and read.**

## 5. PART D — dirty-file ownership (M5)

Compares `git status --short` against a claim file
(`docs/collab/claims/<session>.json`). Any dirty path not in the claim file
is reported as possibly owned by another session.

## 6. PART E — optional execution

`--run` executes the computed fan-in set. Requires the CI env to be sourced
first (the `SECRET_KEY` pydantic artifact).

## 7. Standing mechanisms (founder-approved 2026-12-10)

| ID | Mechanism | Status |
|---|---|---|
| **M1** | One derivation function per challenge tag; prover and verifier both import it | Approved; lands after K6-B1 |
| **M3** | Touch fan-in, not "affected tests" | **Working** (PART A) |
| **M4** | No red-gate handoffs — a session that cannot land green reverts to the last green commit before handing off | Approved; rule, not code |
| **M5** | File claims — `docs/collab/claims/<session>.json`, checked by every block's preflight | Approved; PART D |

## 8. Usage
python dev/kun/integrity_harness.py
python dev/kun/integrity_harness.py --touch src/harmos/lib/kun/batched.py
python dev/kun/integrity_harness.py --touch src/harmos/lib/kun/batched.py --run
python dev/kun/integrity_harness.py --claims docs/collab/claims/mine.json
python dev/kun/integrity_harness.py --registry dev/kun/challenge_registry.json

Reports: `/tmp/kun_integrity/integrity.{json,txt}`.


<!-- M3-FANIN-GATE-BEGIN -->
## M3 fan-in graph hard gate

`dev/kun/fanin_gate.py` is now the hard gate for computing affected tests.
The existing integrity harness remains the read-only inventory and ownership
helper; the new tool is the enforceable scoped-test gate.
<!-- M3-FANIN-GATE-END -->
