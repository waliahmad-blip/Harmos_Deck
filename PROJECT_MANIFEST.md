# Harmos Inc. (`HARMOS.AI`) — Canonical Project Manifest (v4.1)

> **STATUS `2026-11-18` (Cross-Verified & Reconciled):** Branch `main` · Stage 5 complete (`commit 32e573b`) · `G3` signed revocation wave in flight · `1,832` passing tests (`285` PQ-grade) · `16` logged receipts (`14` voided non-canon at `harmos.ai/audit`[cite: 7], `2` canon) · `0` live Bitcoin anchors (`anchored: false`, `block_number: null` everywhere) · Targeted Global Launch: **`1 January 2027` (`IN BUILD`)**[cite: 6].
> **Governing Authority:** `HARMOS_MASTER_LEDGER_v1.6.md` (Appendix J and Current State block — governs wherever any historical snapshot disagrees) & `HARMOS — Platform Overview (2026-11-18)`.
> **Entity & Primary IP:** Harmos Inc. (Delaware C-Corp)[cite: 6, 12] · **USPTO Provisional Patent Application `#63/915,788`** *(filed 2025[cite: 7]; Filing Confirmation `#5773` · Patent Center Reference `#73142303`; utility patent not yet filed[cite: 7]; B-wave counsel review scheduled)*.

---

## 1 · Canonical Monorepo Structure (`2026-11-18` — Linux Pop!_OS Production Host)

Consolidated monorepo at `/data/Omen/AI_Projects/Harmos AI/` on branch `main` (superseded historical Windows `C:\Harmos AI\` Phase 2B snapshot from `2026-09-24` is preserved in §1.1):

```text
/data/Omen/AI_Projects/Harmos AI/
├── harmos-backend/                    # CANONICAL RUNTIME BACKEND (118K+ LoC Python)
│   ├── src/harmos/
│   │   ├── api/v1/                    # 18 product planes under /v1/ (plane_count()) + Router #22
│   │   │   ├── verify.py              # Router #22: POST /v1/verify/conservation (BUILT, Stage 5)
│   │   │   │                          #   & GET /v1/verify/revocation-list (G3 Part B, in flight)
│   │   │   ├── bazar.py               # BAZAR-API marketplace verification & ChainWriter floor
│   │   │   ├── ask.py                 # ASK public answer-grading & verification card pipeline
│   │   │   └── ...                    # synod, oracle, genesis, citadel, core, sentinel, verdict,
│   │   │                              #   custodian, stamp, chronicle, conduit, realm, machina,
│   │   │                              #   fleet, herald, agora
│   │   ├── lib/                       # SINGLE GOVERNED CRYPTOGRAPHY TREE (harmos.lib)
│   │   │   ├── mldsa.py               # NIST FIPS 204 ML-DSA-87 (Category 5, 4,627-B sig / 2,592-B pk)
│   │   │   ├── mlkem.py               # NIST FIPS 203 ML-KEM-1024 engine (Citadel, 1,568-B pk/ct)
│   │   │   ├── merkle.py              # PQCSigner + 64-B SHA-512 odd-node-promotion Merkle trees
│   │   │   ├── receipt.py             # v2 ExecutionReceipt (SHA-512 manifest + assurance_profile)
│   │   │   ├── revocation.py          # G3 Genesis-signed ML-DSA-87 revocation lists (22 self-tests)
│   │   │   ├── epoch.py               # Daily checkpoint root builder
│   │   │   └── anchors_ots.py         # Labelled Bitcoin/OTS adapter (EXTERNAL_RECORDED, 0 live anchors)
│   │   ├── models/                    # SQLAlchemy async ORM (Dev: SQLite WAL+FKs; Prod: PostgreSQL)
│   │   ├── schemas/                   # Pydantic v2 + pydantic-settings (extra="forbid" fail-closed)
│   │   └── services/                  # Conclave, Citadel, Sentinel, Chronicle, Conduit, Bazar, Ask, MCP
│   ├── migrations/versions/           # Alembic migrations (head 0014_anchors_proofs; Stage 8 DB
│   │                                  #   widening across 202 String(64) cols is a launch blocker)
│   ├── scripts/                       # verify_all (8-gate --self-test), anchor_epoch.py,
│   │                                  #   check_anchors.py, check_inference_boundary.py, PQ ratchet
│   ├── tests/                         # 1,832 passing tests (285 PQ-grade; 151 import-boundary;
│   │                                  #   23 kill-switch; 31 conservation KATs; 22 revocation tests)
│   └── .venv/                         # Python 3.12.3 + cryptography 50.0.2 (uv.lock frozen)
├── harmos-presenter/                  # CANONICAL PRODUCTION FRONTEND — HARMOS Q-DECK
│   │                                  #   55K+ LoC Svelte 5.19 + Vite 6.1 + TS 5.7.3 (:3001)
│   │                                  #   4 Doors: DECK · BAZAR (/bazar/* 26 screens) · ASK · VERIFY
├── harmos-sdk/                        # TypeScript SDK (Stage 10 versioned regeneration)
├── harmos-sdk-python/                 # Python SDK (Stage 10 versioned regeneration)
├── harmos-infra/                      # Deployment manifests · systemd units · k6 benchmarks
├── harmos-pitch/                      # Investor data room assets
│   └── docs/                          # HARMOS_MASTER_BLUEPRINT.pdf · HARMOS AI Pitch Deck.pdf
├── docs/                              # HARMOS_MASTER_LEDGER_v1.6.md · HANDOFF.md · Blueprint v3 ·
│                                      #   CBOM v2 · Parameters Registry · Co-Founder Dossiers & QA Banks
├── .github/workflows/ci.yml           # CI workflow (Stage 9 adds mypy crypto, Postgres job, ACVP KATs)
└── README.md / CODE_STANDARD*         # Monorepo standards (GIT PUSH HELD — historical .env in git
                                       #   history; never rewrite history, retire derived key IDs)
```

*(Measured codebase scale: `118K+` LoC Python backend and `55K+` LoC Svelte/TS frontend[cite: 15].)*

### 1.1 · Historical Phase 2B Repository Structure (`2026-09-24` Provenance Snapshot)
Preserved verbatim for audit lineage prior to consolidation into `/data/Omen/AI_Projects/Harmos AI/`:

```text
C:\Harmos AI\
├── apps/
│   └── gateway/          # Historical runtime gateway (:8002, ~90 routes, merged into harmos-backend/)
├── packages/
│   └── crypto_core/      # DELETED 2026-11-17 (ADR-2026-11-17, tag archive/crypto_core-final)
├── harmos-frontend-v2/   # Superseded by harmos-presenter/ (Svelte 5.19 + Vite 6.1 + TS 5.7.3, :3001)
├── harmos-backend/       # Consolidated into canonical runtime & spec backend (18 planes + 12 modules)
├── harmos-sdk/           # TypeScript SDK (npm)
├── harmos-sdk-python/    # Python SDK (pip)
├── harmos-infra/         # Kubernetes · Terraform · CI · k6
├── harmos-pitch/         # Investor materials (HARMOS_MASTER_BLUEPRINT.pdf)
├── docker-compose.yml    # gateway (:8002) + Q-DECK dist via nginx (:3000)
├── Dockerfile            # API-only gateway image (no legacy web payload)
├── launch.ps1            # Legacy Windows launcher
├── run_gateway.py        # Single-command gateway runner
├── ecosystem.config.js   # PM2 process definition
├── .github/workflows/ci.yml  # CI: 6 jobs (lint, typecheck, audit, migrations, test, docker)
└── README.md / CODE_STANDARD*
```

---

## 2 · Removed, Retired & Archived Artifacts (Recoverable via Git History / Archive Tags)

* **Stage 5 Sub-PQ Zero-Knowledge Deletion (`2026-11-18`, `commit 32e573b`, Decision `D15`):**
  * Deleted the entire `EZKL / halo2 / KZG` `BN254` conservation stack (`ezkl_engine.py`, `zk_router`, chronicle ZKML screen, `G18`, 5 build/check scripts, `.onnx` / `.srs` / `vk.key` / `manifest.json` / `proof.json` artefacts, and `ezkl` dependency), preserved at archive tag **`archive/d15-ezkl-final`**, and replaced it with **BUILT** `ML-DSA-87` signed recomputation (`POST /v1/verify/conservation`).
* **Stage 4 Duplicate Crypto Core Deletion (`2026-11-17`, `ADR-2026-11-17`):**
  * Deleted `packages/crypto_core/` (preserved at archive tag **`archive/crypto_core-final`**) to consolidate all cryptography into **`harmos.lib`**, enforced by a `151`-test import-boundary gate.
* **Blueprint v2 Retirement (`2026-11-13`, Decision `D125`):**
  * Retired `docs/BLUEPRINT.v2.md` (`2026-10-30`), superseded by `docs/collab/HANDOFF.md` + `HARMOS_MASTER_LEDGER_v1.6.md` Appendix G/H and Canonical Blueprint v3.
* **Phase 2B Cleanup (`2026-09-24`):**
  * Removed `harmos-frontend/` (v1 React/Next prototype, superseded by Q-DECK), `apps/web/` (legacy static HUD), all `__pycache__/` caches, blueprint HTML + build script, `launch.bat`, and stray dev logs.

---

## 3 · Quick Start & Canonical Runtime Invocation (`2026-11-18`)

### 3.1 · Production Host Invocation (Pop!_OS Linux `.venv` & Systemd)
1. **Load Secrets & Environment (`pqc.env`):**
   ```bash
   cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend" && set -a; . ~/.config/harmos/pqc.env; set +a
   ```
2. **Run Full Automated Verification Suite (`1,832` Passing Tests):**
   ```bash
   cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend" && USE_SQLITE=true SQLITE_PATH=/tmp/sentinel_test.db ALLOW_PLAN_SELF_SELECT=1 .venv/bin/python -m pytest tests/ -q
   ```
3. **Run Eight-Gate Cryptographic & Boundary Ratchet (`--self-test`):**
   ```bash
   cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend" && .venv/bin/python scripts/verify_all.py --self-test
   ```
4. **Canonical Runtime Services & Ports:**
   * `harmos-gateway.service` → `http://127.0.0.1:8002` (FastAPI verification gateway)
   * `harmos-frontend.service` → `https://192.168.18.114:3001` (Svelte 5 `harmos-presenter` Q-DECK, proxying `/v1`, `/healthz`, `/api`)
   * `noorix-gateway.service` → `http://127.0.0.1:8100` (local inference engine reached exclusively via shim `http://172.28.0.1:8200/v1`; direct `:11434` Ollama calls forbidden)
   * `Bitcoin Core v32.1.0` pruned node → `127.0.0.1:8332` (loopback RPC for OpenTimestamps verification; `0` live anchors executed today)
   * `cloudflared-harmos.service` → `inactive` (stopped per founder grant `PR-4` until launch readiness)

### 3.2 · Historical Phase 2B Quick Start (`2026-09-24` Provenance)
1. `python -m uvicorn apps.gateway.main:app --port 8002` (or `./launch.ps1`)
2. `cd harmos-frontend-v2 && npm install && npm run dev` → `:3000`
3. Production: `npm run build` in `harmos-frontend-v2`, then `docker compose up` (gateway `:8002` + Q-DECK `:3000`)

---

## 4 · The Product & Architecture (`2026-11-18` Measured State)

**HARMOS (`HARMOS.AI`)** is a **sovereign receipt platform for the machine economy** — **the court, the notary, the escrow, and the receipt**[cite: 11, 12, 21] across **four receipted domains** (`Scope §S`):

1. **AI Agent Acts (`BUILT`):** Every high-stakes autonomous agent tool call or payment request passes through sub-2ms `ORACLE` risk scoring[cite: 15], `G3` Genesis-signed revocation checks (`harmos.lib.revocation`), and multi-model **`Conclave`** deliberation (`Worker`, `Red Team`, `Compliance`, `Reality Checker`, `Arbiter` — fail-closed) before sealing into a v2 `ExecutionReceipt` (`harmos.lib.receipt.ExecutionReceipt`)[cite: 15]. *(In the `Q-DECK` 3-sovereign governance design, `Harmos` [Engineer], `Noorix` [Intelligence], and `Aegis` [Vigilance] form a 2-of-3 quorum[cite: 6, 15]; five `C3` governance slots and the unconditional Aegis veto specification remain pending founder confirmation.)*
2. **Physical Goods & Global Supply Chain (`PARTIAL / IN BUILD`):** Binds physical cargo events[cite: 7, 17] and **`Stamp`** Physically Unclonable Function (`PUF`) silicon tag certificates[cite: 15, 17] (`BUILT`, rebuilt in Stage 7 wave) to cryptographic receipts (trade document schemas — bill of lading, certificate of origin, phytosanitary certificate, letter of credit — and party workflows await two pending founder answers).
3. **Verified Machine Marketplace — `Bazar` (`BUILT`):** `BAZAR-MARKET` (`26`-screen UI at `/bazar/*`) and `BAZAR-API` record B2B, B2C, and C2C marketplace deals on per-deal hash chains (`ChainWriter`, re-verifiable by external agents via `MCP`) with `Custodian` paused-action escrow and `Verdict` immutable `supersedes`-linked dispute rulings[cite: 15] (shared rate-store quota gate `D99, C12` tracked).
4. **AI Answer Verification — `Ask` (`BUILT`):** Any model's answer is graded `USE / CHECK / DO NOT USE / UNKNOWN` with its `SHA-512` evidence root, Merkle inclusion path, and offline-verifiable receipt[cite: 15] (`Router #22` `POST /v1/verify/conservation` **BUILT** in Stage 5, `zero_knowledge: false`, `completeness_bound: false`).

### 4.1 · Cryptographic & Anchor Honesty (`FIPS 204 ML-DSA-87` + `SHA-512` + `EXTERNAL_RECORDED`)
* **Post-Quantum Signatures (`BUILT`):** `NIST FIPS 204 ML-DSA-87` (Category 5 — `4,627`-byte signature, `2,592`-byte public key, `~2^192` classical / `~2^128` quantum security) over `SHA-512` (`128-hex`) code manifests and odd-node-promotion Merkle trees (`~2^170.7` BHT quantum collision bound at `n=512`)[cite: 16].
* **Pre-Launch Self-Audit (`harmos.ai/audit`):** Pre-launch self-audit caught placeholder cryptography in development receipts `#1–#14`[cite: 7], voided all 14 publicly as `pre_genesis_non_canon`[cite: 7], and began the canonical log at Receipt `#15` (`2` canon receipts logged today).
* **Bitcoin Existence Anchoring (`LAUNCH GATE` — `0` Live Anchors Today):** Daily `SHA-512` checkpoint roots are designed to commit externally via a labelled Bitcoin/OpenTimestamps adapter (`SHA-256(domain‖root)` under evidence label `EXTERNAL_RECORDED`). Today, **`anchored: false`** and **`block_number: null`** everywhere until all **five anchor pre-flight gates** pass (incident residue closed; `R1` primitive `ACVP KATs` + `24` verify self-tests; `E13` independent second verifier byte-for-byte agreement; `E6` clock skew measured; suite-agile `SHA-512` format frozen with `FIPS 205 SLH-DSA` co-signing).

---

## 5 · Co-Founders & Governance Canon (`Harmos Inc., Delaware C-Corp`)

* **Wali Ahmad — Co-Founder & CEO, Harmos Inc.**[cite: 20] *(canon title per founder addendum `2026-11-08` and `Ledger §0` `4cbd95c` — governs over `"Founder & CTO"`[cite: 6] and `"Founder & Principal Sovereign Architect"`)*:
  * Inventor and architect of HARMOS's post-quantum cryptographic verification infrastructure[cite: 6, 20], Deep Behavioral Alignment (`DBA`)[cite: 6, 20], Multi-Layered Trust Architecture (`MLTA`)[cite: 6, 20], and the founder-owned **`KUN-PQ` (`R7`)** hash-based proof system (`FRI + Fiat-Shamir`, `SHA-512` inner hashing per `D162`, post-Stage 9).
  * **IP & Credentials:** **USPTO Provisional Patent Application `#63/915,788`** (filed 2025; utility patent not yet filed)[cite: 7, 12]; UT Austin McCombs Post-Graduate Program in AI, GenAI & ML (`4.33 GPA`, current)[cite: 8, 20]; Harvard University Master's in Cyber Security & Ethical Hacking (**enrollment confirmed, begins February 2027 — future tense only**)[cite: 8]; `26+` A-band credentials[cite: 6, 10, 20]; Marquis Who's Who honoree[cite: 6, 11, 20]; Forbes Technology Council member *(official badge issuance pending confirmed funding close — data-room disclosure only)*[cite: 6, 10, 20].
* **Noorish Sabah — Co-Founder & President, Harmos Inc.**[cite: 20] *(canon title per `Ledger §0`)*:
  * Institutional governance co-founder bringing `13+` years of executive leadership in the Pakistan Administrative Service (`PAS`, 40th Common, CSS)[cite: 1], `MIT DEDP` Advanced Policy Fellow (`2026 onwards`)[cite: 4, 20], land-registry recovery (`PKR 1.4B` via GIS/Arazi)[cite: 4], biometric payroll audit (`PKR 85M` saved)[cite: 2], `PKR 2B` development portfolio governance[cite: 2, 3], architect of the `"Hafizabad Model"`[cite: 2], and multilateral coordination (`UN Women`, `UNFPA`, `UNICEF`, `JICA`, `World Bank`)[cite: 1, 2, 3, 4].
  * **Binding `D106` Governance Rule:** Register item `D106` (civil-service rules resolution: resignation, leave, or secondment) is `OPEN` and must be documented prior to term sheets; every query regarding her civil-service status routes unconditionally to `"That question the founders will answer directly."`
