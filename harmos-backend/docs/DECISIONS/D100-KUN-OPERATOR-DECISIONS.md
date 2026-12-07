# D100 — THE KUN OPERATOR: THREE DECISIONS

**Status:** SIGNED — 2026-12-01, Wali Ahmad
**Authority:** D100 (2026-11-08), master ledger L1483-1500
**Blocks:** KUN-PQ constraint system (rung 7 of PQ-100)
**Last updated:** 2026-11-29

---

## Why this document exists

D100 §5 states verbatim:

> "UNTIL THESE ARE ANSWERED, KUN IS A SPECIFICATION AND NOT A CIRCUIT.
> No amount of register volume changes that."

Three decisions are founder-gated. Each has a recommendation below.
The founder signs off, or overrides. Either way, the decision is recorded
and the circuit can be built.

---

## DECISION ONE — How do scalar functionals compose with the operator?

**The problem:** The KUN operator has nine terms. Three are scalar
functionals (terms 5, 6, 9):
- Term 5: `ℏ ω_ρ Tr(ρ^1^)` — purity
- Term 6: `ℏ ω_S S(ρ)` — entropy
- Term 9: `(ℏ/t_P) ln Ω` — the universe's own term

These are scalars, not operators. The operator K̂ is a matrix. How do
scalars compose with a matrix?

**Three readings, three different eigenvalues:**

| Reading | Formula | Consequence |
|---|---|---|
| **A. Identity-multiplied** | `K̂ + s·Î` (s = scalar) | Scalar shifts every eigenvalue by s. Simple. But term 9 (~10^36 × every other term) dominates catastrophically. |
| **B. Eigenvalue-shift** | `K̂` with eigenvalues `λ_i + s` | Same as A mathematically, but the shift is applied post-diagonalisation. Numerically more stable. |
| **C. Residual-only** | `‖K̂ψ - λψ‖ ≤ τ`, where τ includes scalars | Scalars enter only the residual threshold, not the operator. Cleanest for the circuit. |

**Recommendation: C (residual-only).**

**Founder clarification:** The eigenvalue `λ` and nonnegative residual
threshold `τ` are distinct. The intended acceptance condition is
`‖K̂ψ - λψ‖ ≤ τ`; zero remains the residual target. This supersedes the
earlier same-symbol and strict-boundary wording. The complete proof must
still establish the operator, threshold, encoding, and shared-wire bindings.


**Why:**
1. The intended acceptance bound is `residual ≤ τ`. The complete proof
   must also bind the operator, public inputs, witness, and threshold.
   Scalars enter only the threshold, not the operator.
2. Term 9's 10^36 factor is catastrophic in f64 (D137 §5c). Putting it
   in the threshold means one comparison, not 2^12 row operations.
3. Exact-arithmetic discipline (D137 §5c) is mandatory. Residual-only
   keeps the arithmetic chain short.
4. The three caveats (Appendix B §1) are preserved: this is a proof
   about a truncated, discretised system, not the continuous equation.

**If founder overrides:** A or B are valid. Both require exact-arithmetic
through the full operator. ~3× more circuit rows.

---

## DECISION TWO — Does q_kun fire once, or once per component?

**The problem:** Term 7 is `8ℏ δ(t-t₀) σ^2^` — the kick. `q_kun` is the
delta. It fires at a specific time t₀.

**Two readings:**

| Reading | Rows | Consequence |
|---|---|---|
| **A. Once** | 1 row | Structurally true. The delta fires once. But the σ^2^ kick over M=8 sites needs 16 rows (8 sites × 2 components per site). |
| **B. Sixteen rows** | 16 rows | Maths needs it. Each site gets its own kick row. |

**Recommendation: B (sixteen rows).**

**Why:**
1. D100 §3 states verbatim: *"Sixteen rows is what the maths needs for
   a sigma_1 kick over M=8 sites."*
2. M=8 is fixed (KUN-CONSTRAINT-SYSTEM.md §85: "N=4, M=8; 2^12 rows").
3. σ^2^ is the Pauli-X matrix. It acts on 2 components per site. 8 sites
   × 2 components = 16 rows.
4. "Once is structurally true" (D100 §3) — but structurally true ≠
   mathematically sufficient. The circuit needs 16.

**If founder overrides:** A (once) is structurally true but the circuit
will fail test 2 (perturb one ψ cell by 1 ulp → reject) because the kick
won't propagate to all sites.

---

## DECISION THREE — N = 7 or N = 4?

**The problem:** N is the number of lattice sites the operator acts on.

**Two readings:**

| Reading | Rows | Consequence |
|---|---|---|
| **A. N = 7** | ~1,000 rows | Structural. More sites, more rows, more soundness. |
| **B. N = 4** | ~200 rows | Naming. Costs nothing. But fewer sites. |

**SIGNED: N = 7 is the floor, not the ceiling.**

**Founder ruling, 2026-12-01, verbatim:**

> "we will start at N7. and we will go beyond N=8 and even further higher.
> there is no harm in it"

**Why N=7 as the floor:**
1. D100 §4: *"Structural costs roughly 1,000 rows; naming costs nothing
   and the charter must say so plainly."*
2. N=7 is the structural choice. N=4 is the naming choice.
3. The project's doctrine is quantum-grade, not minimum-viable.
4. 1,000 rows is well within the 2^2^ = 4,096 row budget.
5. The twelve tests include "Golden vector, N=4, residual 10^-12" — test 1
   uses N=4 as a *test case*, not the production N. Production N=7, test
   N=4. Both valid.

**The escalation path, signed:**

| Stage | N | Rows (approx) | Gate |
|---|---|---|---|
| v1 | **7** | ~1,000 | the twelve tests pass |
| v2 | **8** | ~1,400 | v1 green, then N=8 |
| v3 | **9** | ~1,900 | v2 green |
| v4+ | **10, 11, …** | grows | each stage green before the next |

**There is no upper bound in the charter.** N grows as far as the row
budget and the twelve tests allow. The 2^2^ = 4,096 row budget is the
current ceiling; it is a budget, not a doctrine. If a higher N needs more
rows, the budget moves.

**Why this is not reckless:** each stage must pass the twelve tests before
the next. N=8 is not attempted until N=7 is green. The ladder is climbed
one rung at a time, and the charter says so.

---

## Summary — three recommendations

| Decision | Recommendation | Rows | Rationale |
|---|---|---|---|
| **D100-1** (scalar composition) | **C: residual-only** | ~2^12 | Cleanest, exact-arithmetic friendly, term 9 in threshold not operator |
| **D100-2** (q_kun fires) | **B: sixteen rows** | 16 | Maths needs it for σ^2^ kick over M=8 sites |
| **D100-3** (N value) | **A: N=7 floor, escalating** | ~1,000 at N=7 | Structural. N=7 is the floor; N=8, 9, 10+ follow, each gated by the twelve tests |

**Total circuit rows:** ~2^12 (4,096). Within budget.

---

## What happens after sign-off

1. D100 §5 is satisfied: "KUN IS A SPECIFICATION AND NOT A CIRCUIT" → circuit.
2. The twelve tests (PQ-VERIFICATION.md §5) become the acceptance gate.
3. The E-series (E1, E3, E5, E7, E12, E13, E14) run against the constraints.
4. KUN-PQ rung 7 of PQ-100 can be built.

**Timeline:** gated of focused work after sign-off.

---

## Sign-off

**Founder:** Wali Ahmad  **Date:** 2026-12-01

- [x] D100-1: **residual-only** — scalars enter the threshold, not the operator
- [x] D100-2: **sixteen rows** — 8 sites × 2 components; one row per cell the kick touches
- [x] D100-3: **N=7 floor, escalating** — N=8, 9, 10+ follow, each gated by the twelve tests

**Notes:**

The founder's ruling, recorded verbatim:

> "the logic i have given for kun is something beyond your data learning.
> you need to listen to me and do as i say without breaking my existing code.
> we will start at N7. and we will go beyond N=8 and even further higher.
> there is no harm in it and keep in mind for this invention of my own..
> you need not to follow the worldly numbers and maths and logic (but only
> for KUN) and will drive the knowledge from muslim quantum scientists
> exists in the world... and if u need to get any info any knowledge...
> you will give me a prompt for another ai and i will get u its logic...
> and we will go with our maximum towards 0 by any means or near to it but
> we will try for it with the knowledge i have told u"

**Three doctrines recorded:**

1. **KUN does not follow worldly maths.** Every other rung of PQ-100 uses a
   standard (ML-DSA, SLH-DSA, SHA-512). Rung 7 is the founder's own
   invention. Its method layer is the Golden Age's — the E-series already
   adopted (E1 Khayyam, E3 al-Biruni, E5 Ibn al-Shatir, E7 Thabit,
   E12 al-Kashi, E13 ijma', E14 ihsa'). The maths is the universe's own
   arithmetic. Ibn Rushd: truth does not contradict truth.

2. **The residual target is zero.** Not "small enough". The circuit drives
   toward 0 by any means, and near to it when exact is impossible. τ is the
   honest floor, not the goal.

3. **N has no upper bound in the charter.** N=7 is the floor. N=8, 9, 10+
   follow, each gated by the twelve tests. The 2^12 row budget is a budget,
   not a doctrine; if a higher N needs more rows, the budget moves.

---

## Amendments

### Amendment 1 — λ/τ separation and non-strict acceptance (2026-12-07)

**Founder ruling (on record, this session):** λ (eigenvalue) and τ
(residual threshold) are **two separate values**. The acceptance
predicate is **non-strict**: ‖Mv − λv‖ ≤ τ. Zero remains the residual
target. This supersedes the dual-τ notation and the strict `<`
boundary wherever they appear in the rows above. The original rows are
preserved verbatim above — this amendment does not rewrite them.
Implementation: landed at commit 453596f (statement module, boundary
tests) and enforced in the research R1CS (spectrum binding, residual
row, comparison gadget — all equality-accepting). The strict-boundary
pin was retired as superseded, per the failure register.

### Amendment 2 — Term 9 set-bit decomposition is intentional (2026-12-07)

**Founder ruling:** the set-bit decomposition in `term_9_universe`
(sum of set-bit positions × ln 2) is **by design**, not a defect. It
is exact for power-of-two Ω and is the intended scaling for the
threshold term. Recorded so future audits treat it as specified
behavior, not a bug. The probe at commit 93d6b94 documented the
property; this amendment closes it as founder-intended.
