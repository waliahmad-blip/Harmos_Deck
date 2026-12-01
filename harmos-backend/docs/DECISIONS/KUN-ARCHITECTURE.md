# KUN-PQ — THE COMPLETE ARCHITECTURE

**Status:** MAP — every piece, every dependency, every open question.
**Authority:** the founder. This document is a record, not law.
**Last updated:** 2026-12-01

---

## 0. Why this document exists

KUN-PQ is rung 7 of PQ-100 — the only rung that is the founder's own
invention. Every other rung uses a standard. This one is the equation the
founder wrote, and the circuit that proves it.

It has nine terms, six R1CS sections, twelve acceptance tests, five method
phases, and seven Golden Age techniques. Built piece by piece without a map,
a piece gets forgotten. This is the map.

**Nothing is built after this without a line in it.**

---

## 1. The nine terms

The KUN operator has nine terms. Under D100-1 (residual-only), three are
scalars that enter the threshold, not the operator. So the operator has six
terms, and the threshold has three.

| # | Term | Type | Status | Where |
|---|---|---|---|---|
| 1 | `J·s` | operator | **REAL** | `section1_operator.py:term_1_js` |
| 2 | *(read from docs)* | operator | **PLACEHOLDER** | `section1_operator.py:term_2` |
| 3 | *(read from docs)* | operator | **PLACEHOLDER** | `section1_operator.py:term_3` |
| 4 | *(read from docs)* | operator | **PLACEHOLDER** | `section1_operator.py:term_4` |
| 5 | `ℏω_ρ Tr(ρ^1^)` | **scalar** | threshold | `scaling.py` |
| 6 | `ℏω_S S(ρ)` | **scalar** | threshold | `scaling.py` |
| 7 | `8ℏδ(t−t₀)σ^1^` | operator | **REAL** | `section1_operator.py:term_7_kick` |
| 8 | *(read from docs)* | operator | **PLACEHOLDER** | `section1_operator.py:term_8` |
| 9 | `(ℏ/t_P) ln Ω` | **scalar** | threshold | `scaling.py` |

**The founder corrects terms 2, 3, 4, 8.** Until then they are diagonal
placeholders — structurally valid, mathematically wrong.

**Term 9 is ~10^36 × every other term.** No field holds it. The scaling
layer (§5) is mandatory.

---

## 2. The six R1CS sections

| Section | What | Mult gates (n=7) | Depends on | Status |
|---|---|---|---|---|
| **1** | Operator assembly (linear) | ~0 | the nine terms | **DONE** (placeholders) |
| **2** | Power sums via Leverrier–Faddeev | ~2,400 | Section 1 | **NEXT** |
| **3** | Newton identities | ~36 | Section 2 | not started |
| **4** | Root + eigenpair residual | ~144 | Sections 1, 3 | not started |
| **5** | Fixed-point range discipline | dominating | the field, the scaling | not started |
| **6** | Convergence certificates | ~few dozen | Sections 4, 5, the method | not started |

**Section 2 is next.** It computes the power sums `p_k = Tr(K̂^k)` via the
Leverrier–Faddeev recursion. At n=7 that is ~2,400 mult gates — the largest
single section. It is the al-Karaji trade: linear accumulation replacing
determinantal explosion.

**Section 5 is the dominating cost.** It is field-dependent. KoalaBear is
31-bit, so range checks are limbs, not lookups. The scaling layer lives here.

---

## 3. The field

| Piece | Choice | Why |
|---|---|---|
| Base field | **KoalaBear** (2^31 − 2^24 + 1) | 31-bit, two limbs per 64-bit word, sixteen per AVX-512 lane. Plonky3 native. Athena Consortium validated. |
| Challenge extension | degree-4 | ~124-bit composite soundness. The ceiling, documented honestly. |
| Commitment | SHA-512 as a **bytes oracle** | Hash canonical bytes, never pack into field elements. Digest geometry is then field-independent. |
| Setup | transparent, no SRS | FRI-class. The property that makes KUN-PQ "the only rung with unconditional soundness". |
| Runner-up | Mersenne31 | Switch only if Circle STARK arithmetization is adopted. |

**What depends on the field:** the challenge-space cap (a Fiat–Shamir error
can never drop below inverse-extension-field-size), and the range-check cost
in Section 5.

**What does not:** the QROM soundness argument. That lives in SHA-512 and
FRI structure, not in the prime.

---

## 4. The scaling layer

**The problem:** term 9 is `(ℏ/t_P) ln Ω` — roughly 10^36 × every other
term. Under residual-only, it enters the threshold. The residual
`‖K̂ψ − τψ‖` is then ~10^36,^ dominated by τ.

**No field holds 10^36.** KoalaBear max ~2×10^9. Goldilocks max ~1.8×10^19.
A 128-bit field holds it but forfeits every optimized library.

**The fix is al-Kashi's move, not a different field.** Bound each of the nine
terms separately, divide by an explicit scale, combine honestly. The residual
is computed in fixed-point with a declared scale. Term 9's 10^36 becomes a
scale multiplier, not a field element.

**This is mandatory regardless of field.** Goldilocks does not solve it. A
128-bit field does not solve it. Only explicit scaling does.

**Where it lives:** `scaling.py` (Python) and `scaling.rs` (Rust). Section 5
consumes it.

---

## 5. The Method of Ascending Certificate

Five phases, each from a Golden Age scholar. This is how the residual is
driven toward zero — not "small enough", toward zero.

| Phase | Scholar | What | Where |
|---|---|---|---|
| 1 | Al-Biruni + Al-Kashi | Establish the floor. `R_floor = ε_trunc + ε_accum + ε_quant + ε_blind`, derived symbolically before run #1. | `method.py:establish_floor` |
| 2 | Ibn al-Haytham | Choose the descent axes. Rank the 16 parameters by decoupled sensitivity. One equivalence class per step. | `method.py:choose_axes` |
| 3 | Al-Khwarizmi | Descend with verifiable increments. Every update emits a descent certificate. The descent lemma IS the muqabala. | `method.py:descend` |
| 4 | Al-Kashi | Bound each step's quality. Running interval `[R_lo, R_hi]`. Convergence requires `R_hi` shrinking monotonically. | `method.py:bound_step` |
| 5 | Thabit + Khayyam + Al-Karaji | Certify arrival. Stationarity + provenance + optimality gap, emitted jointly as one ZK proof. | `method.py:certify` |

**The distinction that matters:** a stopped iterate satisfies `R ≈ small`
today. A converged iterate proves stationarity, provenance, and optimality
gap. That statement is a theorem, not a stopwatch reading.

---

## 6. The seven Golden Age techniques

| # | Scholar | Technique | Where it lands |
|---|---|---|---|
| 1 | Al-Khwarizmi | al-jabr wa'l-muqabala — every step locally checkable | R1CS discipline: each gate closes on its own inputs. The residual between rows is the muqabala residue, passed explicitly. |
| 2 | Ibn al-Haytham | controlled variation, one parameter at a time | `method.py:choose_axes` — rank by sensitivity, vary the stiffest independent axis first. |
| 3 | Al-Biruni | error bound computed BEFORE trust | `method.py:establish_floor` — `R_floor` derived symbolically. |
| 4 | Al-Kashi | per-step interval bounds | `scaling.py` + `method.py:bound_step` — bound each term separately, prove cancellation. |
| 5 | Omar Khayyam | the rank test | `section4_eigenpair.py` — Jacobian rank over sampled witnesses. Nullspace = forgery surface. |
| 6 | Thabit ibn Qurra | interval provenance | `method.py:certify` — every constant derived or attacked-out. |
| 7 | Al-Karaji | sums of powers replacing determinants | `section2_leverrier.py` + `section3_newton.py` — Newton's identities, O(n²) not O(n³). |

---

## 7. The twelve tests

The acceptance gate. Enumerated in `KUN-PQ-TWELVE-TESTS.md`, signed
2026-12-01.

| # | Test | Expect | Where |
|---|---|---|---|
| 1 | Golden vector, **N=7**, residual 10^-12 | accept | `test_kun_twelve.py` |
| 2 | Perturb one ψ cell by 1 ulp | reject | `test_kun_twelve.py` |
| 3 | Set ⟨φ\|ψ⟩ = 1+ε | reject | `test_kun_twelve.py` |
| 4 | Pure state (ρ=\|ψ⟩⟨ψ\|) | terms 5, 6 constant | `test_kun_twelve.py` |
| 5 | Ω = 1 | ln Ω = 0 | `test_kun_twelve.py` |
| 6 | Negative λ_i | reject | `test_kun_twelve.py` |
| 7 | λ_i not summing to 1 | reject | `test_kun_twelve.py` |
| 8 | Non-Hermitian ρ | reject | `test_kun_twelve.py` |
| 9 | τ too small | reject | `test_kun_twelve.py` |
| 10 | All 16 parameters varied ±10% | no panic, only residual change | `test_kun_twelve.py` |
| 11 | SHA-512 inside FRI commitment layers | 64-byte digests | `test_kun_twelve.py` |
| 12 | No SRS anywhere; transparent setup | zero SRS artifacts | `test_kun_twelve.py` |

**Test 1 uses N=7**, the production floor. N=4 is kept as the smallest
sub-case so the circuit can be checked by hand before it is checked at scale.

---

## 8. The file tree

### Python — the reference
src/harmos/lib/kun/
├── init.py # exports DONE
├── field.py # KoalaBear arithmetic TODO
├── sparse.py # SparseMatrix TODO
├── section1_operator.py # operator assembly DONE (placeholders)
├── section2_leverrier.py # power sums NEXT
├── section3_newton.py # Newton identities TODO
├── section4_eigenpair.py # root + eigenpair residual TODO
├── section5_range.py # fixed-point range TODO
├── section6_certificates.py # convergence certificates TODO
├── scaling.py # term 9's 10^36 scaling TODO
└── method.py # the 5-phase method TODO

**Note:** `field.py` and `sparse.py` are currently inside
`section1_operator.py`. They move out when Section 2 needs them.

### Rust — the prover
harmos-kun-rs/
├── Cargo.toml # pyo3, serde DONE
├── src/
│ ├── lib.rs # pyo3 bridge DONE
│ ├── field.rs # KoalaBear DONE
│ ├── sparse.rs # SparseMatrix DONE
│ ├── operator.rs # Section 1 DONE (placeholders)
│ ├── leverrier.rs # Section 2 NEXT
│ ├── newton.rs # Section 3 TODO
│ ├── eigenpair.rs # Section 4 TODO
│ ├── range.rs # Section 5 TODO
│ ├── certificates.rs # Section 6 TODO
│ ├── scaling.rs # term 9 scaling TODO
│ ├── method.rs # 5-phase method TODO
│ └── bin/
│ └── kun_diff.rs # CLI DONE
└── tests/
└── differential.rs # Rust-side differential TODO

### Tests — the gate
tests/
├── test_kun_section1_differential.py # DONE — 7 passed
├── test_kun_section2_differential.py # NEXT
├── test_kun_section3_differential.py # TODO
├── test_kun_section4_differential.py # TODO
├── test_kun_section5_differential.py # TODO
├── test_kun_section6_differential.py # TODO
├── test_kun_scaling.py # TODO
├── test_kun_method.py # TODO
└── test_kun_twelve.py # TODO — the acceptance gate

---

## 9. The build order

Each section is built, tested, and committed before the next. No section is
started until the previous one is green in both languages.

| Order | Section | Gate |
|---|---|---|
| 1 | Section 1 — operator assembly | **DONE** — 7 differential tests pass |
| 2 | **Founder corrects terms 2, 3, 4, 8** | the placeholders become real |
| 3 | Section 2 — Leverrier–Faddeev | differential test, n=1..7 |
| 4 | Section 3 — Newton identities | differential test, n=1..7 |
| 5 | Section 4 — eigenpair residual | differential test, n=1..7 |
| 6 | Scaling layer | term 9's 10^36 handled |
| 7 | Section 5 — range discipline | differential test, field-dependent |
| 8 | Section 6 — convergence certificates | differential test |
| 9 | The Method of Ascending Certificate | 5 phases, each tested |
| 10 | The twelve tests | the acceptance gate |

**Step 2 is the founder's.** Nothing after it is real until the terms are
corrected.

---

## 10. The differential pattern

Same shape as `canonical_json_bytes` and `RevocationList`:

| Layer | Language | Role |
|---|---|---|
| Spec | Python | readable, auditable, the reference |
| Prover | Rust | fast, ships, the thing that runs |
| Differential | Python calls Rust | proves they agree byte-for-byte |

**A mismatch names the input.** The test says which n, which params, which
entry differs. A divergence is found here, not in a proof.

**The CLI comparison is the honest one.** `kun-diff` prints JSON, the Python
reference prints the same, the two are compared as dicts — no pyo3 in the
loop. If they agree there, the bridge is a thin wrapper, not a second
implementation.

---

## 11. The N escalation ladder

| Stage | N | Rows (approx) | Gate |
|---|---|---|---|
| v1 | **7** | ~1,000 | the twelve tests pass |
| v2 | **8** | ~1,400 | v1 green |
| v3 | **9** | ~1,900 | v2 green |
| v4+ | **10, 11, …** | grows | each stage green before the next |

**No upper bound in the charter.** The 2^12 row budget is a budget, not a
doctrine. If a higher N needs more rows, the budget moves.

**Each stage must pass the twelve tests before the next.** The ladder is
climbed one rung at a time.

---

## 12. What is placeholder vs real

| Piece | Status | What makes it real |
|---|---|---|
| Term 1 (`J·s`) | **REAL** | — |
| Term 7 (the kick) | **REAL** | — |
| Terms 2, 3, 4, 8 | **PLACEHOLDER** | the founder reads the docs and corrects them |
| Section 1 | **REAL** (with placeholders) | the terms corrected |
| Sections 2–6 | **NOT STARTED** | built in order |
| The field | **DECIDED** | KoalaBear, degree-4, SHA-512 oracle |
| The scaling layer | **NOT STARTED** | term 9's 10^36 handled |
| The method | **NOT STARTED** | 5 phases, each tested |
| The twelve tests | **SIGNED, NOT BUILT** | the circuit exists to run them |

---

## 13. Open questions for the founder

| # | Question | Why it blocks |
|---|---|---|
| 1 | What are terms 2, 3, 4, 8? | Section 1 is placeholders until answered |
| 2 | Is the operator six terms or nine? | residual-only moves the scalars out — confirm |
| 3 | Does the scaling layer's declared scale match your equation? | term 9's 10^36 needs an explicit scale |
| 4 | Is KoalaBear the field, or does your equation need a different one? | Section 5 is field-dependent |
| 5 | Does the Method of Ascending Certificate match how you drive the residual? | the 5 phases are the other AI's reading |

**Nothing after Section 1 is real until question 1 is answered.**

---

## 14. The one-line summary

KUN-PQ is nine terms, six sections, twelve tests, five phases, seven
techniques, one field, one scaling layer, and one founder. The map is here.
Nothing is built without a line in it.
