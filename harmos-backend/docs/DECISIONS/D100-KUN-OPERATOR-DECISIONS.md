# D100 — THE KUN OPERATOR: THREE DECISIONS

**Status:** AWAITING FOUNDER SIGN-OFF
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
| **C. Residual-only** | `‖K̂ψ - τψ‖` where τ includes scalars | Scalars enter only the residual threshold, not the operator. Cleanest for the circuit. |

**Recommendation: C (residual-only).**

**Why:**
1. The circuit attests `residual < τ`. The residual is the only thing
   that matters for soundness. Scalars in the threshold, not the operator.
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

**Recommendation: N = 7.**

**Why:**
1. D100 §4: *"Structural costs roughly 1,000 rows; naming costs nothing
   and the charter must say so plainly."*
2. N=7 is the structural choice. N=4 is the naming choice.
3. The project's doctrine is quantum-grade, not minimum-viable. N=7 is
   more quantum-grade.
4. 1,000 rows is well within the 2^12 = 4,096 row budget.
5. The twelve tests (PQ-VERIFICATION.md §5) include "Golden vector, N=4,
   residual 10^-12" — test 1 uses N=4 as a *test case*, not the
   production N. Production N=7, test N=4. Both valid.

**If founder overrides:** N=4 is valid. The circuit is smaller, faster,
and test 1 already uses N=4. But the charter must say "N=4, naming
choice" plainly, not pretend it's structural.

---

## Summary — three recommendations

| Decision | Recommendation | Rows | Rationale |
|---|---|---|---|
| **D100-1** (scalar composition) | **C: residual-only** | ~2^12 | Cleanest, exact-arithmetic friendly, term 9 in threshold not operator |
| **D100-2** (q_kun fires) | **B: sixteen rows** | 16 | Maths needs it for σ^2^ kick over M=8 sites |
| **D100-3** (N value) | **A: N=7** | ~1,000 | Structural, quantum-grade, within 2^12 budget |

**Total circuit rows:** ~2^12 (4,096). Within budget.

---

## What happens after sign-off

1. D100 §5 is satisfied: "KUN IS A SPECIFICATION AND NOT A CIRCUIT" → circuit.
2. The twelve tests (PQ-VERIFICATION.md §5) become the acceptance gate.
3. The E-series (E1, E3, E5, E7, E12, E13, E14) run against the constraints.
4. KUN-PQ rung 7 of PQ-100 can be built.

**Timeline:** 2–3 months of focused work after sign-off.

---

## Sign-off

**Founder:** ___________________________  **Date:** ___________

- [ ] D100-1: residual-only (recommended) / identity-multiplied / eigenvalue-shift
- [ ] D100-2: sixteen rows (recommended) / once
- [ ] D100-3: N=7 (recommended) / N=4

**Notes:**
