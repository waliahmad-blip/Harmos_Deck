# KUN D97 — the `dt` founder slot: resolved as DEAD CODE

_Recorded 2026-12-10 from a read-only trace of every `dt` / `FOUNDER_SLOT`
occurrence under `src/harmos`. Nothing in this document changes code._

## 1. The question

`src/harmos/lib/kun/kun_operator_adapter.py` carries:
#: D97 founder slots — provisionally filled, LOUDLY. If a key appears
#: here, the adapter logs that its value is a placeholder awaiting the
#: founder's signed ruling.
FOUNDER_SLOT_DEFAULTS: dict[str, float] = {
"dt": 1.0,
}

The founder mandate is zero placeholders. This entry looked like a live
placeholder shipping a made-up number into the operator the whole proof
system is built on. It is not.

## 2. Finding: `dt` is not a parameter of the operator

| Check | Result |
|---|---|
| Lines in `section1_operator.py` mentioning `dt` | **zero** |
| Keys `assemble_operator` reads | `laplacian_coeff, w0, w1, free_entries, m_sites, kick, g1, g2, g3, s1, s2, s3, a1, a2` — no `dt` |
| `_params_from_main_block()` returns | exactly those 13 keys — no `dt` |
| `dt` reaches any wire / canonical / statement | **0 lines** |
| `dev/kun/k6_first_box_results.json` mentions `dt` | **False** |

`default_params` runs:
for k in FOUNDER_SLOT_DEFAULTS:
if k in params: # <-- never True: params has no "dt"
logger.warning(...) # <-- never fires
params[k] = ... # <-- never executes

The module docstring already says it: *"provisions founder slots (D97: dt)
LOUDLY **if they ever appear**"*. They never appear. The branch is
unreachable.

## 3. Why it exists

`dt` belongs to **term 1 (time, constant — hbar/dt)**. `section1_operator.py`'s
docstring states that under D100-1 (residual-only) four terms enter the
threshold, **not** the operator: term 1 (time), term 5 (purity), term 6
(entropy), term 9 (universe). The operator has five terms: 2, 3, 4, 7, 8.

So `dt` is a founder slot for a term that is **architecturally excluded from
the operator**. `docs/collab/HANDOFF.md` records it as *"unset in every
document — a founder slot"*. It was never wired because it was never in scope.

## 4. Two real defects in the mechanism

**4.1 Latent type bug.** `FOUNDER_SLOT_DEFAULTS` is typed
`dict[str, float]`, but `assemble_operator(n, params: Dict[str, int])` takes
ints and `kb_reduce`s every coefficient. If the slot ever activated, `1.0`
would flow into `SparseMatrix.add_entry` and be stored as a **float** in a
KoalaBear field-element dict.

**4.2 A vacuous test.** `tests/test_kun_b2m4_operator_adapter.py`:
if "dt" in keys:
assert "dt" in ad.FOUNDER_SLOT_DEFAULTS

`dt` is never in `keys`, so the assert never runs. The test passes without
testing anything — the same shape as the Link-8 lesson (an honest-path test
that never asserts verification).

## 5. Recommendation (NOT applied — needs a founder ruling)

1. Delete the dead `"dt": 1.0` entry.
2. Record D97 as: *"term 1 is excluded from the operator per D100-1; `dt` is
   therefore not an operator parameter."*
3. If term 1 is ever ruled into scope, `dt` must be added to
   `assemble_operator`'s parameter surface as an **int** and
   `FOUNDER_SLOT_DEFAULTS` must not be resurrected as a float.
4. Fix the vacuous test in `test_kun_b2m4_operator_adapter.py` — either
   assert the mechanism is absent, or delete the conditional.

## 6. Adjacent finding (cosmetic)

`kun_operator_adapter.py` `sparse_to_dense`:
if dim := M.shape[0]:
_ = dim

A walrus assignment whose value is immediately discarded. No effect.

## 7. What this document does NOT claim

* It does not claim `dt` is unimportant to the *physics*. It claims `dt` is
  not consumed by `assemble_operator` today, and therefore cannot affect the
  assembled operator, the certified `sigma_max = 0.0625`, or the residual
  bound `16/15` in `dev/kun/k6_first_box_results.json`.
* It does not change any code. The adapter is outside the K6-B1 patch set.

<!-- D97-DEAD-CODE-LANDED -->
## Landed

The dead founder-slot mechanism was removed, the vacuous conditional test
was replaced by a real assertion that no founder slot remains, and the
unused walrus in `sparse_to_dense` was deleted. D97 `dt` remains absent from
`assemble_operator`; if term 1 ever enters the operator, `dt` must be added as
an integer parameter.
<!-- /D97-DEAD-CODE-LANDED -->
