# HARMOS — PROJECT STATUS
# Updated: 2026-10-20 (supersedes the 2026-10-05 edition)
# Resume Reference: if the chat window fills, give this file to the AI

> UPDATE 2026-11-16: the 2026-10-20 status below is a dated snapshot. Where it disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs. Current facts: SHA-512 is the rule for every HARMOS digest (D140, D162); the browser tree check uses SHA-256 (CONFLICT, D158 C1, T36); the wire-format freeze is NOT MET (ledger Appendix J).

## PROJECT IDENTITY
- Name: Harmos AI — Q-Deck + Bazar (Lane 1) · Ask trust plane (Lane 2)
- Stack: Svelte 5 + Vite + TypeScript + CSS animations (no WebGL)
- Build Gate: `svelte-check --tsconfig ./tsconfig.json` — 0 errors / 0 warnings (green @ b9709a3)
- Background: #020406
- Deck tokens: cyan #00e5ff / violet #a855f7 / amber #f59e0b · Orbitron + JetBrains Mono
- Bazar tokens: Sovereign Gold scale · Silk Physics motion tokens (--silk-1..4)
- Router: hash router (#/cockpit, #/bazar, #/ask, …)
- Gate: glyph-sequence lock — sequence intentionally undocumented (never in repo, docs, or UI)

## GIT STATE
- Frontend: origin = github.com/waliahmad-blip/Harmos_Deck.git · branch main @ b9709a3
  - b9709a3 — chore: drop stray root BazarApp.svelte (web-upload cleanup)
  - 27b318d — fix(bazar): lift the curtain — fallback silk tokens + 1.8s safety timer
  - 8bb0090 — feat: full bazar redesign (31 motifs) + ask trust-strip / api-base fixes
- Backend: remote `private` = harmos-gateway-live.git · branch master
- Rules: push only on operator's word · no force pushes

## DEPLOY MAP
- harmos.ai → Netlify, auto-deploy from Harmos_Deck main
- api.harmos.ai → cloudflared → 127.0.0.1:8002, systemd harmos-gateway.service
- Live bundle after curtain-fix deploy: assets/index-GsJKfdgd.js + index-DiORs9bf.css
- (Legacy dev note retired: port 3001 / harmos-frontend.service is no longer the serving path)

## FLOW
BootSequence (story) → GateLock → Q-Deck → module pages
#/ask and verify routes bypass the story gate — the trust plane is public-facing.

## ROUTES (15)
Deck (13): / · /cockpit · /auth · /studio · /explorer · /synod · /oracle · /genesis ·
/citadel · /conduit · /machina · /stamp · /fleet
Lanes: /bazar (Lane 1 marketplace) · /ask (Lane 2 trust plane)

## LANE 1 — DECK + BAZAR
- Deck: 8 module consoles DONE (glass UI, metrics, wards, mobile CSS)
- Bazar: REDESIGNED & LIVE — 31 unique motifs, GATEWAY LIVE status strip, notice wall
- Curtain-veil bug FIXED (27b318d): silk CSS vars were defined on .bz-floor and do not
  inherit sideways to the sibling .curtain-veil → invalid animation shorthand →
  animationend never fired → veil stayed forever. Fix: fallback values in the
  shorthand + 1.8s JS safety timer. Live-verified in a normal browser profile.
- Bazar wall honestly bare: 0 notices pinned — no mock listings, by design.

## LANE 2 — ASK (trust plane)
- UI live; trust strip renders the real gateway stats contract
  (verifications_sealed / cache_hit_share / appeals_overturned)
- API base hostname law fixed (8bb0090)
- Query path 502s until Key Day keys are set (.env only, never committed):
  SEARCH_API_KEY · LLM key (Anthropic/OpenAI) · WhatsApp OTP provider
  → restart harmos-gateway.service → one real /ask end-to-end.

## VERIFIED
- svelte-check 0 errors / 0 warnings; production build green
- Curtain lifts in a normal browser profile (live capture, 2026-10-20)
- Bazar live: GATEWAY LIVE strip · bare wall · 0 notices pinned
- docs/ tree secrets-scanned clean (no key patterns)

## NOT VERIFIED / OPEN
- /ask real query E2E — blocked on Key Day keys
- Proxy E2E with a real hmk_ key
- Mobile on a real device (DevTools-simulated only so far)
- Studio / Explorer / Auth page quality (not reviewed since deck era)

## SECURITY DEBT
- Old public repo faizancodesdev/harmos-backend contains a committed .env
  → rotate those keys, take the repo private / purge history
- Deferred advisories: Lane-1 write throttles · slowapi defaults-or-remove ·
  Netlify CSP report-only

## ROADMAP REMAINDER
- Phases 26 / 27 / 28
- IPv6 / DNS hardening · parked wss://ws/live
- M2 money · zkML

## HOUSEKEEPING
- Delete local backups when satisfied:
  AskHome.svelte.bak_trustfix · ask.api.ts.bak_trustfix · BazarApp.svelte.bak_curtain

## DOCS MAP
PROJECT-BLUEPRINT.md (repo root) — the ONE consolidated blueprint, FINAL edition 2026-10-20;
all earlier blueprint documents superseded + deleted (document law, blueprint §12)
docs/blueprint/  — PHASE-0-DECISIONS · Lane-1/Lane-2 roadmaps · setup
docs/phases/     — Phase 10–14 build logs
docs/audits/     — HARMOS-DEEP-AUDIT · DEEP-AUDIT-BAZAR
docs/design/     — PHASE-24-BAZAR-DESIGN-MENU
docs/            — HARMOS-USER-GUIDE.md · harmos-system-prompt.txt (operator-owned, append-only)

## STANDING RULES (operator)
- One command per message; operator runs everything on his own machine
- Never kill ports 5173 / 8080 / 8090 / 8188; never touch noorix.harmos.ai;
  Ollama restart needs explicit approval
- api.ts additive-only · no mock presented as live · component-scoped keyframes only
- Gate sequence + admin paths never in UI / README / docs
- Secrets in .env only; secrets scan before committing docs
- Back up DB before any migration
