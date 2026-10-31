# HARMOS — Execution Log

One row per delivered file or edit. Third record after the Ledger and git.
Every R15 confirmation and every R16 permission is recorded verbatim.

## Delivered

| Date | File | NEW/EDIT | wc -l | Verify | Commit | Stage | Notes |
|---|---|---|---|---|---|---|---|
| 2026-10-30 | `harmos.db.snapshot_1793365081` | NEW | — | integrity ok · 73 tables · 14 receipts | — | A2 | sha256 `826813f4…` |
| 2026-10-30 | `harmos_full_backup_1793365304.tar.gz` | NEW | — | 10,071 entries · 90 MB | — | A3 | superseded — exclude leakage |
| 2026-10-30 | `harmos_full_backup_1793370545.tar.gz` | NEW | — | 1,154 entries · 15 MB · `.env` + `harmos.db` present | — | A3 | sha256 `421b1028…` |
| 2026-10-30 | `.gitignore` | EDIT | 84 | line 75 `.git.pre-baseline` · check-ignore bites | `9559eb6` | A4 | 9 patterns added |
| 2026-10-30 | `docs/history/audit-2026-10-07/AUDIT-REPORT.md` | NEW | — | sha256 `096eea90…` | `9559eb6` | A3 | extracted from audit zip |
| 2026-10-30 | `docs/history/audit-2026-10-07/PROJECT-BLUEPRINT-2026-10-12-SUPERSEDED.md` | NEW | — | sha256 `7b399c8c…` | `9559eb6` | A3 | extracted, labelled SUPERSEDED |
| 2026-10-30 | `harmos-backend/src/harmos/api/v1/agent.py` | EDIT | — | compile OK · no `xortron` | uncommitted | A | comment-only · declared exception |
| 2026-10-30 | `harmos-backend/src/harmos/services/citadel_service.py` | EDIT | — | compile OK · no bypass in any return | uncommitted | D21 | removed `or len(signature) == 128` |
| 2026-10-30 | `harmos-backend/src/harmos/core/security.py` | EDIT | — | compile OK · no bypass in any return | uncommitted | D21 | removed `or len(clean_sig) >= 64` |
| 2026-10-30 | `docs/BLUEPRINT.v2.md` | NEW | 280 | 10 sections · §4.1 at line 123 | uncommitted | B1 | Gate B1 approved |

## R15 — external resources, Founder-confirmed

| Resource | Confirmation | Date |
|---|---|---|
| `Harmos_Deck` visibility | private until ~80% complete | 2026-10-30 |
| `noorix-gateway` | `127.0.0.1:8100`, loopback only, commit `dc131ee` | 2026-10-30 |
| Gateway auth | `Bearer nk1.<key_id>.<ts>.<hmac>` — no secret supplied, none invented | 2026-10-30 |
| Service separation | `noorix-gateway` :8100 · `noorix-shim` 172.28.0.1:8200 · `harmos-gateway` :8002 | 2026-10-30 |
| `agents/harmos/manifest.yaml` | `model.tag = noorix-coder` (was `noorix-social`) | 2026-10-30 |
| `docs/BASE_MANIFEST.json` | 99 entries | 2026-10-30 |
| `services/rag/embedding.py` | `EMBED_MODEL = "noorix-embed"` · `VECTOR_DIM = 1024` | 2026-10-30 |

## R16 — permissions granted, verbatim

| # | Action | Approval |
|---|---|---|
| PR-1 | write snapshot + tarball to `/data/Omen/AI_Projects/` | granted by execution |
| PR-2 | stop/start `harmos-gateway.service` | granted by execution |
| PR-3 | push `baseline-v2` to `Harmos_Deck` | "ok push to baseline" |
| PR-4 | stop `cloudflared-harmos.service` | "I approve stopping cloudflared-harmos.service until Gate 1." — executed, `inactive` |

## Ledger additions — F22 onward

| # | Finding | Evidence |
|---|---|---|
| F22 | `cloudflared-harmos.service` published `:8002` as `api.harmos.ai` | `systemctl list-units` — now suspended |
| F23 | WAL + `foreign_keys=ON` listener present in code, not taking effect | `database.py:59-62` vs `PRAGMA` = `delete` / `0` |
| F24 | Six direct-Ollama `:11434` sites across five files, four endpoints | grep |
| F25 | `/v1/agent/chat` returns 200 OK while Ollama returns 404 | gateway journal |
| F26 | `citadel` router has no auth — 19 POST routes, `APIRouter()` bare | `citadel.py:34`, `router.py:38` |
| F27 | Two nested git repos with GitHub remotes — contradicts §3 | `.git.pre-baseline` × 2 |
| F28 | 26 routers, not 21 | `api/v1/router.py:35-60` |
| F29 | 95 Svelte / 21 TS, not 108 / 26 | `find src` |
| F30 | `verify_signature_static` accepted any 128-char string | `citadel_service.py:1725` — mitigated D21 |
| F31 | `verify_mldsa87_signature` accepted any 64+ char string | `security.py` — mitigated D21 |
| F32 | `merkle.py` verifier is a prefix check | `merkle.py:75` — Stage 1 |