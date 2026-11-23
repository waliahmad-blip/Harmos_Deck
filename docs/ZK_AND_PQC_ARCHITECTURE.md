> STATUS 2026-11-18 (Cross-Verified & Reconciled): Technical cryptographic specification audited and updated against `HARMOS_MASTER_LEDGER_v1.6.md` (Appendix J and Current State block — governs wherever any historical snapshot disagrees), `HARMOS — Platform Overview (2026-11-18)` (branch `main`, Stage 5 complete `commit 32e573b`, `G3` signed revocation wave in flight), `HARMOS — Canonical Technical & Governance Blueprint (v3)`, `CycloneDX 1.6 CBOM v2 (2026-11-18)`, `Stage 2 — Gate 2 Report (Reconciled)`, and `SYSTEM PROMPT — HARMOS PQC ARCHITECT (v3.1)`.
> **Major Architectural Update (`Stage 5`, `commit 32e573b`, Decision `D15`):** In Stage 5, the legacy sub-post-quantum `EZKL / halo2 / KZG` `BN254` zero-knowledge conservation stack documented in earlier snapshots was **deleted** (archived at git tag `archive/d15-ezkl-final`) and replaced by **BUILT `NIST FIPS 204 ML-DSA-87` signed recomputation** over `SHA-512` Merkle-committed inputs and exact `int64` quantized arithmetic at **Router #22 (`POST /v1/verify/conservation`)** (`zero_knowledge: false`, `completeness_bound: false`). All historical `EZKL/BN254` parameters and digests are preserved in §3.2 strictly as deleted provenance.

# Signed Conservation Verification and Post-Quantum Signatures: Separate Guarantees

**Scope of this document.** HARMOS makes two active cryptographic guarantees (`Signature Authenticity` and `Deterministic Conservation Recomputation`) and one external existence-anchoring guarantee (`Permanence / Existence in Time`, currently **BUILT** as an adapter with **`0` live anchors** ahead of launch pre-flight gates). They rest on different mathematics, fail independently, and are pinned by separate artifacts. This specification separates them so a reader, auditor, or presenter cannot merge them, states the exact limit of each claim in the same section as the claim, and labels every mechanism **BUILT**, **IN FLIGHT**, **PLANNED**, or **DELETED**.

**How to falsify this document.** Every claim below is tied to a byte length, a `SHA-512` (`128-hex`) or `SHA-256` (`64-hex`) digest, a NIST FIPS / IETF RFC publication number, or an exact integer arithmetic identity recomputable offline from public fields alone. If any digest, length assertion, or fail-closed verification check fails, the corresponding claim is void. If any conservation response sets `zero_knowledge: true` or `completeness_bound: true` before a post-quantum-sound prover and verified external anchor exist, that claim is void.

---

## 1 · Summary Table of Independent Guarantees (`2026-11-18`)

| Guarantee & Status | Mechanism & Standard | Quantum-Resistant? | What It Proves | What It Does Not Prove |
|---|---|---|---|---|
| **1. Signature Authenticity & Key Revocation**<br>*(Signature: **BUILT**; `G3` Revocation: **BUILT** core / `GET` route **IN FLIGHT**)* | `ML-DSA-87` (`NIST FIPS 204`, Category 5; `4,627`-byte signature, `2,592`-byte public key, `32`-byte raw seed in `Citadel`), domain-separated via `HARMOS-SIG-V2:<plane>:<object>` over length-prefixed `SHA-512` transcripts (`…/v2-sha512\x00`), paired with Genesis-signed `ML-DSA-87` revocation lists (`HARMOS-SIG-V2:revocation:list`, `≤90`-day window). | **Yes**, under the `ML-DSA-87` lattice assumption: forgery costs **`~2^192` classical** and **`~2^128` quantum** operations (`NIST` Category 5 floor — both values, always: `C5`). | That the exact receipt bytes (including action, `conclave_verdict`, `SHA-512` `manifest_hash`, `SHA-512` `merkle_root`, and v2 `assurance_profile`) were signed by the private key matching the public key, and that the key is unrevoked in the supplied signed revocation list. | That the signer was authorized in human business terms, that the key was not stolen (`Citadel` `PROD` witnessed ceremony owed), that the receipt's business content is truthful, or that `FIPS 204` `ACVP` project-wide `KATs` have run (`R1` pre-flight owed). |
| **2. Checkpoint Co-Signing**<br>*(**PLANNED** — Launch Blocker, Stage 9 / Pre-Anchor)* | `SLH-DSA-SHA2-256s` (`NIST FIPS 205`, Category 5; `29,792`-byte stateless hash-based signature) co-signing daily `CORE` checkpoint roots alongside `ML-DSA-87` under a **dual-sign AND-policy** with a separate keypair in separate offline/HSM custody. | **Yes**, under stateless hash-only assumptions (`FIPS 205` Category 5), independent of lattice hardness. | Once built and integrated, that daily checkpoint permanence rests on two independent post-quantum assumption families (one lattice, one hash-only). | Nothing today — `slh_dsa` is currently absent from `harmos.lib` (provider selection pending; explicit launch blocker). |
| **3. Arithmetic Conservation Verification**<br>*(**BUILT** — Stage 5 `commit 32e573b`, `D15` replacement for deleted `EZKL/BN254`)* | Router #22 (`POST /v1/verify/conservation`): `ML-DSA-87` signature verification over a canonical statement + `64-byte SHA-512` Merkle leaf inclusion + exact `int64` quantized arithmetic (`INT64_EXACT_QUANTIZED_1E8`, floats refused at parse) enforcing `residual == 0` (`F50`) across 6 gates (`31` known-answer self-tests). | **Yes** for signature and `SHA-512` leaf commitment (`~2^170.7` BHT PQ collision). **Not zero-knowledge (`zero_knowledge: false`)** — inputs/legs are visible. | That a signed canonical ledger statement balances exactly (`residual == 0` in `INT64_EXACT_QUANTIZED_1E8`) and each leaf is committed in the `SHA-512` Merkle tree. | **Zero-knowledge privacy (`zero_knowledge: false`)**, omission-exclusion (`completeness_bound: false`), or that the underlying off-chain funds are real, distinct, or lawful. *(Legacy `EZKL/BN254` was deleted in Stage 5; future PQ-sound `KUN-PQ` `R7` is scheduled post-Stage 9.)* |
| **4. Permanence / Existence in Time**<br>*(Adapter **BUILT**; **`0` Live Anchors Today** — Launch Gate)* | Daily `64-byte SHA-512` (`128-hex`) odd-node-promotion Merkle root committed externally via a labelled Bitcoin/OpenTimestamps adapter (`SHA-256(domain‖root)` under evidence label `EXTERNAL_RECORDED`), chaining `receipt -> daily root -> Bitcoin block` via `.ots` proofs (`alice` & `bob` calendars + pruned Bitcoin Core `v32.1.0`). | Internal Merkle root rests on `SHA-512` (`~2^170.7` BHT PQ collision; `2^256` Grover preimage). The external `SHA-256(domain‖root)` OTS commitment is a classical existence adapter (`EXTERNAL_RECORDED`); the PQ claim rests on `ML-DSA-87` above the rail. | Once live, that the daily checkpoint root — and any receipt with a valid inclusion path — existed no later than a confirmed Bitcoin block height. | **Any live anchor today (`anchored: false`, `block_number: null` everywhere until all 5 anchor pre-flight gates pass)**; exact receipt creation timestamp (upper bound only); content truthfulness; or finality prior to sufficient block confirmations. |

The four rows are not interchangeable and are not cumulative. Row 1 does not make Row 3 zero-knowledge; Row 3 does not prove who authorized an off-chain bank transfer; Row 4 proves existence in time once anchored, not authorship or truth.

---

## 2 · Post-Quantum Signatures (`ML-DSA-87` & Planned `SLH-DSA` Dual-Sign)

### 2.1 · What Exists (`BUILT` — `harmos.lib.merkle.PQCSigner` & `harmos.lib.revocation`)
Every v2 `ExecutionReceipt` (`harmos.lib.receipt.ExecutionReceipt`), daily `CORE` checkpoint root, and `G3` revocation list is signed with **`ML-DSA-87`**, standardized in **`NIST FIPS 204`** at **NIST Security Category 5**. Measured object sizes (asserted fail-closed on every sign and verify call; never sniffed) are:

| Cryptographic Object | Exact Size (Bytes) | Hex Characters | Custody & Wire-Format Rules (`2026-11-18`) |
|---|---|---|---|
| `ML-DSA-87` Signature (`FIPS 204`) | **`4,627`** | **`9,254`** | Bound to `HARMOS-SIG-V2:<plane>:<object>` over length-prefixed canonical transcripts with NUL-terminated domain tag (`…/v2-sha512\x00`) |
| `ML-DSA-87` Public Key (`FIPS 204`) | **`2,592`** | **`5,184`** | Embedded in full inside `ExecutionReceipt` and `G3` revocation lists (`HARMOS-SIG-V2:revocation:list`) — never truncated 16-hex fingerprints alone |
| `ML-DSA-87` Private Seed (`Citadel`) | **`32`** | **`64`** | Raw-seed custody doctrine in `Citadel` (seeds stored, never expanded keys); offline witnessed `Genesis PROD` key ceremony owed before launch (dev key active today) |
| `SLH-DSA-SHA2-256s` Signature (`FIPS 205`, **PLANNED**) | **`29,792`** | **`59,584`** | Stateless hash-based Category 5 co-signature on daily `CORE` checkpoints only (dual-sign AND-policy, separate offline/HSM keypair; provider pending, launch blocker) |

These signature sizes are larger than classical `ECDSA`/`Ed25519` signatures. That storage and bandwidth cost is paid per receipt off-chain so that only a single `64-byte SHA-512` daily checkpoint root (compressed via labelled `SHA-256(domain‖root)` for OTS) needs to touch Bitcoin (§4). Size is a transport/storage property, not a security proof.

### 2.2 · Cryptographic Security Bounds (Canonical `C5` Framing)
* **Security Target:** Against `NIST FIPS 204` Category 5 `ML-DSA-87`, forging a valid signature over a distinct message without the private key requires approximately **`2^192` classical operations** and approximately **`2^128` quantum operations** (`Ledger §9`, `C5` — both numbers are always stated together).
* **Retired Classical Thermodynamic Framing (`VOICE_PRESENTER §8`, `Ledger §9`):** Earlier draft documents converted `2^192` operations into classical Landauer-limit joules, solar output years (`"1,491 sun-years"`), and global electricity fractions (`"five-in-a-quintillion"`). **That framing is permanently retired and banned across all HARMOS surfaces** because classical thermodynamic arithmetic mischaracterizes a post-quantum lattice security bound and ignores key extraction or side-channel risks.
* **Algorithm Agility Without Downgrade (`WIRE_FORMAT §2`):** Every signed envelope binds `algorithm_id`, envelope version, required `digest_algorithm` (missing equals immediate refusal, never defaulted), `key_class` (`PROD` vs. `DEV` — `DEV` keys and `DEV` revocation lists are rejected in `PROD` at parse time), `key_id`, and `FIPS 204` context separation (`HARMOS-SIG-V2:<plane>:<object>`).

### 2.3 · What Signature Verification Proves
That the exact canonical receipt bytes — including `receipt_id`, `agent_id`, `action`, `conclave_verdict`, `SHA-512` `manifest_hash`, `SHA-512` `merkle_root`, `nonce`, `timestamp`, and v2 `assurance_profile` — were signed by the holder of the private key corresponding to the pinned `2,592`-byte public key, and that the public key has not been revoked in an unexpired Genesis-signed revocation list (`issued_at`/`expires_at` within a `90`-day window, strictly increasing sequence number).

### 2.4 · What Signature Verification Does Not Prove
* **Key Theft & Hardware Attestation:** It does not prove the signing device was uncompromised or that an offline `PROD` HSM ceremony has occurred. Today, `Genesis PROD` offline key generation is still pending (launch blocker), and loopback/dev receipts carry `assurance_profile` `SOFTWARE_MODELLED` rather than hardware enclave attestation.
* **Content Truthfulness:** It does not prove the receipt's commercial or factual statements are true — only who signed which bytes.
* **FIPS 204 Conformance `KATs` (`R1` Pre-Flight Gate):** Round-trip tests verify internal signer/verifier consistency (`1,832` passing tests), and one pinned cross-implementation `KAT` covers the canonical revocation transcript; project-wide `FIPS 204` `ACVP` Known-Answer Tests remain an explicit pre-anchor gate (`Overview §3.3, §7`).
* **Zero-Knowledge Hiding:** Signatures do not hide receipt fields or make §3 zero-knowledge.

---

## 3 · Arithmetic Conservation Verification (`Stage 5` Signed Recomputation) & Historical `D15` Supersession

### 3.1 · Active Mechanism (`BUILT` — Stage 5 `commit 32e573b`, Router #22 `POST /v1/verify/conservation`)
In **Stage 5 (`commit 32e573b`, Decision `D15`)**, HARMOS replaced the legacy pairing-based conservation circuit with deterministic, post-quantum-authenticated **signed recomputation** at **Router #22 (`POST /v1/verify/conservation`)**, backed by **`31` known-answer self-tests** and **six fail-closed verification gates**:

| Field / Gate | Canonical Value (`2026-11-18`) | Engineering Rule |
|---|---|---|
| **Endpoint & Router** | `POST /v1/verify/conservation` (Router #22) | Mounted in `main.py`; rate-limited via `slowapi`; fail-closed env config at import (`extra="forbid"`) |
| **Signature Gate** | `ML-DSA-87` (`NIST FIPS 204`, Category 5) | Verifies canonical statement under `HARMOS-SIG-V2:<plane>:<object>` |
| **Commitment Gate** | `SHA-512` (`64-byte` / `128-hex`) Merkle inclusion | Walks leaf digest up odd-node-promotion tree (`~2^170.7` BHT PQ collision bound) |
| **Arithmetic Gate (`F50`)** | `INT64_EXACT_QUANTIZED_1E8` (exact `int64`) | Refuses floating-point inputs at parse; recomputes invariant digest and enforces `residual == 0` (`F50`); unbalanced valid signatures return HTTP `200` with `balanced: false` |
| **Explicit Caveat Fields** | `"zero_knowledge": false`<br>`"completeness_bound": false` | Built directly into every response payload (`Overview §3.4`) — never omitted or overridden |

**What §3 Proves Today:** That a canonical accounting statement signed with `ML-DSA-87` and committed in a `SHA-512` Merkle tree satisfies exact `int64` arithmetic balance (`residual == 0`) upon independent offline recomputation.

**What §3 Does Not Prove Today:**
* **Zero-Knowledge Privacy (`zero_knowledge: false`):** Transaction legs and quantized amounts are visible to the verifier; nothing is hidden.
* **Omission Exclusion (`completeness_bound: false`):** Merkle leaf inclusion proves that verified leaves are in the tree, not that other leaves were omitted, until an external existence anchor is cryptographically verified.
* **External Solvency:** It does not prove that off-chain bank balances or physical assets actually exist outside the signed statement.

### 3.2 · Historical Provenance Record — Deleted `EZKL / halo2 / KZG` `BN254` Stack (`Stage 5`, `D15`, `archive/d15-ezkl-final`)
*(Retained strictly for audit traceability; **DELETED** from `main` in Stage 5 `commit 32e573b` and `CycloneDX 1.6 CBOM v2` component `crypto/kzg-bn254`.)*
* **Deleted Engine & Curve:** `EZKL 23.0.5`, `halo2/KZG` over elliptic curve `BN254` (`input_scale: 8`, `param_scale: 8`, `input_visibility: Public` per `F22`, `post_quantum: false`). Because `BN254` relies on discrete logarithms (broken by Shor's algorithm) and an unattested public `SRS` setup, it violated Non-Negotiable Constraint #1 (`No sub-post-quantum boundary`) and was permanently removed in Stage 5 (`archive/d15-ezkl-final`). Dropping the legacy `zkml_status` database column is scheduled in **Stage 8**.
* **Historical Pinned Digests (Archived):**
  * Archived `vk.key` (`263,431 bytes`): `SHA-256` `6756b82378ca0608d1051281c1f7f22c0fed8670459774a5f4fd461896fd1dc0`
  * Archived `kzg.srs` (`16,777,476 bytes`): `SHA-256` `41509f380362a8d14401c5ae92073154922fe23e45459ce6f696f58607655db7`
  * Historical compiler finding (`BC1`): `onnx -> compiled` was non-deterministic (`0984a464` vs. `609f4ecf`), whereas `compiled -> vk` was byte-stable.
  * Historical deferred three-flow model (`T21`, $\sum \text{in} - \sum \text{out} - \sum \text{fees} = 0$ at scale $2^{12}$): superseded by the `D15` architectural pivot to signed recomputation and `KUN-PQ` (`R7`).

### 3.3 · Platform Zero-Knowledge Doctrine & Founder's `KUN-PQ` (`R7`)
* **Zero-Knowledge Doctrine (`Blueprint v3 §6.2`, `PQC Architect Prompt v3.1`):** No zero-knowledge claim is permitted anywhere in HARMOS until a post-quantum-sound prover passes its verification bar.
* **`KUN-PQ` (`R7` — `PLANNED`, Post-Stage 9):** Co-Founder & CEO Wali Ahmad's proprietary equation and hash-based proof system (`FRI + Fiat-Shamir`, STARK-family, raw proofs never `Groth16`-wrapped, `SHA-512` inner hashing per `D162`, mandatory exact integer/rational arithmetic because Term 9 is `~10^36×` larger than the remaining terms, `dt`/`m`/`h` + 16 founder-gated parameters per `C20`, unbounded `ln f` slack, functions `≤ 80` lines per `D122`, and a 12-test enumerated gate under *"false until it succeeds"*). Specification runs in parallel now; implementation follows Stage 9.

---

## 4 · Permanence, `SHA-512` Merkle Commitments & External Rail Doctrine

### 4.1 · What Exists (`BUILT` Internal Merkle & Adapter; **`0` Live Anchors Today**)
* **Receipts Never Go on Bitcoin:** No raw receipt, payload, signature, or public key is written to the Bitcoin blockchain. Receipts stay in HARMOS's append-only log (`Chronicle` / production `PostgreSQL`).
* **Internal `SHA-512` Odd-Node-Promotion Merkle Trees (`BUILT` — `D140` / `D162`):** Leaf receipts and `CORE` daily epoch trees use **`64-byte SHA-512` (`128-hex`)** digests with domain-separated tags and **odd-node promotion** (never leaf duplication, eliminating `CVE-2012-2459`). By the Brassard-Høyer-Tapp (`BHT`) quantum collision bound ($2^{n/3}$ at $n=512$), internal Merkle trees hold **`~2^170.7` post-quantum collision resistance** and **`2^256` Grover preimage resistance**. *(Launch blocker: Stage 8 additive-first `PostgreSQL` column widening across `202` `String(64)` columns in `10` models to persist 128-hex `SHA-512` digests.)*
* **Labelled External Existence Adapter (`EXTERNAL_RECORDED` — `anchors_ots.py`, `anchor_epoch.py`):** Because OpenTimestamps/Bitcoin commits 32-byte digests, HARMOS uses an explicitly labelled adapter committing `SHA-256(domain‖root)` into a Bitcoin `OP_RETURN` transaction as `EXTERNAL_RECORDED` existence evidence (`Ledger §17`, `Overview §2`). The post-quantum authenticity claim rests on the `ML-DSA-87` signature (and planned `SLH-DSA` co-signature) above the rail, with long-term renewal following `RFC 4998` principles.
* **Dual OpenTimestamps Calendars & Local Pruned Node:** Configured against two independent trustless calendars (`alice.btc.calendar.opentimestamps.org` and `bob.btc.calendar.opentimestamps.org`), upgraded and verified via `ots upgrade` / `ots verify` against a local pruned Bitcoin Core `v32.1.0` node (`127.0.0.1:8332`, loopback RPC only), with `SENTINEL` (`check_anchors.py`) raising an alarm if any epoch remains unanchored for `> 26 hours`. Secondary `RFC 3161` qualified TSA timestamping (`D43`) is **PLANNED**.
* **Current Live Status (`2026-11-18`):** **`0` live Bitcoin anchors exist today** (`anchored: false`, `block_number: null` everywhere). Execution of the first live anchor is blocked until all **five anchor pre-flight gates** pass: (1) incident residue closed; (2) `R1` primitive `ACVP KATs` + `24` verify self-tests passing; (3) `E13` independent second verifier achieving byte-for-byte agreement on the first receipt; (4) `E6` clock skew measured; and (5) suite-agile `SHA-512` wire format frozen with `SLH-DSA` dual-signing.

### 4.2 · What Permanence Proves (Once Live)
That a specific `SHA-512` daily checkpoint root — and therefore any receipt with a valid Merkle inclusion path into that root — existed **no later than** a specific Bitcoin block height visible on `mempool.space`.

### 4.3 · What Permanence Does Not Prove
* **Pre-Launch Existence:** Today (`2026-11-18`), `anchored: false` everywhere — zero receipts have Bitcoin block attestations.
* **Exact Creation Time (Upper Bound Only):** Once live, a Bitcoin block height proves the root existed *at or before* that block; it is not a lower bound on when the receipt was generated.
* **Content Truthfulness or Authorship:** Bitcoin anchoring proves existence of a commitment, not that the signature is valid or that the underlying transaction is truthful.
* **Shallow Reorg Risk:** Unconfirmed or 1-confirmation anchors can shift during shallow chain reorganizations; verifiers must enforce confirmation depth before treating an anchor as settled.
* **Calendar Availability & Bitcoin Consensus Assumptions:** Two calendars reduce censorship/loss risk (`alice` and `bob`), while `.ots` proofs remain self-verifiable by anyone holding the root and Bitcoin block headers. Bitcoin proof-of-work consensus and `SHA-256` adapter hashes are classical existence assumptions (`EXTERNAL_RECORDED`), never claimed as post-quantum signatures.

---

## 5 · The Conjunction: How the Guarantees Combine Without Conflation

The exact canonical sentence that is true as of `2026-11-18` is:

> **"Post-quantum `ML-DSA-87` (`FIPS 204`) signatures and `G3` Genesis-signed revocation lists paired with deterministic `SHA-512` Merkle-committed conservation recomputation (`zero_knowledge: false`), engineered for daily `SHA-512` checkpoint anchoring into Bitcoin (`anchored: false` today until launch pre-flight gates pass)."**

This statement is a conjunction of independent guarantees, and it holds only because each conjunct is stated with its exact build status and mathematical boundary:
1. **Signature Authenticity (§2 — `BUILT`):** Proves byte-level authorship under `ML-DSA-87` (`~2^192` classical / `~2^128` quantum) and checks key status against signed revocation lists, but proves nothing about accounting balance and can be defeated by key compromise.
2. **Conservation Recomputation (§3 — `BUILT`, `zero_knowledge: false`):** Proves exact `int64` arithmetic balance (`residual == 0`) over `SHA-512` Merkle-committed inputs (`~2^170.7` BHT PQ collision), but reveals the legs (`zero_knowledge: false`) and does not prove completeness (`completeness_bound: false`).
3. **Checkpoint Permanence (§4 — Adapter `BUILT`, `0` Live Anchors):** Will prove existence in time by Bitcoin block height once all five anchor pre-flight gates pass and `SLH-DSA` co-signing (`PLANNED`) is integrated, but proves nothing about truth or authorship.

Each layer answers a separate question — **who signed and whether the key was revoked** (§2), **whether the signed numbers balance** (§3), and **by what block height the commitment existed** (§4) — and merging them into a single undifferentiated adjective would overstate every one of them.

---

## 6 · What We Never Claim (`VOICE_PRESENTER` §8 & Non-Claims Register)

The following claims and strings are strictly forbidden across all engineering documentation, API payloads, pitch decks, dossiers, and presenter responses:

1. **Forbidden Hardware & Runtime Capabilities (Not Built on Current Deployments):**
   * No hardware enclave attestation (`Intel TDX` / `AMD SEV-SNP` / `ARM CCA`) on loopback/dev deployments (`SOFTWARE_MODELLED` today).
   * No `WASM` sandbox in `GENESIS` (`IN BUILD` — deferred to Stage 8).
   * No on-chain smart-contract receipt verification.
   * No live post-quantum `Conduit` session channel (`PARTIAL` — legacy handshake disabled by `PROD` kill switch; `C3` `ML-KEM-1024` + mutual `ML-DSA-87` scheduled in Stage 6).
   * No live `HSM` or witnessed `Genesis PROD` ceremony completed yet (`Citadel` dev key active; `PROD` ceremony is an explicit launch blocker).
   * No live `SLH-DSA` dual-signing yet (`PLANNED` — provider pending, launch blocker).
2. **Forbidden Characterizations of Conservation Verification & Zero-Knowledge:**
   * Never describe `POST /v1/verify/conservation` or any active HARMOS surface as **"zero-knowledge"**, **"ZK settlement proof"**, **"zk-SNARK"**, **"zk-STARK"**, or **"post-quantum ZK"**. Every conservation response explicitly sets `"zero_knowledge": false` and `"completeness_bound": false`.
3. **Forbidden Retired Strings & Overclaims (`VOICE_PRESENTER` §8):**
   * Never output `"1,491 sun-years"`, `"1,491 years of the Sun's entire energy output"`, `"five-in-a-quintillion"`, `"quantum-proof"`, `"live since genesis #15"`, `"anchored daily"` (as a present-tense live claim while `anchored: false`), `"proofs survive the company"` (until `D103`'s continuity instrument, open license, and shutdown procedure exist), `"CI-gated honesty enforced"`, or `"built after 2035"`.
   * Never say *"receipts are stored on Bitcoin"* (only the daily checkpoint root commitment is anchored via `OP_RETURN`, and `0` anchors exist today).
   * Never apply post-quantum claims to **billing**, **chat**, **`HS256` session JWTs** (`SHARED_SECRET_MAC`), or **`PROTOCOL_MANDATED`** external formats (`Stripe HMAC`, `AWS SigV4`, `TOTP SHA-1`, `webhook HMAC`).
