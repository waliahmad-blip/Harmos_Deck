# HARMOS — Setup & Canonical Local Runtime Runbook

> **STATUS `2026-11-18` (Cross-Verified & Reconciled):** Audited against `HARMOS_MASTER_LEDGER_v1.6.md` (Appendix J and Current State block — governs wherever any historical snapshot disagrees), `HARMOS — Platform Overview (2026-11-18)` (branch `main`, Stage 5 complete `commit 32e573b`, `G3` signed revocation wave in flight), `HARMOS — Canonical Technical & Governance Blueprint (v3)`, `HARMOS — Canonical Project Manifest (v4.1)`, and `HARMOS — Execution Log & Provenance Ledger`.
> **Monorepo Root & Git Discipline:** `/data/Omen/AI_Projects/Harmos AI/` (`harmos-backend/`). **Git push is currently `HELD`** due to a historical `.env` in git history (never push until resolved by the founder, and **never rewrite git history** so anchored manifest roots remain intact).

One chain, three steps. Everything else in this repository is either a governed library (`harmos.lib`), a plane/module under `/v1/`, or a historical provenance record.

---

## 1 · The Boot Chain (One Chain, Three Steps)

Run from the canonical backend directory using full absolute paths and the project `.venv` only:

```bash
cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend"
uv sync --frozen
.venv/bin/python -m alembic upgrade head
.venv/bin/python -m uvicorn harmos.main:app --host 127.0.0.1 --port 8002
```

### How Each Step Is Enforced
1. **`uv sync --frozen`:** Installs exact pinned dependencies from `uv.lock` (`101` locked packages; legacy `ezkl` removed in Stage 5 `commit 32e573b` per `D15`, and `packages/crypto_core` deleted per `ADR-2026-11-17`). If `uv.lock` is stale or mismatched, the command fails closed rather than silently re-resolving.
2. **`.venv/bin/python -m alembic upgrade head`:** Applies all schema migrations up to head (`0014_anchors_proofs`, covering `0002_bazar_baseline`, `0006_proxy_plane`, `0007_citadel_keys`, `0008_genesis_epoch`, `0011_waitlist_persistence`, `0012_waitlist_created_epoch`, and `0014_anchors_proofs`).
   * *Dev vs. Production DB Note:* Local development uses SQLite (`harmos.db` with `WAL` mode and `foreign_keys=ON`). Production targets **PostgreSQL** — **Stage 8 Launch Blocker:** `202` `String(64)` columns across `10` models currently reject `128-hex` `SHA-512` digests and require additive-first widening migrations (plus dropping legacy `zkml_status`) before production launch.
3. **`.venv/bin/python -m uvicorn harmos.main:app --host 127.0.0.1 --port 8002`:** Boots the FastAPI verification gateway on loopback `127.0.0.1:8002` (`118K+` LoC Python backend[cite: 15]; `18` product planes under `/v1/` read dynamically from `plane_count()` + `12` non-plane modules including Router #22 `POST /v1/verify/conservation`).

---

## 2 · Environment & Fail-Closed Secret Configuration

Copy `.env.example` to `.env` (or source `~/.config/harmos/pqc.env`) and populate all required slots before booting:

```bash
cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend" && set -a; . ~/.config/harmos/pqc.env; set +a
```

### Mandatory Configuration Rules (`extra="forbid"`, Fail-Closed at Import)
* **No Default Secrets (`SECRET_KEY` & `HARMOS_PQC_PRIVATE_KEY`):** `SECRET_KEY` has no default — the application refuses to boot without it. `HARMOS_PQC_PRIVATE_KEY` supplies the `32-byte` `NIST FIPS 204 ML-DSA-87` raw private seed (`Citadel` raw-seed custody doctrine: seeds are stored, never expanded keys; dev seed active today, offline witnessed `Genesis PROD` key ceremony owed before launch).
* **Fail-Closed Verification Slots (`11` `HARMOS_VERIFY_*` Slots):** Router #22 (`src/harmos/api/v1/verify.py`) and `config.py` read operational ceilings at import with **no defaults** (`HARMOS_VERIFY_MAX_PROOF_BYTES`, `HARMOS_VERIFY_MAX_ARTIFACT_BYTES`, etc.) and enforce `extra="forbid"` — missing or retired environment slots raise immediately at import time.
* **Single-Quote `$`-Bearing Hashes (`Argon2id`):** Admin password hashes (`RFC 9106 Argon2id`) and secrets containing `$` characters **must be single-quoted** (`'...'`) in `.env` / `pqc.env` so bash variable expansion does not corrupt the hash. Pydantic settings precedence is strictly `os.environ > .env`.
* **Never Commit Secrets (`G39` Roadmap):** `.env` and `pqc.env` are gitignored; `1Password` (`op run`) runtime secret injection (`G39`) is scheduled in Stage 10.

---

## 3 · Verification Suite & Machine-Enforced Gates

### 3.1 · Full Automated Test Suite (`1,832` Passing Tests)
Always supply `ALLOW_PLAN_SELF_SELECT=1` and point `SQLITE_PATH` to an isolated temporary test database so tests never touch the dev database:

```bash
cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend"
set -a; . ~/.config/harmos/pqc.env; set +a
USE_SQLITE=true SQLITE_PATH=/tmp/sentinel_test.db ALLOW_PLAN_SELF_SELECT=1 PYTHONPATH=src .venv/bin/python -m pytest tests/ -q
```

* **Why `ALLOW_PLAN_SELF_SELECT=1` Is Required:** With the production default (`False`), tenant registration silently downgrades to the free tier and fee-gated endpoints return HTTP `402`. `/tmp/harmos_verify.db` (exported by `scripts/test_env.sh`) is also a canonical test database and must not be deleted as debris.
* **Measured Test Coverage (`2026-11-18`):** **`1,832` passing tests** (`285` post-quantum-grade tests), including `151` import-boundary tests (`ADR-2026-11-17`), `23` simulated-KEM kill-switch proof tests, `31` conservation known-answer self-tests (`POST /v1/verify/conservation`), and `22` revocation self-tests + pinned transcript KAT (`harmos.lib.revocation`, `G3` wave).

### 3.2 · Eight-Gate Cryptographic & Boundary Ratchet (`verify_all`)
Run the machine-enforced post-quantum boundary ratchet, import-boundary gate, and auth allowlist ratchet (including `--self-test` proving every detector fires):

```bash
cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend"
.venv/bin/python scripts/verify_all.py --self-test
```

---

## 4 · Systemd Services & Local Runtime Topology

The canonical backend gateway runs as a `systemd` user unit on loopback:

```bash
systemctl --user status harmos-gateway.service
systemctl --user restart harmos-gateway.service
```

### Complete Host Service Map (`Pop!_OS` Production Host)

| Service / Process | Bind Address & Port | Role & `2026-11-18` Operational State |
|---|---|---|
| `harmos-gateway.service` | `http://127.0.0.1:8002` | Canonical FastAPI verification gateway (`18` planes + `12` non-plane modules; `16` logged receipts: `14` voided non-canon at `harmos.ai/audit`[cite: 7], `2` canon; `0` live anchors) |
| `harmos-frontend.service` | `https://192.168.18.114:3001` | Svelte 5.19 + Vite 6.1 + TS 5.7.3 `harmos-presenter` Q-DECK (`55K+` LoC)[cite: 15], proxying `/v1`, `/healthz`, `/api` (`DECK`, `BAZAR`, `ASK`, `VERIFY`) |
| `noorix-gateway.service` | `http://127.0.0.1:8100` | Loopback-only local model inference gateway (`commit dc131ee`), reached internally via local shim `http://172.28.0.1:8200/v1` |
| `Bitcoin Core v32.1.0` *(pruned)* | `127.0.0.1:8332` | Loopback RPC only (no systemd unit) for OpenTimestamps `ots upgrade` / `ots verify`; **`0` live anchors executed today (`anchored: false`)** |
| `cloudflared-harmos.service` | `inactive` *(stopped)* | Public Cloudflare tunnel (`api.harmos.ai`) — **stopped per founder grant `PR-4`** until pre-launch gates pass |

---

## 5 · Agent Inference & Local-Weights-Only Boundary

The HARMOS agent **never** talks to Ollama (`:11434`) directly and **never** sends visitor messages to external third-party LLM APIs (`OpenAI`, `Anthropic`, `Google`). It calls the local sovereign gateway:

```http
POST [http://127.0.0.1:8100/v1/agent/harmos/chat](http://127.0.0.1:8100/v1/agent/harmos/chat)
Authorization: Bearer nk1.<key_id>.<ts>.<hmac>
```

* **Internal Application Shim:** Backend services (`ask_pipeline.py` / `agent` module) route exclusively through the local shim slot `http://172.28.0.1:8200/v1` (named config slot, no default, fail-closed if unset).
* **Pinned Model & RAG Manifest:** Model tags are pinned in the gateway's manifest (`agents/harmos/manifest.yaml`: `model.tag = noorix-coder`), not hardcoded in application routes. RAG retrieval (`services/rag/embedding.py`) uses `EMBED_MODEL = "noorix-embed"` (`VECTOR_DIM = 1024`).
* **Static Boundary Enforcement:** Direct `:11434` Ollama calls or external LLM hosts in application code are forbidden and checked by `scripts/check_inference_boundary.py` (allowlisted solely for `proxy_service.py` tenant-configured customer legs and `synod_service.py` egress detection).
* **Sole External Service Exception:** Optional Text-to-Speech via **Fish Audio** under a strict public-text allowlist, stateless zero-retained audio clips, and explicit user consent (`Platform Overview §1`).

---

## 6 · Historical Provenance: What This File Used to Say

Earlier drafts of this setup file documented a Phase-4 install running `ollama pull qwen2.5:7b-instruct-q4_K_M` directly and running health checks against the public tunnel `api.harmos.ai`. Both are obsolete:

1. **Direct Ollama Calls Retired:** All model inference moved behind `noorix-gateway` (`127.0.0.1:8100` / internal shim `172.28.0.1:8200/v1`) so every call passes through gateway authentication, rate limits, and audit logging.
2. **Public Tunnel Suspended (`PR-4`):** `cloudflared-harmos.service` (`api.harmos.ai`) was stopped by founder approval (`PR-4`) and remains `inactive` until all launch blockers (Stage 8 `PostgreSQL` column widening, `FIPS 205 SLH-DSA` provider integration, offline witnessed `Genesis PROD` key ceremony, `G3` signed revocation enforcement, and the five anchor pre-flight gates) are closed ahead of the targeted **`1 January 2027`** global launch (**IN BUILD**)[cite: 6].
