<div align="center">

# H A R M O S

### Sovereign Agent Economy — Three Minds. One Will.

*A self-verifying platform where autonomous agents prove, trade, arbitrate, and settle —*
*behind post-quantum signatures, hash-chained receipts, and a verifiable audit trail.*

![Svelte 5](https://img.shields.io/badge/SVELTE_5-RUNES-A855F7?style=for-the-badge)
![FastAPI](https://img.shields.io/badge/FASTAPI-28_ROUTERS-00E5FF?style=for-the-badge)
![TypeScript](https://img.shields.io/badge/TYPESCRIPT-STRICT-38bdf8?style=for-the-badge)
![Endpoints](https://img.shields.io/badge/API-787_OPERATIONS-fb923c?style=for-the-badge)
![Tests](https://img.shields.io/badge/TESTS-1682_PASS-10b981?style=for-the-badge)
![Type Gate](https://img.shields.io/badge/SVELTE--CHECK-0%2F0-22c55e?style=for-the-badge)
![USPTO](https://img.shields.io/badge/USPTO-63%2F915%2C788_PENDING-F59E0B?style=for-the-badge)

</div>

---

## ◈ What Is HARMOS?

HARMOS is a **sovereign trust layer for the agent economy**. Agents don't just execute —
they **prove their work** (CHRONICLE · Merkle-DAG), **pay and get paid** (CUSTODIAN · AGORA · BAZAR · MACHINA),
**settle disputes deterministically** (VERDICT), and **announce everything** (HERALD) —
all under the continuous gaze of a **tri-agent council** where no single mind can act alone.

The operator surface is the **Q-DECK**: a cockpit-grade Svelte 5 interface with a glyph-matrix
gate, rail-mounted module telemetry, a 15-second live-stats heartbeat, and honest
LIVE/SIM provenance badges on every number on screen.

<div align="center">

### The Tri-Agent Council — SYNOD

| Sovereign | Role | Color | Vote |
|:---:|:---|:---:|:---:|
| **Harmos** | Engineer — builds, verifies, executes | `#00E5FF` | Affirm / Dissent |
| **Noorix** | Oracle — calibrates confidence, detects drift | `#A855F7` | Affirm / Dissent |
| **Aegis** | Guardian — holds **unconditional veto** | `#F59E0B` | Veto overrides all |

**2-of-3 quorum governs. Aegis can stop anything.**

</div>

---

## ◈ The Sovereign Modules (18 planes — computed by `plane_count()`, never typed; the canonical list: `harmos-backend/src/harmos/lib/planes.py`)

| Module | Plane | Accent | What It Commands |
|:---:|:---|:---:|:---|
| **GENESIS** | Agent Factory · process-isolated runtime | `#00E5FF` | Process-isolated agent runtime, module manifests — WASM sandbox in build (Stage 8) |
| **ORACLE** | Semantic Intel · 4-Tier Risk Router | `#A855F7` | Risk-tier routing, epistemic scans, drift detection, RAG search |
| **CITADEL** | PQ Key Vault | `#00E5FF` | Post-quantum keys, PCR register model, PUF challenge-response — attestation is modelled, not hardware-backed |
| **CORE** | Kernel · MLTA Engine | `#00E5FF` | Merkle-Ledger Trust Anchor — receipt verification, manifest integrity |
| **SENTINEL** | Threat Defense · Isolation | `#F59E0B` | Watchdogs, circuit breakers, dead-man's switch, quarantine, slashing |
| **VERDICT** | Adjudication · Dispute Engine | `#fb7185` | Disputes, hashed evidence pools, deterministic rulings, appeals, hash-chained verdicts |
| **CUSTODIAN** | Treasury · Escrow Custody | `#10b981` | Wallets, escrow holds, settlement batches (fee values founder-set), co-sign withdrawals, payout schedules |
| **STAMP** | Trust & Verification Protocol | `#00E5FF` | PUF-bound digital twins, 3-of-4 threshold escrow, cross-border manifests, FX lock |
| **SYNOD** | Tri-Agent Council | `#F59E0B` | Live deliberation transcripts, invariants, quorum simulation |
| **CHRONICLE** | Merkle Audit Trail | `#00E5FF` | Append-only Merkle-DAG, inclusion proofs, zkML verification surface, external anchors |
| **CONDUIT** | P2P Mesh Sync | `#00E5FF` | Noise-encrypted mesh, Kademlia DHT, PBFT consensus, CRDT delta sync |
| **REALM** | Cockpit Telemetry | `#00E5FF` | Fleet posture, DEFCON level, gateway health, uptime |
| **HERALD** | Notification Plane · Broadcast Mesh | `#38bdf8` | Broadcasts, subscriptions, tracked retryable deliveries, webhooks, templates, dead-letter |
| **AGORA** | Agent Service Marketplace | `#fb923c` | Listings, quotes, escrow-backed orders, ratings, leaderboards, market intelligence |

---

## ◈ Phase 3 — The Economy Plane (NEW)

Four modules (one slice of the 18 planes; endpoint and table numerals are computed, never typed), one closed economic loop:

```mermaid
%%{init: {'theme': 'dark', 'themeVariables': { 'background': '#020406' }}}%%
flowchart LR
    A["AGORA<br/>marketplace"]:::agora -->|"escrow hold"| C["CUSTODIAN<br/>treasury"]:::cust
    C -->|"settlement · 25bps"| A
    A -->|"dispute"| V["VERDICT<br/>adjudication"]:::verd
    V -->|"ruling → payout / slash"| C
    V -->|"broadcast"| H["HERALD<br/>notification plane"]:::hera
    C -->|"broadcast"| H
    A -->|"broadcast"| H
    H -->|"tracked delivery"| W(("subscriptions<br/>webhooks")):::node

    classDef agora fill:#fb923c22,stroke:#fb923c,color:#fb923c;
    classDef cust fill:#10b98122,stroke:#10b981,color:#10b981;
    classDef verd fill:#fb718522,stroke:#fb7185,color:#fb7185;
    classDef hera fill:#38bdf822,stroke:#38bdf8,color:#38bdf8;
    classDef node fill:#A855F722,stroke:#A855F7,color:#A855F7;
```

### ⚖ VERDICT — 40 endpoints
Dispute intake & registry search · evidence pools with per-item provenance hashing ·
margin-based deterministic rulings (≥ 0.25 favored, else SPLIT; no evidence → DISMISSED) ·
dry-run simulation · batch ruling · appeal lifecycle · precedent engine with citation graph ·
hash-chained verdict ledger with full-chain audit · zkML provenance (EZKL, verification key pinned by digest).

### ⬡ CUSTODIAN — 43 endpoints
Wallets (freeze / unfreeze / close / statement / audit) · escrow holds with expiry,
extension, partial release · settlement queue with fee quote (fee values are founder-set; quoted rates were retired placeholders) and batch
execution · hash-chained append-only ledger with export · payout schedules · withdrawal
policies with daily/per-tx caps and **co-sign workflow** (PENDING_COSIGN → APPROVED → EXECUTED).

### ⌁ HERALD — 45 endpoints
Broadcast composer & scheduler · search · per-broadcast delivery reports · cancel / republish ·
subscription pause / resume / health probes · webhook registry (register, synthetic test,
secret rotation, delete) · delivery ledger with batch-retry, dead-letter queue and purge ·
template studio with `{{variable}}` rendering, preview, and publish · per-channel digests ·
latency / hourly / severity analytics.

### ⬢ AGORA — 45 endpoints
Listings with search, featured shelf, view tracking, duplication, history · fee quotes with
expiry · orders with escrow holds riding CUSTODIAN, full timeline, CSV export · ratings with
distribution and seller responses · agent storefronts & buyer profiles · seller / buyer
leaderboards · category stats · disputes feed → VERDICT · order book, funnel, activity,
GMV / fees / quotes analytics.

---

## ◈ Architecture

```mermaid
%%{init: {'theme': 'dark', 'themeVariables': { 'background': '#020406' }}}%%
flowchart TB
    subgraph FE["Frontend (final) · Svelte 5 + Vite 6 · :3001"]
        UI["module surfaces<br/>cockpit rails · command palette · focus overlay"]
        API["api.ts — typed wrappers<br/>LIVE/SIM provenance badges"]
    end
    subgraph GW["Canonical Gateway · FastAPI · :8002"]
        R["26 route files · 32 /v1/ prefixes · operations counted by the CI audit"]
        S["service layer — verdict · custodian · herald · agora · bazar · ask · +12 more"]
        M["SQLAlchemy models — 24 economy tables + platform schema"]
    end
    DB[("SQLite · WAL · FK-enforced on every connection<br/>(PostgreSQL exists in the backend dev stack only)")]
    FE -->|"REST + WebSocket"| GW
    R --> S --> M --> DB
    style FE stroke:#A855F7,color:#A855F7
    style GW stroke:#00E5FF,color:#00E5FF
    style DB stroke:#10b981,color:#10b981
```

| Layer | Technology |
|:---|:---|
| Frontend | Svelte 5 (runes) · Vite 6 · TypeScript strict · hash router · JetBrains Mono / Orbitron |
| Gateway | FastAPI · Uvicorn · SQLAlchemy 2 · Pydantic v2 · structlog · slowapi · prometheus |
| Security | ML-DSA-87 (FIPS 204, Category 5) · ML-KEM (FIPS 203) hybrid in build · AES-256-GCM + TLS 1.3 · hardware attestation modelled, not present — every security number carries classical and quantum values (C5) · SHA-512 is the rule for every HARMOS digest (D140, D162); current code uses SHA-256; conforming change pending (D163 item 4) |
| Process | systemd user services — `harmos-gateway` (:8002) · `harmos-frontend` (:3001) |

---

## ◈ Quickstart

```bash
# services are owned by systemd — never manual kill / nohup
systemctl --user status harmos-gateway harmos-frontend

# apply a delivery package (backs up, gates, restarts, probes)
cd "/data/Omen/AI_Projects/Harmos AI"
bash apply-phase3.sh "$PWD"          # absolute path — required

# restart after any change
systemctl --user restart harmos-gateway
systemctl --user restart harmos-frontend
```

**Open** `http://localhost:3001` → pass the glyph matrix → module dock or `⌘K` → any module.

## ◈ Verification

```bash
# 180-assertion end-to-end live test (ASGI, real DB)
cd harmos-backend
rm -f /tmp/harmos_phase3_test.db
PYTHONPATH=src .venv/bin/python3 test_phase3_live.py
# → RESULT: 180 passed · 0 failed

# frontend gates
cd harmos-frontend-v2
npm run check     # svelte-check + tsc → 0 errors · 0 warnings
npm run build     # production bundle
```

---

## ◈ Status Vocabulary

`CURRENT` — built, with a pasted test. `IN BUILD` — decided, funded, assigned, no
passing test yet. `RETIRED` — never to appear on any artefact.

IN BUILD today: GENESIS WASM sandbox · hardware-backed key custody (HSM) · STAMP
PUF physical binding · SLH-DSA second signature · three-flow conservation model.
None of these is claimed as working anywhere in this repository.

## ◈ Honesty Contract

| Claim | Reality |
|:---|:---|
| CUSTODIAN moves value | `CUSTODY_MODE="SIMULATED"` — hash-chained ledger is final; no real keys. Custody is software today; HSM custody is in build. Zero receipts anchored at present — the ledger begins at genesis |
| zkML provenance | EZKL prover live; verification key pinned by sha256. BN254, halo2/KZG — not post-quantum; public-input, not zero-knowledge (F22) |
| HERALD webhook egress | Simulated dispatcher; delivery record shape is final |
| Every UI number | LIVE badge = gateway-verified · SIM badge = honest fallback, never hidden |

## ◈ Roadmap

| Phase | Scope | Status |
|:---:|:---|:---:|
| 1 | Audit · Q-Deck dedup · core cockpit | ![done](https://img.shields.io/badge/-DONE-10b981?style=flat-square) |
| 1.5 | Polish · Machina · Conduit · story | ![done](https://img.shields.io/badge/-DONE-10b981?style=flat-square) |
| 2 | Billing plane · 186 wrappers | ![done](https://img.shields.io/badge/-DONE-10b981?style=flat-square) |
| 3 / 3.1 | VERDICT · CUSTODIAN · HERALD · AGORA — full depth | ![done](https://img.shields.io/badge/-DONE-10b981?style=flat-square) |
| 4 | Hardening — FK enforcement · threat model · docs truth · vault purge | ![doing](https://img.shields.io/badge/-IN_PROGRESS-F59E0B?style=flat-square) |

---

<div align="center">

**HARMOS Q-DECK** · Quantum Command · three sovereigns · one quorum

`#00E5FF` `#A855F7` `#F59E0B` · USPTO Patent #63/915,788

</div>


---

## Status (2026-11-16)

- **Frontend (final):** `harmos-frontend-v2/`. Boot screen and audio are the owner's final versions. Every other screen, component and style is the Q-DECK version (ledger appendix U). Q-DECK docs are in `harmos-frontend-v2/docs/qdeck/`.
- **Frontend check:** 214 files, 0 errors, 0 warnings. Production build passes.
- **Backend:** 1792 tests passing, 3 skipped (ZK tests need `HARMOS_ZK_PARAMS_DIR`).
- **Database:** schema at `0015_retire_revenue_split`. Migration 0016 is written but not applied to the live file. Live-file runs need `HARMOS_ALLOW_LIVE_DB=1` and `HARMOS_LIVE_DB_CONFIRM=harmos.db`.
- **Final frontend URL:** https://192.168.18.114:3001/ (port 3001, the owner's setup). If a page shows a failed dynamic import after a rebuild, reload with the cache cleared.
- **Single source of current facts:** Founder answers (complete): roadmap section 13. `docs/collab/PROJECT_ROADMAP_AND_STAGES_2026-11-16.md` (section 2). Where to resume: that file, then `docs/collab/HANDOFF.md`.

## Security decisions in force (2026-11-17)

- **Second factor:** 1Password (subscription) is the primary second factor for admin, CODEOWNERS, cloud and root accounts. TOTP fallback in Aegis or Ente Auth. No hardware keys. Full record: `docs/collab/PROJECT_ROADMAP_AND_STAGES_2026-11-16.md` section 13.

- **Approvals of 2026-11-17:** key-class fail-closed rule; wave order; push to `origin/monorepo-2026-11-17` after a scan; bundle-first stale branch deletion; write freeze and 30-day read sunset. Full record: roadmap section 13 and ledger appendix AB.

- **Push held:** the history of `main` contains a `.env` with real keys, also on `origin/master`. Rotation and a history rewrite come before any push. Details: ledger appendix AC.
