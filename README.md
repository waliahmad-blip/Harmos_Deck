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
> **Governing Authority:** this README (Master Handoff) — governs wherever any historical snapshot disagrees. Every capability below is explicitly labelled **BUILT**, **IN FLIGHT**, **PARTIAL**, or **PLANNED**.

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

---

# MASTER HANDOFF (merged from HANDOFF.md, 2026-12-16)

> Absorbed from the 504K session handoff. Session-log filler dropped; load-bearing sections kept verbatim.

## Overall rating (honest, weighted)

| Dimension | Score | Gap |
|---|---|---|
| Seal layer (crypto, chain, guard, verify) | 8.5 | Multi-entity flush fixed in v7. No Rust yet. |
| Security (ML-DSA-87, ACVP, revocation, delegation) | 7.5 | KUN-PQ root pending. No key rotation scheduler. |
| Test coverage | 7.5 | 4,700+ tests, mutation gate 0/0 on 4 files. 10 of 13 planes example-only. |
| Multi-tenancy (realms, signers, isolation) | 7.0 | Boot-order risk on fresh DB. No cross-tenant verify test. |
| API surface | 6.5 | 845 routes (757 v1 + 84 v2). No rate limits, webhooks, quota. |
| Frontend parity | 6.0 | 66-route finding closed. Marketplace admin screen pending. |
| Code quality | 6.0 | Python. Every bug today was Python dynamism. Mutation gate partial. |
| Plane coverage | 5.0 | 6 of 13 sealed. Ask, conduit, sentinel, oracle, citadel, stamp, proof, verdict pending. |
| Docs | 5.0 | 4 contract docs. No architecture guide, no runbook. |
| Operational readiness | 4.5 | Migrations at d8e1c4f7a9b2. No alerts, TTL, webhooks, rate limits. |
| **Weighted** | **6.9** | **Production-adjacent. Quantum-grade seal. Mid-grade elsewhere.** |

---
## The two-path protocol (official)

### Path to 8.5/10 — production-grade claim (~gated)

| Item | Weight | Status |
|---|---|---|
| S8c-2 + S8c-3 (bazar complete) | +0.3 | In progress (v7 running) |
| S8 planes (ask, conduit, sentinel) | +0.5 | Pending |
| Rate limits + webhooks + TTL rotation | +0.3 | Pending |
| Rust seal microservice | +0.4 | Post-S9 |
| Docs (architecture + runbook) | +0.2 | Contract docs done, architecture/runbook pending |
| Frontend marketplace screen | +0.1 | Pending |

### Path to 9.5/10 — audit-defensible (gated)

| Item | Weight | Status |
|---|---|---|
| KUN-PQ root ceremony | +0.3 | Founder-only |
| Cross-tenant verification test | +0.2 | Pending |
| Key rotation scheduler | +0.2 | Pending |
| Full-plane mutation gate | +0.4 | Pending (currently 4 files) |
| On-call runbook | +0.1 | Pending |

**Discipline:** do not skip a step to reach a later one. Do not mark a plane "sealed" without ACVP + property + mutation gate.

---
## Rust — hybrid decision (locked)

**Not a rewrite. Post-S9. `harmos-seal-rs` via `pyo3`.**

- ~2,500 LOC Rust replaces ~4,000 LOC Python in `lib/seal/` + `lib/merkle.py`
- Domain (services, models, api, schemas, tests) stays Python
- Feature flag `HARMOS_SEAL_BACKEND=rust|python`, default flips after 6-week migration
- Differential test proves byte-identical output for 10,000 random inputs
- Rollback via env var, < 1 min
- Full design: `the seal microservice README (never written; the code is in harmos-seal-rs/src/bin/service.rs)`

**Why hybrid over pure:** 90% of recent bugs were seal-layer Python dynamism (`AttributeError: seal_key`, `TypeError: missing argument`, `UnsealedMutationError`). Rust catches all three at compile time. Domain bugs are rarer; SQLAlchemy/FastAPI mature; rewriting loses 4,700-test infrastructure.

**Why not now:** S8c-2 is one function change from green. Rewriting today throws away gated of sealed, tested, committed code.

---
## Sealed models — current state

**Bazar (5 sealed, +Deal pending v7):**
- BazarDisputeRulingModel (S6-A1)
- BazarModerationFlagModel (S6-A1)
- BazarPaymentProofModel (S6-A1)
- BazarRealmModel (S8c-1)
- BazarListingModel (S8c-1)
- BazarDealModel (S8c-2 v7 — pending commit)

**Custody (11):** CustodyCosigner, CustodyHold, CustodyLedgerEntry, CustodyPayout, CustodySettlement, CustodyWallet, DisputeCase, EvidencePacket, VerdictRecord, WithdrawalPolicy, WithdrawalRequest (S5)

**Identity (9):** IdentityApiKeyModel, IdentityAuditEventModel, IdentityAuthAssertionModel, IdentityCapabilityModel, IdentityCredentialModel, IdentityLoginAttemptModel, IdentityPrincipalModel, IdentitySessionModel, IdentityUserModel (S4)

**Conclave (2):** EscrowAction, EscrowCosignature (S6-conclave)

**Synod (1):** SynodTranscriptModel (S6-A2)

**Agora (4):** AgoraListing, AgoraOrder, AgoraQuote, AgoraRating (S8a)

**Total: 26 sealed models across 6 planes (bazar, custody, identity, conclave, synod, agora)**

---
## Marketplace API — external integrators

**Status:** M1 + M2 live. M3–M5 pending.

### Shipped

**M1** (`74e65da`) — `POST /v1/marketplace/register`
- Any herald registers a marketplace realm
- Returns `realm_id`, `signer {key_id, public_key_hex, key_class, realm_scope}`, `delegation {body, signature_hex}`, one-time `seed_hex`
- Server stores only `public_key_hex` — private key never leaves tenant
- 409 duplicate slug, 503 signer unavailable

**M2** (`ad71ac5`) — `POST /v1/marketplace/verify`
- Any party verifies any marketplace signature under the registered public key
- No auth, no trust in Harmos
- `verified: false` is a result, not an error (HTTP 200 always)
- Context binding prevents cross-protocol replay (default `HARMOS-SIG-V2:marketplace:verify`)

**Contract doc** (`2b7fea3`) — `docs/MARKETPLACE_CONTRACT.md` v1.1

### Pending

**M3** — Rate limits + quota per realm
**M4** — Real webhook delivery (model exists, "egress SIMULATED")
**M5** — SDK (Python, JS, Go) + docs

---
## Route inventory — 845 routes

| Prefix | Routes | Purpose |
|---|---|---|
| /v1 | 757 | Canonical API |
| /v2 | 84 | Mirror of verdict_router + bazar_router (same handlers) |
| /api | 2 | Meta |
| /healthz | 1 | Health |
| /metrics | 1 | Prometheus |

**The 66-route frontend finding was false.** `/v2/*` is real, mirrors `/v1/*` for verdict + bazar. Frontend probe iterated `/v1/*` only → 84 false negatives. Fix: iterate `app.openapi()["paths"]` fully.

---
## Plane coverage

**Sealed:** bazar, custody, identity, conclave, synod, agora (6)
**Pending:** ask, conduit, sentinel, oracle, citadel, stamp, proof, verdict (7)

Each pending plane needs:
1. `SealedEntityMixin` on models
2. `_SEAL_ACTOR` + `_seal_bazar`-equivalent helper
3. `_arm` calls before `ChainWriter.seal` (if dual-chain)
4. Seal calls after last mutation, before `if owned: flush()`
5. ACVP gate (if PLANES changes)
6. Property tests + mutation gate

---
## Production concerns

1. **`open_deal` may have been failing on every call** if deployed on Stage 7c+. Boolean payload bug. Verify after S8c-2 v7 deploys.

2. **Genesis realm boot order** — `BazarRealmModel` creation now seals (S8c-1). On fresh DB, genesis realm seeding must run AFTER `bazar_signers` is seeded. Existing prod DB has the realm already, no risk.

3. **KUN-PQ root ceremony** — pending. Currently using session-scoped genesis signer.

---
## The discipline

**Do not skip a step to reach a later one.** Each plane goes through:
1. Read (models, mutations, existing tests)
2. Apply (mixin + helper + seals + tests)
3. Gate (ACVP if PLANES changes)
4. Commit
5. Next plane

**Do not mark a plane "sealed" without:**
- ACVP green
- Property tests green
- Mutation gate 0/0 on that plane's seal helpers
- Guard-ON test proving every transition fires

**Do not start Rust before S9 closes.** Hybrid is the answer. gated post-S9, not gated now.

---
## Next packet

**S8c-2-court apply** — 6 dispute mutation sites identified in `bazar_court.py`:
- `open_dispute` (CREATE)
- `_run_tier1`, `_escalate`, `_tier3` (MUTATE)
- `_apply_ruling` (MUTATE — also seals deal + listing)
- `appeal` (MUTATE)

`_seal_ruling` already seals ruling + deal. `_apply_ruling` mutates dispute but doesn't seal it. `_seal_bazar` + `_arm` already present in `bazar_court.py`. Needs:
1. `SealedEntityMixin` on `BazarDisputeModel`
2. Seal calls at 6 sites
3. Multi-entity `_seal_bazar` fix (already in S8c-2 v7 if landed)

Then **S8c-3 herald** — 16 sites, cross-cutting 6 files, needs `seal_realm_id` override (no `tenant_id`, no `realm_id`, no `email`).

Then **S8 planes** — ask, conduit, sentinel.

Then **Rust** — post-S9.


---

# PART II — METHODOLOGY, KUN, NEW SECTIONS

_Adopted from 2026-11-16 / 2026-11-25 handoffs and KUN design files._
## 37. PRODUCT, ARCHITECTURE, STACK

**Product.** Harmos is a sealed, dispute-adjudicating commerce and governance platform. Planes (bazar, agora, custodian, synod, court, verdict, identity, citadel, ask, herald, conduit, sentinel, stamp, proof, conclave) each own a service, a model module and a suite. Every state transition is sealed with post-quantum signatures. Honest boundary: integrity and authorship survive Shor; confidentiality, key custody, truth and the genesis root do not.

**Paths.** Git root `/data/Omen/AI_Projects/Harmos AI` (shared with frontend, never rewrite history). Backend `…/harmos-backend` — all work there, every command `cd`s in. Frontend `…/harmos-frontend-v2`. Untracked: `harmos-pitch/`, `Cockpit.svelte.backup`.

**Backend layout.** `src/harmos/{api/v1,services,models,schemas,lib,lib/seal}`. Migrations `migrations/versions/` (an empty `alembic/` dir exists — cleanup item 73). Gates `dev/seal/`. Tests flat in `tests/`.

**Stack.** Python 3.12 in `.venv` — only `.venv/bin/python`. FastAPI, SQLAlchemy 2.1.6, SQLite `harmos.db`, Postgres/Neon in production, Alembic, pytest, pytest-asyncio with **no `asyncio_mode=auto`**, liboqs/`PQCSigner` (ML-DSA-87, SLH-DSA), passlib/argon2, slowapi + `AdaptiveRateLimiter`.

**Seal core.** `lib/seal/{__init__,canonical,envelope,exceptions,guard,mixin,models,verifier,writer}.py`. Exports `ActorContext, CausalRef, SealEventModel, SealStreamModel, SealVerifier, SealWriter, SignerUnavailableError, UnsealedMutationError, GENESIS_PREV`. Tables `seal_streams`, `seal_events`, `plane_cutovers` — migration `0027`, revision `c8261ccbc439`. Own family `HARMOS-SEAL-EVENT-V1` + `SEAL_EVENT_DOMAIN`; `bazar_deal_events` byte-identical, frozen.

**Doctrine — fail closed.** `WRITE_REQUEST → validate (invalid → 400) → sign (revoked/HSM → 503) → atomic commit (row + event + head)`.

**Verdicts.** `VERIFIED`; `LEGACY_UNSEALED` (no stream AND `id <= legacy_max_id` AND `updated_at < cutover`); `TAMPERED` (missing post-cutover stream, broken link, bad signature, `live_row_hash != head.new_state_hash`).

**Exclusion rule.** Seal iff authoritative domain/financial/access state, input or output of a binding decision/dispute/settlement, or actor identity/provenance. Excluded: derived data, ephemeral UX state, telemetry.

**ActorContext.** `(actor_type, actor_id, actor_assertion_digest)`, frozen slots; vocabulary `platform|tenant|agent|court|system`; digest exactly 128 hex chars.

**Body contract** (23 exact): `envelope_version, algorithm_id, digest_algorithm, key_class, key_id, plane, object_type, realm_id, deal_id, event_sequence, chain_length, event_type, actor_type, actor_id, actor_assertion_digest, occurred_at, recorded_at, payload_digest, prev_leaf_hash, state_schema_version, old_state_hash, new_state_hash`. 0-based; `chain_length = seq + 1`. Genesis `""`; `LEGACY_SNAPSHOT` `0x00…00` at seq 0. `STATE_SCHEMA_VERSION=1`, `MINOR_SCALE=1_000_000`, text capped 512, `normalize_money` exact-or-refuse.

**Guard.** `TARGETS_KEY`/`UNSEALED_KEY` in `session.info`; `do_orm_execute` for Update/Delete; WHERE-less DML exempted; creation validated at commit; `HARMOS_SEAL_GUARD` default `on`.

**Ladder.** L0 <10s; L1 1–2 min; L2 full + ACVP + `verify_full_dump.py`. Changes under `lib/seal`, `lib/merkle`, `lib/key_class` escalate to ACVP.

**Lanes.** A identity/citadel/custodian/fee_engine; B conclave/synod/proof/stamp; C agora/conduit/sentinel/ask_*. No lane edits `lib/seal` or another lane.

---
## 38. PROTOCOL AND QUALITY BAR (LOCKED)

Founder executes; wait for output; never assume success. Classify reds code-side or test-side on evidence; never weaken an assertion. Batches as `bash <<'SH' … SH`; never push; `git commit -q -m`. Size with `--collect-only`. `=== FRONTEND ===` block for consumed contract changes. Every packet **tees to `/tmp/*.log` and prints the path** — terminal-close destroyed three runs on 2026-11-25. Every packet opens with target, plane, expected exit codes. Every gate ships with a control that must fail. Effective target resolved before any gate (`dev/seal/target.sh`). Zero prototypes/TODOs/mocks/hardcoded data.

**Live-DB confirmation.** Alembic needs `HARMOS_ALLOW_LIVE_DB=1` **and** `HARMOS_LIVE_DB_CONFIRM=<dbname>`; the guard derives the name from the URL. The variable alembic honours is **`HARMOS_DB_URL`** — `DATABASE_URL` is ignored and a bare run falls back to SQLite.

**Driver matrix.** asyncpg wants `ssl=`; psycopg wants `sslmode=`; alembic needs a sync driver (`+psycopg`). The process `DATABASE_URL` is asyncpg.

---
## 39. DONE — DO NOT REDO

Commits: `162d5c3` baseline; `6ad4281` bazar_realm 80/80; `decd6be` bazar_synod 187; `e8cbaab` agora 152; `ac9ec67` agora production grade; `918ff5f` S1; `201667d` G1; `abe6535` Stage 9 G-items; `dad92c6` test deepening; `cf1078d`, `7d58af2`, `54ef9b7`, `daa2e65`, `8379eab`, `17dd9fa`; `b7a4b95` identity plane adopted; `4c226fb` frontend contract fix; `b709523` verifier registry and cutover hardening; `e99171b` frontend Machina network-strip fix; `8c4e41d` Machina network-stats contract; `4d13a48` feed-death visibility; `909f966` sync/async database URL normalization and Alembic boundary; `03a1ee1` shared feed-health surface; `a531141` floating-chip mobile mini-bar fix.

S1–S3 complete. S4 complete for the identity plane: nine models sealed and registered, all mutation sites sealed, plane cut over on both engines.

Session 2026-11-25 additionally: `newplane` check 1 accepts the inherited snapshot hook; check 2 rebuilt on `__seal_plane__` with per-function mutation↔append pairing, AST append detection and fetched-vs-constructed distinction, three controls; cutover moved to `load_bundle_file`/`STORE.install` and records `seal_event_id` (the `event_id`, not `global_seq`); check 4 requires the linked event to resolve; `validate_api_key` seals `last_used_at` as `API_KEY_TOUCHED`; `verify_full_dump` forwards `--plane`/`--strict`; tamper controls A (head flip) and B (signature corruption) both exit 1 with named reasons; revocation bundle re-issued at the canonical path for 30 days across 3 planes; Neon migrated to head and the delegation provisioned; identity cut over on Neon.

---
## 40. WIRING, STYLING, ENVIRONMENT

**Frontend.** Svelte 5, Vite 6, TS 5.7, `gsap@3.15.0`, `three@0.186.0`. **No Tailwind** — per-component CSS, custom props as animation inputs. `tsconfig` strict, noEmit, isolatedModules, verbatimModuleSyntax. Enforced: `motion-registry-check.mjs`, `evidence-ratchet-check.mjs`, `plain-language-scan.mjs`; `build` = `check && vite build`; eight `node --test` suites inside `check`.

**API surface.** `src/lib/api-contract.ts` registry (`{plane, method, path, auth}`), all `/v1/...`. `API_BASE`, `DISPUTE_API_PREFIX` default `/v2`. Env `VITE_API_URL`, `VITE_DISPUTE_API_PREFIX`.

**Ports.** 3001 dev+preview; preview HTTPS via `~/.config/harmos/tls/harmos-frontend.{key,crt}`; proxy `/v1`, `/healthz`, `/api` → `127.0.0.1:8002`, ws on `/v1`. Backend serves on `:8002` — `target.sh` reads its environ for the effective DB.

**Identity surface.** PKs `tenant_id`/`session_id`/`key_hash`; SSO tables `identity_principals` (PRN), `identity_credentials` (CRD), `identity_capabilities` (CAP), `identity_auth_assertions` (AAS) with `evidence_class` (`PROTOCOL_MANDATED`, `SOVEREIGN_PQ`) and purposes `ADMIT|RECOVER|INVITE`. `sla_id` is a required query parameter on the Machina verify route — 422 absent, 404 unknown.

**`.env` keys.** `ADMIN_PASSWORD_HASH`, `ANTHROPIC_API_KEY`, `FEE_ENGINE_ENABLED`, the five `HARMOS_VERIFY_*`, `OPENAI_API_KEY`, `REDIS_URL`, `SEARCH_API_KEY`, `SEARCH_PROVIDER`, `SECRET_KEY`, `USE_SQLITE` (**ignored local `.env` now has `false`, matching the process**). Secrets not in `.env`: `HARMOS_PQC_PRIVATE_KEY`, `HARMOS_BAZAR_SIGNER_SEED`, `HARMOS_REVOCATION_*` live in `~/.config/harmos/pqc.env` and are sourced at boot.

---
## 41. HUMAN-ONLY DECISIONS

Per plane: whether three attribute mutations in one function are one domain event or two transitions; wiring the real `actor_assertion_digest` from the request layer instead of `service_principal`; which upstream leaf must be causally bound to a downstream settlement; borderline table as authoritative or derived.
## 42. ACVP REFUSAL TOKENS

`preHash preHash not executed`, `signatureInterface internal not executed`, `testType VAL not executed`, `SLH-DSA keyGen not executed`, `function decapsulationKeyCheck not executed`, `function encapsulationKeyCheck not executed`. `CORRUPT`/`ZERO_OK` stay empty. `FLOORS` at `tests/test_acvp_nist.py:75` — never lower one.
## 43. THE `rlm_bazar_genesis` TRAP

The `bazar_realm` fixture must write `rlm_bazar_genesis` for the genesis slug; the sentinel gate hardcodes it. Never tidy that slug. Neon's realm is `rlm_bazar_genesis`, slug `bazar`, status `active`.

---
## 44. FAILED APPROACHES — DO NOT REPEAT

`grep -c 'def test_'` sizing. `git commit --no-pager`. `ls alembic/versions/*.py`. Assuming `before_bulk_update` on 2.1.6. Empty `$FILES`. Speculative patching instead of one traceback. Weakening expectations instead of observing runtime. Treating a guard-off pass as proof. Deleting `Cockpit.svelte.backup` unchecked. Frontend agent staging `harmos-backend/**`. AST line-slicing decorated functions. **Assuming a table's column names** (`bazar_realms.is_active` cost a run — introspect `information_schema`). **`env -u DATABASE_URL` for alembic** — use `HARMOS_DB_URL`. **Guessing a model's module** — resolve via `sealed_classes()` or `Base.registry.mappers`. **Pasting a 280-line heredoc** — it echoed and silently failed to write; use two chunks into `/tmp` and `mv`.
## 45. SCRIPT CONTRACTS

`newplane.sh <plane> <dump>` — five checks: mixin + snapshot (explicit or inherited); per-function mutation↔append pairing on the plane's models; registry mappings; `PLANE_CUTOVER` with a live `seal_event_id` and genesis modes; full-dump verify scoped to the plane.

`cutover.py <plane> --db <url|path> --seed <hex> --revocation <bundle>` — records legacy bounds, appends `PLANE_CUTOVER`, links the event, flips `sealed_enabled`. Loads the canonical bundle through `load_bundle_file`.

`verify_full_dump.py <sqlite> [--plane P] [--strict]` — SQLite magic check, then `harmos.cli.verify`.

`target.sh [--strict]` — compares `.env` against the `:8002` process environ, exits 1 on mismatch under `--strict`.
## 46. METRICS AND HALTS

5–8 services sealed per week; `<2` for two consecutive weeks halts. L0 <10s, L1 <2 min, halt above 5 min. Bypass escape 0 — any escape halts. Rebase >25% halts. Sealed-path write-lock p99 >100 ms moves that plane to batch. Assertion delta strictly additive.
## 47. FRONTEND BUILD FACTS

`package.json` pins `allowScripts: {"esbuild@0.25.12": true}`. Scripts `dev`, `build`, `preview`, `check`, `ratchet:evidence(:regen)`, `scan:copy(:test)`. `netlify.toml` present.

---
## 48. PINNED NUMBERS

`fee_estimate(10.0) = 0.025`; order total excludes fee; hold covers the CUSTODIAN fee. ACVP 1737/1737; only the six §7b allowances. Widening 205/72/5. `FUNCTION_CEILING = 80`. Registry 9. Bypass suite 24 cases. Identity suites 3/12/5/3.

---
## 49. CROSS-VERIFICATION

| Check | Verdict |
|---|---|
| Every created/modified path accounted for | YES — §0, §6 |
| Every backend-to-frontend link documented | YES — contract registry, env, proxy, ports |
| Styling, z-index ladder, breakpoints, reduced-motion | YES (unchanged from v1) |
| Every `.env` key, port, config tweak | YES — including the local-only `USE_SQLITE=false` alignment |
| Founder + Lead Architect loop | YES |
| Zero placeholders | YES |

---
## 50. FIRST ACTION

```bash
cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend"
bash <<'OUTER' 2>&1 | tee /tmp/harmos_resume.log
bash dev/seal/target.sh || true
git log --oneline -2
git status --porcelain -- .
OUTER
echo "LOG: /tmp/harmos_resume.log"
```

Then run the `_live_row` direct-call packet to classify `[no live row]` and close item 49. Do not start S5 until 49 and 99 are closed.
## 51. PQC ARCHITECTURE

### Algorithm
- **Signature:** ML-DSA-87 (FIPS 204, formerly Dilithium5)
- **Digest:** SHA-512
- **Signature size:** 4,627 bytes → 9,254 hex chars
- **Public key size:** 2,592 bytes → 5,184 hex chars
- **Key class:** `DEV` | `STAGING` | `PROD` via `declared_key_class()`

### 14 planes (`src/harmos/lib/seal/envelope.py::PLANES`)
`agora`, `ask`, `bazar`, `citadel`, `conduit`, `conclave`, `custody`, `identity`, `oracle`, `proof`, `sentinel`, `stamp`, `synod`, `verdict`

### 4 signing contexts
| Context | Purpose | Defined in |
|---|---|---|
| `HARMOS-SIG-V2:seal:event` | Seal-layer envelope | `lib/seal/envelope.py:44` |
| `HARMOS-SIG-V2:bazar:deal-event` | Frozen deal chain | `lib/bazar_event_seal.py:48` |
| `HARMOS-SIG-V2:bazar:signer-delegation` | Signer delegation | `lib/bazar_event_seal.py:50` |
| `HARMOS-SIG-V2:marketplace:verify` | Marketplace receipt | `schemas/marketplace.py` default |

A signature from one context **cannot** verify under another. Enforced by `PQCSigner.verify_message(data, sig, pub_key, context=...)`.

### Honest boundary
- **Survives Shor:** integrity, authorship
- **Does not survive Shor:** confidentiality, key custody, truth, genesis root
## 52. PROJECT STRUCTURE
harmos-backend/
├── src/harmos/
│ ├── main.py # mounts api_router (/v1), v2_router (/v2), verify_router (/v1)
│ ├── api/v1/ # 30 route files, 757 routes
│ ├── api/v2_router.py # mirrors verdict_router + bazar_router under /v2 (84 routes)
│ ├── models/ # 86 models
│ │ ├── bazar.py # 8 sealed, 6 gap, 7 exclude
│ │ ├── economy.py # Custody 11, Agora 4, Verdict 3 (all sealed)
│ │ ├── core.py # EscrowAction, EscrowCosignature (2 sealed)
│ │ ├── sovereign.py # SynodTranscriptModel (1 sealed)
│ │ ├── ask.py # Ask* (10 unsealed)
│ │ ├── identity.py + identity_sso.py # 9 sealed
│ ├── services/
│ │ ├── bazar_deals.py # 2,000+ LOC
│ │ ├── bazar_court.py # 1,100+ LOC
│ │ ├── bazar_realm.py # 835 LOC
│ │ ├── bazar_auth.py # 1,000+ LOC
│ │ ├── bazar_reputation.py # 1,160 LOC
│ │ ├── bazar_flags.py # 1,285 LOC
│ │ ├── custodian_service.py, verdict_service.py, agora_service.py
│ │ ├── conclave_service.py (2,700+ LOC), ask_pipeline.py (3,300+ LOC)
│ │ ├── sentinel_service.py (3,300+ LOC), conduit_service.py (2,400+ LOC)
│ ├── lib/seal/ # THE CORE ASSET
│ │ ├── writer.py # SealWriter.append + append_batch
│ │ ├── verifier.py # verify_stream + verify_batch + verify_causal_order
│ │ ├── envelope.py # PLANES, 4 contexts, build_envelope, sign_seal_event
│ │ ├── canonical.py # canonical_bytes, normalize_value, payload_digest
│ │ ├── guard.py # UnsealedMutationError, _before_flush, _consume
│ │ ├── mixin.py # SealedEntityMixin, SEALED_REGISTRY
│ │ ├── models.py # 4 seal models
│ │ ├── exceptions.py # 5 classes
│ ├── lib/merkle.py # MerkleTree, PQCSigner, _batch_root
│ ├── lib/bazar_event_seal.py # Frozen deal chain
│ ├── schemas/marketplace.py # M1 + M2
├── migrations/versions/ # 32 alembic migrations
├── tests/ # 4,700+ tests
├── docs/collab/HANDOFF.md # THIS FILE
├── docs/MARKETPLACE_CONTRACT.md # v1.1
├── the seal microservice README (never written; the code is in harmos-seal-rs/src/bin/service.rs)
├── conftest.py # _stub_signer_resolver
└── .env # USE_SQLITE=false
## 53. PUBLIC ENDPOINTS

### Marketplace (live)
- POST /v1/marketplace/register — M1, herald session, returns realm+signer+seed
- POST /v1/marketplace/verify — M2, no auth, verifies under registered key

### Receipt verification
- POST /v1/conclave/receipts/verify
- POST /v1/conclave/receipts/batch-verify
- GET /v1/conclave/receipts/{id}/merkle-proof
- GET /v1/conclave/receipts/{id}/export
- GET /v1/conclave/receipts/agent/{id}/summary
- GET /v1/conclave/manifest

### Trees + proof
- POST /v1/verify/conservation, GET /v1/verify/revocation-list
- GET /v1/trees, GET /v1/trees/proof/{id}, GET /v1/trees/consistency
- GET /v1/proof/summary
- GET /v1/bazar/signers

### Batch verdict
- POST /v2/verdict/disputes/batch-rule
- Response: ruled, failed (each with dispute_id, error, error_code, retry_after_s), ruled_count, failed_count, over_batch_cap
- 503 on all-signer-failed

### Auth model
- Public: M2, /v1/trees/*, /v1/proof/summary, /v1/bazar/signers, /v1/verify/*
- Herald session: require_herald returns Tuple of (BazarHeraldModel, BazarSessionModel)
- Tenant: get_current_tenant
## 54. VERIFICATION PROTOCOL

Verify receipt: 1) GET /v1/conclave/receipts/{id}/export 2) GET /v1/bazar/signers 3) PQCSigner.verify_message(payload, sig, pub_key, context=b"HARMOS-SIG-V2:seal:event"). No trust in Harmos servers required.

Verify stream: SealVerifier(db).verify_stream(plane, object_type, object_id) returns VERIFIED or LEGACY_UNSEALED or TAMPERED.
## 55. ACVP + MUTATION GATE

ACVP 1737/1737 (tests/test_acvp_nist.py). Any lib/seal/, lib/merkle.py, lib/key_class.py change escalates. FLOORS at line 75 — never lower. CORRUPT and ZERO_OK stay empty.

Mutation 0/0 survivors on 4 files. Target: full-plane after each plane seals.
## 56. GUARD MULTI-ENTITY ROOT CAUSE

Bug fixed at 8bd5abc: guard._consume cleared ALL arms after every flush. Multi-entity transactions (dispute+deal+listing) armed B, sealing A's flush cleared B, B flushed dirty unarmed, UnsealedMutationError.

Fix: 1) _before_flush snapshots session.new SealEventModels into session.info["_seal_pending"] 2) _consume reads snapshot, clears only arms covered by new leaf.

Prior failed: TARGETS_KEY = set() (cleared all), session.new at after_flush_postexec (always empty).
## 57. MULTI-TENANT REALM ISOLATION

Each marketplace is a realm (BazarRealmModel). Isolated: signers, fees, rules, branding. Shared: Herald identity, reputation, court, chain.

Cross-tenant verification proven (tests/test_b8_cross_tenant_verify.py): A's signature verifies under B's realm, does NOT verify under B's key.
## 58. DEPLOY MECHANISM

Prior claim "systemd override.conf" was WRONG. Real deploy: user systemd.

harmos-gateway.service — :8002 (backend), running
harmos-model-router.service — :11437, running
harmos-presenter.service — ACTIVATING/AUTO-RESTART (BROKEN)
harmos-reranker.service — ACTIVATING/AUTO-RESTART (BROKEN)

Cloudflare tunnel cloudflared-harmos-gateway.service (system) proxies api.harmos.ai to :8002.

Process 2347 = model_router.py, NOT the backend. Backend is PID 6143. Env vars: /proc/6143/environ not /proc/2347/environ.

Presenter/reranker BROKEN — auto-restart loop. Not API blocker.
## 59. MARKETPLACE FRONTEND CONTRACT

M1 POST /v1/marketplace/register:
- Request: slug, name, realm_type, tagline, accent
- realm_type: Literal of P2P, B2B, B2C, C2C, B2B2C
- Response 201: realm_id, signer (key_id, public_key_hex, key_class, realm_scope), delegation (body, signature_hex), seed_hex, created_at
- 409 duplicate, 503 signer unavailable
- seed_hex shown ONCE. Server stores only public_key_hex.

M2 POST /v1/marketplace/verify:
- Auth: none
- Request: key_id, payload_b64, signature_hex, context
- Response 200: verified, key_id, public_key_hex, realm_id, checked_at, reason, reason_code
- verified:false = RESULT not error. HTTP 200 always.
- reason_code: empty, key_not_registered, signer_not_active, payload_malformed, signature_mismatch, verify_error
## 60. BUGS FIXED THIS SESSION

1. S6-A1 dangling seals after return, unreachable. Root: AST patcher missed async with block. Fixed 951dbd6.
2. Boolean payloads over_free_quota, within_deadline passed bools to _normalize_payload (refuses them). Fixed 8bd5abc.
3. Multi-entity flush guard._consume cleared all arms. Fixed 8bd5abc.
4. Conftest prefix test_s8_ missed test_s8a_, test_s8c1_, test_s8c2_. Fixed.
5. Verifier revocation asymmetry — now forward-looking.
6. BazarDisputeModel.seal_object_id — PK is id, public identity is dispute_id. Fixed 8bd5abc.
7. cancel_deal seal order — moved before listing query (autoflush). Fixed 8bd5abc.
8. open_dispute missing deal seal — BAZAR_DEAL_DISPUTED added. Fixed 8bd5abc.
9. _seal_ruling missing arm — _arm before ChainWriter.seal. Fixed 8bd5abc.
10. Test signature mismatches — verify_stream args, require_herald tuple, get_db from harmos.deps, created_at float.
## 61. KUN-PQ ROOT CEREMONY

_Extracted from 4 design files. Full text preserved below for the end-of-project ceremony._

### 61a. Ceremony

```
# Root key ceremony: standard operating procedure (draft)

Status: DRAFT for specialist review. Not yet run. Decision A10.

---

## Current State (2026-12-16)
- HEAD lineage: f8ff3cc (M6) -> baebe56 (cleanup 1) -> f10411c (cleanup 2) -> cleanup 3 (this).
- D3 (object-level final-root-only BatchedProof): V7 block emitted, awaiting green tail.
- Forensic branch `d3-bad-d461c47` preserved. Do not use as baseline, do not delete.
- Canonical advisor ledger: `harmos-backend/docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md`.
- Quick gates only: py_compile, cargo build/test in harmos-kun-rs, fanin_gate.py two-phase, scoped pytest. NO full `pytest tests/` except final release.
- Standing invariant: NO_I300_END_TO_END_FIGURE_ESTABLISHED.
