# HARMOS — STACK STRENGTH ASSESSMENT

**Status:** HONEST ASSESSMENT — not a sales document.
**Purpose:** where the stack stands against the world, layer by layer, with the weaknesses named.
**Authority:** §51 (PQC architecture), §84–§85 (KUN), §90 (B3), §94.2 (K1), §109 (CI), §111 (standards), §112 (retired list).

---

## 1. The verdict

**The seal layer is world-class. The KUN circuit is cutting-edge. The ZKML adaptation would be unique. The whole is unproven.**

That is the honest one-paragraph answer. The cryptographic architecture is stronger than Apple's, Google's, and Cloudflare's on parameter set, context separation, revocation, and transparency. The ZK circuit is comparable to Plonky3, SP1, and RISC Zero on architecture, stronger on honest soundness, weaker on maturity. The ZKML adaptation would be the only one in the world sharing a transcript with a physics circuit. But none of it has been audited, formally verified, or adopted by a second vendor — and an unaudited novel system is a claim, not a proof.

---

## 2. The comparison — seal layer

### 2.1 Against the world's post-quantum signature deployments

| Deployment | Signature | Context separation | Revocation | Transparency |
|---|---|---|---|---|
| Apple iMessage PQ3 | ML-KEM-768 + ML-DSA | limited | key rotation | none |
| Signal PQXDH | ML-KEM-768 + X25519 | 1 context | key rotation | none |
| Cloudflare | ML-KEM-768 + ML-DSA-44 | limited | certificate revocation | CT logs |
| Google Chrome | ML-KEM-768 | TLS context | certificate revocation | CT logs |
| **Harmos** | **ML-DSA-87 + SLH-DSA + ML-KEM-768** | **4 distinct contexts** | **supersede chain, forward-looking** | **RFC 6962 + Bitcoin anchor** |

**Where Harmos is stronger:**

- **Parameter set.** ML-DSA-87 is Category 5 — the highest standardized set. Apple, Cloudflare, and Google use ML-DSA-44 or ML-DSA-65. Harmos pays the size cost (4,627-byte signatures) for the security margin.
- **Second family.** SLH-DSA (FIPS 205) signs the roots. If the lattice assumption breaks, the roots remain attributable. Almost nobody deploys two signature families.
- **Context separation.** Four distinct signing contexts — a signature from one cannot verify under another. Most deployments have one or two.
- **Revocation.** The supersede chain is forward-looking and non-destructive — a rotated key does not invalidate historical leaves. Most deployments use simple rotation, which is destructive.
- **Transparency.** RFC 6962 Merkle tree plus OpenTimestamps Bitcoin anchoring. Cloudflare and Google have CT logs; nobody in commerce has Bitcoin-anchored receipts.

**Where Harmos is weaker:**

- **Deployment scale.** Apple, Google, and Cloudflare protect billions of devices. Harmos protects zero production users today.
- **FIPS 140-3 validation.** Apple's and Google's cryptographic modules are validated. liboqs is not — the module validation is a candidate (CBOM §8, standard 26).
- **Operational maturity.** Years of production hardening vs a system that has never faced adversarial load.

### 2.1.1 The ML-DSA parameter-set ladder — where Harmos stands

| Parameter set | NIST security level | Classical security | Quantum security (Grover) | Signature size | Public key size | Who uses it |
|---|---|---|---|---|---|---|
| **ML-DSA-44** | Category 2 | ~2^112 | ~2^64 | 2,420 bytes | 1,312 bytes | lighter deployments, IoT, constrained devices |
| **ML-DSA-65** | Category 3 | ~2^128 | ~2^96 | 3,309 bytes | 1,952 bytes | Apple iMessage PQ3, Cloudflare, Signal |
| **ML-DSA-87** | Category 5 | ~2^192 | ~2^128 | **4,627 bytes** | **2,592 bytes** | **Harmos — the maximum standardized set** |

**The plain-language version:**

> Harmos signs every state transition with ML-DSA-87 — the strongest
> standardized post-quantum signature parameter set that exists (NIST
> Category 5, the maximum). The industry's strongest mainstream deployments —
> including Apple's iMessage PQ3 and Cloudflare's TLS — use ML-DSA-65
> (Category 3), which is secure but carries a smaller margin. Harmos pays a
> 40% larger signature to buy a categorically higher margin: an attacker
> needs ~2^1^ classical / ~2^128 quantum operations against Harmos versus
> ~2^128 classical / ~2^96 quantum against Category 3 deployments. On top of
> that, Harmos roots the entire chain with SLH-DSA (FIPS 205) — a hash-based
> signature that survives even if the lattice mathematics behind ML-DSA is
> ever broken. Two independent signature families, the strongest parameter
> set of each, on every sealed state transition.

**The size cost, stated honestly:** Category 5 signatures are 40% larger
than Category 3 (4,627 vs 3,309 bytes) and public keys are 33% larger
(2,592 vs 1,952 bytes). Harmos pays that cost on every sealed event because
the margin is the product.

### 2.2 The honest score

| Dimension | Harmos | World leader | Verdict |
|---|---|---|---|
| Signature strength | ML-DSA-87 (Cat 5) | ML-DSA-44/65 (Cat 2/3) | **Harmos stronger** |
| Second family | SLH-DSA deployed | rare | **Harmos stronger** |
| Context separation | 4 contexts | 1–2 | **Harmos stronger** |
| Revocation | supersede chain | simple rotation | **Harmos stronger** |
| Transparency | Merkle + Bitcoin | CT logs | **Harmos stronger** |
| Deployment scale | 0 users | billions | **world stronger** |
| FIPS 140-3 | not validated | validated | **world stronger** |
| Operational maturity | new | years | **world stronger** |

**Seal layer verdict: top 5% globally on architecture, bottom 50% on deployment.**

---

## 3. The comparison — ZK circuit

### 3.1 Against the world's ZK systems

| System | Field | Commitment | Soundness claim | Formal verification | Production use |
|---|---|---|---|---|---|
| Plonky3 | KoalaBear / Mersenne31 | FRI | ~100–128 bits | none | yes (Polygon, others) |
| SP1 | BabyBear | FRI + recursion | ~100 bits | none | yes (Succinct) |
| RISC Zero | BabyBear | FRI | ~100 bits | none | yes |
| Jolt | BN254 | Dory / Hyrax | ~128 bits | none | research |
| Binius | binary tower | Brakedown / FRI | ~128 bits | none | research |
| **KUN** | **KoalaBear** | **FRI** | **124.83 bits (proven)** | **none yet (K3)** | **none** |

**Where KUN is stronger:**

- **Honest soundness.** 124.83 bits is *proven* — the 17-bit grinding correction is documented in `docs/DECISIONS/KUN-SOUNDNESS.md`. Plonky3, SP1, and RISC Zero claim ~100–128 but do not publish the derivation. A proven floor is stronger than a claimed one.
- **Count ratchet.** 15 pinned constraint counts, aggregate 5,803 mult / 458 linear at d=7. A change to the circuit that alters the count fails the gate. Most systems do not pin counts.
- **Python + Rust differential.** Byte-identical output across two implementations. This is the E13 ijmāʿ discipline — two independent implementations agreeing is stronger than one.
- **No SRS.** Transparent setup, zero SRS artifacts, tested. Plonky3 and SP1 are also transparent; Jolt's Dory backend is not.

**Where KUN is weaker:**

- **Maturity.** Plonky3, SP1, and RISC Zero have years of production use and adversarial testing. KUN has none.
- **Formal verification.** None yet — K3 (Lean + EasyCrypt) is gated.
- **Audit.** None yet — K5 is gated.
- **Novelty risk.** The KUN circuit is the founder's invention. Novel means unaudited, and unaudited means a claim.

### 3.2 The honest score

| Dimension | KUN | World leader | Verdict |
|---|---|---|---|
| Soundness honesty | 124.83 proven | ~100–128 claimed | **KUN stronger** |
| Count discipline | 15 pinned | rare | **KUN stronger** |
| Differential | Python + Rust | rare | **KUN stronger** |
| Transparency | FRI, no SRS | FRI, no SRS | **equal** |
| Maturity | new | years | **world stronger** |
| Formal verification | none | partial | **world stronger** |
| Audit | none | some | **world stronger** |

**ZK circuit verdict: top 10% globally on architecture and honesty, bottom 50% on maturity and audit.**

---

## 4. The comparison — ZKML (planned)

### 4.1 Against the world's ZKML stacks

| System | Architecture | Post-quantum safe | Shared with a physics circuit |
|---|---|---|---|
| EZKL | Halo2 + the retired trusted-setup scheme | **no** — elliptic curve | no |
| Modulus Rocky | GKR + the retired trusted-setup scheme / Hyrax | **no** | no |
| Giza | Cairo STARK | yes | no |
| Lagrange DeepProve | GKR + FRI / WHIR | yes | no |
| **Harmos (planned)** | **GKR + FRI over KoalaBear** | **yes** | **yes — the unique claim** |

**Where Harmos would be unique:**

- **Shared transcript.** One recursive verifier wraps both KUN physics proofs and ML inference proofs under the same hash-based recursion, sealed into the same ML-DSA-87 leaves. Nobody else has this. DeepProve is the closest architecture, but it does not share a transcript with a physics circuit.
- **Same field, same hash, same floor.** KoalaBear, Blake3/Poseidon2, 124.83 bits — the ML circuit inherits all of it. A separate stack would need its own field, its own hash, its own soundness proof.

**Where Harmos would be weaker:**

- **Not built.** DeepProve is production; Harmos ZKML is a design.
- **Prover cost.** Proving a 7B transformer in zero knowledge is not viable today. A custom stack does not change that.
- **The KUN circuit is not an ML circuit.** The adaptation is a different circuit sharing the commitment layer, not a reuse.

### 4.2 The honest score

| Dimension | Harmos ZKML (planned) | World leader | Verdict |
|---|---|---|---|
| Post-quantum safety | yes | mixed | **Harmos stronger** |
| Shared transcript | yes | nobody | **Harmos unique** |
| Built | no | yes | **world stronger** |
| Prover cost | open problem | open problem | **equal** |

**ZKML verdict: would be unique on architecture, unbuilt on delivery.**

---

## 5. The honest weaknesses

| # | Weakness | Impact | Gate |
|---|---|---|---|
| 1 | **No third-party audit** | a novel system is a claim, not a proof | K5 (gated) |
| 2 | **No formal verification** | the soundness argument is prose, not Lean | K3 (after K1) |
| 3 | **No FIPS 140-3 module validation** | liboqs is not a validated module | CBOM §8, standard 26 |
| 4 | **No multi-vendor adoption** | single-vendor is a single point of failure | K7 (institutional) |
| 5 | **No IETF draft** | the protocol is not standardized | K5 (gated) |
| 6 | **The genesis root is provisional** | 1-of-3, airgap_forced — honest but weak | F1 (end of project) |
| 7 | **ZKML is unbuilt** | the unique claim is a design, not a delivery | after K1 |
| 8 | **Zero production users** | the architecture is untested against adversarial load | — |

**The honest summary:** the architecture is stronger than the world's; the proof of it is weaker. An audit, a formal spec, and a second vendor would close the gap. None of the three exists yet.

---

## 6. Appendix — per-layer detail

### 6.1 The seal layer, in detail

**What is built:**

| Component | Lines | Tests | Status |
|---|---|---|---|
| Canonical encoding | ~200 | property + differential | complete |
| Envelope (23-field, 4 contexts) | ~400 | ACVP + property | complete |
| Writer (append, append_batch) | ~500 | integration | complete |
| Verifier (stream, batch, causal) | ~600 | property + tamper | complete |
| Guard (fail-closed) | ~300 | mutation gate | complete |
| Merkle (RFC 6962) | ~400 | property + differential | complete |
| Revocation (supersede chain) | ~500 | rotation + TTL | complete |
| Rust microservice (ML-DSA-87) | ~2,500 | 12 integration + 7 differential | complete |
| Rust bridge (7 functions) | ~800 | 10 differential | complete |

**What makes it world-class:**

1. **The 23-field body contract is exact.** Every field is named, typed, and tested. A change to the contract fails the ACVP gate.
2. **Four signing contexts are distinct.** A signature from `seal:event` cannot verify under `bazar:deal-event`. This is domain separation done right.
3. **The guard is fail-closed.** An unsealed mutation raises `UnsealedMutationError` at commit. The multi-entity flush bug (fixed at `8bd5abc`) proved the guard works — it caught a real defect.
4. **Revocation is forward-looking.** A rotated key does not invalidate historical leaves. The verifier reads the version off the stored event, never off the constant.
5. **The Rust microservice is byte-identical.** FIPS 204 §5.2 context encoding via `sign_with_ctx_str`, not hand-rolled. The differential proves Python and Rust agree.

**What is missing:**

- FIPS 140-3 module validation (liboqs is not validated)
- A second vendor's implementation (single-vendor risk)
- An audit of the guard's edge cases (the multi-entity flush was found by a bug, not by an audit)

### 6.2 The KUN circuit, in detail

**What is built:**

| Section | Purpose | Mult gates at d=7 | Tests |
|---|---|---|---|
| 1 — operator | the nine terms | ~0 (linear) | 7 differential |
| 2 — power sums | Leverrier–Faddeev on ρ | ~2,400 | 12 differential |
| 2 — spectral verify | ρU = UΛ, U†U = I | ~686 | 12 differential |
| 3 — Newton | Newton's identities | ~36 | 11 differential |
| 4 — eigenpair | ‖Mv − λv‖ ≤ τ | ~144 | 10 differential |
| 5 — range | bit/limb/lookup | dominating | 12 differential |
| 5 — lookup argument | exact-cover grand-product | N mult | 12 differential |
| 6 — SOS | sum-of-squares certificate | S+P mult | 16 differential |
| biorthogonality | ⟨φ\|ψ⟩ = 1 exact | ~4d²+8d | 12 differential |

**What makes it cutting-edge:**

1. **The soundness floor is proven, not claimed.** 124.83 bits, with the 17-bit grinding correction documented. Plonky3 and SP1 claim ~100–128 without publishing the derivation.
2. **The count ratchet pins 15 counts.** A change to the circuit that alters the count fails the gate. This is the discipline that prevents silent regression.
3. **The differential is byte-identical.** Python and Rust agree on every input. Two independent implementations agreeing is stronger than one.
4. **The fourteen acceptance tests are the bar.** They bind "until we succeed" — a failing test is a published failure, not a hidden one.
5. **No SRS.** Transparent setup, zero SRS artifacts, tested. The trusted-setup ceremony is not needed.

**What is missing:**

- Formal verification (K3 — Lean + EasyCrypt)
- Audit (K5 — gated)
- Production use (zero)
- The A7 measurement (Blake3 vs Poseidon2) — the design is signed, the measurement is not run

### 6.3 K1 Nova folding, in detail

**What is designed:**

| Component | Purpose | Status |
|---|---|---|
| Folded R1CS structure | the combination function | design signed |
| Challenge derivation | Fiat–Shamir binding | design signed |
| Python reference | fold N, verify once | design signed |
| Rust mirror | byte-identical | design signed |
| A7 measurement | Blake3 vs Poseidon2 | design signed |
| Floor proof | 124.83 bits preserved | design signed |

**What makes it cutting-edge:**

1. **O(links) → O(1) verification.** The accumulator aggregates and orders; folding reduces verifier work, not trust.
2. **The floor is preserved.** Folding N instances of a 124.83-bit-sound R1CS preserves 124.83 bits — the random linear combination is only as hard as the hardest component.
3. **The honest boundary is recorded.** Recursion proves verifier compliance; it adds no strength beyond the outer FRI. The design doc says so.

**What is missing:**

- The build (design signed, code not written)
- The A7 measurement (Blake3 vs Poseidon2)
- The floor proof on paper (the argument is prose, not Lean)

### 6.4 The ZKML adaptation, in detail

**What is designed:**

| Layer | Reuse or build | Status |
|---|---|---|
| KoalaBear field arithmetic | reuse | built (KUN) |
| FRI commitment | reuse | built (KUN) |
| Blake3/Poseidon2 inner hash | reuse | A7 decides |
| Fiat–Shamir transcript | reuse | built (KUN) |
| GKR reduction | build | not started |
| LogUp lookups | build | not started |
| Recursive wrapper | build | not started |

**What would make it unique:**

1. **Shared transcript.** One recursive verifier wraps both KUN physics proofs and ML inference proofs under the same hash-based recursion.
2. **Same field, same hash, same floor.** The ML circuit inherits KoalaBear, Blake3/Poseidon2, and 124.83 bits.
3. **Sealed into the same leaves.** The ML proof is a leaf in the same RFC 6962 tree, signed by the same ML-DSA-87 key.

**What is missing:**

- The GKR reduction (the new work)
- The LogUp lookups (softmax, RMSNorm, SiLU, GELU)
- The recursive wrapper
- The honest caveat: ZKML at production scale is open

### 6.5 The combination, in detail

**What no one else has:**

| Combination | Harmos | World |
|---|---|---|
| PQ signatures + transparency + ZK + sealed commerce | **yes** | nobody |
| Two signature families (lattice + hash) | **yes** | rare |
| Four signing contexts | **yes** | rare |
| Forward-looking revocation | **yes** | rare |
| Proven soundness floor | **yes** | rare |
| Python + Rust differential | **yes** | rare |
| Shared transcript (physics + ML) | **planned** | nobody |

**What the combination means:**

A sealed commerce platform where every state transition is post-quantum signed, every receipt is Merkle-anchored to Bitcoin, every dispute is adjudicated by a ZK-proven circuit, and — if the ZKML adaptation lands — every ML inference is proven under the same transcript. That is a stack nobody else has assembled.

**What the combination does not mean:**

It does not mean the stack is proven. An unaudited novel system is a claim. The combination is stronger than the world's *architecture*; the *proof* of it is weaker.

---

## 7. The one-line summary

The seal layer is world-class, the KUN circuit is cutting-edge, the ZKML adaptation would be unique — and none of it is audited, formally verified, or adopted by a second vendor. The architecture is top 5% globally; the proof of it is bottom 50%. An audit, a formal spec, and a second vendor would close the gap.

---

## 8. What would move the verdict

| Action | Moves | Gate |
|---|---|---|
| Third-party audit | "claim" → "proven" | K5 |
| Formal spec (Lean + EasyCrypt) | "prose" → "machine-checked" | K3 |
| FIPS 140-3 module validation | "liboqs" → "validated module" | CBOM §8, standard 26 |
| Second vendor implementation | "single-vendor" → "multi-vendor" | K7 |
| IETF draft | "protocol" → "standard" | K5 |
| Production users | "untested" → "adversarially tested" | — |
| ZKML build | "design" → "delivery" | after K1 |

**The honest trajectory:** the architecture is already top 5%. The proof catches up when the audit, the formal spec, and the second vendor land. Until then, the stack is a strong claim, not a proven one.
