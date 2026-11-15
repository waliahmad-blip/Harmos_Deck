> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# HARMOS AI — Deep Audit Report
**Date:** 2026-10-07 · **Scope:** full-stack (harmos-backend + harmos-frontend-v2) · **Method:** live boot + 245-call battery + headless-browser render of all 14 routes + static import/CSS/animation cross-reference

---

## 1. VERDICT

The system is in far better shape than the open-items list suggested: **510 routes boot clean, contract is 208/208, frontend builds with 0 errors / 0 warnings, zero dead files, zero unused animations.** The audit found **11 real bugs** — all fixed, patched, and re-verified live in the sandbox. One of them was critical infrastructure: **your production frontend was silently disconnected from the backend.**

---

## 2. CRITICAL — the proxy bug (would have killed go-live)

**`vite.config.ts` only defined `server.proxy` — which `vite preview` ignores entirely.**

Your systemd service runs `npm run preview` → `vite preview` serves `dist/`. Preview uses the separate `preview.proxy` config key, which did not exist. Consequences once you rebuilt dist:

- Every `/v1/*` call from the live deck → preview returns `index.html` → api.ts non-JSON guard → **entire deck silently on SIM/mock data in production**
- `/v1` proxy also lacked `ws: true` → **`ws://…/v1/ws/live` can never connect through Vite** — this is the root cause of the console error logged in blueprint §11.2 ("WebSocket is closed before the connection is established")

**Fix (applied, proven live in sandbox):** single shared `gateway` proxy block used by both `server` and `preview`, with `ws: true` on `/v1`.
Verified through the real preview server: `GET :3001/v1/fleet/status → 200` (real DEFCON JSON), `ws://:3001/v1/ws/live → CONNECTED, heartbeat streaming`.

---

## 3. BACKEND — 5 live 500s (all fixed, re-verified 200)

Found by firing all 245 distinct frontend calls at a live sandbox boot of the gateway:

| # | Route | Error | Root cause | Fix |
|---|---|---|---|---|
| 1 | `GET /v1/citadel/puf/calibration` | `TypeError: object of type 'method' has no len()` | `citadel.py:662` called `len(puf.challenge_response)` — it's a method | Added `_crps_evaluated` counter in `PhysicalUnclonableFunction.evaluate_challenge` (citadel_service.py:1103); route reads it via `getattr` |
| 2 | `GET /v1/conduit/sanitizer/stats` | `AttributeError: no attribute 'get_statistics'` | `conduit.py:894` called a method `ZeroTrustIngressSanitizer` never had | Compute stats from the sanitizer's real `audit_log` (total/accepted/blocked + violations by level) |
| 3 | `GET /v1/oracle/rag/documents` | `AttributeError: 'dict' object has no attribute 'doc_id'` (×2 sites) | `oracle.py:756,763` treated `rag.documents` values as objects; they're dicts keyed by doc_id | Iterate `.items()`, use `d["content"]`, key as doc_id |
| 4 | `GET /v1/oracle/risk-tiers` | `TypeError: 'str' object is not callable` | `oracle.py:1231` called `t.display_name()` etc. — they're `@property` on the RiskTier enum | Dropped the `()` on all four property accesses |
| 5 | `GET /v1/sentinel/anomalies/matrix` | `AttributeError: no attribute 'failure_score'` | `sentinel.py:504` referenced a breaker field that doesn't exist | Use the breaker's real `_calculate_decayed_score(time.time())` |

**Rest of the battery:** 115×200 · 24×401 (auth-enforced, correct pre-login) · 80×422 (route exists, DTO rejected the empty probe body — correct) · 14×404 on `test-id` path params = resource-not-found, routes exist.

---

## 4. FRONTEND — 5 wiring bugs (all fixed, pages re-rendered clean)

| # | Page | Bug | Fix |
|---|---|---|---|
| 6 | Oracle | `gateway.oracle.pagerank`/`subgraph` used **GET**; backend only serves POST → live **405**, PageRank panel stuck on SIM forever | Wrappers now POST (api.ts:421-422); OracleModule also maps the real `top_nodes` → `{label, score}` response shape — the panel had a shape mismatch too, so even after the method fix it would have stayed SIM |
| 7 | Conduit | `TypeError: ke.replace is not a function` — page crash. Backend `/conduit/bft/validators` returns **objects** `{validator_id, jurisdiction,…}`; the page stored them raw then called `.replace()` | Map validators to their `validator_id` strings (ConduitModule.svelte:142); hex ids trimmed to 12 chars for the chip display |
| 8 | Studio | `each_key_duplicate` — page crash. Guardrail presets have **no `id` field**; three presets all mapped to key `"?"` | id falls back to `name` (unique), then index; `rules` array → `rules.length` (was `Number(array)` = NaN) |
| 9 | Studio | **Template Gallery silently empty**: fetch read `d.templates`, backend returns `d.presets`; field names also differ (`callsign`, `default_tools`) | Read `templates ?? presets`; id from `callsign`; tools from `default_tools[].name`. Verified: all 4 templates (Sentinel Watchdog, Synod Quorum, ERP Ledger, Machina Channel Arbiter) now render |
| 10 | Studio | agents list `id` fallback `"?"` could also duplicate | index fallback added |

**Full render sweep after fixes (headless Chromium, 1440×900, live backend proxied):** 13/14 routes with **zero console errors**. The one remaining entry is Cockpit's `401` on `/v1/auth/me` — pre-login, auth-enforced, handled gracefully (correct by design per blueprint §9).

---

## 5. VERIFIED HEALTHY (nothing to do)

- **Boot:** `harmos.main:app` boots clean; healthz signature matches production exactly; 510 routes / 208-208 contract confirmed from source
- **WebSocket:** `/v1/ws/live` connects and streams heartbeats (the blueprint's one never-verified surface — now closed). `/v1/ws/conclave` + `/v1/ws/synod` also exist
- **Dead files:** import graph from `main.ts` reaches **47/47** source files — the 9 queued dead files are already gone. No `.bak/.orig/copy` files anywhere
- **CSS/animations:** 105 keyframes defined → **all 105 used**; every dynamic class prefix (`chip-*`, `b-*`, `k-*`, `t-*`, `badge-*`) has matching definitions
- **Assets:** `public/harmos-logo.png` exists and is referenced in 4 places ✓ (backlog item closed)
- **Git:** frontend now IS a git repo with commits (blueprint said unversioned — outdated); working tree has uncommitted changes worth committing after these fixes land

---

## 6. MINOR / COSMETIC (not breaking)

- 17 CSS classes used but never defined (e.g. `cit-page`, `ora-page`, `routemap`, `drift-chart`, `cta-text`) — pages carry the styled `module-page` base so nothing breaks visually; these are unwritten per-page style hooks. Fill or drop at your leisure
- Synod page header label reads `GET /v1/synod/consensus-matrix`; the live wrapper calls `/v1/synod/agents/consensus-matrix` — label text only, no broken call
- `router.py` docstring says "14 module routers" — 16 included (known, backlog)
- `Studio.svelte` fetches `/v1/studio/templates` via `api.request` directly instead of a `gateway.studio` wrapper — works, but bypasses the api.ts law; wrap it in Batch 2
- Backend root has `gateway.log` + 3 `test_*_live.py` (blueprint already marks them pending deletion)

---

## 7. REMAINING GAPS — Batch 2 route candidates

Four frontend wrappers call routes the backend genuinely does not serve (all four are "SPEC — pre-wired" wrappers with honest fallbacks, so nothing crashes today):

1. `DELETE /v1/conduit/noise/sessions/{id}` — `conduit.noiseTerminate`
2. `GET /v1/conclave/receipts/{id}/export` — `conclave.receiptExport` (.harmos evidence file)
3. `GET /v1/studio/agents/{id}/export-sdk` — `studio.exportSdk`
4. `POST /v1/machina/sla/{id}/verify-breach` — `machina.verifyBreach`

---

## 8. APPLY & VERIFY (5 minutes)

```bash
cd ~ && tar xzf harmos-audit-fixes.tar.gz && cd harmos-audit-fixes && bash apply-fixes.sh
```

The script: backs up all 10 originals to `~/backups/` (standing rule 7) → copies patched files → restarts the gateway → rebuilds dist → restarts the frontend → prints live verification (expect all 200s).

Then the browser pass from blueprint §9: login → console silent → chips flip SIM→LIVE → `auth/me` 200. The WebSocket will now connect through the proxy — the fix for the last unverified surface is already in.

**Recommended commit after:**
```bash
cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend" && rm -f test_*_live.py gateway.log && git add -A && git commit -m "Audit: fix 5 live 500s (puf-calibration, sanitizer-stats, rag-documents, risk-tiers, anomalies-matrix); drop live-test scripts"
cd "/data/Omen/AI_Projects/Harmos AI/harmos-frontend-v2" && git add -A && git commit -m "Audit: preview proxy + ws:true (production gateway uplink), oracle POST fixes, conduit validator objects, studio presets wiring"
```
