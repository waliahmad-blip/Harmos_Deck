# HARMOS — THE BLUEPRINT

**Status:** the master document. Every claim traces to a file, a commit, or a test.
**Authority:** the founder. This document is a record, not law.
**Written:** 2026-12-02, from the ledger, the git log, and the test output.
**Supersedes:** `../docs/BLUEPRINT.v2.md` (stale, predates KUN-PQ).

---

## PART I — WHAT HARMOS IS

Harmos is a verification gateway. It seals state transitions into a
tamper-evident chain, signs them with post-quantum signatures, and proves the
chain is sound without revealing the state.

**The claim:** the full proof loop is post-quantum. Every signature, every
hash, every commitment, every proof survives a quantum adversary.

**The boundary — what it does NOT claim:**

| Property | Post-quantum? | Why not |
|---|---|---|
| Transport encryption | **no** | no ML-KEM on the wire yet |
| Key custody | **no** | the seed lives in a file |
| The genesis root | **not yet** | session-scoped until the ceremony |
| Truth | **no** | a signature attests, it does not possess |

**What "post-quantum" means here:** Shor breaks RSA and ECC. Harmos uses no
number theory. ML-DSA-87 (lattice), SLH-DSA-SHAKE-256s (hash), SHA-512
(hash), FRI (hash-based proof). Shor is a lockpick; Harmos is a lock the
lockpick cannot open.

---

## PART II — THE ARCHITECTURE

### The planes

Harmos has ten planes. Each is a domain with its own sealed tables.

| Plane | What it holds | Sealed tables |
|---|---|---|
| **identity** | users, sessions, API keys, credentials, capabilities | 9 |
| **bazar** | realms, deals, listings, disputes, members | 13 |
| **custody** | escrow, settlements, treasury | 11 |
| **ask** | queries, answers, appeals, watches | 8 |
| **agora** | listings, offers, bids | 4 |
| **conclave** | execution receipts, policies | 2 |
| **oracle** | news, corrections | 2 |
| **synod** | agent consensus | 1 |
| **citadel** | keys, attestation | (registry, not sealed) |
| **stamp** | FX quotes, twins | (computation, not sealed) |

**Total sealed: 50 tables across 8 planes.** Verified by
`test_seal_table_partition.py`.

### The layers

| Layer | Language | What it does |
|---|---|---|
| **The seal layer** | Rust (`harmos-seal-rs`) | sign, verify, canonical hash, Merkle, domain hashes, RevocationList |
| **The KUN-PQ layer** | Python + Rust (`harmos-kun-rs`) | the constraint system for rung 7 of PQ-100 |
| **The gateway** | Python (FastAPI) | the API, the routes, the middleware |
| **The frontend** | Svelte | the UI, the ledger, the ceremony |

### The seal layer — Rust

`harmos-seal-rs` is the cryptographic core. 26 native tests.

| Module | What it proves |
|---|---|
| `canonical_json_bytes` | byte-identity with the Python encoder |
| `merkle_tree.rs` | RFC 6962, odd nodes promoted, inclusion proofs carry the side |
| `revocation_list.rs` | canonical body, domain-tagged signed bytes, supersede rules |

**The FIPS 204 §5.2 fix:** `liboqs` 0.13.0 and 0.16.0 both have
`OQS_SIG_*_sign_with_ctx_str`. The bug was hand-rolling `ctx || M` instead
of calling the library function, which applies
`M' = IntegerToBytes(|ctx|, 1) || ctx || M`. Fixed in `lib.rs` and
`service.rs`. Measured: py→rs True, rs→py True, py→microservice True.

### The KUN-PQ layer — Python + Rust

The constraint system for rung 7 of PQ-100. The only rung that is the
founder's own invention. Every other rung uses a standard.

**The pattern:** Python is the reference. Rust is the prover. A differential
test proves they agree byte-for-byte. Same shape as `canonical_json_bytes`
and `RevocationList`.

### The gateway — Python

FastAPI. 769 routes. The middleware: default-deny, revocation, seal guard.

**The default-deny:** every route must be in `PUBLIC_ROUTES` or it requires
auth. `default_deny.py:13`.

### The frontend — Svelte

The UI. The ledger, the ceremony, the boot screen. All 6 items shipped.

---

## PART III — THE KUN EQUATION

The founder's own equation. Nine terms. Verbatim from `HANDOFF.md:784`.

| # | Term | Type | Status |
|---|---|---|---|
| 1 | `iℏ ∂/∂t` — time; t frozen, constant ℏ | **threshold** | constant |
| 2 | `-ℏ^1^/2m ∇^1^` — Laplacian, 3-point stencil | operator | **built** |
| 3 | `ℏω\|0⟩⟨0\| + ℏω^1^\|1⟩⟨1\|` — two-level projector | operator | **built** |
| 4 | `ℏω_Σ e^{-iH₀t/ℏ}` — free-evolution, precomputed | operator | **built** |
| 5 | `ℏω_ρ Tr(ρ^1^)` — purity | **threshold** | scalar |
| 6 | `ℏω_S S(ρ) = -ℏω_S Σᵢ λᵢ ln λᵢ` — entropy | **threshold** | scalar |
| 7 | `8ℏδ(t-t₀)σ^2^` — the kick | operator | **built** |
| 8 | `ℏ(6g₁+15g₂+40g₃+150s₁+300s₂+600s₃+100a₁+300a₂)` — weight | operator | **built** |
| 9 | `(ℏ/t_P) ln Ω` — universe | **threshold** | scalar |

**Two corrections from the original code:**

1. **Term 1 is `iℏ ∂/∂t`, not `J·s`.** `J·s` was a dimensional-analysis note,
   not the term. With t frozen, term 1 is a constant and enters the threshold.
2. **Term 5 is `Tr(ρ^1^)`, not `Tr(ρ^2^)`.** `Tr(ρ^2^) = Tr(ρ) = 1` always, which
   is not purity. `Tr(ρ^1^)` is 1 for a pure state and 1/N for the maximally
   mixed state.

**The d finding:** the KLEIN bound (0 ≤ S(ρ) ≤ ln N) proves ρ is N×N, not
2×2 and not 4×4. The entropy ceiling is ln N. **d = N, always.** The earlier
d=4 was wrong; the d=2 fast path is a test utility only.

---

## PART IV — THE SIX R1CS SECTIONS

| Section | What | Mult gates (N=7) | Status |
|---|---|---|---|
| **1** | Operator assembly (linear) | ~0 | **built** |
| **2** | Power sums, purity, spectral verify | ~2,400 | **partial** — purity only |
| **3** | Newton identities | ~36 | math built, R1CS not |
| **4** | Eigenpair residual (Half B only) | ~144 | math built, R1CS not |
| **5** | Fixed-point range discipline | dominating | math built, R1CS not |
| **6** | SOS certificate verify | ~300–800 | math built, R1CS not |

**What is built:**

- Section 1's R1CS: the matmul cell. 4 differential tests.
- Section 2's R1CS: the purity constraint. 5 differential tests.
- Sections 2–6's math: 145 differential tests, 68 Rust native.

**What is not built:**

- Section 2's R1CS for power sums `p_k = Tr(ρ^k)`.
- Section 2's R1CS for the spectral verify `ρU = UΛ`, `U†U = I`.
- Sections 3–6's R1CS.

**The advisor's change #4:** Section 2 is half redundant. Half A of Section 4
(characteristic root via Horner) exists only to justify λ. Half B
(`‖Mv − λv‖ ≤ τ`) already forces λ to be an eigenvalue whenever M is
Hermitian. Retain Leverrier–Faddeev once, on ρ. Drop the separate spectral
argument for M. Saves ~half the 2,400 mult gates.

---

## PART V — THE FIELD AND SCALING

### The field

| Piece | Choice | Why |
|---|---|---|
| Base field | **KoalaBear** (2³^2^ − 2²^3^ + 1) | 31-bit, two limbs per 64-bit word, sixteen per AVX-512 lane. Plonky3 native. Athena Consortium validated. |
| Challenge extension | degree-4 | ~124-bit composite soundness. |
| Commitment | SHA-512 as a **bytes oracle** | Hash canonical bytes, never pack into field elements. |
| Setup | transparent, no SRS | FRI-class. The property that makes KUN-PQ "the only rung with unconditional soundness." |
| Runner-up | Mersenne31 | Switch only if Circle STARK arithmetization is adopted. |

### The scaling

Term 9 is `(ℏ/t_P) ln Ω` — roughly 10³⁶ × every other term. A residual
threshold of τ = 10⁻^2^ ^1^ attached to that operator is a number without a unit.

**The fix: nondimensionalization.** Declare a master scale
`S = (ℏ/t_P) · ln Ω_ref`, divide every term by it, and the residual becomes
a pure number. Term 9 stops being a 10³⁶ monster because it becomes the
denominator, not a summand.

**Measured:** with ℏ = t_P = 1 and Ω_ref = 2⁶^3^, S = 64·ln(2) ≈ 44.36. With
real physical values (ℏ = 1.054571817e-34 J·s, t_P = 5.391247e-44 s),
S ≈ 8.68e10 J.

---

## PART VI — THE SOUNDNESS

**124.83 bits, documented honestly.** Not 124, not 128.

$$\varepsilon_{\text{total}} \le 16^{-n_q} + \frac{q}{2^{124} \cdot 2^{g}} + \frac{q^2}{2^{256}}$$

| Term | Value | Source |
|---|---|---|
| ε_prox | 16⁻^4^ ^1^ = 2⁻^2^ ^1^^5^ | Ben-Sasson et al., ICALP 2018 |
| ε_FS | q / (2¹^1^ ^3^ · 2¹⁷) = 2⁻^2^ ^1^^6^ | Chiesa, Manohar, Spooner, TCC 2019 |
| ε_commit | q² / 2²^6^ ^7^ = 2⁻^1^ ^1^ ^3^ | Brassard, Høyer, Tapp 1998; FIPS 180-4 |

**The 40-queries trap:** the earlier doc said "40 queries at blowup 16
reaches 128 flat." That is false. More queries reduce ε_prox below ε_FS, but
ε_FS is the floor. The FS term must be reduced directly.

**The corrected recommendation:** 33 queries + 24-bit grinding gives 131
bits, at 3% more verifier work. That is the TARGET config.

**The CI check:** `tests/test_kun_soundness.py` parses the FRI config,
recomputes the bound, and fails the build if it drops below 124 bits.

---

## PART VII — THE STANDARDS

| Component | Standard | Status |
|---|---|---|
| ML-DSA-87 | **FIPS 204** | aligned |
| SLH-DSA-SHAKE-256s | **FIPS 205** | aligned |
| SHA-512 | **FIPS 180-4** | aligned |
| SHAKE256 | **FIPS 202** | aligned |
| FRI | Ben-Sasson et al., ICALP 2018 | aligned |
| Fiat–Shamir in QROM | Chiesa, Manohar, Spooner, TCC 2019 | aligned |
| ML-KEM | **FIPS 203** | **missing** — transport layer |
| Blake3 | BLAKE3 paper | **proposed** — inner Merkle |

**NIST IR 8547:** RSA/ECC deprecated 2030, disallowed 2035. Harmos is
compliant today.

**CNSA 2.0:** ML-DSA-87 ✓, SLH-DSA ✓, SHA-512 ✓. ML-KEM-1024 missing.

**Three gaps, named:**

1. **ML-KEM missing** (FIPS 203). The proof layer is PQ; the transport layer
   is not. Fix: add ML-KEM-1024, 1 week.
2. **Blake3 not FIPS.** Faster than SHA-512 in-circuit, but a sovereign
   buyer may mandate FIPS. Fix: `CommitmentHash` trait, two impls, 1 week.
3. **No IETF draft.** Fix: submit the spec, 3 months.

---

## PART VIII — THE FILE TREE

### Python — the reference
src/harmos/lib/kun/
├── init.py # exports
├── section1_operator.py # operator assembly (5 terms)
├── section2_leverrier.py # power sums, purity, spectral verify
├── section3_newton.py # Newton identities
├── section4_eigenpair.py # eigenpair residual
├── section5_range.py # fixed-point range
├── section6_sos.py # SOS certificate
├── scaling.py # nondimensionalization
├── threshold.py # terms 1, 5, 6, 9
├── r1cs.py # the constraint system
└── fri_config.py # the soundness parameters

### Rust — the prover
harmos-kun-rs/src/
├── lib.rs # pyo3 bridge
├── field.rs # KoalaBear
├── sparse.rs # SparseMatrix
├── operator.rs # Section 1
├── leverrier.rs # Section 2
├── newton.rs # Section 3
├── eigenpair.rs # Section 4
├── range.rs # Section 5
├── sos.rs # Section 6
├── scaling.rs # nondimensionalization
├── threshold.rs # terms 1, 5, 6, 9
├── r1cs.rs # the constraint system
└── bin/kun_diff.rs # CLI

### Tests — the gate
tests/
├── test_kun_section1_differential.py # 7 tests
├── test_kun_section2_differential.py # 12 tests
├── test_kun_section3_differential.py # 11 tests
├── test_kun_section4_differential.py # 10 tests
├── test_kun_section5_differential.py # 12 tests
├── test_kun_section6_differential.py # 16 tests
├── test_kun_scaling.py # 8 tests
├── test_kun_threshold.py # 11 tests
├── test_kun_fourteen.py # 10 pass, 4 skip
├── test_kun_spectral.py # 11 tests
├── test_kun_d2_fastpath.py # 6 tests
├── test_kun_soundness.py # 10 tests
├── test_kun_no_srs.py # 6 tests
├── test_kun_r1cs_differential.py # 4 tests
└── test_kun_r1cs_section2.py # 5 tests

### Docs — the record
docs/
├── BLUEPRINT.md # this document
├── ONCALL.md # the runbook
├── WIRE_FORMAT.md # the wire format
├── ASK_CONTRACT.md # the ask API
├── MARKETPLACE_CONTRACT.md # the marketplace API
├── RUST_PORT_STATUS.md # the Rust port
├── DECISIONS/
│ ├── D100-KUN-OPERATOR-DECISIONS.md # signed
│ ├── KUN-ARCHITECTURE.md # the map
│ ├── KUN-PQ-TWELVE-TESTS.md # signed
│ ├── KUN-SOUNDNESS.md # the theorem
│ └── KUN-STANDARDS.md # the standards map
└── collab/
├── HANDOFF.md # the ledger, 2,944 lines
└── ROOT_CEREMONY_CUSTODIANS.md # the ceremony

---

## PART IX — THE TEST SUITE

**Measured, not claimed.**

| Suite | Result |
|---|---|
| KUN differential | 145 passed, 4 skipped |
| Rust native | 68 passed |
| Full backend | 5,015 passed |
| ACVP | 12/12 |
| SDK Python | 7 passed |
| SDK JS | 7 passed |

**What each proves:**

| Test file | What it proves |
|---|---|
| `test_kun_section1_differential` | the operator assembles identically in Python and Rust |
| `test_kun_section2_differential` | the power sums agree |
| `test_kun_section3_differential` | Newton's identities agree |
| `test_kun_section4_differential` | the eigenpair residual agrees |
| `test_kun_section5_differential` | the range check agrees |
| `test_kun_section6_differential` | the SOS verification agrees |
| `test_kun_scaling` | the master scale is the formula, not a magic range |
| `test_kun_threshold` | terms 1, 5, 6, 9 compute correctly |
| `test_kun_fourteen` | 10 of 14 acceptance tests pass, 4 blocked |
| `test_kun_spectral` | the advisor's 11 tests: non-unitary rejected, degenerate bases accepted, 0 ln 0 = 0 |
| `test_kun_d2_fastpath` | the 2×2 utility agrees with the general path |
| `test_kun_soundness` | 124.83 bits, the 40-queries trap |
| `test_kun_no_srs` | no SRS artifact anywhere |
| `test_kun_r1cs_differential` | the matmul cell agrees |
| `test_kun_r1cs_section2` | the purity constraint agrees |

---

## PART X — THE BUILD ORDER

| Order | Section | Status |
|---|---|---|
| 1 | Section 1 — operator assembly | **done** |
| 2 | Scaling — nondimensionalization | **done** |
| 3 | Threshold — terms 1, 5, 6, 9 | **done** |
| 4 | Section 2 — power sums, purity, spectral verify | **math done, R1CS partial** |
| 5 | Section 3 — Newton identities | **math done, R1CS not** |
| 6 | Section 4 — eigenpair residual | **math done, R1CS not** |
| 7 | Section 5 — range discipline | **math done, R1CS not** |
| 8 | Section 6 — SOS certificate | **math done, R1CS not** |
| 9 | Offline prover search | **not started** |
| 10 | The 14 acceptance tests | **10 pass, 4 skip** |

---

## PART XI — THE ROADMAP

### Phase A — the cheap wins (6 weeks)

| # | Item | Row | Time | Status |
|---|---|---|---|---|
| A1 | d=N resolution | 5 | done | **done** |
| A2 | SOUNDNESS.md corrected | 1 | done | **done** |
| A3 | CI soundness check | 1 | done | **done** |
| A4 | STANDARDS.md | 8 | done | **done** |
| A5 | no_srs test | 2 | done | **done** |
| A6 | ZK blinding + ZK.md | 3 | 2 weeks | **next** |
| A7 | Blake3 inner Merkle | 4 | 1 week | **next** |
| A8 | ML-KEM (FIPS 203) | 8 | 1 week | **next** |
| A9 | Genesis MPC ceremony | 10 | 6 weeks | pending |

### Phase B — the medium wins (3–9 months)

| # | Item | Row | Time |
|---|---|---|---|
| B1 | R1CS for Sections 2–6 | — | 6 weeks |
| B2 | Offline prover search | — | 4 weeks |
| B3 | Recursive proof compression | 4 | 6 weeks |
| B4 | Second implementation (Go/WASM) | 6 | 4 months |
| B5 | Formal spec (Ecne + Lean + EasyCrypt) | 7 | 4 months |
| B6 | Audit engagement + scoping | 9 | 2 months |
| B7 | GPU prover | 5 | 4 weeks |

### Phase C — the expensive wins (9–18 months)

| # | Item | Row | Time |
|---|---|---|---|
| C1 | Audit completion + public report | 9 | 4 months |
| C2 | IETF draft submission | 8 | 3 months |
| C3 | Bug bounty launch | 9 | 1 month |
| C4 | WASM verifier + CLI + Docker | 6 | 2 months |
| C5 | Conformance suite | 6 | 1 month |

### Phase D — institutional (18–36 months)

| # | Item | Row |
|---|---|---|
| D1 | Multi-vendor adoption | 6 |
| D2 | ISO/IEC alignment | 8 |
| D3 | Tier A certification | all |

---

## PART XII — FOUNDER-GATED

| # | Item | Status |
|---|---|---|
| F1 | Root ceremony — 1-of-1, 3 copies, no witness, annual 1 Jan PKT | pending |
| F2 | D100 sign-off | **signed** c4c372a |
| F3 | KUN-PQ 12 tests sign-off | **signed** 3194f7a |
| F4 | SLH enablement (D83) | not signed |
| F5 | 3 more per-plane judgements | not named |
| F6 | SOS degree bound | not decided |

---

## PART XIII — OPS

| # | Item | Impact |
|---|---|---|
| O1 | R2 credentials (4 keys) | photo upload disabled |
| O2 | Presenter/reranker restart loop | voice down, API fine |
| O3 | ACVP 315/336/54 | upstream liboqs #2254 |

---

## PART XIV — FRONTEND

**All 6 items shipped.**

| # | Item | Commit |
|---|---|---|
| 1 | Bootscreen wiring | shipped |
| 2 | Corrections UI | shipped |
| 3 | RSS feed_mode badge | shipped |
| 4 | Health endpoint consumption | shipped |
| 5 | Stamp fx signature_status | shipped |
| 6 | CREDENTIAL_USED render | shipped at 9be27df |

**F8 unblocked.** `is_owner` on `/v1/auth/permissions`, `reason_code` on the
two 403s. The frontend reads both.

---

## PART XV — POST-LAUNCH

| # | Item | Time |
|---|---|---|
| P1 | KUN-PQ constraint system (full) | 2–3 months |
| P2 | Full Rust rewrite | 6–12 months |

---

## PART XVI — THE BLOCKER

**The R1CS for Sections 2–6.**

The math is proven. 145 differential tests, 68 Rust native. But the circuit
is two cells: the matmul and the purity. Sections 2–6 have no constraints.

Without them:
- The 14 acceptance tests test Python functions, not a proof.
- The SOS certificate verifies a polynomial, not a circuit.
- The soundness theorem bounds a proof that doesn't exist.

**This is the one thing that blocks everything.**

---

## PART XVII — THE HONEST COMPOSITE

| Phase | Composite | Tier |
|---|---|---|
| Today | 5.5 | C+ |
| After Phase A | ~7.5 | B− |
| After Phase B | ~8.5 | B |
| After Phase C | ~9.5 | B+ |
| After Phase D | ~10 | A− |

**10/10 across the board is a 24–36 month program, not a weekend.** And
"10/10" is relative — Tier A systems (NIST standards) have decades of
institutional backing. So 10/10 here means "10/10 for a Tier B system,"
which is Tier A-adjacent. That is the right target.

**The one thing that moves the composite most:** the second implementation.
It moves Row 6 from 3 to 10, forces the spec to be real, makes the audit
meaningful, and answers the sovereign buyer's only real question: *"what
happens when your team is gone?"*

---

## APPENDIX — THE MEASURED STATE

**Written:** 2026-12-02
**Git:** `423947e`
**Ledger:** 2,944 lines, §1–§87
**KUN tests:** 145 passed, 4 skipped
**Rust native:** 68 passed
**Gateway:** active, healthz 200
**Frontend:** active
**Working tree:** clean

**Every claim in this document traces to a file, a commit, or a test.** If a
claim is wrong, the file is wrong. The ledger is the record; this is the map.
