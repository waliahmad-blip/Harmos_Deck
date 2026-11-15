> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# HARMOS AI — ROADMAP PLAN & EXECUTION DESIGN

**Date:** 2026-10-17 · **Owner sign-off required before any code** · Companion to HARMOS-PROJECT-HANDOFF.md
**State at writing:** Phase 20/20b verified live (bundle `index-mt3-lLbZ.js` / `index-CwaH1g2p.css`, all markers present, phone + desktop confirmed). Parked: ISP QUIC/UDP resets in browsers (fix = `#enable-quic` → Disabled per browser, owner's call).

---

## STANDING LAWS (apply to every phase below)

- `api.ts` frozen, additive-only. No new global keyframes (component-scoped only). `prefers-reduced-motion` guards.
- Crypto honesty: every number traces to a real endpoint or is labeled sim. Empty = honest empty.
- Observer doctrine: navigation free (`data-nav`), actions ask who you are (ObserverVeil pattern).
- Files ≥1000 lines except documented exception classes (shells, small screens, migrations, widgets).
- He runs ALL commands on his machine. Push only on his explicit word. DB backup before any migration.
- No secrets in chat — `.env` only. Keys land on Key Day, which is ALWAYS LAST.
- Delivery per phase: sandbox work → svelte-check 0/0 + build green (in `/tmp` copy) → bundle (files + `MANIFEST.sha256` + `APPLY-INSTRUCTIONS.md` + proof screenshots) → `tar czf` → `openssl enc -aes-256-cbc -pbkdf2` → uguu.se → password in chat + persisted to `/mnt/agents/work/<phase>.pw` → he applies, builds, verifies markers → push on his word.

---

## PHASE 21 — SQUARE TAPE ON THE DECK

**Goal:** a live bazar pulse strip on the cockpit stage, directly above the "LANES QUIET — NO FURTHER OPERATIONS" bottom bar. Real data only; empty pilot shows an honest invitation.

### 21.1 Backend (small, additive, no migration)

- New endpoint: `GET /v1/bazar/stats/public` — no auth, rate-limited, ~15s in-memory cache.
- Response:
  ```json
  {
    "live_listings": 0,
    "sealed_deals": 0,
    "open_rooms": 0,
    "open_flags": 0,
    "realms": 0,
    "recent_seals": [
      {"kind": "listing|deal|ruling|realm", "ref": "lst_x9…", "hash_prefix": "a91f…", "ts": "…"}
    ]
  }
  ```
- `recent_seals`: last ≤12 public-safe seal events (no party identities, no amounts — kind + ref + hash prefix + timestamp only).
- Reads existing tables via COUNT queries — **no schema change, no migration**.
- New file `src/harmos/api/v1/bazar_stats.py`, router include is one additive line. Service helper in `bazar_engine.py` or new `bazar_stats_service.py` (small-file exception class).

### 21.2 Frontend

- `src/lib/api.ts` — additive wrapper at the end of the Bazar namespace: `statsPublic()`.
- `src/lib/moduleStats.svelte.ts` — additive: extend the existing `bazar` pull entry with the stats endpoint (rides the same paced cycle, circuit breaker applies).
- New component `src/components/SquareTape.svelte` (widget exception class):
  - Layout: full-width thin strip between stage content and the ops bar; left = hex-coin mini glyph + `SQUARE TAPE`; center = scrolling recent seals (`kind · ref · hash_prefix · time-ago`); right = 5 count chips (`LISTINGS / DEALS / ROOMS / FLAGS / REALMS`).
  - **Empty pilot state (ships day one):** static line `THE FLOOR IS OPEN — AWAITING FIRST SEAL` + counts at 0 + `ENTER THE BAZAR` chip with `data-nav` → `#/bazar/enter`.
  - Scroll: component-scoped keyframes `squaretape-scroll` only; `prefers-reduced-motion` → static row, no scroll; pauses when tab hidden.
  - Mobile/narrow (<1100px): collapses to one static line (no scroll, counts hidden except LISTINGS).
  - Click a seal → navigates (`data-nav`) to the public surface for that ref when one exists (listing → `#/bazar/l/{id}`); otherwise no-op.
- Mount point: `Landing.svelte` stage, above the bottom ops bar. Also consider cockpit `ModulePanel` footer — decide in review, one mount first.

### 21.3 Verify

- svelte-check 0/0, build green; headless: boot → ENTER AS OBSERVER → tape visible with honest empty state; click chip → EnterGate.
- Live markers: `SQUARE TAPE`, `AWAITING FIRST SEAL`, `squaretape-scroll` in bundle; endpoint returns 200 from outside.
- **Bundle:** `phase21-square-tape.tar.gz.enc`.

---

## PHASE 22 — TRUST TAGS SURFACING

**Goal:** Harmos Verified / Verify Before Pay / Scam Alerts onto listing + herald cards. Tags are derived from real ledger facts — never decorative.

### 22.1 Tag canon (thresholds to be confirmed by owner before build)

| Tag | Derives from (real data) | Proposed rule (owner confirms) |
|---|---|---|
| **HARMOS VERIFIED** | Verdict score + sealed history | verdict ≥ 70 AND ≥ 3 sealed deals AND 0 upheld disputes |
| **VERIFY BEFORE PAY** | seller newness / value at stake | seller verdict < 60 OR deal amount above realm median OR seller < 3 sealed deals |
| **SCAM ALERT** | sentinel flags | ≥ 1 open flag on the herald or listing, unresolved |

### 22.2 Backend (additive, no migration if computable in serializers)

- Public payloads (`GET /bazar/listings`, `GET /bazar/listings/{id}`, `GET /bazar/heralds/{id}`) gain a computed block:
  ```json
  "trust": {"verdict": 50, "verified": false, "flags_open": 0, "tags": ["VERIFY BEFORE PAY"]}
  ```
- Computed in `bazar_reputation.py` / serializers from existing verdict + flags tables. If any input isn't queryable without schema change → stop, report, owner decides on migration (with DB backup).

### 22.3 Frontend

- Extend `src/routes/bazar/w/VerdictBadge.svelte` (additive props `tags`, `flags_open`) — it already mounts on Square, HeraldPassport, ListingCard, MyPassport: one widget change surfaces everywhere.
- Chips: amber `HARMOS VERIFIED`, intel `VERIFY BEFORE PAY`, alert `SCAM ALERT`. Tag with zero factual basis never renders.
- Observer-safe: display-only, no gate changes.

### 22.4 Verify

- Headless: seeded test herald crossing each threshold renders the right chip; clean herald renders none.
- **Bundle:** `phase22-trust-tags.tar.gz.enc`.

---

## PHASE 23 — DROPS 8–9: OPENAI-COMPATIBLE PUBLIC PROXY + E/F CRYPTO

**Goal:** any tool that speaks the OpenAI API repoints `base_url` to Harmos and inherits brokering + sealing.

### 23.1 Backend (the core drop)

- `POST /v1/proxy/chat/completions` — OpenAI request schema in, OpenAI response schema out. Non-streaming + SSE streaming.
- Auth: Harmos API keys (herald-scoped), minted/revoked in-app; `Authorization: Bearer hmk_…`. Keys stored hashed.
- Routing: hands the request to `core/llm.py` cascade — user's BYOK providers first (vault from Phase 24), platform providers behind a per-user toggle. Circuit breakers + cost metering already exist in `llm.py` — the proxy meters and logs through them.
- Sealing: every exchange produces a receipt (prompt hash + response hash + model + provider + cost + ts), sealed ML-DSA-87; returned as `x-harmos-receipt-id` header + `harmos.receipt` body extension (ignored by standard clients).
- `GET /v1/proxy/models` — the caller's available model list mapped from their providers.
- **E/F crypto machinery:** public `GET /v1/receipts/{id}/verify` — anyone recomputes the seal without an account. (Detailed E/F spec to be pulled from owner's notes — see Decisions.)
- **DB migration expected** (api_keys, receipts, usage metering) → backup first, migration numbered next in sequence.

### 23.2 Frontend (minimal this phase)

- Settings surface gets API-key mint/revoke (lane placement decided in 24 — may ship in the app lane only).
- Observer doctrine unchanged.

### 23.3 Verify

- `curl` an OpenAI-format request against the tunnel with a test key → OpenAI-format response + receipt header; verify endpoint recomputes; wrong key → 401; cascade fallback proven by killing primary provider in config.
- **Bundle:** `phase23-proxy.tar.gz.enc` (backend-heavy; frontend bundle only if settings surface ships).

---

## PHASE 24 — HARMOS AI APP (LANE 2)

**Goal:** the everyday lane. **BLOCKED on one input: the owner's Drop-8/9 plan notes** to reconstruct the 16-feature list. Do not merge the lanes.

### 24.0 Step zero (owner)

- Paste/share the Drop-8/9 notes → we reconstruct the 16 features → owner signs the list → only then build.

### 24.1 Known canon (from handoff §1b — the skeleton the 16 features hang on)

1. Two-gate entry: observer posture free → herald passport (same identity as bazar) unlocks action.
2. BYOK key vault: user adds provider keys (Gemini, Claude, Kimi, OpenAI, local Ollama/vLLM) — encrypted at rest, never logged, revoke anytime.
3. Broker core on `core/llm.py`: one inbox, one history, all models side by side; cascade + fallback; cost honesty per task.
4. Proof layer: prompt-injection firewall scan → optional CONCLAVE verification pass → sealed receipt (ML-DSA-87) per answer.
5. Proxy console: surface for the Phase-23 endpoint — connection snippet, usage, receipts.
6. Trust downhill: Verdict scores visible inside the app for agents/heralds.

### 24.2 Architecture

- New route lane `#/app/*` with its own shell (separate from deck chrome and bazar chrome) — the deck's cockpit density stays untouched.
- Reuses: `live.svelte.ts` probe, observer seam pattern, widget conventions, CSS vars, scoped-keyframe law.
- Backend: `src/harmos/api/v1/app.py` (new namespace), BYOK vault service + migration (backup first).

### 24.3 Sequencing

- 24 ships in drops after 23 (the proxy is its plumbing): 24a vault + broker inbox → 24b receipts + cost views → 24c remaining features per the signed 16-list.
- **Bundles:** `phase24a-app-vault-broker.tar.gz.enc`, `24b`, `24c`.

---

## PHASE 25 — SMALL SWEEP

1. **Verdict 60→50 prompt-canon sed** — backend prompt text alignment; grep for every `60` in verdict prompt canon, sed, test.
2. **`.env` history purge from git** — destructive history rewrite (git filter-repo/BFG). Owner runs it on his machine; requires force-push → **explicit approval on the day, never assumed**. Verify no live secret is still valid before rewriting (rotate first if any was ever real).
3. **G4 telemetry pipe** — scope to be confirmed against his G4 notes before build.
4. **Standalone `#/protocol` page** — additive hash route + page; `data-nav` entry point; public, observer-free (pure reading surface).
- **Bundle:** `phase25-small-sweep.tar.gz.enc`.

---

## PHASE 26 — KEY DAY (ALWAYS LAST)

- **OTP vendor decision:** Twilio Verify recommended — one integration, both channels (SIM SMS + WhatsApp), OTP lifecycle handled. Keys (3): `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_VERIFY_SERVICE_SID`. Alternative: Meta WhatsApp Cloud API direct (`WHATSAPP_*` ×4 + template name) + separate SMS vendor.
- Backend (prepared ahead, dormant): additive `channel` param (`whatsapp`|`sms`) on `POST /v1/bazar/auth/otp`; EnterGate gets the channel choice UI (both options, WhatsApp default).
- `R2_*` ×5 land → real upload sealing.
- Keys via `.env` only, never in chat. Landing keys **kills the dev OTP seam** (`ENV` → production posture): verify real OTP end-to-end on both channels the same hour, keep rollback ready.
- **Bundle:** `phase26-keyday.tar.gz.enc` (code prep ships earlier; keys themselves never in a bundle).

---

## EXECUTION ORDER & DEPENDENCIES

```
21 Square Tape ──┐
22 Trust Tags ───┤ independent, either order
23 Proxy (8–9) ──┤ needs owner E/F spec input
24 Lane 2 app ───┤ BLOCKED on Drop-8/9 notes (16-feature list); after 23
25 Small Sweep ──┤ independent; .env purge needs explicit force-push approval
26 Key Day ──────┤ ALWAYS LAST; needs vendor decision (Twilio recommended)
```

## DECISIONS NEEDED FROM OWNER

1. Phase 21 tag/strip content sign-off (counts + recent_seals shape).
2. Phase 22 threshold canon (table above — confirm or adjust numbers).
3. E/F crypto machinery spec (from his notes) before 23.
4. **Drop-8/9 plan notes** — the 16-feature list (hard blocker for 24).
5. OTP vendor: Twilio Verify (recommended) vs Meta direct + SMS vendor.
6. G4 telemetry pipe scope (his G4 notes).

*End of plan. No code until owner picks the first phase and signs its canon.*
