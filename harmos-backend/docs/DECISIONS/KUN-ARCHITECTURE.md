# KUN-PQ — THE COMPLETE ARCHITECTURE (v2)

**Status:** MAP — every piece, every dependency, every open question.
**Authority:** the founder. This document is a record, not law.
**Version:** v2, 2026-12-01. Advisor-reviewed; six changes adopted.
**Supersedes:** v1 (593b54b).

---

## 0. Why this document exists

KUN-PQ is rung 7 of PQ-100 — the only rung that is the founder's own
invention. Every other rung uses a standard. This one is the equation the
founder wrote, and the circuit that proves it.

It has nine terms, six R1CS sections, fourteen acceptance tests, one
nondimensionalization layer, one sum-of-squares certificate, and seven
Golden Age techniques. Built piece by piece without a map, a piece gets
forgotten. This is the map.

**Nothing is built after this without a line in it.**

---

## 1. The nine terms

Under D100-1 (residual-only), four terms enter the threshold, not the
operator. So the operator has five terms, and the threshold has four.

| # | Term | Type | Status | Where |
|---|---|---|---|---|
| 1 | `iℏ ∂/∂t` — time; t frozen, constant ℏ | **threshold** | constant | `threshold.py` |
| 2 | `-ℏ^1^/2m ∇^1^` — Laplacian, 3-point stencil | operator | **BUILD** | `section1_operator.py:term_2` |
| 3 | `ℏω\|0⟩⟨0\| + ℏω^2^\|1⟩⟨1\|` — two-level projector | operator | **BUILD** | `section1_operator.py:term_3` |
| 4 | `ℏω_Σ e^{-iH₀t/ℏ}` — free-evolution, precomputed | operator | **BUILD** | `section1_operator.py:term_4` |
| 5 | `ℏω_ρ Tr(ρ^1^)` — purity | **threshold** | scalar | `threshold.py` |
| 6 | `ℏω_S S(ρ) = -ℏω_S Σᵢ λᵢ ln λᵢ` — entropy | **threshold** | scalar | `threshold.py` |
| 7 | `8ℏδ(t-t₀)σ^2^` — the kick | operator | **REAL** | `section1_operator.py:term_7_kick` |
| 8 | `ℏ(6g₁+15g₂+40g₃+150s₁+300s₂+600s₃+100a₁+300a₂)` — weight | operator | **BUILD** | `section1_operator.py:term_8` |
| 9 | `(ℏ/t_P) ln Ω` — universe | **threshold** | scalar | `threshold.py` + `scaling.py` |

**Correction from v1:** term 1 is `iℏ ∂/∂t`, not `J·s`. `J·s` was a
dimensional-analysis note about term 1, not the term itself. With t frozen,
term 1 is a constant and enters the threshold.

**Correction from v1:** term 5 is `Tr(ρ^1^)`, not `Tr(ρ^2^)`. The D100 doc
has a typo; the handoff is correct.

**Term 9 is the master scale.** Under nondimensionalization (§4), term 9
becomes the denominator, not a summand. It stops being a 10^36 monster.

---

## 2. The six R1CS sections

| Section | What | Mult gates (n=7) | Depends on | Status |
|---|---|---|---|---|
| **1** | Operator assembly (linear) | ~0 | the nine terms | **DONE** (placeholders) |
| **2** | Power sums via Leverrier–Faddeev **on ρ only** | ~1,200 | Section 1 | **NEXT** |
| **3** | Newton identities | ~36 | Section 2 | not started |
| **4** | Eigenpair residual **only** (Half B) | ~144 | Sections 1, 3 | not started |
| **5** | Fixed-point range discipline | dominating | the field, the scaling | not started |
| **6** | SOS certificate verification | ~300–800 | Sections 4, 5 | not started |

**Advisor finding adopted:** Section 2 is half redundant. Half A of Section 4
(characteristic root via Horner over e₁…eₙ) exists only to justify λ. But
Half B (‖Mv − λv‖ ≤ τ per-coordinate) already forces λ to behave like an
eigenvalue whenever M is Hermitian — and term 3's projector structure plus
test 8 (non-Hermitian ρ rejected) keeps everything in the Hermitian world.

**The asymmetric cut:** retain Leverrier–Faddeev **once, on ρ**, because the
entropy term (term 6) genuinely needs the spectrum {λᵢ} and tests 6–7 enforce
trace and positivity on exactly those eigenvalues. Drop the separate spectral
argument for M entirely.

**What this saves:** roughly half the 2,400 mult gates, and it shrinks the
n⁴ blowup ahead of the N-escalation — precisely where it hurts most.

**Section 6 changed.** It was "convergence certificates" (a few dozen gates).
It is now "SOS certificate verification" (300–800 gates). The trade: the
descent apparatus leaves the circuit, the algebraic identity enters it.

---

## 3. The field

| Piece | Choice | Why |
|---|---|---|
| Base field | **KoalaBear** (2^31 − 2^24 + 1) | 31-bit, two limbs per 64-bit word, sixteen per AVX-512 lane. Plonky3 native. Athena Consortium validated. |
| Challenge extension | degree-4 | ~124-bit composite soundness. The ceiling, documented honestly. |
| Commitment | SHA-512 as a **bytes oracle** | Hash canonical bytes, never pack into field elements. Digest geometry is then field-independent. |
| Setup | transparent, no SRS | FRI-class. The property that makes KUN-PQ "the only rung with unconditional soundness". |
| Runner-up | Mersenne31 | Switch only if Circle STARK arithmetization is adopted. |

**Advisor verdict adopted:** keep KoalaBear + degree-4 at ~124 bits. No field
delivers a flat 128 without exiting the audited ecosystem, and a documented
124 with Biruni-honest composite accounting is sounder than an undocumented
128.

**What depends on the field:** the challenge-space cap (a Fiat–Shamir error
can never drop below inverse-extension-field-size), and the range-check cost
in Section 5.

**What does not:** the QROM soundness argument. That lives in SHA-512 and
FRI structure, not in the prime.

---

## 4. The scaling layer — NONDIMENSIONALIZATION

**Advisor finding adopted.** v1's per-term bounds declared a scale but never
normalized. A residual threshold of τ = 10^-12 attached to an operator whose
ninth term outweighs the rest by ~10^36 means τ is a number without a unit,
and the whole convergence story inherits that ambiguity.

**The fix: renormalize the operator once, off-circuit.**

Declare a master scale:

    S = (ℏ/t_P) · ln Ω_ref

where Ω_ref is a committed reference record size. Rewrite all nine terms as
dimensionless ratios τᵢ/S with an explicitly committed divisor. The residual
R̃ is then a pure number, τ = 10^-12 means something invariant under unit
drift, and term 9 stops being a 10^36 monster because it becomes the
denominator, not a summand.

**What this changes:**

| v1 | v2 |
|---|---|
| per-term bounds + explicit divisor | nondimensionalization by the dominant term |
| τ = 10^-12, unit ambiguous | τ = 10^-12, dimensionless, invariant |
| term 9 is a 10^36 summand | term 9 is the denominator |
| residual is ~10^36 | residual is O(1) |

**Where it lives:** `scaling.py` (Python) and `scaling.rs` (Rust). Section 5
consumes it. Every term is divided before it enters the circuit.

**This is mandatory regardless of field.** Goldilocks does not solve it. A
128-bit field does not solve it. Only explicit nondimensionalization does.

---

## 5. The method — SUM-OF-SQUARES CERTIFICATE

**Advisor finding adopted.** v1's five-phase method put an optimizer's
trajectory adjacent to the certificate (descent lemmas, running intervals,
per-step increments) when the Golden Age logic implies something stronger:
convergence should be proven **statically**, as an exhibited algebraic
identity, not demonstrated dynamically by replaying a descent.

**The fix: replace Phases 2–4 with a single static certificate.**

The prover exhibits, offline, a sum-of-squares decomposition:

    τ − R̃ = Σₖ sₖ(w)^2 + Σⱼ gⱼ(w)·hⱼ(w)

valid on the constraint variety, where hⱼ are the circuit relations. The
circuit verifies only the expansion of the identity: squares, products,
coefficient-matching, perhaps 300–800 mult gates depending on the
certificate's degree.

**Descent stays entirely off-circuit as a prover heuristic for finding sₖ.**
What enters the proof is a theorem — "the residual cannot exceed τ, here is
the squared witness of that fact" — which converges by construction, not by
iteration. That is exactly the distinction between proving it converged and
proving it stopped.

**The five phases, now purely the prover's offline search strategy:**

| Phase | Scholar | What it does now |
|---|---|---|
| 1 | Al-Biruni + Al-Kashi | Establish the floor. `R_floor` derived symbolically. Still in the proof as the τ. |
| 2 | Ibn al-Haytham | Choose the descent axes. **Offline only** — ranks the monomials worth including in the SOS search. |
| 3 | Al-Khwarizmi | Descend with verifiable increments. **Offline only** — the prover's search loop. |
| 4 | Al-Kashi | Bound each step's quality. **Offline only** — the prover's stopping criterion. |
| 5 | Thabit + Khayyam + Al-Karaji | Certify arrival. **In the proof** — the SOS identity is the certificate. |

**What this costs:** prover-side SOS search is NP-hard in general. The
engineer pays real offline time — possibly days per operator revision, helped
by the Ibn al-Haytham sensitivity ranking to prioritize the monomials worth
including. But circuit cost *drops*: Sections 2–4's trajectory baggage and
the gap-certificate machinery compress into one verification, and every
microsecond of search difficulty is absorbed off-chain where FRI does not
care.

---

## 6. The seven Golden Age techniques

| # | Scholar | Technique | Where it lands now |
|---|---|---|---|
| 1 | Al-Khwarizmi | al-jabr wa'l-muqabala — every step locally checkable | R1CS discipline: each gate closes on its own inputs. **Offline** as the prover's search loop. |
| 2 | Ibn al-Haytham | controlled variation, one parameter at a time | **Offline** — ranks the monomials for the SOS search. |
| 3 | Al-Biruni | error bound computed BEFORE trust | **In the proof** — `R_floor` is the τ. |
| 4 | Al-Kashi | per-step interval bounds | **Offline** — the prover's stopping criterion. |
| 5 | Omar Khayyam | the rank test | **In the proof** — Jacobian rank over sampled witnesses. Nullspace = forgery surface. |
| 6 | Thabit ibn Qurra | interval provenance | **In the proof** — every constant derived or attacked-out. |
| 7 | Al-Karaji | sums of powers replacing determinants | **In the proof** — Newton's identities, O(n²) not O(n³). |

**The split:** techniques 1, 2, 4 are the prover's offline search. Techniques
3, 5, 6, 7 are in the proof. The method-bearers' demand that the final object
be an identity, not a history, is what moved 1, 2, 4 out.

---

## 7. The fourteen tests

The acceptance gate. Twelve signed 2026-12-01; two added by the advisor.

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
| **13** | **Scale-swap poison** | **reject** | `test_kun_thirteen.py` |
| **14** | **Cross-field agreement (M31)** | **bit-identical scaled residual** | `test_kun_fourteen.py` |

**Test 13 — the scale-swap poison.** The plan's unique failure mode is silent
misnormalization, and none of the twelve tests attack it. Construct a witness
that passes eight terms perfectly and is wrong on term 9 by *slightly less
than τ read in the wrong scale*. The corrected circuit must reject; the buggy
one accepts.

**Test 14 — cross-field agreement.** Recompute the golden-vector residual in
a second field (Mersenne31 serves nicely) and require bit-agreement on the
scaled residual. This is Thabit's provenance rule turned into an executable
check, and it will catch every limb-width and rounding-convention drift
before N-escalation bakes them in.

---

## 8. The file tree

### Python — the reference
src/harmos/lib/kun/
├── init.py # exports DONE
├── field.py # KoalaBear arithmetic TODO
├── sparse.py # SparseMatrix TODO
├── section1_operator.py # operator assembly DONE (placeholders)
├── section2_leverrier.py # power sums on ρ only NEXT
├── section3_newton.py # Newton identities TODO
├── section4_eigenpair.py # eigenpair residual only TODO
├── section5_range.py # fixed-point range TODO
├── section6_sos.py # SOS certificate verify TODO
├── scaling.py # nondimensionalization TODO
├── threshold.py # terms 1, 5, 6, 9 TODO
└── method.py # offline prover search TODO

### Rust — the prover
harmos-kun-rs/
├── Cargo.toml # pyo3, serde DONE
├── src/
│ ├── lib.rs # pyo3 bridge DONE
│ ├── field.rs # KoalaBear DONE
│ ├── sparse.rs # SparseMatrix DONE
│ ├── operator.rs # Section 1 DONE (placeholders)
│ ├── leverrier.rs # Section 2 (ρ only) NEXT
│ ├── newton.rs # Section 3 TODO
│ ├── eigenpair.rs # Section 4 (Half B only) TODO
│ ├── range.rs # Section 5 TODO
│ ├── sos.rs # Section 6 TODO
│ ├── scaling.rs # nondimensionalization TODO
│ ├── threshold.rs # terms 1, 5, 6, 9 TODO
│ ├── method.rs # offline prover search TODO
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
├── test_kun_threshold.py # TODO
├── test_kun_method.py # TODO
├── test_kun_twelve.py # TODO — tests 1-12
├── test_kun_thirteen.py # TODO — scale-swap poison
└── test_kun_fourteen.py # TODO — cross-field agreement

---

## 9. The build order

Each section is built, tested, and committed before the next. No section is
started until the previous one is green in both languages.

| Order | Section | Gate |
|---|---|---|
| 1 | Section 1 — operator assembly | **DONE** — 7 differential tests pass |
| 2 | **Founder corrects terms 2, 3, 4, 8** | the placeholders become real |
| 3 | **Nondimensionalization layer** | every term divided by S; residual is O(1) |
| 4 | Threshold layer (terms 1, 5, 6, 9) | the four scalars enter τ |
| 5 | Section 2 — Leverrier–Faddeev on ρ only | differential test, n=1..7 |
| 6 | Section 3 — Newton identities | differential test, n=1..7 |
| 7 | Section 4 — eigenpair residual only | differential test, n=1..7 |
| 8 | Section 5 — range discipline | differential test, field-dependent |
| 9 | Section 6 — SOS certificate verify | differential test |
| 10 | The offline prover search | finds the SOS certificate |
| 11 | The fourteen tests | the acceptance gate |

**Step 2 is the founder's.** Nothing after it is real until the terms are
corrected.

**Step 3 is new.** Nondimensionalization comes before Section 2 because it
changes every term. Building Section 2 on unnormalized terms means rebuilding
it after.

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

## 11. The N escalation ladder — and the d freeze

**Advisor finding adopted.** The real ceiling is ρ's dimension, not the row
count. Row estimates grow gently (1,000 → 1,900), but the Faddeev cost grows
as d⁴ in the density matrix's dimension d, and d is quietly coupled to N
through the Hilbert space unless severed.

**The severance:** declare d an independent charter parameter. Escalate N only
for terms that consume N (kinetic stencil, kick localization). Pin d
permanently.

**The d decision: d = N.** The KLEIN bound (0 ≤ S(ρ) ≤ ln N) proves it:
the entropy ceiling is ln N, so ρ is an N×N density matrix. Not 2×2, not
4×4. The earlier d=4 was wrong; the d=2 fast path is a test utility only.

**v1: cap N = 7.** The Faddeev cost is N⁴ = 2,401 mults at N=7, within the
2^2^ budget. N=8 is 4,096, at the edge. N=11 is 14,641, over budget.

**v2: verified spectral decomposition (Option D).** The prover computes the
spectral decomposition off-circuit (LAPACK, ARPACK, Lanczos). The circuit
verifies ρU = UΛ, U†U = I, λᵢ ≥ 0, Σλᵢ = 1. That is O(N³), not O(N⁴), and
it proves the result, not the search.

**Do NOT put Lanczos in the circuit.** Lanczos is a prover-side algorithm.
A fixed iteration count does not guarantee all eigenvalues were found;
convergence depends on spectral gaps; full reorthogonalization adds cost.
You would end up proving that Lanczos converged — harder than proving the
answer. That repeats the mistake corrected elsewhere: proving the search
rather than proving the result.

**The N ladder:**

| Stage | N | d | Faddeev mults | Gate |
|---|---|---|---|---|
| v1 | **7** | **7** | 2,401 | the fourteen tests pass |
| v2 | **8** | **8** | 4,096 | v1 green, spectral verify |
| v3 | **9** | **9** | 6,561 | v2 green, spectral verify |
| v4+ | **10, 11, …** | **N** | N⁴ | each stage green before the next |

**d = N, always.** The density matrix is N×N. The v2 spectral verification
is O(N³), not O(N⁴), so the ladder extends further. But the row budget is
still a budget: N=11 at N⁴ is 14,641 mults, over the 2^12 budget. The
spectral verification at N³ is 2,662, within budget.

**No upper bound on N in the charter.** The 2^12 row budget is a budget, not
a doctrine. If a higher N needs more rows, the budget moves.

---

## 12. What is placeholder vs real

| Piece | Status | What makes it real |
|---|---|---|
| Term 1 (`iℏ ∂/∂t`) | **threshold** | constant, enters τ |
| Term 7 (the kick) | **REAL** | — |
| Terms 2, 3, 4, 8 | **PLACEHOLDER** | the founder reads the docs and corrects them |
| Terms 5, 6, 9 | **threshold** | scalars, enter τ |
| Section 1 | **REAL** (with placeholders) | the terms corrected |
| Sections 2–6 | **NOT STARTED** | built in order |
| The field | **DECIDED** | KoalaBear, degree-4, SHA-512 oracle |
| The scaling layer | **DECIDED, NOT BUILT** | nondimensionalization by S |
| The method | **DECIDED, NOT BUILT** | SOS certificate |
| The fourteen tests | **SIGNED, NOT BUILT** | the circuit exists to run them |
| d | **DECIDED** | d = 4, frozen |

---

## 13. Open questions for the founder

| # | Question | Why it blocks |
|---|---|---|
| 1 | What are terms 2, 3, 4, 8? | Section 1 is placeholders until answered |
| 2 | ~~Is d = 4 correct?~~ **Resolved: d = N.** The KLEIN bound proves it. | — |
| 3 | What is Ω_ref, the committed reference record size? | the master scale S depends on it |
| 4 | Does the SOS certificate's degree stay under 8? | the circuit cost is 300–800 gates at degree 8 |

**Nothing after Section 1 is real until question 1 is answered.**

---

## 14. The one-line summary

KUN-PQ is nine terms, six sections, fourteen tests, one nondimensionalization
layer, one SOS certificate, seven techniques, one field, one frozen d, and one
founder. The map is here. Nothing is built without a line in it.

---

## 15. The advisor verdict — six changes adopted

**Reviewed:** 2026-12-01. **Adopted:** all six.

| # | Change | What it fixes |
|---|---|---|
| 1 | **Field: keep KoalaBear + degree-4 at ~124 bits** | no field gives flat 128 without leaving the audited ecosystem |
| 2 | **Scaling: nondimensionalize by the dominant term** | τ was a number without a unit; term 9 was a 10^36 summand |
| 3 | **Method: SOS certificate, not descent history** | convergence proven as algebra, not witnessed as history |
| 4 | **Section 2: Leverrier–Faddeev on ρ only** | half the 2,400 mult gates were redundant |
| 5 | **Tests: add 13 (scale-swap poison) and 14 (cross-field)** | the unique failure mode was untested |
| 6 | **d vs N: freeze d = 4, escalate N only** | N = 11 would mean a 2048×2048 eigendecomposition |

**The advisor's own words, recorded:**

> "The skeleton is right — transparent FRI over KoalaBear, Leverrier–Faddeev
> plus Newton identities, the twelve gates, honest floors — but there is a
> better plan hiding inside your own document, and it fixes the two places
> where the current plan quietly undermines itself."

**What the advisor found that the plan missed:**

1. **Scaling without normalization.** Per-term bounds declared a scale but
   never normalized. τ was unitless in name only.
2. **Method certifying a process.** The five-phase method proved "I descended
   step by step" — a history. The Golden Age logic implies a theorem.
3. **Section 2 half redundant.** Half A of Section 4 exists only to justify
   λ, but Half B already forces it.
4. **The unique failure mode untested.** Silent misnormalization had no test.
5. **d coupled to N.** The real ceiling is ρ's dimension, not the row count.

**The one cost accepted:** prover-side SOS search is NP-hard. Possibly days
per operator revision. The trade: circuit gets cheaper, prover gets slower.
For a circuit growing from 2^12 to 2^16 rows, cheaper circuit wins.

## CANDIDATE: KUN-I300 complete statement and theorem gates

**Status:** CANDIDATE. This section is a binding-obligation contract, not
an implemented complete verifier or a soundness proof.

**Adoption gate: KUN-I300-STATEMENT-GATE.** Specify one canonical public
statement containing the profile and operator identifiers, operator
parameters, public inputs, public outputs, arithmetic and encoding,
domain, size limits, and claimed endpoints. Define the private witness
and every required equality between sections. Prove that every satisfying
witness denotes a valid execution of that exact statement, and add
negative tests for changed identifiers, parameters, inputs, outputs,
endpoints, encodings, and shared values.

The current Section 1 assembly has five matrix terms; the other four terms
are assigned to the threshold under the existing operator decision.
The complete relation must bind both parts. The research operator matrix
and the research `rho` are currently independent; their intended
relationship must be specified and enforced rather than assumed.

The following source interfaces are evidence of existing components, not
proof that they compose into the complete relation:

- **Section 1:** `src/harmos/lib/kun/section1_operator.py` — `assemble_operator(n: int, params: Dict[str, int])`.
- **Section 2:** `src/harmos/lib/kun/r1cs.py` — `purity_constraints(r1cs, witness, rho_re, rho_im, d)`; `power_sums_constraints(r1cs, witness, rho_re, rho_im, d)`.
- **Section 3:** `src/harmos/lib/kun/section3_newton_r1cs.py` — `build_newton_r1cs(d: int)`; `verify_witness(p: Sequence[float], e: Sequence[float], assignment: dict[str, float], tol: float=1e-09)`.
- **Section 4:** `src/harmos/lib/kun/section4_eigenpair_r1cs.py` — `build_eigenpair_r1cs(d: int)`; `verify_witness(m: Matrix, v: Matrix, lam: Sequence[float], tau_sq: float, assignment: dict[str, float], tol: float=1e-09)`.
- **Section 5:** `src/harmos/lib/kun/section5_range_r1cs.py` — `build_range_r1cs(n_bits: int)`; `verify_witness(value: int, n_bits: int, assignment: dict[str, int], tol: float=0.0)`.
- **Section 6:** `src/harmos/lib/kun/section6_sos_r1cs.py` — `build_sos_r1cs(s: int, p: int)`; `verify_witness(s: int, p: int, assignment: dict[str, int])`.

The Section 2 through Section 6 helpers do not all use the same arithmetic
representation. The gate must specify the field or fixed-point meaning of
each input, coefficient, witness value, range, rounding operation, and
no-wrap condition. An SOS identity in a finite field does not by itself
establish a real inequality.

**Selection gate: KUN-I300-FRI-THEOREM-GATE.** Identify a specific
published proximity theorem and its exact hypotheses. Match it to the
declared oracle statement, field, evaluation domain, degree and masking
bounds, rate, folding schedule, terminal condition, challenge fields,
query sampling, and opening protocol. Record every query-dependent and
additive term, derive the query count from the allocated error, and
independently review that the implementation enforces the hypotheses.

The present Section 2 quotient, sampled-fold, and Merkle-opening code are
bounded full-data research experiments. The standalone FRI module uses a
different field. No cross-field gadget, applicable FRI theorem, complete
event coverage, or complete interactive soundness bound is established by
this contract.

**Claim boundary:** No end-to-end I300 or Q300 strength is established by
these source interfaces, documentation checks, or research prototypes.

**Founder clarification:** The intended residual acceptance condition is
non-strict, with distinct eigenvalue and threshold values. The residual
target remains zero. In exact real arithmetic, a nonnegative threshold
permits comparison of squared residual and squared threshold. The local
floating-point helper also applies an arithmetic tolerance; its supplied
matrix and squared threshold still need to be bound to the intended
operator and computed threshold in the complete statement.

The eigenvalues used for the density-matrix entropy calculation and the
operator eigenvalues must be named separately in the complete schema.
Any relationship between them must be explicitly specified and proved.

**Term 9 open finding:** The current floating-point implementation sums
the positions of set bits multiplied by `ln(2)`. For general integer
values this is not the natural logarithm of the integer. In the tested
case, values two and three give the same contribution to the threshold.
The complete statement must specify and constrain the intended logarithm
approximation, domain, error, and fixed-point encoding before using this
term in a soundness claim.
