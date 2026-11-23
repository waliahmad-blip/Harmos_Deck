<div align="center">

# H A R M O S

### Sovereign Receipt Infrastructure for the Machine Economy — Three Minds. One Quorum.

*A self-verifying platform where autonomous agents, supply chains, marketplaces, and AI answers prove, trade, arbitrate, and settle —*
*behind NIST FIPS 204 ML-DSA-87 post-quantum signatures, SHA-512 Merkle trees, signed revocation lists, and offline-verifiable receipts.*

![Svelte 5](https://img.shields.io/badge/SVELTE_5-RUNES-A855F7?style=for-the-badge)
![FastAPI](https://img.shields.io/badge/FASTAPI-18_PLANES_%2B_12_MODULES-00E5FF?style=for-the-badge)
![TypeScript](https://img.shields.io/badge/TYPESCRIPT-STRICT-38bdf8?style=for-the-badge)
![PQC](https://img.shields.io/badge/PQC-FIPS_204_ML--DSA--87-fb923c?style=for-the-badge)
![Tests](https://img.shields.io/badge/TESTS-1832_PASS_(285_PQ)-10b981?style=for-the-badge)
![Type Gate](https://img.shields.io/badge/SVELTE--CHECK-0%2F0-22c55e?style=for-the-badge)
![USPTO](https://img.shields.io/badge/USPTO-63%2F915%2C788_PROVISIONAL-F59E0B?style=for-the-badge)

</div>

> **STATUS `2026-11-18` (Cross-Verified & Reconciled):** Branch `main` · **Stage 5 complete (`commit 32e573b`)** · **`G3` signed revocation wave in flight** · **`1,832` passing tests (`285` PQ-grade)** · **`16` logged receipts** (`14` voided non-canon at `harmos.ai/audit`[cite: 7], `2` canon) · **`0` live Bitcoin anchors** (`anchored: false`, `block_number: null` everywhere) · Targeted Global Launch: **`1 January 2027` (`IN BUILD`)**[cite: 6].
> **Governing Authority:** `HARMOS_MASTER_LEDGER_v1.6.md` (Appendix J and Current State block — governs wherever any historical snapshot disagrees) & `HARMOS — Platform Overview (2026-11-18)`. Every capability below is explicitly labelled **BUILT**, **IN FLIGHT**, **PARTIAL**, or **PLANNED**.

---

## ◈ What Is HARMOS?

**HARMOS (`HARMOS.AI` · Harmos Inc., Delaware C-Corp)**[cite: 6, 12] is a **sovereign receipt platform for the machine economy** — **the court, the notary, the escrow, and the receipt**[cite: 11, 12, 21] across **four receipted domains**:

1. **AI Agent Acts (`BUILT`):** Autonomous agent tool calls and spending limits pass through sub-2ms `ORACLE` policy checks[cite: 15], `G3` Genesis-signed revocation checks (`harmos.lib.revocation`), and multi-model **`Conclave`** deliberation (`Worker`, `Red Team`, `Compliance`, `Reality Checker`, `Arbiter` — fail-closed) before sealing into a v2 `ExecutionReceipt` (`harmos.lib.receipt.ExecutionReceipt`)[cite: 15].
2. **Physical Goods & Global Supply Chain (`PARTIAL / IN BUILD`):** Binds physical cargo events[cite: 7, 17] and **`Stamp`** Physically Unclonable Function (`PUF`) silicon tag certificates (`BUILT`)[cite: 15, 17] to cryptographic receipts (trade document schemas — bill of lading, certificate of origin, phytosanitary certificate, letter of credit — and party workflows await two pending founder answers).
3. **Verified Machine Marketplace — `BAZAR` (`BUILT`):** `BAZAR-MARKET` (`26`-screen UI at `/bazar/*`) and `BAZAR-API` record B2B, B2C, and C2C deals on per-deal hash chains (`ChainWriter`, re-verifiable by external agents via `MCP`) with `Custodian` paused-action escrow and `Verdict` immutable `supersedes`-linked dispute rulings[cite: 15] (shared rate-store quota gate `D99, C12` tracked).
4. **AI Answer Verification — `ASK` (`BUILT`):** Grades any model's answer (`USE / CHECK / DO NOT USE / UNKNOWN`) with its `SHA-512` evidence root, Merkle inclusion path, and offline-verifiable receipt[cite: 15] (`Router #22` `POST /v1/verify/conservation` **BUILT** in Stage 5, `zero_knowledge: false`, `completeness_bound: false`).

The operator and public interface is the **Q-DECK (`harmos-presenter`)**: a Svelte 5 interface featuring a rotating 32-slogan boot sequence, four public frontend doors (**`DECK`**, **`BAZAR`**, **`ASK`**, **`VERIFY`**), cockpit module telemetry, and honest `LIVE / SIM / MOCK / SPEC` provenance badges on every surface.

<div align="center">

### The Three Sovereigns — Q-DECK Conclave Architecture

| Sovereign | Role | Accent | Governance Function |
|:---:|:---|:---:|:---|
| **Harmos** | Engineering (`45%` design weight) — builds, verifies, executes | `#00E5FF` | System architecture, cryptographic receipts, ledger integrity, public voice |
| **Noorix** | Intelligence (`32%` design weight) — epistemic routing & risk calibration | `#A855F7` | Knowledge graph, confidence calibration, drift detection |
| **Aegis** | Vigilance (`23%` design weight) — threat defense & quorum veto | `#F59E0B` | Threat defense, enclave integrity, unconditional veto design |

**Multi-model Conclave deliberation (`Worker`, `Red Team`, `Compliance`, `Reality Checker`, `Arbiter`) is BUILT and fail-closed; five `C3` governance slots and the unconditional Aegis veto specification remain pending founder confirmation[cite: 6].**

</div>

---

## ◈ The 18 Product Planes (`/v1/` — Computed via `plane_count()`, Never Hardcoded)

Each plane is registered exactly once in the test-enforced plane registry (`harmos-backend/src/harmos/lib/planes.py`; `18` is provisional pending two open boundary classifications: `FLEET`/`REALM` and `billing`), alongside **12 non-plane modules** (`agent`, `auth`, `billing`, `fleet`, `mcp`, `presenter`, `proof`, `router`, `trees`, `verify`, `waitlist`, `websocket`):

| # | Plane | Plain Name | Status (`2026-11-18`) | What It Commands |
|:---:|:---|:---|:---:|:---|
| 1 | **SYNOD** | The Review Board | **BUILT** *(within Conclave)* | Escalation deliberation bench reviewing high-stakes acts before receipt sealing |
| 2 | **ORACLE** | The Safety Check | **BUILT** *(G24 context owed)* | Sub-2ms policy and risk scoring gate routing major decisions to `SYNOD`[cite: 15] |
| 3 | **GENESIS** | The Safe Workspace | **IN BUILD** *(Stage 8 WASM)* | Process-isolated agent execution workspace (`WASM` sandboxing deferred to Stage 8) |
| 4 | **CITADEL** | The Digital Vault | **BUILT** *(PROD ceremony owed)* | `FIPS 203 ML-KEM-1024` engine (`MLKEM1024Engine`) & raw-seed custody (`32-B` ML-DSA seed, `64-B` ML-KEM seed `d‖z`); offline witnessed Genesis `PROD` ceremony owed |
| 5 | **CORE** | The Master Fingerprint | **BUILT** *(0 live anchors)* | Batches daily `SHA-512` receipt trees into a sequential checkpoint root for Bitcoin/OTS existence anchoring |
| 6 | **SENTINEL** | The Automatic Safety Guard | **BUILT** *(G11 telemetry owed)* | Watchdogs, circuit breakers, `26h` unanchored-epoch alarms, and anomaly trip lines (`G11` vs `D158`) |
| 7 | **VERDICT** | Dispute Resolution | **BUILT** | Re-adjudicates disputes against signed evidence and issues new receipts with `supersedes` links (`Ledger §23.2`) |
| 8 | **CUSTODIAN** | Payment Protection | **BUILT** *(demo rails; Stage 7)* | Paused-action escrow holding funds/actions until human or policy resolution (`ResolveEscrowRequest`); closed-gate rebuilds in Stage 7 (`G16`) |
| 9 | **STAMP** | Proof of Physical Delivery | **BUILT** *(Stage 7 rebuild)* | `PUF`-based silicon tag certificates, physical cargo attestation, tamper status, and tag revocation (`HARDWARE_ATTESTED` / `PARTY_ATTESTED`) |
| 10 | **CHRONICLE** | The Permanent Record | **BUILT** | Append-only hash-chained channels with `verify_chain` walks and labelled rail serializers (`BTC`, `EVM`, `Cosmos`, `Solana`) |
| 11 | **CONDUIT** | The Private Network | **PARTIAL** *(C3 in Stage 6)* | `PBFT` (`2f+1` quorum), `CRDT` deltas (`OR-Set`, `PN-Counter`, `LWW-register`), & `Genesis→Synod→Validator` key chain (`A1`) **BUILT**; legacy handshake killed in `PROD` (`23`-test proof suite) ahead of Stage 6 `C3` (`ML-KEM-1024` + mutual `ML-DSA-87`) |
| 12 | **REALM** | The Control Room | **BUILT** | Operator observability deck, gateway health, and posture telemetry |
| 13 | **MACHINA** | Agent Banking & Identity | **BUILT** *(PoP keys B-wave)* | Agent accounts, `DID` verification methods (`F29`), `HS256` `jti`-bound sessions (`SHARED_SECRET_MAC`), hashed API keys, tenant eviction |
| 14 | **FLEET** | Emergency Controls | **BUILT** *(G32 tracked)* | Global emergency kill switches, closed-fleet membership certs, and `256-bit SHAKE256[:32]` `DHT` |
| 15 | **HERALD** | Business & Webhook Passports | **BUILT** *(B-wave hardening)* | Enterprise connectors, notifications, and external protocol adapters (`PROTOCOL_MANDATED`) |
| 16 | **AGORA** | The Marketplace Floor | **BUILT** *(0 live listings)* | Marketplace listing schema, discovery shelf, and order-book floor |
| 17 | **BAZAR** | The Verified Marketplace | **BUILT** *(D99/C12 quota gate)* | `26`-screen `BAZAR-MARKET` UI (`/bazar/*`) + `BAZAR-API` per-deal `ChainWriter` hash ledgers |
| 18 | **ASK** | Verify Anything Free | **BUILT** *(0 live anchors)* | Public answer-grading pipeline (`/ask`) sealing `question_hash`, `answer_hash`, `evidence_root`, and Merkle path |

---

## ◈ Closed Economic & Dispute Loop

```mermaid
%%{init: {'theme': 'dark', 'themeVariables': { 'background': '#020406' }}}%%
flowchart LR
    A["AGORA / BAZAR<br/>marketplace floor"]:::agora -->|"paused-action escrow"| C["CUSTODIAN<br/>escrow custody"]:::cust
    C -->|"receipted settlement<br/>(founder-set fee)"| A
    A -->|"dispute"| V["VERDICT<br/>adjudication"]:::verd
    V -->|"supersedes receipt → payout"| C
    V -->|"notification"| H["HERALD<br/>event plane"]:::hera
    C -->|"notification"| H
    A -->|"notification"| H
    H -->|"tracked delivery"| W(("subscriptions<br/>webhooks")):::node

    classDef agora fill:#fb923c22,stroke:#fb923c,color:#fb923c;
    classDef cust fill:#10b98122,stroke:#10b981,color:#10b981;
    classDef verd fill:#fb718522,stroke:#fb7185,color:#fb7185;
    classDef hera fill:#38bdf822,stroke:#38bdf8,color:#38bdf8;
    classDef node fill:#A855F722,stroke:#A855F7,color:#A855F7;
```

* **Immutable Dispute Arbitration (`VERDICT` — `BUILT`):** Dispute intake, per-item hashed evidence pools, deterministic state-machine rules, multi-ward `Synod` deliberation, appeals, and `supersedes`-linked `ML-DSA-87` verdict receipts (originals never mutate; legacy `EZKL/BN254` ZK circuit deleted in Stage 5 `commit 32e573b`, `D15`).
* **Paused-Action Escrow (`CUSTODIAN` — `BUILT` on demo rails; Stage 7 rebuilds):** Escrow holds (`ResolveEscrowRequest`), expiry/release workflows, append-only ledger export, and realized-revenue settlement mechanics (`docs/DECISIONS/VALIDATOR-ECONOMICS.md` — legacy `70/20/10` revenue split retired `2026-11-08`).
* **Event & Webhook Plane (`HERALD` — `BUILT`):** Broadcasts, subscriptions, delivery ledgers, dead-letter queues, and external webhook adapters (`PROTOCOL_MANDATED` evidence label; replay/rotation hardening tracked in B-wave).
* **Marketplace Surfaces (`BAZAR` & `AGORA` — `BUILT`):** `BAZAR` (`26`-screen `BazarApp` + `BAZAR-API` `ChainWriter` ledgers + `MCP` external deal-chain verification) and `AGORA` (`0` live listings today; shared rate-store quota gate `D99, C12` tracked).

---

## ◈ System Architecture (`2026-11-18`)

```mermaid
%%{init: {'theme': 'dark', 'themeVariables': { 'background': '#020406' }}}%%
flowchart TB
    subgraph FE["Frontend · harmos-presenter (Svelte 5.19 + Vite 6.1 + TS 5.7.3 · :3001)"]
        UI["4 Public Doors: DECK · BAZAR (/bazar/* 26 screens) · ASK · VERIFY<br/>LIVE / SIM / MOCK / SPEC provenance badges"]
    end
    subgraph GW["Canonical Gateway · harmos-backend (FastAPI · 127.0.0.1:8002)"]
        R["18 Product Planes (/v1/) + 12 Non-Plane Modules (incl. Router #22 /v1/verify/conservation)"]
        C["Single Crypto Tree: harmos.lib (ML-DSA-87 · ML-KEM-1024 · SHA-512 Merkle · G3 Revocation)"]
        S["Service Layer: Conclave · Citadel · Chronicle · Conduit · Stamp · Bazar · Ask · MCP"]
    end
    subgraph INF["Sovereign Local Inference · noorix-gateway (:8100 / shim 172.28.0.1:8200)"]
        LLM["Local Weights Only (noorix-coder / noorix-embed) — Zero External LLM APIs"]
    end
    DB[("Dev: SQLite (WAL + FKs enforced)<br/>Prod: PostgreSQL (Stage 8 widening across 202 String(64) cols is a launch blocker)")]

    FE -->|"REST + WebSocket + SSE"| GW
    GW -->|"Local Shim Only"| INF
    R --> C --> S --> DB
    style FE stroke:#A855F7,color:#A855F7
    style GW stroke:#00E5FF,color:#00E5FF
    style INF stroke:#F59E0B,color:#F59E0B
    style DB stroke:#10b981,color:#10b981
```

| Layer | Technology & Measured Posture (`2026-11-18`) |
|---|---|
| **Frontend (`harmos-presenter`)** | `55K+` LoC Svelte 5.19 (runes) · Vite 6.1 · TypeScript 5.7.3 strict · `https://192.168.18.114:3001`[cite: 15] |
| **Backend (`harmos-backend`)** | `118K+` LoC Python 3.12.3 · FastAPI (`127.0.0.1:8002`) · SQLAlchemy 2 async · Pydantic v2 (`extra="forbid"`) · `slowapi`[cite: 15] |
| **Post-Quantum Cryptography (`harmos.lib`)** | Single governed tree (`packages/crypto_core` deleted per `ADR-2026-11-17`, 151-test import-boundary gate): `ML-DSA-87` (`FIPS 204` Cat 5: `~2^192` classical, `~2^128` quantum, `4,627-B` sig / `2,592-B` pk — **BUILT**), `SHA-512` (`FIPS 180-4` 128-hex manifests & odd-node-promotion Merkle trees, `~2^170.7` BHT PQ collision — **BUILT**), `SHA3-512` / `SHAKE256` / `KMAC256` (`FIPS 202` — **BUILT**), `G3` Genesis-signed revocation lists (`harmos.lib.revocation` — **BUILT** core, `GET` route **IN FLIGHT**), `ML-KEM-1024` (`FIPS 203` — **BUILT** engine in `Citadel`; `C3` handshake **PLANNED** Stage 6), `SLH-DSA-SHA2-256s` (`FIPS 205` — **PLANNED** launch blocker), `KUN-PQ` (`R7` — **PLANNED** post-Stage 9) |
| **Evidence Labels (`Policy-Enforced`)** | `MLDSA87` · `SHARED_SECRET_MAC` (internal IPC & `HS256` session JWTs only) · `EXTERNAL_RECORDED` (Bitcoin/OTS `SHA-256(domain‖root)` adapter) · `NONE` · `PROTOCOL_MANDATED` (Stripe HMAC, AWS SigV4, TOTP SHA-1, webhook HMAC). Billing and chat are permanently outside the PQ claim. |
| **Local Inference (`noorix-gateway`)** | Local weights served via `http://172.28.0.1:8200/v1` (`127.0.0.1:8100`); direct `:11434` Ollama calls forbidden; sole external service exception is optional Fish Audio TTS under public-text allowlist, zero clip retention, and consent gate. |
| **Process & Host** | `systemd` user units (`harmos-gateway.service` `:8002`, `harmos-frontend.service` `:3001`, `noorix-gateway.service` `:8100`); `Bitcoin Core v32.1.0` pruned node (`127.0.0.1:8332`); `cloudflared-harmos.service` `inactive` (`PR-4`). |

---

## ◈ Quickstart & Verification (`2026-11-18`)

```bash
# 1. Check systemd user services (never manual kill / nohup)
systemctl --user status harmos-gateway.service harmos-frontend.service

# 2. Run the full automated backend test suite (1,832 passing tests, 285 PQ-grade)
cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend"
set -a; . ~/.config/harmos/pqc.env; set +a
USE_SQLITE=true SQLITE_PATH=/tmp/sentinel_test.db ALLOW_PLAN_SELF_SELECT=1 PYTHONPATH=src .venv/bin/python -m pytest tests/ -q

# 3. Run the 8-gate cryptographic & boundary ratchet (--self-test proves every detector fires)
cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend"
.venv/bin/python scripts/verify_all.py --self-test

# 4. Frontend type-check & production build
cd "/data/Omen/AI_Projects/Harmos AI/harmos-presenter"
npm run check && npm run build
```

---

## ◈ Honesty Contract (`BUILT` vs. `PLANNED` vs. `LAUNCH-GATED`)

| Capability / Claim | Measured Reality (`2026-11-18`) |
|---|---|
| **Post-Quantum Signatures (`ML-DSA-87`)** | **BUILT** (`harmos.lib.merkle.PQCSigner`, `4,627-B` sig / `2,592-B` pk, `~2^192` classical / `~2^128` quantum). `Citadel` stores raw seeds (`32-B` ML-DSA, `64-B` ML-KEM); offline witnessed `Genesis PROD` key ceremony and project-wide `FIPS 204 ACVP KATs` remain owed before first live anchor. |
| **Conservation & Balance Verification (`Router #22`)** | **BUILT** (`POST /v1/verify/conservation`, Stage 5 `commit 32e573b`, `31` self-tests): `ML-DSA-87` signed recomputation + `SHA-512` Merkle leaf inclusion + exact `int64` arithmetic (`INT64_EXACT_QUANTIZED_1E8`). Legacy `EZKL/BN254` ZK stack **DELETED** (`D15`, `archive/d15-ezkl-final`). Explicitly outputs `zero_knowledge: false` and `completeness_bound: false`. |
| **Bitcoin Existence Anchoring (`.ots`)** | **ADAPTER BUILT · `0` LIVE ANCHORS TODAY:** `16` logged receipts (`14` pre-genesis non-canon voided publicly at `harmos.ai/audit`[cite: 7], `2` canon); `anchored: false` and `block_number: null` everywhere until all 5 anchor pre-flight gates pass. |
| **Conduit Session Handshake (`C3`)** | **PARTIAL:** `PBFT` and `CRDT` built; legacy session handshake disabled in `PROD` by a `23`-test kill-switch proof suite ahead of Stage 6 `C3` (`ML-KEM-1024` + mutual `ML-DSA-87` + `HKDF-SHA512` + `AES-256-GCM`). |
| **Custodian Escrow & Herald Webhooks** | `Custodian` runs in software/demo rails ahead of Stage 7 closed-gate rebuilds (`Custodian ×2`) and licensed custody rail onboarding[cite: 20]; external webhook formats carry `PROTOCOL_MANDATED` with replay/rotation hardening in B-wave. |
| **Hardware Attestation, `WASM`, `SLH-DSA` & `KUN-PQ`** | **PLANNED / IN BUILD:** `GENESIS` `WASM` sandbox (`Stage 8`), `SLH-DSA-SHA2-256s` (`FIPS 205`) checkpoint co-sign (`Launch Blocker`), hardware enclave attestation (`TDX` / `SEV-SNP` / `CCA`), and founder's `KUN-PQ` (`R7`) proof system (`post-Stage 9`) are never claimed as shipped today. |

---

## ◈ Engineering Roadmap (`Stages 1–10` & `R7`)

| Stage / Wave | Scope | Status (`2026-11-18`) |
|---|---|---|
| **Stages 1–4** | Baseline, verify surface, `packages/crypto_core` deletion (`ADR-2026-11-17`) | ![done](https://img.shields.io/badge/-DONE-10b981?style=flat-square) |
| **Stage 5 (`32e573b`)** | `D15` sub-PQ `EZKL/BN254` ZK deletion (`archive/d15-ezkl-final`) + `POST /v1/verify/conservation` signed recomputation | ![done](https://img.shields.io/badge/-DONE-10b981?style=flat-square) |
| **`G3` Wave** | Genesis-signed `ML-DSA-87` revocation lists (`harmos.lib.revocation`) + strict gates + `GET /v1/verify/revocation-list` | ![in-flight](https://img.shields.io/badge/-IN_FLIGHT-F59E0B?style=flat-square) |
| **Stage 6** | `C3` `ML-KEM-1024` + mutual `ML-DSA-87` Conduit handshake (5 founder decisions parked) | ![pending](https://img.shields.io/badge/-PENDING-38bdf8?style=flat-square) |
| **Stage 7** | `C4/C5` + closed-gate rebuilds (`Custodian ×2`, `Conclave ×1`) | ![pending](https://img.shields.io/badge/-PENDING-38bdf8?style=flat-square) |
| **Stage 8 (`Blocker`)** | Additive-first `PostgreSQL` column widening (`202` `String(64)` cols across `10` models → `128-hex` `SHA-512`) + `zkml_status` drop + `GENESIS` isolation | ![blocker](https://img.shields.io/badge/-LAUNCH_BLOCKER-fb7185?style=flat-square) |
| **Stage 9** | `C6` + `SLH-DSA` (`FIPS 205`) + dynamic proof suite + CI (`mypy`, Postgres, `ACVP KATs`) + `G1–G39` debt | ![pending](https://img.shields.io/badge/-PENDING-38bdf8?style=flat-square) |
| **Stage 10 & `R7`** | Versioned regen, frontend verifiers, SDKs, `1Password` custody (`G39`), patent counsel review, prose audit; `KUN-PQ` (`R7`) post-Stage 9 | ![pending](https://img.shields.io/badge/-PENDING-38bdf8?style=flat-square) |

---

## ◈ Operational Status & Governance Decisions in Force (`2026-11-18`)

* **Canonical Frontend & Backend:** `harmos-presenter/` (`55K+` LoC Svelte 5.19 + Vite 6.1 + TS 5.7.3 at `https://192.168.18.114:3001/`, `0` errors, `0` warnings)[cite: 15] and `harmos-backend/` (`118K+` LoC Python, `1,832` passing tests, `285` PQ-grade)[cite: 15].
* **Database & Migrations:** SQLite (`WAL` + FKs) in dev at Alembic head `0014_anchors_proofs`; production targets **PostgreSQL** (`Stage 8` widening of `202` `String(64)` columns across `10` models is an explicit launch blocker).
* **Second Factor & Secret Custody (`G39`):** **1Password** is the primary second factor for admin, `CODEOWNERS`, cloud, and root accounts (with TOTP fallback in Aegis or Ente Auth; no hardware keys), with `op run` runtime secret injection scheduled in Stage 10 (`G39`).
* **Git Push Hold & Non-Rewrite Rule (`CRITICAL`):** Pushing `main` is **HELD** because git history contains a historical `.env` file. **Per HARMOS governance (`Platform Overview §5, §8` & `PQC Architect Prompt v3.1`), git history is NEVER rewritten** (rewriting history invalidates anchored manifest roots); instead, exposure is documented, derived key IDs are permanently retired, and scanner fingerprints are allowlisted before any push.
* **Leadership & IP Canon (`Harmos Inc., Delaware C-Corp`)[cite: 6, 12]:**
  * **Wali Ahmad (`Co-Founder & CEO`)**[cite: 20] — Post-quantum cryptographic verification & `KUN-PQ` architect[cite: 6, 20]; USPTO Provisional Patent Application `#63/915,788` (filed 2025; utility patent not yet filed)[cite: 7, 12]; UT Austin McCombs AI/ML post-grad (`4.33 GPA`, current)[cite: 8, 20]; Harvard Master's in Cyber Security & Ethical Hacking (**begins February 2027 — future tense only**)[cite: 8].
  * **Noorish Sabah (`Co-Founder & President`)**[cite: 20] — `13+` years PAS executive leadership[cite: 1] & `MIT DEDP` Advanced Policy Fellow (`2026+`)[cite: 4, 20]; register item **`D106`** (civil-service rules resolution) is `OPEN` and must be documented prior to term sheets (every civil-service status question routes to `"That question the founders will answer directly."`).

---

<div align="center">

**HARMOS Q-DECK** · `HARMOS.AI` · Three Sovereigns. One Quorum.

`#00E5FF` `#A855F7` `#F59E0B` · Harmos Inc. (Delaware C-Corp) · USPTO Provisional `#63/915,788` · Targeted Global Launch: `1 January 2027` (`IN BUILD`)

</div>
