# HARMOS — CRYPTOGRAPHIC BILL OF MATERIALS (CBOM)

**Status:** LIVING DOCUMENT — updated at every algorithm decision.
**Standard:** CycloneDX 1.6 CBOM profile; NIST IR 8547 (transition to post-quantum cryptography).
**Authority:** §51 (PQC architecture), §61 (KUN-PQ root), §84–§85 (KUN field), §86 (roadmap), §90.4 (founder ruling B), §94.2 (K1 scope).
**Purpose:** every algorithm, every key, every planned upgrade, every deprecation row — in one place, with the decision gate named.

---

## 1. The three layers

A CBOM that lists only deployed algorithms is incomplete for a project with a documented upgrade path. This document carries three layers:

| Layer | Meaning | Changes when |
|---|---|---|
| **Current** | deployed, in production, signing real state | a new algorithm ships |
| **Planned** | decided or under measurement, with a named gate | the gate closes |
| **Deprecated** | quantum-vulnerable or superseded, with the IR 8547 timeline | the timeline advances |

---

## 2. Current inventory (deployed)

### 2.1 Signatures

| Algorithm | Standard | Use | Signature size | Public key size | Security |
|---|---|---|---|---|---|
| **ML-DSA-87** | FIPS 204 | every seal event, every receipt, every verdict | 4,627 bytes (9,254 hex) | 2,592 bytes (5,184 hex) | Category 5 — ~2^1^ classical, ~2^128 quantum (Module-LWE/SIS) |
| **SLH-DSA-SHAKE-256s** | FIPS 205 | the genesis root, the daily root | 29,792 bytes | 64 bytes | Category 5 — hash-only, survives Shor |

**Signing contexts (4, distinct — a signature from one cannot verify under another):**

| Context | Purpose | Defined in |
|---|---|---|
| `HARMOS-SIG-V2:seal:event` | seal-layer envelope | `lib/seal/envelope.py:44` |
| `HARMOS-SIG-V2:bazar:deal-event` | frozen deal chain | `lib/bazar_event_seal.py:48` |
| `HARMOS-SIG-V2:bazar:signer-delegation` | signer delegation | `lib/bazar_event_seal.py:50` |
| `HARMOS-SIG-V2:marketplace:verify` | marketplace receipt | `schemas/marketplace.py` default |

### 2.2 Key encapsulation

| Algorithm | Standard | Use | Sizes | Security |
|---|---|---|---|---|
| **ML-KEM-768** | FIPS 203 | hybrid transport (R5 rung) | ek 1,184 / dk 2,400 / ct 1,088 / ss 32 bytes | Category 3 — ~2^192 classical, ~2^96 under Grover |
| **X25519** | RFC 7748 | classical leg of the hybrid combiner | 32 bytes | **quantum-vulnerable** — see §4 |

The hybrid combiner is domain-separated SHA-512 with length prefixes (G5) and an algorithm tag binding the classical leg's identity.

### 2.3 Digests

| Algorithm | Standard | Use | Output | Security |
|---|---|---|---|---|
| **SHA-512** | FIPS 180-4 | every canonical digest, every Merkle leaf, every FRI commitment layer (D150) | 64 bytes | collision 2^256 classical, ~2^170.7 quantum (BHT 2^(n/3)) |

### 2.4 The KUN circuit (rung 7)

| Component | Value | Source |
|---|---|---|
| **Field** | KoalaBear, P = 2,130,706,433 | §84.3, §85.1 |
| **Extension degree** | 4 | §85.1 |
| **Soundness floor** | 124.83 bits (17-bit grinding) | `docs/DECISIONS/KUN-SOUNDNESS-LEDGER.md` |
| **Commitment** | FRI — transparent, no SRS | §89.7, `tests/test_kun_no_srs.py` |
| **Inner hash** | **Blake3 (proposed)** — measured against Poseidon2 in K1 | §90.4, §94.2 |
| **Outer hash** | SHA-512 (D150) | §90.4 |
| **Compression** | batched FRI f=4, 7.74× | §90.1 |
| **Accumulator** | `link_i = H(DOMAIN ‖ link_{i−1} ‖ stmt_i)` | §90.3 |

### 2.5 The Rust seal microservice

| Component | Value |
|---|---|
| **Algorithm** | ML-DSA-87 via the `oqs` crate 0.11.0 |
| **liboqs** | 0.13.0 (Rust, static) + 0.16.0 (Python, shared) — coexist via separate processes |
| **Context encoding** | FIPS 204 §5.2 — `sign_with_ctx_str` / `verify_with_ctx_str`, not hand-rolled `ctx ‖ M` |
| **Transport** | HTTP on `127.0.0.1:8092` |

### 2.6 The Rust bridge

| Function | Purpose |
|---|---|
| `canonical_hash`, `canonical_hash_hex` | canonical JSON digest |
| `merkle_leaf`, `merkle_node`, `merkle_root` | RFC 6962 |
| `domain_leaf_hash`, `domain_canonical_hash` | domain-separated variants |

Feature flag: `HARMOS_SEAL_BACKEND=rust|python|auto` (default `auto`). Differential: 10 tests, byte-identical.

---

## 3. Planned inventory (with decision gates)

### 3.1 The inner hash — Blake3 vs Poseidon2

| Candidate | Status | Gate | Source |
|---|---|---|---|
| **Blake3** | proposed (founder ruling B, 2026-12-03) | measured against Poseidon2 in K1's design phase | §90.4, §94.2 |
| **Poseidon2** | candidate | measured against Blake3 in K1's design phase | §90.4, §94.2 |

**The measurement protocol** (from `docs/DECISIONS/K1-NOVA-FOLDING-DESIGN.md` §6):

| Axis | Unit | Corpus |
|---|---|---|
| Prover time | seconds per folded proof, N=8 | `dev/kun/b3_baseline.json` |
| Verifier time | milliseconds per folded proof | same |
| Proof size | bytes, folded vs flat | same |
| Constraint count | R1CS gates for the hash, per instance | same |
| Soundness | bits, both hashes | same |

**What decides:** the hash that wins on (prover time × proof size) at equal soundness. If Blake3 wins, ruling B stands. If Poseidon2 wins by >20% on both axes, a new founder ruling is required before the build.

**What does NOT decide:** FIPS status (neither is FIPS; both are proposed), community adoption, or the outer layer (stays SHA-512, D150).

### 3.2 The KUN build (K1–K7)

| # | Item | Gate | Source |
|---|---|---|---|
| **K1** | Nova-style verifier folding — O(links) → O(1) | design doc signed (`a850403`) | §94.2 |
| **K2** | B4 — Go/WASM second implementation (E13 byte-agreement) | after K1 | §86.4 |
| **K3** | B5 — formal spec (Lean + EasyCrypt) | after K1 | §86.4 |
| **K4** | B7 — GPU prover | after K1 | §86.4 |
| **K5** | C1–C3 — audit / IETF draft / bug bounty | **GATED** | §86.5 |
| **K6** | C4/C5 — WASM verifier + Docker; conformance suite | after C1 | §86.5 |
| **K7** | D1–D3 — multi-vendor, ISO/IEC, Tier A | institutional | §86.6 |

### 3.3 The PQC build (founder-held)

| # | Item | Gate | Source |
|---|---|---|---|
| **F1** | KUN-PQ root ceremony — SLH-DSA-SHA2-256s, 3-of-5 Shamir, air-gapped | end of project | §61 |
| **F4** | SLH enablement (D83) — co-signature form on checkpoint root | founder signature | §62 |
| **A9** | Genesis MPC ceremony | gated | §62 |

### 3.4 ZKML adaptation — the recommended stack

The KUN circuit is a zero-knowledge proof system for a quantum constraint. A
ZKML adaptation — proving ML inference in zero knowledge — is **not yet
scoped**. The infrastructure that would carry it:

| Component | Current state | ZKML adaptation |
|---|---|---|
| R1CS sections 1–6 | built, 5,803 mult gates at d=7 | the constraint system generalizes to any arithmetic circuit |
| FRI commitment | transparent, no SRS | the same |
| Nova folding (K1) | design signed | folds N inference proofs into one |
| GPU prover (B7) | gated | the prover cost is the bottleneck for ML-scale circuits |

**Status:** not scoped. The CBOM records the infrastructure, not a commitment.

#### 3.4.1 The three invariants any ZKML stack must preserve

1. **Post-quantum soundness** — anchored by FIPS 204 ML-DSA-87
2. **Transparency without trusted setup** — no ceremony, no SRS
3. **Operational alignment with small-field, hash-based proof infrastructure** — KoalaBear (P = 2^31 − 2^24 + 1), FRI, Blake3/Poseidon2

A stack that introduces elliptic-curve discrete logarithm or pairing
assumptions collapses the post-quantum floor the RFC 6962 Merkle seal layer
guarantees.

#### 3.4.2 The candidate assessment

| Stack | Verdict | Why |
|---|---|---|
| **Lagrange DeepProve** (GKR + Basefold/WHIR/FRI over Plonky3) | **primary fit** | shares KoalaBear, FRI, Blake3/Poseidon2 with KUN; GKR reduces layer-by-layer matmul claims without committing every intermediate wire; LogUp for non-linearities (softmax, RMSNorm, SiLU, GELU); Plonky3 small-field ecosystem applies directly |
| **Binius** (binary tower fields) | **specialized alternative** | best for INT4/binary/ternary weights; eliminates prime-field modular reduction; hash-based Brakedown/FRI commitments stay transparently post-quantum; but splits field arithmetic from KUN |
| EZKL (Halo2 + the retired trusted-setup scheme) | **rejected** | elliptic curve — broken by Shor |
| Modulus Rocky/Remainder | **rejected** | the retired trusted-setup scheme or Hyrax — broken by Shor |
| Jolt / Lasso | **rejected** | Dory/Hyrax backends break PQ; zkVM instruction-fetch overhead on dense tensor algebra |
| SP1 / RISC Zero | **rejected** | cycle blowup emulating matrix algebra in a RISC-V trace; SP1 Hypercube's memory argument uses DL over the degree-7 extension of KoalaBear — broken by Shor despite sharing the base prime |
| Giza (Cairo) | **rejected** | PQ-transparent via FRI, but forces felt252/Mersenne31 and Cairo VM overhead, not native Plonky3 KoalaBear |

#### 3.4.3 The one-line answer

DeepProve over Plonky3/KoalaBear with FRI or WHIR commitments — same field,
same hash, same transparency, same post-quantum floor. Binius only if the
models are heavily quantized.

#### 3.4.4 The honest caveat

ZKML at production scale is an open problem. Proving a 7B-parameter
transformer in zero knowledge is not yet viable. The KUN circuit proves a
quantum constraint, not an ML model — the adaptation is a different circuit,
not a reuse.


### 8.1 Tier 1 — directly applicable

| # | Standard | Covers | Status | Plane |
|---|---|---|---|---|
| 1 | **RFC 9943 — SCITT** | Supply Chain Integrity, Transparency, Trust | ADOPTED | receipts (§37) |
| 2 | **RFC 8785 — JCS** | JSON Canonicalization Scheme | CANDIDATE | seal layer — `tests/test_canonical_jcs.py` measures the profile; 4 divergences pinned (non-ASCII escaping, floats, booleans, UTF-16 key order) |
| 3 | **RFC 6962 / RFC 9162 — CT v1/v2** | Certificate Transparency | ADOPTED | trees — RFC 6962 Merkle |
| 4 | **RFC 4998 / RFC 5035 — ERS** | Evidence Record Syntax | CANDIDATE | proof — long-term evidence validation |
| 5 | **RFC 3161 — TSP** | Time-Stamp Protocol | CANDIDATE | proof — second timestamp authority path |
| 6 | **W3C VC 2.0** | Verifiable Credentials | CANDIDATE | marketplace — the delegation as a VC |
| 7 | **W3C DID Core 1.0** | Decentralized Identifiers | CANDIDATE | identity — realm/signer as a DID |
| 8 | **CycloneDX 1.6 — CBOM profile** | Cryptographic Bill of Materials | ADOPTED | this document |
| 9 | **SPDX 3.0** | Software Bill of Materials | CANDIDATE | supply chain — the SBOM companion |
| 10 | **SLSA 1.0** | Supply Chain Levels for Software Artifacts | CANDIDATE | CI — build provenance |

### 8.2 Tier 2 — plane-specific

| # | Standard | Covers | Status | Plane |
|---|---|---|---|---|
| 11 | **RFC 9334 — RATS** | Remote ATtestation procedureS | CANDIDATE | citadel — attestation |
| 12 | **RFC 9711 — EAT** | Entity Attestation Token | CANDIDATE | citadel — attestation token format |
| 13 | **C2PA 2.x** | Content Provenance and Authenticity | CANDIDATE | oracle news — provenance manifest |
| 14 | **eIDAS 2.0 / EUDI Wallet ARF** | EU digital identity | REFERENCE | identity — EU users |
| 15 | **FAPI 2.0** | Financial-grade API | CANDIDATE | marketplace — commerce API profile |
| 16 | **ISO 20022** | Financial messaging | REFERENCE | custody — settlement messages |
| 17 | **RFC 9421 — HTTP Message Signatures** | Signed HTTP requests | CANDIDATE | API surface — request signing |
| 18 | **RFC 9530 — Digest Fields** | HTTP content digests | CANDIDATE | API surface — body digest header |
| 19 | **RFC 9449 — DPoP** | Demonstrating Proof of Possession | CANDIDATE | auth — token binding |
| 20 | **OpenID4VC / OpenID4VP** | Credential issuance / presentation | CANDIDATE | identity — VC exchange |
| 21 | **SD-JWT** | Selective disclosure JWT | CANDIDATE | identity — minimal claim disclosure |
| 22 | **ISO/IEC 18013-5 — mDL** | Mobile driver's license | REFERENCE | identity — mDL profile |

### 8.3 Tier 3 — institutional / certification

| # | Standard | Covers | Status | Plane |
|---|---|---|---|---|
| 23 | **ISO/IEC 27001:2022** | Information security management | CANDIDATE | the ISMS the audit feeds |
| 24 | **ISO/IEC 27701** | Privacy information management | CANDIDATE | the PIMS |
| 25 | **ISO/IEC 15408 — Common Criteria** | Security evaluation | REFERENCE | formal evaluation path |
| 26 | **FIPS 140-3** | Cryptographic module validation | CANDIDATE | liboqs module validation |
| 27 | **PCI DSS 4.0** | Payment card industry | REFERENCE | if card data is touched |
| 28 | **BSI TR-02102-1** | German crypto recommendations | REFERENCE | second national authority |
| 29 | **ANSSI** | French crypto guidance | REFERENCE | third national authority |
| 30 | **ETSI TS 103 744** | PQ hybrid schemes | CANDIDATE | the hybrid combiner |
| 31 | **ISO/IEC 23837** | PQ security evaluation | REFERENCE | PQ-specific evaluation |

### 8.4 Tier 4 — AI / ZKML

| # | Standard | Covers | Status | Plane |
|---|---|---|---|---|
| 32 | **ISO/IEC 42001:2023** | AI management system | CANDIDATE | ZKML adaptation governance |
| 33 | **NIST AI RMF 1.0** | AI Risk Management Framework | CANDIDATE | ZKML risk model |
| 34 | **ISO/IEC 22989** | AI concepts and terminology | REFERENCE | vocabulary |
| 35 | **ISO/IEC 23053** | AI framework | REFERENCE | framework |
| 36 | **ZKProof Community Reference** | ZK proof system standards | REFERENCE | KUN circuit external reference |

### 8.5 The conformance gate

A standard moves from CANDIDATE to ADOPTED only when a test proves it. The
test lives in the plane's suite, named for the standard:

| Standard | The test that would prove it |
|---|---|
| JCS (2) | `tests/test_canonical_jcs.py` — the HARMOS profile measured against RFC 8785; 4 divergences pinned as strict xfails |
| ERS (4) | `tests/test_evidence_record.py` — an evidence packet validates under RFC 4998 |
| VC 2.0 (6) | `tests/test_marketplace_vc.py` — the delegation verifies as a VC |
| SLSA (10) | `.github/workflows/` — build provenance attestation |
| RATS (11) | `tests/test_citadel_rats.py` — the attestation follows RFC 9334 |
| C2PA (13) | `tests/test_oracle_c2pa.py` — a news item carries a C2PA manifest |
| FAPI 2.0 (15) | `tests/test_marketplace_fapi.py` — the commerce API profile |
| ETSI TS 103 744 (30) | `tests/test_hybrid_etsi.py` — the combiner follows the standard |

A standard with no test is a CANDIDATE, never ADOPTED. The CBOM records the
status honestly.

### 8.6 The one-line summary

36 standards tracked: 3 adopted (SCITT, CT, CycloneDX), 19 candidates with
named gates, 14 references. A standard becomes ADOPTED only when a test
proves it.
