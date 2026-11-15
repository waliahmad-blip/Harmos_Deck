> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# HARMOS — DEEP AUDIT (backend + frontend + ops)

**Date:** 2026-10-18 · **Scope:** full tree — backend 117 py files / 74.5k LOC, frontend 107 ts+svelte / 35k LOC, plus live-deploy topology.
**Method:** pattern sweeps (SQLi, eval, pickle, TLS-off, shell, XSS, token hygiene) + line-by-line review of the money/auth/receipt paths + live endpoint probing.

---

## CRITICAL

### C1 — Live gateway runs `ENV=development` → OTP codes leak in the API response
The systemd unit (`harmos-gateway.service`) sets `PYTHONUNBUFFERED`, `USE_SQLITE`, `PYTHONPATH` — but **never sets `ENV`**, and `config.py` defaults to `"development"`. Chain of consequences:
- `DevEchoSender` is the active OTP sender (no WhatsApp creds until Key Day) and only runs in development.
- `request_otp` therefore appends `dev_code` (the actual 6-digit login code) to the **public, unauthenticated** `POST /v1/bazar/auth/otp` response.

**Impact: anyone on the internet can log in as ANY phone number** — request an OTP for a victim's number, read the code from the response, verify, receive a 30-day session as that herald. Full account takeover of the entire bazar plane, live right now.

**Fix (his choice, one command each):**
- **(a) Hard close (recommended):** add `Environment=ENV=production` to `/home/harmos/.config/systemd/user/harmos-gateway.service.d/override.conf`, `systemctl --user daemon-reload && systemctl --user restart harmos-gateway`. OTP requests then answer an honest 503 ("no OTP sender wired") until Twilio Verify lands at Key Day. His existing 30-day session keeps working.
- **(b) Softer:** a small backend patch gating `dev_code` behind an explicit `ALLOW_DEV_OTP=1` env flag. Keeps dev login possible, still a deliberate hole — not recommended for a public URL.

## HIGH

### H1 — The bazar/proxy backend exists in exactly ONE place: the live box
`Harmos_Deck/backend/` on GitHub is a pre-bazar snapshot (85 py files; the entire bazar/identity/proxy plane — 32 files — was never pushed). One disk failure on the server loses the plane. Fix: push the live backend tree to a private repo (or refresh `Harmos_Deck/backend`), with `.env` excluded.

### H2 — The deck gate code is in the public repo
`waliahmad-blip/Harmos_Deck` is **public** (clones with no auth), and `PROJECT_STATUS.md` states the gate code (`8451`) in plain text. The GateLock is theater, not security — but the standing rule says lock material never ships in docs. Fix: scrub it from the file + git history (or accept and rotate the code).

## MEDIUM

### M1 — `/docs`, `/redoc`, `/openapi.json` are public in production
Fetched live with no auth — the complete route map of the gateway. Fix: gate `docs_url`/`redoc_url`/`openapi_url` on `ENV != "production"`.

### M2 — Money is `Float` across the economy + bazar models
Balances, prices, dispute bonds, fees — all binary floats. Harmless while the pilot is free (`fees_enabled: False`), but must become integer cents / `Decimal` **before** fees or escrow flip on. Float rounding on money is how ledgers drift.

### M3 — `.env` vs systemd env drift
`.env` says `USE_SQLITE=false` with Postgres URLs; the unit forces `USE_SQLITE=true`. The live DB is SQLite at `/data/Omen/AI_Projects/Harmos AI/harmos.db`. The Postgres DSN (with a weak password) sits unused in `.env`. Fix: make one source of truth; delete the dead DSN.

## LOW

- **L1 — Receipt chain head race:** `seal()` reads the last `receipt_hash` then inserts; two concurrent proxy calls can fork the chain (same `prev_hash`). Harmless at pilot volume; fix = serialize the head read/insert when traffic grows.
- **L2 — `POST /v1/bazar/telemetry` is an unauthenticated write.** Row-inflation spam vector; add a light per-IP cap.
- **L3 — Dev upload store** is in-memory and public (files vanish on gateway restart). By design until R2 Key Day; no path traversal (dict-keyed, no filesystem).
- **L4 — `wss://api.harmos.ai/v1/ws/live` fails in the browser** (pre-existing, parked). Suspects remain ISP/QUIC or the cloudflared edge; test after the QUIC flag flip.
- **L5 — `land()` replace semantics:** fixed for bazar in Phase 21 rev-a, but other multi-pull modules (genesis, conclave…) still show only their *last* pull's stats on cards. Display-only; revisit in the small sweep.

## VERIFIED CLEAN (explicitly checked)

- No f-string SQL, no `eval`/`exec`, no pickle, no `verify=False`, no `shell=True`, no `print()` in src.
- OTP storage: salted SHA-256 only, single live challenge per phone, 5-attempt cap, 5-min TTL, OFAC prefix screen, resend rate limits. Solid design — the only hole is C1's environment flag.
- Machine keys: raw key shown once, SHA-256 at rest, constant-shape auth failure, revoke keeps the audit row.
- Receipts: append-only, ML-DSA-87 signed, hash-chained, public verify with four named recomputation checks.
- XSS surfaces: 3 `{@html}` sites, all constant-fed (fixed SVG switch, hardcoded entities). Safe.
- CORS: locked allowlist, credentials scoped. No wildcards.
- Bazar route decorator: service errors map to shaped payloads; unexpected errors re-raise (no silent 500-with-secrets).
- `_OwnedSession` commits on success, rolls back on exception. State writes persist correctly.

## SUGGESTED ORDER

1. **C1 now** — one line in the systemd override + restart (2 minutes).
2. **H1 + H2** — private backend repo push; scrub the gate code.
3. **M1** — docs gating (2-line patch, next backend touch).
4. M2/M3 + lows — the Phase 25 small sweep.
