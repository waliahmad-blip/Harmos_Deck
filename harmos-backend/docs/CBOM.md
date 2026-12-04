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
| **Soundness floor** | 124.83 bits (17-bit grinding) | `docs/DECISIONS/KUN-SOUNDNESS.md` |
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

| # | Item | Gate | Est. | Source |
|---|---|---|---|---|
| **K1** | Nova-style verifier folding — O(links) → O(1) | design doc signed (`a850403`) | 4–6 wks | §94.2 |
| **K2** | B4 — Go/WASM second implementation (E13 byte-agreement) | post-K1 | 4 mo | §86.4 |
| **K3** | B5 — formal spec (Lean + EasyCrypt) | post-K1 | 4 mo | §86.4 |
| **K4** | B7 — GPU prover | post-K1 | 4 wks | §86.4 |
| **K5** | C1–C3 — audit / IETF draft / bug bounty | **GATED** | — | §86.5 |
| **K6** | C4/C5 — WASM verifier + Docker; conformance suite | post-C1 | — | §86.5 |
| **K7** | D1–D3 — multi-vendor, ISO/IEC, Tier A | institutional | — | §86.6 |

### 3.3 The PQC build (founder-held)

| # | Item | Gate | Source |
|---|---|---|---|
| **F1** | KUN-PQ root ceremony — SLH-DSA-SHA2-256s, 3-of-5 Shamir, air-gapped | end of project | §61 |
| **F4** | SLH enablement (D83) — co-signature form on checkpoint root | founder signature | §62 |
| **A9** | Genesis MPC ceremony | 6 wks, gated | §62 |

### 3.4 ZKML adaptation

The KUN circuit is a zero-knowledge proof system for a quantum constraint. A ZKML adaptation — proving ML inference in zero knowledge — is **not yet scoped**. The infrastructure that would carry it:

| Component | Current state | ZKML adaptation |
|---|---|---|
| R1CS sections 1–6 | built, 5,803 mult gates at d=7 | the constraint system generalizes to any arithmetic circuit |
| FRI commitment | transparent, no SRS | the same |
| Nova folding (K1) | design signed | folds N inference proofs into one |
| GPU prover (B7) | planned | the prover cost is the bottleneck for ML-scale circuits |

**Status:** not scoped. The CBOM records the infrastructure, not a commitment.

---

## 4. Deprecation timeline (NIST IR 8547)

| Algorithm | Status | Deprecated | Disallowed | Replacement |
|---|---|---|---|---|
| **X25519** | quantum-vulnerable PKC | after 2030 | after 2035 | ML-KEM-768 (already the primary leg) |
| **RSA** (if present) | quantum-vulnerable PKC | after 2030 | after 2035 | ML-DSA-87 / SLH-DSA |
| **ECDSA** (if present) | quantum-vulnerable PKC | after 2030 | after 2035 | ML-DSA-87 |
| **ECDH** (if present) | quantum-vulnerable PKC | after 2030 | after 2035 | ML-KEM-768 |
| **ML-DSA-87** | destination | — | — | — |
| **SLH-DSA** | destination | — | — | — |
| **ML-KEM-768** | destination | — | — | — |
| **SHA-512** | hash (Grover only halves) | — | — | — |
| **Blake3** | proposed (inner) | — | — | — |
| **Poseidon2** | candidate (inner) | — | — | — |

**The clock:** X25519 is the only quantum-vulnerable algorithm in the current inventory. It is the classical leg of the hybrid combiner — the ML-KEM-768 leg already carries the post-quantum security. The hybrid is the transition mechanism; the classical leg can be dropped after 2035 without changing the security claim.

---

## 5. The decision log

| Date | Decision | Source |
|---|---|---|
| 2026-11-08 | ML-DSA-87 for seals, SLH-DSA for roots | §51 |
| 2026-11-16 | SHA-512 for all digests (D140) | §51 |
| 2026-12-01 | KoalaBear + degree-4 at ~124 bits (advisor change #1) | §85.1 |
| 2026-12-01 | SOS certificate, not descent history (advisor change #3) | §85.1 |
| 2026-12-03 | Blake3 for the inner circuit, deferred to K1 (ruling B) | §90.4 |
| 2026-12-03 | Poseidon2 measured against Blake3 in K1's design phase | §90.4, §94.2 |
| 2026-12-03 | F6 — SOS degree bound = 8 | §89.5 |
| 2026-12-04 | K1 design appendix signed — the measurement protocol is the gate | `a850403` |

---

## 6. How this document stays current

| Trigger | Action |
|---|---|
| A new algorithm ships | add to §2, remove from §3 |
| A gate closes | move the item from §3 to §2 (or delete if rejected) |
| A deprecation date passes | update §4 |
| A founder ruling lands | add to §5 |
| The audit starts | the CBOM is deliverable 7 of `docs/AUDIT-SCOPE.md` §5 |

**The manifest generator** (`scripts/audit_manifest.py`) hashes every in-scope file, including this one. A CBOM that drifts from the code is caught by the manifest check.

---

## 7. The one-line summary

Every algorithm is named with its standard, its size, its security level, its use, and — for the planned ones — the gate that decides it. The CBOM is not a snapshot; it is the record of what is deployed, what is coming, and what is leaving.
