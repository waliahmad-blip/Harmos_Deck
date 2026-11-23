> STATUS 2026-11-18 · Branch: `main` · Stage 5 complete (`32e573b`) · `G3` signed revocation wave in flight.
> **Governing Authority:** `HARMOS_MASTER_LEDGER_v1.6.md` (Appendix J and Current State block) and `HARMOS — Platform Overview (2026-11-18)`. Where any historical artifact disagrees with the Master Ledger, the Ledger governs.
> **Provenance:** Supersedes retired `HARMOS — BLUEPRINT v2` (`2026-10-30`, retired `2026-11-13` per `D125`), `harmos-frontend-v2/PROJECT-BLUEPRINT.md` (`2026-10-20`), and `PROJECT-BLUEPRINT-2026-10-12-SUPERSEDED.md`. Every capability below is explicitly labelled **BUILT**, **IN FLIGHT**, **PARTIAL**, or **PLANNED** — nothing claims a check that does not run.

# HARMOS — CANONICAL TECHNICAL & GOVERNANCE BLUEPRINT (v3)

**Legal Entity:** Harmos Inc. (Delaware C-Corp) · **Primary IP:** USPTO Provisional Patent Application `#63/915,788` (filed 2025; Filing Confirmation `#5773` · Patent Center Reference `#73142303`; utility conversion pending)
**Leadership (Canon Titles, `Ledger §0`):** Wali Ahmad (`Co-Founder & CEO`) · Noorish Sabah (`Co-Founder & President` — subject to `D106` binding routing on all civil-service status queries)
**Targeted Global Launch:** `1 January 2027` (**IN BUILD**)

---

## 1 · What HARMOS Is

HARMOS is a **sovereign receipt platform for the machine economy** — **the court, the notary, the escrow, and the receipt** for autonomous AI agents, physical supply chains, digital marketplaces, and verified AI answers.

Three institutional roles operate inside one verifiable loop (`Do It · Check It · Lock It · Prove It`):

* **The Court (`Conclave` / `Synod` / `Verdict` — `BUILT`):** Multi-model deliberation and verdicts evaluating agent actions, red-team injection risk, policy compliance, and reality checks before sealing a decision. Post-action disputes re-adjudicate against signed evidence and issue a new signed receipt with a `supersedes` link — original records never mutate (`Ledger §23.2`, `§30.2`).
* **The Notary (`ExecutionReceipt` / `Chronicle` / `Stamp` — `BUILT`):** Cryptographically sealed execution receipts, `SHA-512` code manifests, odd-node-promotion `SHA-512` Merkle trees, Physically Unclonable Function (`PUF`) silicon/cargo certificates, and daily checkpoint roots proving that specific code produced a specific action at a recorded time under `NIST FIPS 204 ML-DSA-87` signatures.
* **The Escrow (`Custodian` / `Bazar` — `BUILT` on demo rails):** Paused-action escrow holding value or execution until human or policy resolution (`ResolveEscrowRequest`), with every resolution itself sealed in a receipt.

### 1.1 · Four Receipted Domains (`Scope §S`)
Every broad description of HARMOS spans all four domains:
1. **AI Agent Acts:** Tool calls, spending limits, and policy deliberations sealed by the `Conclave` deliberation pipeline (`BUILT`).
2. **Physical Goods & Global Supply Chain:** Binding cargo events and `Stamp` `PUF` silicon tag certificates (`BUILT`, rebuilt in Stage 7 wave) to cryptographic proof; trade document schemas (bill of lading, certificate of origin, phytosanitary certificate, letter of credit) and party workflows (carrier, forwarder, customs, bank) remain pending two founder answers.
3. **Verified Machine Marketplace (`Bazar`):** B2B, B2C, and C2C marketplace transactions (`BAZAR-MARKET` 26-screen UI and `BAZAR-API` — `BUILT`, subject to shared rate-store quota gate `D99, C12`) recorded on per-deal hash chains (`ChainWriter`).
4. **AI Answer Verification (`Ask`):** Any model's answer graded `USE / CHECK / DO NOT USE / UNKNOWN` with its supporting evidence root, Merkle path, and public receipt (`BUILT`).

### 1.2 · Sovereignty & The Honest Proof Statement
* **Secretless Offline Verification:** Verification runs from an object's public fields alone. A carried digest is an attacker-controlled claim; verifiers recompute everything locally with zero access to HARMOS servers, databases, networks, or secrets.
* **Sole External Dependency:** The only external service permitted anywhere in HARMOS is Text-to-Speech (**Fish Audio**), strictly governed by a public-text allowlist, stateless zero-retained audio clips, and an explicit consent gate (`Overview §1`).
* **The Honest Anchor Statement:** Receipts remain in HARMOS's append-only log (`Chronicle` / production `PostgreSQL`). The daily `SHA-512` checkpoint root is committed externally via a labelled Bitcoin/OpenTimestamps existence adapter (`EXTERNAL_RECORDED`), and each receipt carries an inclusion proof chaining it to that root and block. HARMOS never claims that *"receipts are stored on Bitcoin."* Today, **`anchored: false`** and **`block_number: null`** everywhere until all five anchor pre-flight gates pass.

---

## 2 · Current Measured System State (`2026-11-18`)

| Fact / Subsystem | Measured Value (`2026-11-18`) | Verification & Governance Notes |
|---|---|---|
| **Monorepo Root** | `/data/Omen/AI_Projects/Harmos AI/` | Backend, presenter, docs, sibling repos; **git push HELD** due to historical `.env` in git history (never rewrite history; document + retire derived key IDs + allowlist scanner fingerprints) |
| **Backend Codebase** | `118K+` LoC Python (`harmos-backend/`) | FastAPI (`127.0.0.1:8002`), SQLAlchemy async, Pydantic v2 + `pydantic-settings`, `slowapi` rate limiting |
| **Frontend Codebase** | `55K+` LoC Svelte / TypeScript (`harmos-presenter/`) | Svelte 5.19 · Vite 6.1 · TS 5.7.3 (`https://192.168.18.114:3001`, proxying `/v1`, `/healthz`, `/api`; rotating 32-slogan boot sequence with `localStorage` no-repeat) |
| **Cryptographic Library** | Single governed tree: `harmos.lib` | `packages/crypto_core` deleted (`ADR-2026-11-17`, archive tag `archive/crypto_core-final`), enforced by `151`-test import-boundary gate |
| **Product Planes & Routers** | **18 product planes** under `/v1/` + **12 non-plane modules** | Plane count read dynamically via `plane_count()` (test-enforced single registration); includes Router #22 (`POST /v1/verify/conservation`) |
| **Database (Dev vs. Prod)** | Dev: SQLite (WAL + FKs enforced) · Prod: PostgreSQL | **LAUNCH BLOCKER (Stage 8):** `202` `String(64)` columns across `10` models currently reject 128-hex `SHA-512` digests; additive-first widening migration + `zkml_status` drop required |
| **Logged Receipts & Anchors** | `16` logged receipts (`14` voided non-canon, `2` canon) · `0` live anchors | Receipts `#1–#14` voided publicly at `harmos.ai/audit` (`pre_genesis_non_canon`); `0` live `Ask` receipts; `anchored: false`, `block_number: null` everywhere |
| **Signature & Key Sizes** | `ML-DSA-87`: `4,627`-byte sig / `2,592`-byte pk · `ML-KEM-1024`: `1,568`-byte pk/ct | `ML-DSA` raw seed: `32` bytes; `ML-KEM` raw seed (`d‖z`): `64` bytes (`Citadel` raw-seed custody doctrine) |
| **Automated Test Suite** | **`1,832` passing tests** (`285` PQ-grade) | Includes `151` import-boundary tests, `23` kill-switch proof tests, `31` conservation self-tests, `22` revocation self-tests, and 8-gate `verify_all --self-test` |
| **Runtime Services** | `harmos-gateway` (`127.0.0.1:8002`), `harmos-presenter` (`:3001`), `cloudflared-harmos` (`api.harmos.ai`), `noorix-gateway` (`http://172.28.0.1:8200/v1`) | Local-weights-only inference enforced through `noorix-gateway` |

---

## 3 · Post-Quantum Cryptography Doctrine & Wire Format (`WIRE_FORMAT` §2)

Every cryptographic boundary making a security claim is post-quantum:

| Cryptographic Boundary | Canonical Standard | Measured Status (`2026-11-18`) |
|---|---|---|
| **Digital Signatures** | `ML-DSA-87` (`NIST FIPS 204`, Category 5 — `~2^192` classical, `~2^128` quantum) | **BUILT** — single signer `harmos.lib.merkle.PQCSigner` (`4,627`-byte signature) |
| **Key Encapsulation** | `ML-KEM-1024` (`NIST FIPS 203` — `1,568`-byte pk/ct, `32`-byte ss, `64`-byte seed `d‖z`) | **BUILT** engine in `Citadel` (`MLKEM1024Engine`); `C3` Conduit session handshake **PLANNED** (Stage 6) |
| **Checkpoint Co-Signing** | `SLH-DSA-SHA2-256s` (`NIST FIPS 205`) | **PLANNED** — provider decision pending; dual-sign AND-policy (launch blocker) |
| **Cryptographic Digests** | `SHA-512` (`FIPS 180-4`, 128-hex / 64-byte), `SHA3-512`, `SHAKE256`, `KMAC256` (`FIPS 202`) | **BUILT** (`~2^170.7` BHT quantum collision bound at `n=512`) |
| **Random Number Generation** | `SP 800-90A Hash_DRBG SHA-512`, `seedlen 888` | Doctrine |
| **Password KDF** | `Argon2id` (`RFC 9106`) — approved exception | **BUILT** |
| **Edge Transport Security** | Hybrid KEM per `RFC 10024` into pure `ML-KEM-1024` termination | **PLANNED** — edge claim covers confidentiality only, never authentication |

### 3.1 · Forbidden Primitives & Stage 5 Deletion (`D15`)
* **Forbidden on PQ-Labelled Boundaries:** `RSA`, `ECDSA`, `Ed25519`, `X25519-sole`, `SHA-1`, `MD5`, `SHA-256-primary`, `KZG/BN254` pairings, and `IPA`.
* **Legacy ZK Stack Deleted:** The entire `EZKL/BN254` zero-knowledge stack was deleted in Stage 5 (`commit 32e573b`, decision `D15`, archived at `archive/d15-ezkl-final`) and replaced by **BUILT** `ML-DSA-87` signed recomputation (`POST /v1/verify/conservation`).

### 3.2 · Agility Without Downgrade & Evidence Labels
* **Domain Separation & Fail-Closed Parsing:** Every signed artifact binds algorithm ID, envelope version, required `digest_algorithm` (missing equals immediate refusal, never defaulted), key class (`PROD` or `DEV`), key ID, and plane/object separation via `FIPS 204` contexts (`HARMOS-SIG-V2:<plane>:<object>`) over length-prefixed canonical transcripts with NUL-terminated domain tags (`…/v2-sha512\x00`). No weaker fallback, no `DEV` keys in `PROD`, no environment overrides on gates, and no silent `except ImportError` on crypto imports.
* **Five Policy-Enforced Evidence Labels:**
  1. `MLDSA87` — `NIST FIPS 204` post-quantum digital signature.
  2. `SHARED_SECRET_MAC` — Internal ephemeral IPC and `HS256` session JWTs only (never PQ-labelled).
  3. `EXTERNAL_RECORDED` — External existence-anchoring adapters (Bitcoin/OTS committing `SHA-256(domain‖root)`).
  4. `NONE` — Unauthenticated or legacy disclosed records.
  5. `PROTOCOL_MANDATED` — External third-party protocol formats (`Stripe HMAC`, `AWS SigV4`, `TOTP SHA-1`, `webhook HMAC`) carrying zero HARMOS PQ evidence claim.
* **Permanent Scope Exclusion:** Billing and chat surfaces are permanently outside the post-quantum claim.
* **External Rail Doctrine:** Internal roots are `SHA-512` (128-hex). External rails mandating `SHA-256` (Bitcoin/OpenTimestamps) use a labelled adapter committing `SHA-256(domain‖root)` as `EXTERNAL_RECORDED` existence evidence; the post-quantum authenticity claim rests solely on the `ML-DSA-87` signature above the rail, with renewal following `RFC 4998` principles.

---

## 4 · The Execution Receipt, Verification & Revocation (`WIRE_FORMAT` §2)

### 4.1 · v2 `ExecutionReceipt` Structure (`BUILT` — `harmos.lib.receipt.ExecutionReceipt`)
Every sealed receipt binds:
* `receipt_id`, `agent_id`, and `action` (tool name and parameters).
* `conclave_verdict` — deliberation status, confidence, red-team risk, compliance risk, reality-check status, and reasoning.
* `manifest_hash` — `SHA-512` digest over sorted per-file `SHA-512` digests of the exact code that executed (`generate_code_manifest`), with per-file digests carried alongside so the binding is recomputable offline.
* `merkle_root` — `64-byte SHA-512` trace commitment using odd-node **promotion** (never leaf duplication, eliminating `CVE-2012-2459`) and domain-separated tags.
* `nonce`, `timestamp`, `ML-DSA-87` `signature` (`4,627` bytes), and full `public_key` (`2,592` bytes).
* `assurance_profile` (v2) — `signature_scheme` plus `attestation_backing` (`SOFTWARE_MODELLED` | `PARTY_ATTESTED` | `HARDWARE_ATTESTED` | `EXTERNAL_RECORDED`), signed **inside** the canonical message. Anchor status (`anchored`, `block_number`) mutates after external confirmation and is therefore stored in the log metadata, never inside the signed receipt bytes.

### 4.2 · Three-Gate Offline Integrity Verification (`BUILT` — `verify_integrity`)
1. **`signature_valid`:** Real `ML-DSA-87` signature verification over the canonical transcript; fails closed on every malformed or mismatched path.
2. **`manifest_matches`:** Full recomputation from carried file digests; missing content equals failure with explicit reason, never an uncomputed pass (`F13`).
3. **`revocation_clear` (`G3` Wave — In Flight):** Checked against an explicitly supplied Genesis-signed revocation list; no list supplied equals unchecked (`revocation_clear: false`), never a default pass.
* **Combined Verdict & Honest Caveat Fields:** `valid` is the strict conjunction of all required checks. Every conservation/verification payload explicitly carries `completeness_bound: false` (Merkle inclusion proves membership, not omission-exclusion, until an external anchor is cryptographically verified) and `zero_knowledge: false`. Round-trip tests verify signer/verifier agreement; project-wide `FIPS 204` `ACVP` Known-Answer Tests (`KATs`) remain an owed anchor pre-flight gate.

### 4.3 · Genesis-Signed Revocation Lists (`BUILT` — `harmos.lib.revocation`, 22 Self-Tests)
* Portable public artifacts signed by the Genesis key under `FIPS 204` context `HARMOS-SIG-V2:revocation:list`.
* Carries full `2,592`-byte public keys (never truncated 16-hex fingerprints), signed `issued_at` / `expires_at` timestamps (`90`-day maximum validity window defeating withhold-and-replay attacks), and strictly increasing sequence numbers per `(key_class, plane)` scope.
* Revocation is strictly one-way unless an explicit signed entry with `reinstated: true` is published. `DEV`-class revocation lists are rejected in `PROD` at parse time; invalid instances are unconstructible. One pinned cross-implementation `KAT` covers the canonical revocation transcript; `GET /v1/verify/revocation-list` (`G3` Part B) is the next endpoint deliverable.

---

## 5 · System Architecture: 18 Planes, 12 Modules & 4 Frontend Doors

### 5.1 · The 18 Product Planes (`/v1/` — Read Dynamically via `plane_count()`)
Each plane is registered exactly once in the test-enforced plane registry (`18` is provisional pending resolution of two open classifications: `FLEET` vs. `REALM` boundary and `billing` module placement):

| # | Codename | Plain Display Name | Measured Status (`2026-11-18`) | Architectural Role |
|---|---|---|---|---|
| 1 | **SYNOD** | The Review Board | **BUILT** *(within Conclave)* | Escalation deliberation bench reviewing high-stakes agent actions before receipt sealing |
| 2 | **ORACLE** | The Safety Check | **BUILT** *(G24 context owed)* | Sub-2ms policy and risk scoring gate routing major decisions to `SYNOD` |
| 3 | **GENESIS** | The Safe Workspace | **IN BUILD** *(WASM Stage 8)* | Sandboxed execution workspace for untrusted workloads (WASM isolation deferred to Stage 8) |
| 4 | **CITADEL** | The Digital Vault | **BUILT** *(PROD ceremony owed)* | Houses `MLKEM1024Engine` (`FIPS 203`) and raw-seed custody (`32-B` ML-DSA seed, `64-B` ML-KEM seed `d‖z`; never expanded keys); offline witnessed Genesis `PROD` ceremony owed |
| 5 | **CORE** | The Master Fingerprint | **BUILT** *(0 live anchors)* | Batches daily `SHA-512` receipt trees into a sequential checkpoint root for Bitcoin/OTS existence anchoring |
| 6 | **SENTINEL** | The Automatic Safety Guard | **BUILT** *(G11 telemetry owed)* | Always-on circuit breakers, unanchored-epoch alarms (`>26h`), and anomaly trip lines (`G11` vs `D158`: metric failures must raise `TelemetryError`) |
| 7 | **VERDICT** | Dispute Resolution | **BUILT** | Re-adjudicates disputes against signed evidence and issues new receipts with `supersedes` links (`Ledger §23.2`) |
| 8 | **CUSTODIAN** | Payment Protection | **BUILT** *(demo rails; Stage 7)* | Paused-action escrow holding funds/actions until human or policy resolution (`ResolveEscrowRequest`); closed-gate rebuilds in Stage 7 (`G16` tracked) |
| 9 | **STAMP** | Proof of Physical Delivery | **BUILT** *(Stage 7 rebuild)* | `PUF`-based silicon tag certificates, physical cargo attestation, tamper status, and tag revocation (`HARDWARE_ATTESTED` / `PARTY_ATTESTED`) |
| 10 | **CHRONICLE** | The Permanent Record | **BUILT** | Append-only hash-chained channels with `verify_chain` integrity walks and labelled rail serializers (`BTC double-SHA256/BIP-340`, `EVM keccak`, `Cosmos ICS-23`, `Solana`) |
| 11 | **CONDUIT** | The Private Network | **PARTIAL** *(C3 in Stage 6)* | `PBFT` consensus (`2f+1` quorum, high-water replay refusal), `CRDT` deltas (`OR-Set`, `PN-Counter`, `LWW-register`), and `Genesis → Synod → Validator` key chain (`A1`) **BUILT**; legacy session handshake disabled by `PROD` kill switch (`23`-test proof suite) ahead of Stage 6 `C3` (`ML-KEM-1024` + mutual `ML-DSA-87` + `HKDF-SHA512` + `AES-256-GCM`) |
| 12 | **REALM** | The Control Room | **BUILT** | Operator observability and control deck surfaced via `harmos-presenter` |
| 13 | **MACHINA** | Agent Banking & Identity | **BUILT** *(PoP keys B-wave)* | Agent accounts, `DID` verification method (`F29`), `HS256` `jti`-bound sessions, hashed API keys with IP/expiry controls, and tenant eviction |
| 14 | **FLEET** | Emergency Controls | **BUILT** *(G32 tracked)* | Global emergency kill switches, closed-fleet membership certificates, and `256-bit SHAKE256[:32]` `DHT` (immutable content-addressed vs. publisher-signed mutable records) |
| 15 | **HERALD** | Connect to Your Business Tools | **BUILT** *(B-wave hardening)* | Enterprise connectors and external protocol integrations (`PROTOCOL_MANDATED` webhook/Stripe/SigV4 adapters) |
| 16 | **AGORA** | The Marketplace | **BUILT** *(0 rows today)* | Marketplace listing schema and discovery floor |
| 17 | **BAZAR** | The Verified Marketplace | **BUILT** *(D99/C12 quota gate)* | `BAZAR-MARKET` (26-screen UI) and `BAZAR-API` with per-deal `ChainWriter` hash chains, reputation (`bazar_reputation`), abuse flags (`bazar_flags`), and escrow |
| 18 | **ASK** | Verify Anything Free | **BUILT** *(0 live anchors)* | Public answer-grading pipeline sealing `question_hash`, `answer_hash`, `evidence_root`, Merkle path, and `prev_hash` into verification cards |

### 5.2 · The 12 Non-Plane Modules
`agent` · `auth` (default-deny + exact-path allowlist ratchet; `Argon2id` admin hashes; `TOTP SHA-1` `PROTOCOL_MANDATED`) · `billing` · `fleet` · `mcp` (Model Context Protocol exposing receipt & `ChainWriter.verify_chain` verification to external agents, reporting ledger inclusion separately from signature validity) · `presenter` · `proof` · `router` (including **Router #22** `POST /v1/verify/conservation`) · `trees` · `verify` · `waitlist` · `websocket`.

### 5.3 · The Four Frontend Gates (`App.svelte` — `ROADMAP §2` & `QDECK-CONCLAVE §2z`)
Above the 18 backend planes sit four public frontend doors in `harmos-presenter`:

| Gate | Route | Purpose & Architecture |
|---|---|---|
| **1 · DECK** | `/` (`boot → observer → unlocked deck`) | Operator control room (`REALM` surface) with rotating 32-slogan boot sequence (`localStorage` no-repeat) |
| **2 · BAZAR** | `/bazar/*` | Verified marketplace floor (`35` frontend files, `26`-screen sub-router owned by `BazarApp`: *Entry*: `EnterGate`, `ObserverVeil`, `FoundRealm`; *Identity*: `MyPassport`, `HeraldPassport`, `ProfileEdit`; *Market*: `Square`, `ListingCard`, `SellListing`, `EditListing`; *Deals*: `DealRoom`, `DealInvite`, `DealsInbox`; *Disputes*: `DisputeRoom`, `AppealRoom`, `CourtDocket`; *Realm*: `RealmPage`, `RealmDashboard`, `RealmRoster`, `RealmStudio`, `RealmWidgets`, `RealmDisputes`; *Trust*: `FlagsCabinet`, `FlagDetail`, `SentinelConsole`, `SynodBench`, `SettingsPage`; *Widgets*: `ChainRiver`, `CourtReveal`, `DropZone`, `MerkleRain`, `TrustTags`, `VerdictBadge`, `WardConstellation`) |
| **3 · ASK** | `/ask` & `/ask/c/:id` | Lane 2 public answer verification — renders outside the deck boot wall with zero account required |
| **4 · VERIFY** | `/verify/:id` | Lane 1 public receipt & conservation proof verification page |

---

## 6 · Conservation Verification (`Stage 5`) & `KUN-PQ` (`R7`)

### 6.1 · Signed Conservation Verification (`BUILT` — Router #22, `POST /v1/verify/conservation`)
* Built in Stage 5 (`32e573b`) to replace the deleted `EZKL/BN254` stack (`D15`): verifies an `ML-DSA-87` signature over a canonical statement, `SHA-512` Merkle leaf inclusion, exact `int64` quantized arithmetic (`INT64_EXACT_QUANTIZED_1E8`, refusing floating-point values at parse), and a recomputed invariant digest across six gates (`31` known-answer self-tests).
* Rejection returns HTTP `200` with a per-gate failure breakdown — never a helpful upgrade. Operational configuration slots fail closed at import (`extra="forbid"`).

### 6.2 · `KUN-PQ` — Founder's Hash-Based Proof System (`R7` — `PLANNED` Post-Stage 9)
`KUN-PQ` is Co-Founder & CEO Wali Ahmad's proprietary equation and post-quantum proof system (advised on, never redesigned externally):
* **Proof Architecture:** `FRI` + `Fiat-Shamir` (`STARK`-family, post-quantum-sound, raw proofs — never `Groth16`-wrapped) with `SHA-512` inner hashing (`D162`).
* **Mandatory Exact Arithmetic:** Term 9 of the KUN equation is `~10^36×` the magnitude of the remaining terms; floating-point arithmetic silently annihilates smaller terms, so exact integer/rational arithmetic is mandatory throughout.
* **Founder-Gated Parameters & Engineering Bar:** Parameters `dt`, `m`, `h` plus `16` further parameters are set exclusively by the founder (letter placeholders forbidden per `C20`; `ln f` slack unbounded by design). Functions are capped at `≤ 80` lines (`D122`) under an enumerated 12-test gate (*"false until it succeeds"*). Specification work runs in parallel today; implementation follows Stage 9.
* **Platform ZK Doctrine:** No zero-knowledge claim is permitted until a post-quantum-sound prover passes its verification bar.

---

## 7 · How an External Party or Agent Verifies a Receipt

1. **Obtain the Receipt ID:** Located on the receipt JSON, API response, or `Ask` / `Bazar` verification card.
2. **Open `harmos.ai/ask` or `/verify/:id` (or Call `MCP` / `POST /v1/verify/conservation`):** No account, no login, no server trust required.
3. **Execute Five Deterministic Offline Checks:**
   * **Signature Check (`ML-DSA-87`):** Verifies the `4,627`-byte `FIPS 204` signature against the `2,592`-byte public key and pinned Genesis/validator trust chain (`HARMOS-SIG-V2:<plane>:<object>`).
   * **Code Manifest Check (`SHA-512`):** Recomputes `manifest_hash` from the carried per-file `SHA-512` digests (`F13` fail-closed).
   * **Revocation Check (`G3`):** Verifies the signing key is absent from the latest unexpired Genesis-signed revocation list (`HARMOS-SIG-V2:revocation:list`, `≤ 90`-day window).
   * **Merkle Inclusion Path (`SHA-512`):** Walks the 64-byte leaf hash up the odd-node-promotion Merkle tree to the daily `CORE` checkpoint root.
   * **Bitcoin Existence Anchor (`EXTERNAL_RECORDED` — Once Live):** Verifies the OpenTimestamps (`.ots`) commitment `SHA-256(domain‖root)` against a pruned Bitcoin node (`mempool.space` block height).
4. **Scope of Proof:** Proves cryptographic integrity, code provenance, key validity, and existence at or before the anchored block — never that an underlying human business decision was wise or fair.

---

## 8 · Bitcoin Existence Anchoring & Anchor Pre-Flight Gates (`Ledger §13, §17`)

* **OpenTimestamps Calendars:** `alice.btc.calendar.opentimestamps.org` and `bob.btc.calendar.opentimestamps.org` (trustless, free), upgraded and verified via `ots upgrade` / `ots verify` against a **pruned Bitcoin node** (`scripts/anchor_epoch.py`), with `SENTINEL` raising an alarm if any epoch remains unanchored for `> 26 hours`.
* **Five Mandatory Anchor Pre-Flight Gates (All Five Required Before First Live Anchor):**
  1. **Incident Residue Closed:** Historical `.env` git-history exposure documented, derived key IDs retired, and scanner fingerprints allowlisted (without rewriting git history).
  2. **Primitive KATs & Verify Self-Tests:** `R1` primitive `ACVP` Known-Answer Tests plus `24` verify self-tests passing.
  3. **`E13` Independent Second Verifier:** Byte-for-byte agreement on the first canonical receipt between HARMOS and an independent second verifier (`Ledger D101`).
  4. **`E6` Clock Skew Measured:** Timestamp drift bounds measured and enforced.
  5. **Wire Format Suite-Agile & Frozen:** `SHA-512` everywhere and `FIPS 205 SLH-DSA-SHA2-256s` dual-sign AND-policy integrated.

---

## 9 · Naming System & Display Dictionary (`src/lib/copy.ts` & `src/lib/glossary.ts`)

Internal codenames are permanent across routes, database schemas, and patent filings; user-facing UI strings map through `src/lib/copy.ts` and `src/lib/glossary.ts` (including plain-English number translations such as *"4,627-byte ML-DSA-87 signature — longer than a page of text"*):

| Codename | Plain Display Name | Codename | Plain Display Name |
|---|---|---|---|
| `SYNOD` | The Review Board | `CHRONICLE` | The Permanent Record |
| `ORACLE` | The Safety Check | `CONDUIT` | The Private Network |
| `GENESIS` | The Safe Workspace | `REALM` | The Control Room |
| `CITADEL` | The Digital Vault | `MACHINA` | Agent Banking & Identity |
| `CORE` | The Master Fingerprint | `FLEET` | Emergency Controls |
| `SENTINEL` | The Automatic Safety Guard | `HERALD` | Connect to Your Business Tools |
| `VERDICT` | Dispute Resolution | `AGORA` | The Marketplace |
| `CUSTODIAN` | Payment Protection | `Bazar` | the verified marketplace |
| `STAMP` | Proof of Physical Delivery | `Ask` | verify anything, free |

---

## 10 · Claims Matrix, Roadmap Stages & Launch Blockers

### 10.1 · Public Claims Matrix (Enforced by `VOICE_PRESENTER` §8)

| Claim / Capability | Measured Status (`2026-11-18`) | Governing Gate / Condition |
|---|---|---|
| `FIPS 204 ML-DSA-87` Signatures & `SHA-512` Receipts | **BUILT** (`1,832` tests; `285` PQ-grade) | `ACVP` project-wide `KATs` owed before first live anchor |
| Signed Conservation / Balance Verification (`Router #22`) | **BUILT** (`Stage 5`, `32e573b`) | `zero_knowledge: false`; `completeness_bound: false` |
| Genesis-Signed Revocation Lists (`G3` Wave) | **BUILT** (`harmos.lib.revocation`) | `GET /v1/verify/revocation-list` (`G3` Part B) in flight |
| Pre-Launch Self-Audit (`Receipts #1–#14` Voided) | **BUILT & PUBLISHED** (`harmos.ai/audit`) | Canonical log starts at Receipt `#15` (`Ledger §28.3`) |
| `SLH-DSA-SHA2-256s` (`FIPS 205`) Checkpoint Co-Sign | **PLANNED** (`Stage 9` / Pre-Anchor) | Provider selection pending — **Launch Blocker** |
| Daily Bitcoin Existence Anchoring (`.ots`) | **PLANNED** (`0` live anchors today) | All 5 Anchor Pre-Flight Gates — `anchored: false` until live |
| `Conduit` Post-Quantum Session Handshake (`C3`) | **PARTIAL** (`PROD` kill switch active) | `Stage 6` (`ML-KEM-1024` + mutual `ML-DSA-87`; 5 founder decisions parked) |
| Hardware Enclave Attestation (`TDX` / `SEV-SNP` / `CCA`) | **PLANNED** (`Stage 7+` / Sovereign Infra) | Never claimed on loopback/dev deployments (`SOFTWARE_MODELLED` today) |
| `WASM` Agent Sandbox (`GENESIS`) | **IN BUILD** (`Stage 8`) | Never claimed as shipped |
| `KUN-PQ` (`R7`) Post-Quantum Proof System | **PLANNED** (`Post-Stage 9`) | Spec in parallel; 12-test gate (*"false until it succeeds"*) |
| *"Proofs survive the company"* (`D103`) | **BANNED UNTIL BUILT** | Stated only as design target until continuity instrument, open license, and shutdown procedure exist |
| *"Quantum-proof"* / *"1,491 sun-years"* / *"ZK settlement"* | **BANNED** (`VOICE_PRESENTER §8`) | Permanently retired; use `~2^192` classical / `~2^128` quantum (`ML-DSA-87`) and `"verifiable balance proof"` |

### 10.2 · Engineering Roadmap (`Stages 1–10` & `R7`) & Four Launch Blockers
* **Stages 1–4 (`DONE`):** Baseline, verify surface, `packages/crypto_core` deletion (`ADR-2026-11-17`).
* **Stage 5 (`DONE` — `32e573b`):** `D15` sub-PQ `EZKL/BN254` ZK deletion + `POST /v1/verify/conservation` signed-recomputation replacement.
* **`G3` Wave (`IN FLIGHT`):** Signed revocation lists (`harmos.lib.revocation` built), strict gates, sticky Conduit revocation, and `GET /v1/verify/revocation-list`.
* **Stage 6 (`PENDING`):** `C3` `ML-KEM-1024` + mutual `ML-DSA-87` Conduit handshake (five founder decisions parked).
* **Stage 7 (`PENDING`):** `C4/C5` + closed-gate rebuilds (`Custodian` ×2, `Conclave` ×1).
* **Stage 8 (`LAUNCH BLOCKER`):** Additive-first `PostgreSQL` column widening (`202` `String(64)` columns across `10` models → 128-hex `SHA-512`) + drop legacy `zkml_status` column + `GENESIS` isolation.
* **Stage 9 (`PENDING`):** `C6` + `SLH-DSA` integration + dynamic proof suite (cross-plane replay, downgrade/tamper properties, secretless sovereignty) + CI (`mypy` on crypto, Postgres job, `ACVP KATs`) + `G1–G39` open debt fixes.
* **Stage 10 (`PENDING`):** Project-wide versioned regeneration, frontend verifiers, `SDKs`, prose audit, `1Password` custody (`G39`), and patent counsel review.
* **`R7` (`POST-STAGE 9`):** `KUN-PQ` implementation.
* **Four Explicit Launch Blockers:** (1) `Stage 8` `PostgreSQL` column widening; (2) `slh_dsa` (`FIPS 205`) provider selection & integration; (3) Offline witnessed `Genesis PROD` key ceremony in `Citadel`; (4) Closing `G3` signed revocation enforcement.

---

## 11 · Local Inference Policy (`noorix-gateway`) & Operational Governance

### 11.1 · Local-Weights-Only Inference Policy (Mandatory)
All internal HARMOS model inference runs against local model weights served by Ollama exclusively through **`noorix-gateway`**:
1. **Single Permitted Route:** `noorix-gateway` reached via the local shim `http://172.28.0.1:8200/v1` (named config slot, no default, fail-closed if unset).
2. **Local Weights & Agent Tags:** Base weights `noorix`, with per-agent tags configured via `HARMOS_AGENT_MODEL` in the systemd override.
3. **Direct `:11434` Calls Forbidden:** Direct calls to Ollama on `:11434` from application code are strictly forbidden (bypassing gateway auth, rate limits, and audit trails).
4. **No Hosted Fallback:** No external inference endpoint may serve HARMOS's own inference in source, config, or environment, and there is no cloud fallback on failure. **Sole Exception:** `proxy_service.py` customer legs, where an enterprise customer's chosen provider is proxied on their behalf and the sealed receipt records the exact provider and model.
5. **Fail-Closed Error Handling & CI Gate:** A missing or unreachable local model raises a hard error; `scripts/check_inference_boundary.py` enforces this boundary (allowlisted solely for `proxy_service.py` and `synod_service.py` egress detection, and scheduled for wiring into `scripts/gate_check.sh`).

### 11.2 · Founder & Stage-Transition Governance
* **Founder Approval Gate:** Explicit founder approval is required before every stage transition, file deletion, dependency change, destructive migration, or boundary change — silence is never consent.
* **Monorepo & History Integrity:** Work one command at a time with full absolute paths inside `.venv` only; commit each green wave; **never push** while the push hold stands, and **never rewrite git history**.
* **Co-Founder Canon & `D106` Routing:** Wali Ahmad is **Co-Founder & CEO, Harmos Inc.** (Harvard Master's in Cyber Security & Ethical Hacking begins **February 2027** — future tense only; Forbes Technology Council badge pending funding close — data-room only). Noorish Sabah is **Co-Founder & President, Harmos Inc.** (`D106` is `OPEN` in the register; every question regarding her civil-service status, leave, secondment, resignation, or legal configuration routes unconditionally to the human presenter via `"That question the founders will answer directly."`).
* **Open Debt Discipline (`G1–G39` & B-Waves):** Open engineering debt (`G1` key-class binding, `G2` receipt `digest_algorithm`, `G4` unsigned timestamps, `G5–G6` transcript delimiters, `G9–G11`, `G13–G14`, `G16`, `G20–G21`, `G23–G24`, `G26–G27`, `G29`, `G31–G33`, `G38–G39`, and B-wave webhook/TOTP/PoP/patent-counsel items) is tracked openly in `HARMOS_MASTER_LEDGER_v1.6.md` and never silently dropped.
