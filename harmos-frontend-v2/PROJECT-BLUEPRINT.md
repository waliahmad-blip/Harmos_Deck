> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.
> RETIRED 2026-11-13 (D125). Workflow authority: docs/collab/HANDOFF.md + ledger Appendix G/H. Retained for provenance and the stage audit. Do not execute.

# HARMOS — COMPLETE PROJECT BLUEPRINT

**Machines act. HARMOS proves it.**

| | |
|---|---|
| Document | Project-wide technical blueprint — the single source of truth |
| Edition | FINAL consolidated edition, 2026-10-20 — every earlier blueprint document is superseded and deleted (§12) |
| Date | 2026-10-20 |
| Frontend | `harmos-frontend-v2` v3.1.0 (Svelte 5 + Vite 6 + Three.js + GSAP) — Deck + Bazar + Ask |
| Backend | Sovereign Verification Gateway v2.0.0 (FastAPI, Python 3.12) |
| Patent | USPTO Application #63/915,788 (patent pending) |
| Live site | https://harmos.ai (Netlify) · API https://api.harmos.ai |
| Repository | github.com/waliahmad-blip/Harmos_Deck (private) — frontend branch `main`, backend branch `master` |
| Verification | Every module, route, endpoint, function, and table machine-checked against the code on 2026-10-12; the Lane-1/Lane-2 delta re-verified live on 2026-10-20. Counts and the Oct 12→20 changelog in §12. |

> **Redaction notice.** Two secrets are deliberately NOT in this document: the GateLock glyph sequence and the seeded admin credentials. They exist, they are unchanged, and they live only in the code and the operator's head. Everything else is documented.

---

## §1 — WHAT HARMOS IS

HARMOS is a **zero-trust execution verification and post-quantum receipt gateway for autonomous AI agents**, wrapped in a live command deck (the Q-DECK) that makes the cryptography visible.

AI agents are beginning to spend, trade, and decide at machine speed — but when an agent moves money, no court, regulator, or counterparty can check a receipt. Trust between machines runs on promises. HARMOS replaces promises with proofs:

1. **Every consequential act is reviewed** by three independent minds (the Synod) — 2-of-3 must agree.
2. **Every decision returns a sealed receipt** — signed (ML-DSA-87 family), timestamped, anchored into a Merkle-chained audit ledger (Chronicle) that no one can quietly rewrite.
3. **Anyone can verify any receipt, forever** — no account, no permission.
4. **Trust itself becomes the product** — dispute adjudication (Verdict), escrow custody (Custodian), portable reputation (Herald), and trust-as-an-API (Agora).

### The three sovereigns (governance canon)

| Sovereign | Role | Share | Color |
|---|---|---|---|
| HARMOS | engineering — builds | 45% | cyan `#00E5FF` |
| NOORIX | intelligence — challenges | 32% | violet `#A855F7` |
| AEGIS | vigilance — guards, holds **unconditional veto** | 23% | amber `#F59E0B` |

Quorum is **2-of-3**. No single mind — and no single failure — can move the system alone.

### The revenue law (70/20/10, blueprint §XV)

Encoded in genesis, unchangeable by the founder. Applies to **actual revenue only** — never fixed amounts:

- **70% — VALIDATOR POOL** (`α`, cyan): every validator that reached consensus, distributed by accuracy tier, stake tier, geography bonus, block-proposer bonus.
- **20% — CARDINAL OWNER FUND** (`β`, violet): creator/curator of the architecture. Adjustable 15–25% only via governance vote (67% validator quorum + founder approval).
- **10% — HARMOS TREASURY** (`γ`, amber): operations, infrastructure, legal, R&D. Adjustable 5–15% via governance vote (67% quorum). Six-month runway in USDC.

Frontend authority: `src/lib/revenue.ts` (`REVENUE_SPLIT`, `SPLIT_GROSS_HCR = 1480` SPEC-illustrative, `shareAmount()`). Backend authority: `src/harmos/services/fee_engine.py`.

### The honesty model (load-bearing)

The deck never fakes life. Every surface is chipped with its provenance:

- **LIVE** — the gateway answered this render.
- **SIM** — simulated logic/data, clearly labeled (e.g. custody money movement, webhook egress, PCR registers).
- **MOCK** — the gateway is offline; blueprint-consistent placeholder data, clearly chipped.
- **SPEC** — pre-wired to an endpoint the gateway does not serve yet; honest "UNAVAILABLE ON THIS GATEWAY" fallback, never a fake trace.

Crypto honesty, stated plainly everywhere it matters: **PQC signatures are the designed/functional signature family** (not hardware-attested ML-DSA in the demo path), **zkML is an API shape**, the **70/20/10 split contract is not yet deployed on-chain**, and **custody is simulated — in production a licensed partner holds funds, never us**. The agent system prompt enforces these as HONESTY LAWS.

---

## §2 — LIVE SYSTEM TOPOLOGY

```
                        ┌────────────────────────────────────────────┐
   visitor ──HTTPS──▶   │  Netlify  (harmos.ai)                      │
                        │  auto-deploy from GitHub main              │
                        │  static SPA: index.html + JS/CSS bundle    │
                        └───────┬────────────────────────────────────┘
                                │ same-origin REST/WS calls
                                │ (VITE_API_URL → https://api.harmos.ai)
                                ▼
                        ┌────────────────────────────────────────────┐
                        │  cloudflared tunnel (cloudflared-harmos)   │
                        │  api.harmos.ai → 127.0.0.1:8002            │
                        └───────┬────────────────────────────────────┘
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│  OPERATOR MACHINE (Pop!_OS) — /data/Omen/AI_Projects/Harmos AI/     │
│                                                                     │
│  ┌─────────────────────────┐   ┌────────────────────────────────┐   │
│  │ FastAPI gateway :8002   │──▶│ Ollama :11434                  │   │
│  │ (systemd, uvicorn)      │   │ · harmos:latest  (chat model)  │   │
│  │ 21 routers · 706 eps    │   │ · bge-m3:latest  (embeddings)  │   │
│  └──────────┬──────────────┘   └────────────────────────────────┘   │
│             │                                                       │
│             ├──▶ PostgreSQL :5432 (docker, 39 tables)               │
│             ├──▶ Redis :6379 (docker, cache/prefix harmos:)         │
│             └──▶ /var/lib/harmos/agent-index.json  (RAG doc index)  │
│                  /var/lib/harmos/harmos-system-prompt.txt (persona) │
└─────────────────────────────────────────────────────────────────────┘
```

### Ports (and the laws around them)

| Port | Owner | Rule |
|---|---|---|
| 8002 | HARMOS gateway | The only backend port. Vite proxies `/v1`, `/healthz`, `/api` here in dev. |
| 3001 | frontend dev (`npm run dev` / `preview --strictPort`) | HARMOS dev surface. |
| 11434 | Ollama | Local-only model runtime. Restarts require explicit operator approval. |
| 5432 / 6379 | PostgreSQL / Redis (docker-compose) | Backend state. |
| **5173** | **Noorix dev server** | **NEVER touch, never kill.** |
| **8080 / 8090 / 8188** | other operator services | **NEVER touch.** |

The `noorix.harmos.ai` tunnel/service/config is untouchable. `cloudflared-harmos.service` is never restarted casually; restarts of HARMOS services are **systemd-only**.

### Machine file layout (operator machine)

```
/data/Omen/AI_Projects/Harmos AI/
├── harmos-frontend-v2/        ← the live frontend repo (branch main)
│   ├── src/ …                 ← deck + bazar + ask sources
│   ├── docs/                  ← phases 10–14 · audits · design menu · roadmaps
│   ├── PROJECT-BLUEPRINT.md   ← THIS DOCUMENT — the one true blueprint
│   ├── README.md · PROJECT_STATUS.md   ← rewritten 2026-10-20
│   ├── package.json           v3.1.0
│   └── vite.config.ts         dev proxy :3001 → :8002
├── (backend checkout)         ← branch master — FastAPI gateway
├── backups/                   ← file snapshots taken before each phase
├── APPLY-INSTRUCTIONS.md      ← operator's own doc (never overwrite)
├── DEEP-AUDIT.md              ← operator's own doc (never overwrite)
└── (blueprint retired from this level 2026-10-20 — the one true copy lives in the repo root)
```

### Repository & branching law

- One private repo: `github.com/waliahmad-blip/Harmos_Deck`. **Push nowhere else, ever.**
- Frontend lives on branch **`main`** (Netlify auto-deploys main → harmos.ai, ~1 minute).
- Backend lives on branch **`master`**.
- Pushes happen **only when the operator says** — never autonomously.

---

## §3 — THE MODULE CANON (how every count reconciles)

The number that matters in copy and UI is **16** — "Sixteen Sovereign Modules. One Organism." Here is why every number in the codebase is consistent:

| Count | What it is | Where |
|---|---|---|
| **16** | Codex-documented surfaces (the canon) | `codex-ref.ts` REFERENCE: oracle, cockpit, verdict, studio, explorer, synod, machina, agora, custodian, sentinel, citadel, genesis, conduit, stamp, fleet, herald — **168 panels documented** |
| **16** | ModuleDock quick-launch items | 13 with their own route page + 3 focus-only (CORE, CHRONICLE, REALM) |
| **14 + 2** | `MODULES` rail array + center defs | `cockpit.svelte.ts`: 7 left-rail (defense stack) + 7 right-rail (protocol stack) + CONCLAVE & COMMAND DECK center surfaces = `MODULE_MAP` (16) |
| **21** | Backend API routers | `api/v1/router.py` mounts 21 routers (706 endpoints) |
| **21** | Frontend hash routes | 6 system pages + 13 module pages + `/bazar` + `/ask` (`App.svelte`) |

Module identities (dock order, glyph, accent):

| # | Module | Subtitle | Rail | Route |
|---|---|---|---|---|
| 1 | SYNOD ◈ | Tri-Agent Council | right | `/synod` |
| 2 | ORACLE ◉ | Semantic Intel · 4-Tier Risk Router | left | `/oracle` |
| 3 | GENESIS ◆ | Agent Studio & Sandboxing | left | `/genesis` |
| 4 | CITADEL ▣ | HW Enclave · PQ Key Vault | left | `/citadel` |
| 5 | CORE ⬡ | Kernel · MLTA Engine | left | focus-only |
| 6 | SENTINEL ◎ | Threat Defense · Isolation | left | `/sentinel` |
| 7 | STAMP ✦ | Trust & Verification Protocol | right | `/stamp` |
| 8 | CHRONICLE ✧ | Merkle Audit Trail | right | focus-only |
| 9 | CONDUIT ◊ | P2P Mesh Sync | right | `/conduit` |
| 10 | REALM ◍ | Cockpit Telemetry | right | focus-only |
| 11 | MACHINA ⚙ | Machine Economy | right | `/machina` |
| 12 | FLEET ❖ | Fleet Containment · DEFCON | right | `/fleet` |
| 13 | VERDICT ⚖ | Adjudication · Dispute Engine | left | `/verdict` |
| 14 | CUSTODIAN ⬡ | Treasury · Escrow Custody | left | `/custodian` |
| 15 | HERALD ⌁ | Notification Plane | right | `/herald` |
| 16 | AGORA ⬢ | Agent Service Marketplace | right | `/agora` |

Digit shortcuts **1–9 then 0** focus the first ten entries of the `MODULES` array (rail order): 1 GENESIS · 2 ORACLE · 3 CITADEL · 4 CORE · 5 SENTINEL · 6 VERDICT · 7 CUSTODIAN · 8 STAMP · 9 SYNOD · 0 CHRONICLE. Guarded against inputs, overlays and modifiers.

---

## §4 — FRONTEND ARCHITECTURE (`harmos-frontend-v2` v3.1.0)

**Stack:** Svelte 5 (runes: `$state`, `$derived`, `$effect`) · Vite 6 · TypeScript (strict, `svelte-check` + `tsc --noEmit` gate every build) · Three.js 0.186 (split into `three-engine` chunk) · GSAP 3.15 (own chunk) · zero router dependency — a 27-line hash router. Build output: `index.html` + ~905 kB JS (269 kB gzip) + ~425 kB CSS (67 kB gzip).

### 4.1 The entry flow (App.svelte)

```
boot (gate.phase="story")  ──▶  BootSequence — 8 movements ("What is HARMOS")
        │ finish()
        ▼
OBSERVER MODE  ── every page renders LIVE, navigation is free, but a
   (default)      capture-phase gatekeeper on .app-shell swallows any
                  ACTION click and summons LockOverlay → GateLock.
                  Navigation passes only via explicit tags:
                  [data-nav] · a[href^="#"] · a[target="_blank"] · [data-tour-ui]
                  Deny by default, permit by tag. An amber "observer
                  covenant" bar (z-index 250) crowns the viewport.
        │ GateLock pattern verified (4-tap glyph sequence — REDACTED)
        ▼
UNLOCKED DECK ── gate.unlocked = true; trustGate seals a trusted device
                  (localStorage) so returning operators skip story+lock.
```

- `src/lib/gateState.svelte.ts` — `gate` $state: `{ phase, unlocked, lockOpen }`.
- `src/lib/trustGate.ts` — `readTrust()` / `sealTrust()` (device trust).
- **Lane exception (2026-10-19):** `#/ask` and the verify routes bypass the story gate entirely — the trust plane is public-facing (§5B).
- `src/lib/router.svelte.ts` — `route = $state({path, raw})`, `go(path)`; hash-based, query-stripped path for routing, raw (incl. `?query`) for deep links like `#/codex?m=oracle&p=09`.

### 4.2 Routes (21)

| Path | Page | Path | Page |
|---|---|---|---|
| `/` (default) | Landing | `/conduit` | ConduitModule |
| `/cockpit` | Cockpit (command deck) | `/machina` | MachinaModule |
| `/auth` | Auth (operator/founder login, MFA) | `/stamp` | StampModule |
| `/studio` | Studio (Conclave console) | `/fleet` | FleetModule |
| `/explorer` | Explorer (receipt audit) | `/sentinel` | SentinelModule |
| `/codex` | Codex (operator's guide) | `/verdict` | VerdictModule |
| `/synod` | SynodModule | `/custodian` | CustodianModule |
| `/oracle` | OracleModule | `/herald` | HeraldModule |
| `/genesis` | GenesisModule | `/agora` | AgoraModule |
| `/citadel` | CitadelModule | `/bazar` | The Bazar — Lane 1 marketplace (§5A) |
| | | `/ask` | Ask — Lane 2 trust plane (§5B) |

### 4.3 The Cockpit layout (src/routes/Cockpit.svelte)

TopBar · LEFT RAIL (7 defense-stack ModulePanels + VerdictFeed + RailTelemetry) · CENTER (SovereignChamber, ModuleDock, DeckWidgets, ActiveOperations, SystemDeck) · RIGHT RAIL (7 protocol-stack ModulePanels + EconomyFlow + RailTelemetry) · EventTicker (bottom strip) · overlays: FocusOverlay, CommandPalette, OnboardingTour, help sheet.

### 4.4 Component inventory (30 + 6 popup files)

| Component | Lines | Purpose |
|---|---|---|
| TopBar | 191 | Brand, Q-SYNC badge, gateway latency spark, palette hint, GUIDED TOUR, ? CODEX (`data-tour="codex"`), LANDING, fullscreen, mobile menu. `data-tour="topbar"` |
| BootSequence | ~700 | The 8-movement origin story (§4.9) + MODULES grid (16 chips) + boot log (HARMOS_KERNEL v3.0.0, 16 module lines) |
| GateLock | 565 | The sovereign pattern lock; kernel v3.0.0; sequence redacted |
| LockOverlay | 112 | Observer-mode checkpoint — GateLock rendered translucent over the live deck |
| HarmosAgent | 313 | ASK HARMOS floating dock (`.ha-fab`, `data-tour="agent"`, panel z-400); SSE stream from `/v1/agent/chat`; honest OFFLINE state; "SIXTEEN MODULES · ONE WITNESS" |
| ModuleDock | 157 | 16-item quick-launch strip (`data-tour="dock"`); routes vs focus-only; LIVE/SIM/MOCK status dots |
| ModulePanel | 529 | The atomic rail card: live stats when reachable, chipped mock stats offline, FOCUS button, `data-tour="module-{id}"` |
| ModuleGrid | 101 | Legacy grid (kept; replaced by ModuleDock on deck) |
| SovereignChamber | 498 | Center-stage hero — tri-agent consensus chamber with self-contained scenarios |
| SystemDeck | 490 | Bottom command strip: OPERATOR / LEDGER / MACHINE ECONOMY / CHANNELS cells (`data-tour="deck"`), 4 pulls per 20 s |
| FocusOverlay | 605 | The showpiece modal — expands a rail module to full width, binds real gateway endpoints (read + write), 55+ curated operator actions across the modules, returns actions to the rail card |
| CommandPalette | ~300 | ⌘K/Ctrl+K fuzzy console: modules (FOCUS), pages, actions, real receipt IDs (copy), recents (localStorage, 8 max) |
| OnboardingTour | 154 | 12-step spotlight walkthrough (§4.8); two-pass placement (200 px estimate → rAF re-measure of real card height via `[data-tour-ui]` card); clamps `TOP_CLEAR=64` + live-measured `.observer-bar` reserve; dim z-260, card z-270 |
| QuickActionOrb | 205 | Bottom-center glass orb, opens upward: EVAL (run Conclave pipeline) and friends |
| EventTicker | 144 | Rolling gateway telemetry strip (`data-tour="ticker"`); clip-path wipe + token bloom |
| RailTelemetry | 163 | Rail-bottom aggregate card per stack (DEFENSE / PROTOCOL) — cross-module rollups that exist nowhere else (`data-tour="telemetry"`) |
| ActiveOperations | 166 | In-flight operations table: pending escrows, open channels, orderbook (`data-tour="ops"`) |
| DeckWidgets | 124 | Mounts ThreatRadar + ConsensusOrbital + ReceiptStream (`data-tour="widgets"`) |
| ThreatRadar | 73 | Sentinel threat sweep widget |
| ConsensusOrbital | — | Tri-agent orbital consensus widget |
| ReceiptStream | 99 | Live sealed-receipt stream |
| VerdictFeed | 130 | Latest Synod rulings in the left rail |
| EconomyFlow | — | Credit flow 24 h rail card; echoes the 70/20/10 split |
| RevenueSplitRing | 137 | The 70/20/10 orbital ring (Machina §23 hero + compact echo) |
| DeckDock | — | "RETURN TO DECK" left-edge rail tab on every non-cockpit page |
| AudioToggle | — | Ambient audio on/off |
| DataProvenanceRibbon | — | Per-panel LIVE/SIM provenance ribbon |
| popups/DeckPopup | 157 | Full-screen popup shell (backdrop, centering) for the 4 SystemDeck surfaces |
| popups/OperatorPopup | 167 | Identity, role, plan, sessions, masked API-key vault, permissions, audit log |
| popups/LedgerPopup | 161 | Plan/subscription, credit balance & burn, invoices, staking, 24 h financial summary |
| popups/MachineEconomyPopup | 159 | Passport registry, payment channels, orderbook, trades, SLA |
| popups/ChannelsPopup | 144 | WS channel health, clients, fan-out stats, alerts |
| popups/PopupSection | 72 | Atomic titled block inside a DeckPopup |

### 4.5 Lib layer (src/lib) — every store and function

| File | Exports / role |
|---|---|
| `api.ts` (1081 lines) | **THE ONE FETCH AUTHORITY.** `HarmosApiClient` (bearer-managed: `setToken/hasToken/request/evaluate/getFleetStatus/getUsage/getReceipts/login/getHealth/getApiInfo`; throws on non-2xx and on non-JSON SPA fallback) · `api` singleton · `keyedRows()` · `wsStream()` · `gateway` — 25 module groups (conclave, synod, oracle, citadel, stamp, sentinel, chronicle, conduit, genesis, machina, studio, fleet, operator, ledger, channels, waitlist, auth, billing, ws, escrow, zkml, verdict, custodian, herald, agora), 100+ route wrappers, frozen-name additive-only contract · `AGENT_BASE` |
| `cockpit.svelte.ts` | `ModuleDef`, `MODULES` (14), `CENTER_DEFS` (2), `MODULE_MAP` (16), `CONCLAVE_ID`, `SYSTEM_DECK`, `cockpit` $state, `focusModule()`, `setDeck()`, `toggleAudio()`, `toggleFullscreen()` |
| `live.svelte.ts` (538) | The live layer (§4.6): `link`, `connPhase`, `stream`, `provenance`, `latency`, `feedStats`, `deckClock` $states · `scalar()`, `setProvenance()/getProvenance()`, `onFeedEvent()`, `probeGateway()` (2.5 s budget, VITE_API_URL-aware), `startLive()`, `connectionSummary()`, `sessionUptimeSec()/Label()`, `feedRateLabel()`, `dominantToken()`, `FEED_TOKENS` |
| `moduleStats.svelte.ts` (546) | Phase-6 breaker engine — 17 pulls per 15 s cycle: `liveStats`, `statHistory`, `moduleHealth`, `fleetDefcon`, `sentinelBreaker`, `lastAttestAt`, `fleetAgentCount` · `startModuleStats()`, `statAgeSec()`, `isModuleTripped()`, `historyDepth()`, `primaryTrendLabel()` |
| `tutorial.svelte.ts` (101) | The 12 tour steps (§4.8) + `startTour()` |
| `codex-ref.ts` (1041) | `PanelRef`/`ModuleRef` types + `REFERENCE` — all 16 surfaces, 168 panels, each with `what / see / act / src` and panel numbers mirroring the modules; deep links `#/codex?m=<module>&p=<panel>` |
| `motion.svelte.ts` (556) | The sacred animation toolkit: `reducedMotion()`, `watchReducedMotion()`, `EASINGS` (linear/out/expo/spring/beat), `lerp()`, `tween()`, `countUp()`, `scrambleText()`, `typewriter()`, `sequencer()`, `onFrame()`, `stagger()` |
| `revenue.ts` | `REVENUE_SPLIT` (70/20/10 law), `SPLIT_GROSS_HCR`, `shareAmount()` |
| `feed.ts` | `Token` type (5 tokens), `FeedEvent`, `randomEvent()` |
| `gardenBus.svelte.ts` | `emitSeal(strength)`, `onSeal(fn)` — cross-component seal event bus |
| `gateState.svelte.ts` | `gate` $state (boot/gate phases) |
| `trustGate.ts` | `readTrust()`, `sealTrust()` |
| `mock.ts` | `Stat`, `MOCK_STATS` per module, `STAMP_PHASES` (INITIATION→VALIDATION→EXECUTION→SETTLEMENT) |
| `router.svelte.ts` | `route`, `go()` |

### 4.6 The live layer (ladder of truth)

1. **WEBSOCKET** `/v1/ws/live` — push telemetry the moment it happens (exponential backoff, 30 s ceiling).
2. **REST POLL** `/v1/conclave/telemetry` — belt-and-suspenders alongside WS (VITE_API_URL-aware since Phase 12 — kills the Netlify 404-every-6 s).
3. **MOCK** — `randomEvent()` every 2.2 s, clearly chipped.

`probeGateway()` decides the ladder; `connPhase` ∈ boot → probing → websocket | polling | simulated; every module stat carries a `Provenance` (live/sim/mock) chip via `setProvenance`.

### 4.7 SystemDeck polling

Four cells (operator/ledger/economy/channels) each pull their endpoints per 20 s cycle; full detail in the DeckPopup surfaces.

### 4.8 The onboarding tour (12 steps, Phase 12)

COMMAND BAR (`topbar`) → LEFT RAIL — DEFENSE STACK → SOVEREIGN CHAMBER (`.chamber-root`) → MODULE DOCK — ALL 16 SURFACES → DECK WIDGETS → RIGHT RAIL — PROTOCOL STACK → TELEMETRY + ECONOMY FLOW → ACTIVE OPERATIONS → SYSTEM DECK → THE CODEX — EVERY PANEL, DOCUMENTED → ASK HARMOS — TALK TO THE DECK → LIVE TELEMETRY (ticker).

Tour UI controls carry `[data-tour-ui]` so the observer gatekeeper lets the tutorial complete while everything else still summons the lock. Restart any time: TopBar GUIDED TOUR button, or palette "START TUTORIAL".

### 4.9 The boot story (8 movements, Phase 12 rewrite)

1. **THE UNVERIFIED MACHINE** — Machines Act. Nobody Can Prove It.
2. **SEALED SOVEREIGNS** — Three Minds. One Will. (2-of-3 triumvirate)
3. **POST-QUANTUM SECURE** — Attested. Verified. Immutable. (ML-DSA-87 + "verify it yourself in Citadel")
4. **THE SOVEREIGN DECK** — Sixteen Sovereign Modules. One Organism. (names all 16)
5. **SEALED EVIDENCE** — Every Act Leaves a Seal. (Chronicle, verify forever, free)
6. **THE MACHINE ECONOMY** — Agents Pay. Agents Earn. (Machina, channels, escrow)
7. **TRUST, AS A PRODUCT** — Even Disputes Have a Court. (Verdict free check; Custodian 3-of-4 threshold — *simulated on this deck; in production a licensed partner holds the funds, never us*; Herald; Agora; patent)
8. **THE THRESHOLD** — Walk the Deck. Touch Nothing. (observer covenant: "That verification is not the wall around the product. It is the product.")

Keyboard: →/← navigate, Space/Enter advance, R replay. Skippable.

### 4.10 Design system

Two stylesheets: `src/app.css` (global tokens, type scale, base elements) + `src/styles/sovereign-tier.css` (the sovereign glass tier: `--glass-deep-bg`, `--glass-deep-border`, `--glow-sm/md/lg`, `--glow-c`).

- **Fonts:** Space Grotesk (display/body), JetBrains Mono (`--font-mono`).
- **Sovereign colors:** `--harmos #00E5FF` (cyan) · `--noorix #A855F7` (violet) · `--aegis #F59E0B` (amber) · `--intel` (blue) · `--proof` (emerald) · `--alert #FF4D5E` · `--amber #FFB000`.
- **Backgrounds:** `--bg #070B12`, `--bg-deep #05070C`, `--bg-card #0D1520`, glass gradients + `--glass-blur 14px`.
- **Motion law:** durations 120/180/240/420 ms + 2400 ms ambient; easings out/expo/spring/beat; `prefers-reduced-motion` honored everywhere (`watchReducedMotion`); **no duplicate animations** — one effect lives in exactly one place.
- **Elevation:** `--elev-0..4`.
- **z-index ladder:** focus overlay 60/96 · palette 105/110 · help 115/116 · boot 130/200 · observer covenant bar **250** · tour dim **260** · `.ha-fab` 260 · tour card **270** · `.ha-panel` **400**.
- Type scale: `--fs-micro` 9–11.5 px … `--fs-display-xl` clamp(56px,9vw,120px).

---

## §5 — THE SIXTEEN SURFACES, ONE BY ONE

Panel counts are the Codex-documented panels in `codex-ref.ts` (numbers mirror the numbered sections inside each module page, so docs and UI cannot drift). Endpoint counts are the module's backend router.

### 01 · SYNOD — Tri-Agent Council — `/synod` — 14 panels · 25 endpoints
Harmos (#00E5FF) + Noorix (#A855F7) + Aegis (#F59E0B); 2-of-3 quorum, Aegis holds unconditional veto. Live votes stream from `/ws/synod`. Page: consensus matrix, active deliberations, transcript vault, PQC signature verify, constitutional audit, invariants catalog, violations feed, chamber debate, agent profiles, quorum simulator, escrow holds, telemetry, Merkle root, benchmark scenarios. Backend: `synod_service.py` (2,131 lines). Rate-limited 10/min. Cost: 3 credits/deliberation.

### 02 · ORACLE — Semantic Intel · 4-Tier Risk Router — `/oracle` — 21 panels · 47 endpoints
The epistemic risk engine. Every payload is classified T0 PUBLIC → T1 INTERNAL → T2 SENSITIVE → T3 SOVEREIGN, routed inside a zero-egress sandbox, scored for belief quality (confidence, entropy, divergence, drift). T3 data never leaves silicon — Zero-Cloud Egress Invariant enforced across all tiers. Four routing tiers: local kernel (<15 ms), enclave provenance (<120 ms), deep reasoning w/ operator confirmation (<650 ms), air-gapped unanimous TEE w/ 3-of-3 Synod consensus (<1500 ms). Page: risk route map, tiers catalog, route simulator, zero-egress validator, epistemic manifold, divergence analysis, mirror honesty, deep reasoning, knowledge graph, PageRank view. Backend: `oracle_service.py` (1,819 lines).

### 03 · GENESIS — Agent Studio & Sandboxing — `/genesis` — 11 panels · 26 endpoints
Spawn WASM sandboxes, deploy modules, audit syscalls, meter fuel. Page: sandbox validator, deploy WASM, manifests, bytecode, syscall catalog/audit/override, fuel meter/topup, memory stats, attestation, spawn/active sandboxes. (Legacy mapping: Studio → Genesis.)

### 04 · CITADEL — HW Enclave · PQ Key Vault — `/citadel` — 21 panels · 56 endpoints
Hardware-attested enclaves (SEV-SNP/TDX shapes), PCR registers, post-quantum key vault, PUF challenge-response. Page: attestation quote/verify, PCR registers/event log/replay-verify/extend/reset, key rotation, PQC sign/verify, seal/unseal (+ policies/validate), KEM encapsulate/decapsulate, PUF challenge/verify, entropy, DRBG status/reseed, GF(256), Reed-Solomon, zeroize (+status), audit, health. Green = attestation fresh. Backend: `citadel_service.py` (2,161 lines). Honesty: functional PQC model — the demo path is not hardware-attested.

### 05 · CORE — Kernel · MLTA Engine — focus-only
The Merkle-Ledger Trust Anchor kernel: receipt verification, Merkle proofs, manifest integrity. The trust root — every receipt chains back to CORE. Focus surface: manifest + Merkle status (`/v1/manifest`, `/v1/merkle/status`).

### 06 · SENTINEL — Threat Defense · Isolation — `/sentinel` — 10 panels · 42 endpoints
Watchdogs, circuit breakers, dead-man's switch, quarantine, slashing enforcement. Amber on the rail = a breaker tripped or quarantine active. Focus exposes trip/reset controls. Backend: `sentinel_service.py` (1,743 lines). Breaker state feeds `sentinelBreaker` in moduleStats.

### 07 · VERDICT — Adjudication · Dispute Engine — `/verdict` — 5 panels · 40 endpoints
Dispute intake, evidence pools with provenance hashing, margin-based rulings, appeals, hash-chained verdict ledger. Dry-run a ruling before sealing it. MLTA Layer 4. Backend: `verdict_service.py` (1,043 lines); tables `verdict_disputes/evidence/records/timeline/citations`.

### 08 · CUSTODIAN — Treasury · Escrow Custody — `/custodian` — 9 panels · 43 endpoints
Wallets, escrow holds, settlement batches (25 bps fee), payout schedules, co-sign withdrawal policies. **Honesty anchor: "Custody is SIMULATED — no real keys are held"** — the ledger is hash-chained and final; money movement is not real. In production a licensed partner holds funds — never us. Backend: `custodian_service.py` (1,066 lines); 8 `custody_*` tables.

### 09 · STAMP — Trust & Verification Protocol — `/stamp` — 12 panels · 36 endpoints
Digital twins bound by PUF chips, 3-of-4 threshold escrow (product-wide T3 escrow term), cross-border manifests, FX lock. Mission lifecycle strip: INITIATION → VALIDATION → EXECUTION → SETTLEMENT (`STAMP_PHASES`). Backend: `stamp_service.py` (1,615 lines).

### 10 · CHRONICLE — Merkle Audit Trail — focus-only — 29 endpoints
Append-only Merkle-DAG of every event; 7-channel segregated audit ledger; inclusion proofs, zkML verification (API shape), external anchors. Every receipt in the ticker is sealed here; focus opens the DAG explorer. Backend: `chronicle_service.py` (2,895 lines — the largest service).

### 11 · CONDUIT — P2P Mesh Sync — `/conduit` — 7 panels · 43 endpoints
Noise-encrypted peer mesh: Kademlia DHT, PBFT consensus, CRDT delta sync, ingress sanitizer. Page: topology, peer registry, register peer, Noise sessions, encrypt/decrypt, mesh sync, CRDT state, Kademlia DHT, BFT propose/vote/rounds, sanitizer. Backend: `conduit_service.py` (2,201 lines).

### 12 · REALM — Cockpit Telemetry — focus-only
Fleet posture, DEFCON level, active agents, gateway health, uptime — the situational summary. DEFCON changes propagate to every rail (`fleetDefcon`).

### 13 · MACHINA — Machine Economy — `/machina` — 8 panels · 25 endpoints
Agent identity (passports), payment channels (HTLC), live exchange orderbook, SLA. Page: passport registry/register/update, channels open/transfer/close/dispute, orderbook/depth/liquidity field, submit/cancel. Backend includes `machina.py` + `studio.py` routers. Fees: channel open $0.50, exchange commission 50 bps, passport $10.

### 14 · FLEET — Fleet Containment · DEFCON — `/fleet` — 9 panels · 31 endpoints
Global fleet containment, DEFCON 1–5 sovereign operations, persistent SystemFleetState (DB/cache), per-agent air-gap isolation, TEE node attestation, circuit breakers, blast radius. Powers the WarRoomMap topology + blast-radius views.

### 15 · HERALD — Notification Plane · Broadcast Mesh — `/herald` — 11 panels · 45 endpoints
Every verdict, settlement and order event publishes here and fans out to subscriptions with tracked, retryable delivery. Dispatch web lights a spoke per delivery. **Webhook egress is simulated in Phase 3 — no live HTTP egress; the delivery record is the honest artifact.** Backend: `herald_service.py` (1,016 lines); 5 `herald_*` tables.

### 16 · AGORA — Agent Service Marketplace — `/agora` — 10 panels · 45 endpoints
Sellers publish service listings, buyers place orders, escrow rides CUSTODIAN, disputes escalate to VERDICT, ratings and quotes close the loop. Trust as an API for entire marketplaces. Backend: `agora_service.py` (1,176 lines); 6 `agora_*` tables.

### The two center surfaces

- **CONCLAVE** — 5-Agent Verification Pipeline (`/studio` console, 7 panels · 30 endpoints): submit evaluate requests through the pipeline; issues ML-DSA-87-sealed receipts; batch-verify (LIVE), forensics drawer + escrow history + policy simulate (SPEC-honest), scenario run, benchmark, stress test, telemetry, scenarios matrix-run, health, forensics by receipt. Rate-limited 30/min. Cost: 1 credit/evaluate.
- **COMMAND DECK** — SystemDeck's four cells (OPERATOR | LEDGER | ECONOMY | CHANNELS) + Cockpit's 9 documented panels.

---

## §5A — LANE 1 EXTENSION: THE BAZAR (`/bazar`, shipped 2026-10-19)

The sovereign marketplace floor — the public face of the machine economy. Home: `src/routes/bazar/BazarApp.svelte` (651 lines).

- **Design law:** void `#020406` · Sovereign Gold scale · Silk Physics motion tokens (`--silk-1..4`, `--silk-stagger`, cubic-bezier easings) · component-scoped keyframes only, no new globals · no repeated graphics or animations anywhere.
- **31 unique motifs** across the wall — zero repeated visual patterns.
- **Structure:** `.bz-floor` → `.bz-stage` / `stage-rise` → `.curtain-veil` entry ceremony → nav + GATEWAY LIVE status strip + notice wall.
- **Honesty:** the wall is deliberately BARE — 0 notices pinned. No mock listing is ever presented as real inventory.

**The curtain-veil incident (fixed `27b318d`, live-verified 2026-10-20).** The veil renders as a SIBLING of `.bz-floor`, while `--silk-4` / `--silk-in-out` were defined ON `.bz-floor`. CSS custom properties do not inherit sideways → the `curtain-part-*` animation shorthand was invalid at computed-value time → `animationend` never fired → the veil covered the floor forever for non-reduced-motion visitors (reduced-motion users skip the veil — which masked the bug in early captures). Fix: fallback values inside the shorthand (`var(--silk-4, .9s)`, `var(--silk-in-out, cubic-bezier(.83,0,.17,1))`) plus a 1.8 s JS safety timer that drops the veil regardless.

**Live verification (normal browser profile, 2026-10-20):** curtain present at entry, lifted by +3.5 s · GATEWAY LIVE strip · THE WALL IS BARE · 0 NOTICES PINNED.

---

## §5B — LANE 2: ASK — THE CONSUMER TRUST PLANE (`/ask`, shipped 2026-10-19)

The consumer-facing half of HARMOS: ask anything, get a sealed, verifiable answer. Public by design — no lock, no account (gate bypass, §4.1).

- **Trust strip:** renders the REAL gateway stats contract — `verifications_sealed` · `cache_hit_share` · `appeals_overturned` — never a placeholder (fixed `8bb0090`).
- **API base hostname law (fixed `8bb0090`):** the ask client resolves its API base from the deployment hostname, never a hardcoded dev origin.
- **Files:** `src/routes/ask/AskHome.svelte` + `src/lib/ask.api.ts` (additive-only contract respected).
- **Key Day (the one open blocker):** the query path 502s until three keys land in `.env` (never committed): `SEARCH_API_KEY` · LLM key (Anthropic/OpenAI) · WhatsApp OTP provider → restart `harmos-gateway.service` → one real `/ask` end-to-end. Until then the plane is honestly inert — no canned answers.

---

## §6 — BACKEND ARCHITECTURE (gateway v2.0.0)

**Stack:** FastAPI · Python 3.12 · SQLAlchemy 2 (async, asyncpg) + Alembic · PostgreSQL 16 / Redis 7 (docker-compose) · Pydantic Settings · slowapi rate limiting · Prometheus instrumentator · httpx (agent→Ollama) · Uvicorn.

### 6.1 App factory (`src/harmos/main.py`)

- **Lifespan:** dev mode auto-`create_all` (Alembic in production — baseline migration `0001_identity_baseline`) → identity plane hydration (users/sessions/API keys from DB) → durable seeded admin ensure.
- **Middleware:** CORS (locked allowlist: harmos.ai, www, the Netlify preview origin, localhost:3001) → telemetry (`X-Trace-ID` + `X-Response-Time-Ms` on every response) → slowapi rate limiting (default 100/min, evaluate 30/min, synod 10/min) → Prometheus `/metrics`.
- **System endpoints:** `GET /healthz` (status/version/patent/auth_enforced) · `GET /api`, `GET /api/info` · docs at `/docs`, `/redoc`.
- **Entry:** `uvicorn harmos.main:app --host 0.0.0.0 --port 8002` (reload in dev). Docker HEALTHCHECK hits `/healthz` every 30 s.

### 6.2 The 21 routers (706 endpoints — full index in Appendix A)

| Router | Eps | Purpose |
|---|---|---|
| agent | 2 | ASK HARMOS public uplink: `GET /agent/health`, `POST /agent/chat` (SSE) |
| agora | 45 | Marketplace: listings, orders, escrow ride-along, ratings, quotes |
| auth | 25 | Register, login, refresh, logout(-all), MFA (setup/verify/disable/recovery), API keys (create/list/delete/rotate), agent attest, change/reset password, me, sessions, permissions, audit-log, elevate, operator-login, founder-login |
| billing | 41 | Usage, plans, metering, upgrade/subscribe/cancel, invoices (+export/pay), credits (packs/topup/balance/simulate), FX quotes, crypto settlement + tx verify, Stripe webhook, payment methods, sovereign pool, staking (deposit/rewards/claim), epoch close, distributions, state channels (open/list/voucher/close/dispute), financial summary, enterprise contracts, SLA claims/audit |
| chronicle | 29 | 7-channel ledger, events, zkML verify (+accelerated proof), Merkle-DAG, inclusion proofs, anchors |
| citadel | 56 | Enclave, PCR lifecycle, PQC sign/verify/KEM, seal/unseal, PUF, entropy/DRBG, GF(256)/Reed-Solomon, zeroize, audit, health |
| conclave | 30 | evaluate, receipts (list/get/verify/batch-verify/merkle-proof/export/agent summary), escrow (pending/resolve/delegate/cosign/history), policies (list/create/simulate), manifest, merkle status, scenario run, benchmark, stress-test, telemetry, metrics, scenarios, matrix-run, health, forensics |
| conduit | 43 | Topology, peers, Noise sessions, mesh/CRDT sync, Kademlia, BFT, sanitizer |
| custodian | 43 | Wallets, holds, settlements, payouts, ledger, policies (+history), withdrawals |
| fleet | 31 | DEFCON posture, containment, air-gap isolation, TEE attestation, blast radius |
| genesis | 26 | WASM sandboxes, manifests, syscalls, fuel, memory, attestation |
| herald | 45 | Broadcasts, subscriptions, deliveries (tracked/retryable), webhooks (simulated egress), templates |
| machina | 25 | Passports, payment channels (HTLC), orderbook, SLA |
| oracle | 47 | Risk tiers, route, epistemic scan, drift, divergence, knowledge graph, RAG |
| sentinel | 42 | Watchdogs, breakers, dead-man's switch, quarantine, slashing |
| stamp | 36 | Digital twins/PUF, threshold escrow, cross-border manifests, FX lock |
| studio | 19 | Studio/agent guardrails + builder surfaces |
| synod | 25 | Deliberations, votes, transcripts, quorum, invariants, constitutional audit |
| verdict | 40 | Disputes, evidence, rulings (dry-run + seal), appeals, citations, timeline |
| waitlist | 29 | Early-access enqueue, NIST-PQC ticket seals, referral boosts, enterprise pre-screening, cohort invitations, anti-Sybil proof-of-work |
| websocket | 27 | 5 WS channels + channel-health REST: `/ws/live` `/ws/conclave` `/ws/synod` `/ws/sentinel` `/ws/machina` |

### 6.3 Services layer (src/harmos/services)

`conclave_service` (2,009) · `chronicle_service` (2,895) · `conduit_service` (2,201) · `citadel_service` (2,161) · `synod_service` (2,131) · `oracle_service` (1,819) · `sentinel_service` (1,743) · `stamp_service` (1,615) · `agora_service` (1,176) · `custodian_service` (1,066) · `verdict_service` (1,043) · `herald_service` (1,016) · `identity_service` (563 — Phase 4 Track A; state never silently lost) · `fee_engine` (1,009 — sovereign economic & revenue distribution: 70/20/10, slashing 10%→Harmos, 50 bps exchange commission, fixed fees). Plus `core/llm.py` (multi-provider sovereign LLM orchestration — Anthropic/OpenAI shapes; the public agent never touches cloud), `core/security.py` (JWT HS256, MFA TOTP, API keys `hrm_` prefix, password hashing), `lib/merkle.py` (Merkle tree + PQC signer), `lib/receipt.py` (execution receipt + code manifest). Plumbing: `database.py` (sync/async engine + session factories, `Base`), `deps.py` (shared FastAPI dependencies — DB sessions, bearer/current-operator resolution), `middleware/__init__.py` (the slowapi `limiter` instance).

### 6.4 Data layer — 40 tables (Appendix B)

`models/core.py` (7: receipts, escrow_actions, policy_invariants, waitlist, 3 mock ERP) · `models/economy.py` (23: 5 verdict · 8 custody · 5 herald · 5 agora) · `models/identity.py` (5: users, sessions, api_keys, audit_events, login_attempts) · `models/sovereign.py` (3: synod_transcripts, chronicle_audit_events, system_fleet_state) · `models/studio.py` (1).

### 6.5 Config (src/harmos/config.py, env-driven via .env)

ENV/DEBUG/LOG_LEVEL · HOST/PORT(8002)/WORKERS · DATABASE_URL(+SYNC, pool 20+10) · SQLite dev fallback · REDIS_URL/prefix · SECRET_KEY/JWT(HS256, 60 min access, 30 d refresh)/API_KEY_PREFIX `hrm_` · rate limits (100/30/10 per min) · LLM provider keys (empty = sovereign local path) · SIGNER_SEED · fee engine constants (§1) · PLANS (free 50 cr · team 2,500 cr $499 · business 15,000 cr $2,499 · enterprise/sovereign custom) · CREDIT_COSTS (evaluate 1, deliberate 3, twin 10, escrow 25, manifest 50, anchor 100, passport 20, channel 15, certify 30) · CORS allowlist · `ALLOW_PLAN_SELF_SELECT=false` (Track D: public registration lands on free; upgrades are an admin/billing action).

### 6.6 ASK HARMOS — the sovereign agent (api/v1/agent.py)

Public visitor-facing uplink; **no cloud LLM is ever contacted** — sovereignty is true on the wire:

- `POST /v1/agent/chat` — SSE stream of `{"delta": …}` chunks from the LOCAL model via Ollama (`HARMOS_AGENT_OLLAMA` default `http://127.0.0.1:11434`), model `HARMOS_AGENT_MODEL` (default `harmos:latest`).
- **RAG:** doc index at `/var/lib/harmos/agent-index.json` built by `scripts/agent_ingest.py` (chunks 700 chars / 120 overlap, embeds with `bge-m3:latest`, top-5 chunks per question).
- **Persona:** operator-editable `/var/lib/harmos/harmos-system-prompt.txt` (inline fallback in code). Contains the HONESTY LAWS verbatim (never invent; never present SIM/MOCK/SPEC as live; split contract not on-chain; PQC designed family, zkML API shape; no revenue projections; no credentials or lock sequences).
- **Prompt sizing:** composed prompt capped at 22,000 chars (~6.3k tokens) to fit the 8,192-token window with history + 640-token reply headroom — an oversized prompt makes Ollama answer HTTP 400 and the visitor sees an empty stream, so context shrinks first, persona tail-trims only as a logged last resort.
- **Abuse control:** per-IP sliding-window rate limit (10 req / 60 s), history capped at 8 turns / 6,000 chars, message cap 1,200 chars.
- **Honesty contract:** model or index unavailable → health reports degraded/offline, chat answers 503, frontend shows OFFLINE — never fakes a reply.

### 6.7 Tests

Live-smoke suites per module: `tests/test_{chronicle,citadel,conclave,conduit,oracle,sentinel,stamp,synod}_live.py` + root-level `test_phase3_live.py`, `test_phase4a_live.py`, `test_chronicle_live.py`, `test_conclave_live.py`, `test_synod_live.py`.

---

## §7 — DEPLOYMENT & OPERATIONS

| Layer | How it runs |
|---|---|
| Frontend → world | Push to `main` → Netlify auto-build (`npm run build` = `svelte-check && tsc --noEmit && vite build`) → harmos.ai live in ~1 min |
| Frontend dev | `npm run dev` (Vite :3001, proxies `/v1` `/healthz` `/api` → 127.0.0.1:8002) · `npm run preview` (:3001 strict) · `npm run check` (types only) |
| Gateway | systemd unit on the operator machine; uvicorn `harmos.main:app` on :8002; **restarts are systemd-only** |
| Public API | cloudflared tunnel `api.harmos.ai` → 127.0.0.1:8002 (`cloudflared-harmos.service`) |
| Models | Ollama :11434 — `harmos:latest` (chat), `bge-m3:latest` (embed). **Ollama restarts require explicit operator approval; its existing structure is never modified.** |
| Agent data | `/var/lib/harmos/agent-index.json` (rebuild: `python3 scripts/agent_ingest.py <docs dir>`) · `/var/lib/harmos/harmos-system-prompt.txt` (edit persona without a code push; re-ingest + gateway restart to apply) |
| Data | docker-compose: postgres:16-alpine, redis:7-alpine, backend (Dockerfile: python:3.12-slim, non-root `harmos` user, EXPOSE 8002, curl healthcheck) |
| Frontend env | `VITE_API_URL` — when set, all REST/WS/probe traffic goes there directly (production points at `https://api.harmos.ai`); unset = same-origin (Vite proxy in dev) |
| Backend env | `.env` per `config.py` (§6.5); secrets stay on the machine, never in the repo |
| Git tip (2026-10-20) | frontend `main` @ `b9709a3` (stray-upload cleanup) → `27b318d` (curtain fix) → `8bb0090` (bazar redesign + ask fixes) |
| Live bundle | `assets/index-GsJKfdgd.js` + `assets/index-DiORs9bf.css` — deployed hash matches the operator's local build |

**Operational laws (standing, non-negotiable):** never kill or touch ports 5173 (Noorix), 8080, 8090, 8188; never touch the `noorix.harmos.ai` tunnel/service/config; kill only HARMOS processes; save/backup everything before any deletion; pushes only on the operator's word, only to `waliahmad-blip/Harmos_Deck` (frontend `main`, backend `master`); `api.ts` wrapper names are a frozen, additive-only contract.

## §8 — HOW CHANGES SHIP (the phase protocol)

1. Work happens in a sandboxed copy of the repo; checks run there (`svelte-check`, `tsc`, `vite build`) until 0 errors / 0 warnings.
2. The changed files are packaged (`tar -cJf`) with a recorded byte size + sha256, base64-encoded, split into ~4 KB chunks.
3. Each chunk is delivered as a one-line `printf '%s' '…' > /tmp/pXX.NN && wc -c < /tmp/pXX.NN` command — pasted by the operator, one block at a time, each printing its exact size. (Long single pastes lose characters in some terminals; 4 KB blocks with per-block size checks and per-block MD5 fingerprints make every block individually verifiable and re-pastable.)
4. Assemble (`cat`), decode (`base64 -d`), verify sha256, extract from the repo root (`tar -xJf`), `npm run build` — 0 errors before anything goes further.
5. The operator commits + pushes **only when he says**. Netlify does the rest.

## §9 — WHAT IS DELIBERATELY NOT HERE

- The GateLock glyph sequence — redacted. It appears in no document, no README, no UI.
- The seeded admin/founder credentials — redacted, same rule.
- `.env` values, `SECRET_KEY`, `SIGNER_SEED` — structure documented, values stay on the machine.
- Revenue projections — the honesty laws forbid quoting them; the split is a ratio of actual revenue, never amounts.

## §10 — ROADMAP & OPEN LEDGER (2026-10-20)

### Key Day — the only blocker between Lane 2 and real answers
Three keys, `.env`-only, never committed: `SEARCH_API_KEY` · LLM key (Anthropic/OpenAI) · WhatsApp OTP provider → restart `harmos-gateway.service` → one real `/ask` end-to-end.

### Security debt
- Old public repo `faizancodesdev/harmos-backend` contains a committed `.env` → rotate those keys, take the repo private / purge its history.
- Deferred advisories: Lane-1 write throttles · slowapi defaults-or-remove · Netlify CSP report-only.

### Next phases
- Phases 26 / 27 / 28.
- Proxy E2E with a real `hmk_` key · IPv6 / DNS hardening · parked `wss://ws/live` · M2 money · zkML.

### Housekeeping
- Delete local backups when satisfied: `AskHome.svelte.bak_trustfix` · `ask.api.ts.bak_trustfix` · `BazarApp.svelte.bak_curtain`.

### Parked (unapproved, carried from 2026-10-12)
LEARN→ deep links on remaining modules · Conclave→Explorer forensics deep link · ingest more docs into the agent index · `num_ctx` bump for the agent model · keep-alive cron · delete the 2 stray jpgs in project root (unconfirmed) · `agent.py.bak` kept until agent UI proven stable.

---

## §11 — CROSS-VERIFICATION CERTIFICATE

This document was generated from the live code on 2026-10-12 and machine cross-verified:

- **Frontend:** 62 source files (28,008 lines): 19 route pages, 30 components + 6 popup files, 14 lib modules — every file named above. `svelte-check` 0 errors / 0 warnings, `tsc --noEmit` clean, `vite build` green at v3.0.0.
- **Module canon:** 16 Codex surfaces / 168 documented panels; 16 dock items (13 routes + 3 focus-only); MODULES 14 + 2 center; verified against `cockpit.svelte.ts`, `ModuleDock.svelte`, `codex-ref.ts`, `App.svelte`.
- **Tour:** 12 steps vs 12 `data-tour` anchors — all present in DOM.
- **Backend:** 21 routers / **706 endpoints** parsed from decorators (Appendix A is the complete machine-generated index); 39 DB tables (Appendix B); 14 services + fee engine + 2 core libs; config keys enumerated from `config.py`.
- **Builds:** frontend v3.0.0 build pipeline green end-to-end on the operator machine (phase-12 package sha256 `e0d55254…` verified before apply).
- **Addendum 2026-10-20:** Bazar redesign + Ask lane shipped (`8bb0090`); curtain-veil root-caused and fixed (`27b318d`); stray web-upload removed (`b9709a3`); `svelte-check` 0 errors / 0 warnings and `vite build` green at `b9709a3`; deployed bundle hash-matched to the operator's local build; Bazar live-verified in a normal browser profile; `docs/` tree secrets-scanned clean (no key patterns).

*If this blueprint and the code ever disagree, the code is right — fix the doc.*

---

## §12 — CHANGELOG 2026-10-12 → 2026-10-20 · COUNTS · DOCUMENT LAW

### Shipped this window
- **Lane 1 — The Bazar** (`8bb0090`): full redesign, 31 unique motifs (§5A).
- **Lane 2 — Ask trust plane** (`8bb0090`): trust strip on the real gateway stats contract; api-base hostname law (§5B).
- **Curtain-veil fix** (`27b318d`): sibling-scope CSS-variable failure → fallback tokens + 1.8 s safety timer (§5A).
- **Repo hygiene** (`b9709a3`): stray root `BazarApp.svelte` web-upload removed; local and `origin/main` in lockstep.
- **Docs tree assembled:** `docs/{blueprint,phases,audits,design}` — secrets scan clean.
- **README.md + PROJECT_STATUS.md rewritten** for the two-lane reality.

### Counts (machine-verified)
| What | Count |
|---|---|
| Frontend source (pre-Bazar, 2026-10-12) | 62 files · 28,008 lines |
| Routes | 21 (19 deck + `/bazar` + `/ask`) |
| Module canon | 16 surfaces · 168 codex panels |
| Backend | 21 routers · 706 endpoints (Appendix A) · 39 tables (Appendix B) |
| Build gate | `svelte-check` 0 errors / 0 warnings · `vite build` green @ `b9709a3` |

### Document law (from this edition forward)
**This file is the ONLY blueprint.** Every earlier blueprint document is superseded and deleted:
the old `Harmos AI/PROJECT-BLUEPRINT.md` · `harmos-blueprint-economics.md` ·
`dev-agent-mcp/HARMOS_SOVEREIGN_MASTER_BLUEPRINT.md` · the Downloads copies · the `docs/blueprint/` duplicates.

Kept (they are not blueprints): phase logs 10–14 · the two deep audits · the Phase-24 Bazar design menu ·
the Lane-1/Lane-2 roadmaps · PHASE-0-DECISIONS · the user guide · and the operator's own files
(`APPLY-INSTRUCTIONS.md`, `DEEP-AUDIT.md`, `harmos-system-prompt.txt`) — untouched, append-only.

---

## APPENDIX A — COMPLETE ENDPOINT INDEX (706)

All paths are relative to the gateway (`:8002`), under the `/v1` prefix mounted in `router.py`, plus system routes `/healthz`, `/api`, `/api/info`, `/metrics`, `/docs`, `/redoc`. WebSocket paths are marked `WS`.

### agent — 2 endpoints

- GET       /v1/agent/health
- POST      /v1/agent/chat

### agora — 45 endpoints

- POST      /v1/listings
- GET       /v1/listings
- GET       /v1/listings/search
- GET       /v1/listings/featured
- GET       /v1/listings/{listing_id}
- PATCH     /v1/listings/{listing_id}
- DELETE    /v1/listings/{listing_id}
- POST      /v1/listings/{listing_id}/view
- POST      /v1/listings/{listing_id}/duplicate
- GET       /v1/listings/{listing_id}/history
- POST      /v1/listings/{listing_id}/quote
- GET       /v1/listings/{listing_id}/ratings
- GET       /v1/listings/{listing_id}/ratings/distribution
- GET       /v1/quotes
- GET       /v1/quotes/expiring
- GET       /v1/quotes/{quote_id}
- POST      /v1/orders
- GET       /v1/orders
- GET       /v1/orders/search
- GET       /v1/orders/export
- GET       /v1/orders/{order_id}
- GET       /v1/orders/{order_id}/timeline
- POST      /v1/orders/{order_id}/accept
- POST      /v1/orders/{order_id}/complete
- POST      /v1/orders/{order_id}/cancel
- POST      /v1/orders/{order_id}/dispute
- GET       /v1/orders/{order_id}/summary
- POST      /v1/orders/{order_id}/rate
- GET       /v1/orders/{order_id}/rating
- GET       /v1/ratings/{rating_id}
- POST      /v1/ratings/{rating_id}/respond
- GET       /v1/agents/{name}
- GET       /v1/buyers/{name}
- GET       /v1/leaderboard
- GET       /v1/leaderboard/buyers
- GET       /v1/categories
- GET       /v1/disputes
- GET       /v1/book
- GET       /v1/funnel
- GET       /v1/activity
- GET       /v1/overview
- GET       /v1/stats/summary
- GET       /v1/stats/gmv
- GET       /v1/stats/fees
- GET       /v1/stats/quotes

### auth — 25 endpoints

- POST      /v1/auth/register
- POST      /v1/auth/login
- POST      /v1/auth/refresh
- POST      /v1/auth/logout
- POST      /v1/auth/logout-all
- POST      /v1/auth/mfa/setup
- POST      /v1/auth/mfa/verify
- POST      /v1/auth/mfa/disable
- POST      /v1/auth/mfa/recovery
- POST      /v1/auth/api-keys
- GET       /v1/auth/api-keys
- DELETE    /v1/auth/api-keys/{key_id}
- POST      /v1/auth/api-keys/{key_id}/rotate
- POST      /v1/auth/agent/attest
- POST      /v1/auth/change-password
- POST      /v1/auth/password-reset/request
- POST      /v1/auth/password-reset/confirm
- GET       /v1/auth/me
- GET       /v1/auth/sessions
- DELETE    /v1/auth/sessions/{session_id}
- GET       /v1/auth/permissions
- GET       /v1/auth/audit-log
- POST      /v1/auth/elevate
- POST      /v1/auth/operator-login
- POST      /v1/auth/founder-login

### billing — 41 endpoints

- GET       /v1/billing/usage
- GET       /v1/billing/plans
- GET       /v1/billing/metering/history
- GET       /v1/billing/metering/breakdown
- POST      /v1/billing/upgrade
- POST      /v1/billing/subscribe
- GET       /v1/billing/subscription
- POST      /v1/billing/cancel
- GET       /v1/billing/invoices
- GET       /v1/billing/invoices/export
- GET       /v1/billing/invoices/{invoice_id}
- POST      /v1/billing/invoices/{invoice_id}/pay
- GET       /v1/billing/credits/packs
- POST      /v1/billing/credits/topup
- GET       /v1/billing/credits/balance
- POST      /v1/billing/credits/simulate
- GET       /v1/billing/currencies/quotes
- POST      /v1/billing/currencies/quote
- POST      /v1/billing/settlement/crypto
- POST      /v1/billing/settlement/verify-tx
- POST      /v1/billing/webhook/stripe
- GET       /v1/billing/payment-methods
- POST      /v1/billing/payment-methods
- DELETE    /v1/billing/payment-methods/{pm_id}
- GET       /v1/billing/sovereign-pool
- POST      /v1/billing/staking/deposit
- GET       /v1/billing/staking/rewards
- POST      /v1/billing/staking/claim
- POST      /v1/billing/sovereign-pool/epoch/close
- GET       /v1/billing/sovereign-pool/distributions
- POST      /v1/billing/channels/open
- GET       /v1/billing/channels
- GET       /v1/billing/channels/{channel_id}
- POST      /v1/billing/channels/{channel_id}/voucher
- POST      /v1/billing/channels/{channel_id}/close
- POST      /v1/billing/channels/{channel_id}/dispute
- GET       /v1/billing/financial-summary
- POST      /v1/billing/contracts/enterprise
- GET       /v1/billing/contracts/enterprise
- POST      /v1/billing/contracts/sla-claim
- GET       /v1/billing/contracts/sla-audit

### chronicle — 29 endpoints

- GET       /v1/chronicle/channels
- GET       /v1/chronicle/channels/{channel}
- POST      /v1/chronicle/events
- GET       /v1/chronicle/channels/{channel}/integrity
- GET       /v1/chronicle/channels/{channel}/export
- POST      /v1/chronicle/channels/{channel}/search
- POST      /v1/chronicle/zkml/verify
- GET       /v1/chronicle/merkle-dag
- POST      /v1/chronicle/inclusion-proof
- GET       /v1/chronicle/dag/nodes/{node_id}
- POST      /v1/chronicle/dag/lca
- GET       /v1/chronicle/dag/topological-order
- POST      /v1/chronicle/exclusion-proof
- POST      /v1/chronicle/consistency-proof
- POST      /v1/chronicle/anchors/generate
- POST      /v1/chronicle/epochs/seal
- GET       /v1/chronicle/epochs
- GET       /v1/chronicle/epochs/{epoch_index}
- GET       /v1/chronicle/anchors
- POST      /v1/chronicle/anchors/verify
- POST      /v1/zkml/accelerated-proof
- GET       /v1/chronicle/zkml/models
- POST      /v1/chronicle/zkml/models/register
- GET       /v1/chronicle/telemetry
- GET       /v1/chronicle/metrics
- GET       /v1/chronicle/health
- GET       /v1/chronicle/zkml/models/{model_id}
- POST      /v1/chronicle/zkml/simulate
- GET       /v1/chronicle/anchors/status

### citadel — 56 endpoints

- GET       /v1/citadel/attestation
- POST      /v1/citadel/attestation/verify
- GET       /v1/citadel/pcr-registers
- POST      /v1/citadel/extend-pcr
- GET       /v1/citadel/attestation/policy
- GET       /v1/citadel/pcr/{pcr_index}
- GET       /v1/citadel/pcr/event-log
- POST      /v1/citadel/pcr/verify-replay
- POST      /v1/citadel/pcr/reset
- POST      /v1/citadel/rotate-keys
- POST      /v1/citadel/pqc/sign
- POST      /v1/citadel/pqc/verify
- POST      /v1/citadel/pqc/kem/encapsulate
- POST      /v1/citadel/pqc/kem/decapsulate
- POST      /v1/citadel/seal
- POST      /v1/citadel/unseal
- POST      /v1/citadel/sealed/validate
- GET       /v1/citadel/sealed/policies
- GET       /v1/citadel/puf/challenge
- POST      /v1/citadel/puf/verify
- GET       /v1/citadel/puf/fingerprint
- POST      /v1/citadel/puf/fuzzy-decode
- GET       /v1/citadel/puf/calibration
- GET       /v1/citadel/entropy/health
- POST      /v1/citadel/entropy/drbg/reseed
- GET       /v1/citadel/entropy/drbg/status
- GET       /v1/citadel/entropy
- GET       /v1/citadel/health
- POST      /v1/citadel/zeroize/trip
- GET       /v1/citadel/zeroize/status
- GET       /v1/citadel/metrics
- GET       /v1/citadel/diagnostics
- GET       /v1/citadel/codec/gf256
- POST      /v1/citadel/codec/reed-solomon/encode
- POST      /v1/citadel/codec/reed-solomon/decode
- POST      /v1/citadel/pcr/snapshot
- GET       /v1/citadel/pcr/composite
- GET       /v1/citadel/audit-trail
- POST      /v1/citadel/audit-trail/export
- GET       /v1/citadel/subsystems
- GET       /v1/citadel/audit
- GET       /v1/citadel/drbg/status
- POST      /v1/citadel/drbg/reseed
- GET       /v1/citadel/gf256
- POST      /v1/citadel/kem/encapsulate
- POST      /v1/citadel/kem/decapsulate
- GET       /v1/citadel/pcr/events
- POST      /v1/citadel/pcr/replay-verify
- POST      /v1/citadel/reset-pcr
- GET       /v1/citadel/seal/policies
- POST      /v1/citadel/seal/validate
- POST      /v1/citadel/sign
- POST      /v1/citadel/verify
- POST      /v1/citadel/zeroize
- GET       /v1/citadel/zeroize/status
- POST      /v1/citadel/reed-solomon

### conclave — 30 endpoints

- POST      /v1/conclave/evaluate
- GET       /v1/receipts
- GET       /v1/receipts/{receipt_id}
- POST      /v1/receipts/verify
- POST      /v1/receipts/batch-verify
- GET       /v1/receipts/{receipt_id}/merkle-proof
- GET       /v1/receipts/{receipt_id}/export
- GET       /v1/receipts/agent/{agent_id}/summary
- GET       /v1/escrow/pending
- POST      /v1/escrow/{escrow_id}/resolve
- POST      /v1/escrow/{escrow_id}/delegate
- POST      /v1/escrow/{escrow_id}/cosign
- GET       /v1/escrow/history
- GET       /v1/policies
- POST      /v1/policies
- POST      /v1/policies/simulate
- GET       /v1/manifest
- GET       /v1/merkle/status
- POST      /v1/conclave/scenario/run
- POST      /v1/conclave/benchmark
- POST      /v1/conclave/stress-test
- GET       /v1/conclave/telemetry
- GET       /v1/conclave/metrics
- GET       /v1/conclave/scenarios
- POST      /v1/conclave/scenarios/matrix-run
- GET       /v1/conclave/health
- GET       /v1/conclave/forensics/{receipt_id}
- GET       /v1/conclave/escrow/pending
- GET       /v1/conclave/escrow/history
- POST      /v1/conclave/policies/simulate

### conduit — 43 endpoints

- GET       /v1/conduit/topology
- GET       /v1/conduit/peers
- POST      /v1/conduit/register-peer
- DELETE    /v1/conduit/peers/{node_id}
- POST      /v1/conduit/sessions/initiate
- POST      /v1/conduit/sessions/accept
- POST      /v1/conduit/sessions/encrypt
- POST      /v1/conduit/sessions/decrypt
- GET       /v1/conduit/sessions
- DELETE    /v1/conduit/sessions/{session_id}
- POST      /v1/conduit/mesh-sync
- POST      /v1/conduit/crdt-sync
- GET       /v1/conduit/crdt/state
- POST      /v1/conduit/crdt/counter
- POST      /v1/conduit/crdt/register
- GET       /v1/conduit/crdt/digest
- POST      /v1/conduit/kademlia/find-node
- POST      /v1/conduit/kademlia/store
- GET       /v1/conduit/kademlia/buckets
- GET       /v1/conduit/kademlia/record/{key}
- DELETE    /v1/conduit/kademlia/record/{key}
- POST      /v1/conduit/kademlia/ping
- POST      /v1/conduit/bft/propose
- POST      /v1/conduit/bft/vote
- GET       /v1/conduit/bft/records
- GET       /v1/conduit/bft/records/{proposal_id}
- POST      /v1/conduit/bft/view-change
- GET       /v1/conduit/bft/validators
- POST      /v1/conduit/sanitize
- GET       /v1/conduit/sanitizer/stats
- POST      /v1/conduit/sanitizer/deep-inspect
- GET       /v1/conduit/metrics
- GET       /v1/conduit/health
- POST      /v1/conduit/sync
- POST      /v1/conduit/crdt/pn-counter
- POST      /v1/conduit/crdt/lww-register
- POST      /v1/conduit/encrypt
- POST      /v1/conduit/decrypt
- POST      /v1/conduit/kademlia/lookup
- POST      /v1/conduit/kademlia/delete
- POST      /v1/conduit/noise/initiate
- POST      /v1/conduit/noise/accept
- POST      /v1/conduit/sanitizer/inspect

### custodian — 43 endpoints

- POST      /v1/wallets
- GET       /v1/wallets
- GET       /v1/wallets/{wallet_id}
- PATCH     /v1/wallets/{wallet_id}
- POST      /v1/wallets/{wallet_id}/freeze
- POST      /v1/wallets/{wallet_id}/unfreeze
- POST      /v1/wallets/{wallet_id}/close
- POST      /v1/wallets/{wallet_id}/fund
- GET       /v1/wallets/{wallet_id}/statement
- GET       /v1/wallets/{wallet_id}/audit
- POST      /v1/holds
- GET       /v1/holds
- GET       /v1/holds/expiring
- GET       /v1/holds/{hold_id}
- POST      /v1/holds/{hold_id}/extend
- POST      /v1/holds/{hold_id}/partial-release
- POST      /v1/holds/{hold_id}/release
- POST      /v1/settlements
- GET       /v1/settlements
- GET       /v1/settlements/{batch_id}
- POST      /v1/settlements/quote
- POST      /v1/settlements/batch-execute
- POST      /v1/settlements/{batch_id}/execute
- POST      /v1/settlements/{batch_id}/cancel
- GET       /v1/ledger
- GET       /v1/ledger/export
- GET       /v1/ledger/{entry_id}
- POST      /v1/payouts
- GET       /v1/payouts
- GET       /v1/payouts/{payout_id}
- POST      /v1/payouts/{payout_id}/cancel
- POST      /v1/payouts/process-due
- PUT       /v1/policies/withdrawal
- GET       /v1/policies/withdrawal/{wallet_id}
- GET       /v1/policies/history
- POST      /v1/withdrawals
- GET       /v1/withdrawals
- GET       /v1/withdrawals/pending
- POST      /v1/withdrawals/{withdrawal_id}/approve
- POST      /v1/withdrawals/{withdrawal_id}/cancel
- GET       /v1/stats/summary
- GET       /v1/stats/flows
- GET       /v1/stats/fees

### fleet — 31 endpoints

- POST      /v1/fleet/containment
- POST      /v1/fleet/quarantine
- GET       /v1/fleet/status
- POST      /v1/fleet/defcon/{level}
- POST      /v1/fleet/agents/{agent_id}/quarantine
- POST      /v1/fleet/agents/{agent_id}/release
- GET       /v1/fleet/agents/quarantined
- GET       /v1/fleet/agents/{agent_id}/quarantine-status
- GET       /v1/fleet/nodes
- POST      /v1/fleet/nodes/register
- GET       /v1/fleet/nodes/{node_id}/attestation
- POST      /v1/fleet/nodes/{node_id}/drain
- POST      /v1/fleet/nodes/{node_id}/heartbeat
- GET       /v1/fleet/circuit-breakers
- POST      /v1/fleet/circuit-breakers/{breaker_id}/trip
- POST      /v1/fleet/circuit-breakers/{breaker_id}/reset
- GET       /v1/fleet/blast-radius
- POST      /v1/fleet/snapshots
- GET       /v1/fleet/snapshots
- GET       /v1/fleet/snapshots/{snapshot_id}
- POST      /v1/fleet/rollback
- GET       /v1/fleet/invariants/rules
- POST      /v1/fleet/invariants/rules
- POST      /v1/fleet/invariants/evaluate
- DELETE    /v1/fleet/invariants/rules/{rule_id}
- GET       /v1/fleet/mesh/topology
- POST      /v1/fleet/mesh/rebalance
- GET       /v1/fleet/audit-trail
- POST      /v1/fleet/canary/probe
- GET       /v1/fleet/canary/metrics
- POST      /v1/fleet/emergency/killswitch

### genesis — 26 endpoints

- POST      /v1/genesis/validate-sandbox
- POST      /v1/genesis/wasm/deploy
- GET       /v1/genesis/wasm/manifest/{module_id}
- GET       /v1/genesis/wasm/manifests
- GET       /v1/genesis/wasm/bytecode/{module_id}
- GET       /v1/genesis/syscalls/catalog
- POST      /v1/genesis/syscalls/audit
- POST      /v1/genesis/syscalls/override
- POST      /v1/genesis/fuel/meter
- POST      /v1/genesis/fuel/topup
- GET       /v1/genesis/memory/stats
- POST      /v1/genesis/attest
- POST      /v1/genesis/sandboxes/spawn
- GET       /v1/genesis/sandboxes
- GET       /v1/genesis/sandboxes/{sandbox_id}
- DELETE    /v1/genesis/sandboxes/{sandbox_id}
- POST      /v1/genesis/compiler/policy
- POST      /v1/genesis/compiler/verify-invariants
- GET       /v1/genesis/compiler/templates
- POST      /v1/genesis/enclave/verify-quote
- GET       /v1/genesis/enclave/measurements
- GET       /v1/genesis/audit/events
- POST      /v1/genesis/benchmark/run
- GET       /v1/genesis/stats/overview
- GET       /v1/genesis/benchmark
- GET       /v1/genesis/engine/stats

### herald — 45 endpoints

- POST      /v1/broadcasts
- GET       /v1/broadcasts
- GET       /v1/broadcasts/search
- POST      /v1/broadcasts/schedule
- POST      /v1/broadcasts/run-scheduled
- GET       /v1/broadcasts/{broadcast_id}
- GET       /v1/broadcasts/{broadcast_id}/report
- POST      /v1/broadcasts/{broadcast_id}/cancel
- POST      /v1/broadcasts/{broadcast_id}/republish
- POST      /v1/subscriptions
- GET       /v1/subscriptions
- GET       /v1/subscriptions/{sub_id}
- PATCH     /v1/subscriptions/{sub_id}
- POST      /v1/subscriptions/{sub_id}/pause
- POST      /v1/subscriptions/{sub_id}/resume
- DELETE    /v1/subscriptions/{sub_id}
- GET       /v1/subscriptions/{sub_id}/deliveries
- GET       /v1/subscriptions/{sub_id}/health
- POST      /v1/webhooks
- GET       /v1/webhooks
- POST      /v1/webhooks/test
- POST      /v1/webhooks/{webhook_id}/test
- POST      /v1/webhooks/{webhook_id}/rotate-secret
- DELETE    /v1/webhooks/{webhook_id}
- GET       /v1/deliveries
- GET       /v1/deliveries/dead-letter
- POST      /v1/deliveries/batch-retry
- POST      /v1/deliveries/purge-dead
- GET       /v1/deliveries/{delivery_id}
- POST      /v1/deliveries/{delivery_id}/retry
- POST      /v1/templates
- GET       /v1/templates
- POST      /v1/templates/preview
- POST      /v1/templates/{template_id}/publish
- DELETE    /v1/templates/{template_id}
- GET       /v1/digest
- GET       /v1/digest/{channel}
- GET       /v1/critical
- GET       /v1/channels
- GET       /v1/stats/summary
- GET       /v1/stats/channels
- GET       /v1/stats/latency
- GET       /v1/stats/publishers
- GET       /v1/stats/hourly
- GET       /v1/stats/severity

### machina — 25 endpoints

- POST      /v1/machina/passports/register
- GET       /v1/machina/passports/{did}
- GET       /v1/machina/passports
- PATCH     /v1/machina/passports/{did}
- POST      /v1/machina/channels/open
- POST      /v1/machina/channels/{channel_id}/transfer
- POST      /v1/machina/channels/{channel_id}/close
- GET       /v1/machina/channels/{channel_id}
- GET       /v1/machina/channels
- POST      /v1/machina/channels/{channel_id}/dispute
- POST      /v1/machina/sla/negotiate
- POST      /v1/machina/sla/verify-breach
- GET       /v1/machina/sla/{sla_id}
- GET       /v1/machina/sla
- POST      /v1/machina/exchange/order
- GET       /v1/machina/exchange/orderbook
- DELETE    /v1/machina/exchange/order/{order_id}
- GET       /v1/machina/exchange/trades
- POST      /v1/machina/standard/certify
- GET       /v1/machina/standard/certificates/{cert_id}
- GET       /v1/machina/standard/certificates
- DELETE    /v1/machina/standard/certificates/{cert_id}
- POST      /v1/machina/telemetry/heartbeat
- GET       /v1/machina/telemetry/agents
- GET       /v1/machina/stats/network

### oracle — 47 endpoints

- POST      /v1/oracle/route
- GET       /v1/oracle/tiers
- POST      /v1/oracle/route/simulate
- POST      /v1/oracle/egress/validate
- POST      /v1/oracle/epistemic
- GET       /v1/oracle/epistemic/history
- POST      /v1/oracle/epistemic/divergence
- POST      /v1/oracle/epistemic/mirror-honesty
- POST      /v1/oracle/deep-reasoning
- POST      /v1/oracle/knowledge/nodes
- POST      /v1/oracle/knowledge/edges
- POST      /v1/oracle/knowledge/path
- GET       /v1/oracle/knowledge/pagerank
- GET       /v1/oracle/knowledge/graph
- POST      /v1/oracle/drift-scan
- POST      /v1/oracle/drift/cusum
- POST      /v1/oracle/drift/perplexity
- GET       /v1/oracle/drift/heuristics
- POST      /v1/oracle/search
- POST      /v1/oracle/rag/index
- GET       /v1/oracle/rag/documents
- DELETE    /v1/oracle/rag/documents/{doc_id}
- POST      /v1/oracle/rag/rerank
- GET       /v1/oracle/topology
- GET       /v1/oracle/telemetry
- GET       /v1/oracle/metrics
- GET       /v1/oracle/health
- GET       /v1/oracle/audit-trail
- POST      /v1/oracle/vector/embed
- POST      /v1/oracle/vector/similarity
- GET       /v1/oracle/cache/status
- POST      /v1/oracle/cache/clear
- GET       /v1/oracle/subsystems
- GET       /v1/oracle/cache
- POST      /v1/oracle/cusum
- GET       /v1/oracle/drift-heuristics
- POST      /v1/oracle/epistemic-score
- POST      /v1/oracle/kg/node
- POST      /v1/oracle/kg/edge
- POST      /v1/oracle/kg/pagerank
- POST      /v1/oracle/kg/path
- POST      /v1/oracle/kg/subgraph
- POST      /v1/oracle/mirror-honesty
- POST      /v1/oracle/perplexity
- GET       /v1/oracle/risk-tiers
- POST      /v1/oracle/simulate-route
- POST      /v1/oracle/validate-egress

### sentinel — 42 endpoints

- POST      /v1/sentinel/heartbeat
- GET       /v1/sentinel/heartbeats
- POST      /v1/sentinel/heartbeat/verify
- GET       /v1/sentinel/tpm/pcr-log
- POST      /v1/sentinel/tpm/quote
- POST      /v1/sentinel/tpm/verify-quote
- GET       /v1/sentinel/watchdog
- POST      /v1/sentinel/watchdog/restore
- GET       /v1/sentinel/watchdog/canaries
- POST      /v1/sentinel/circuit-breaker/trip
- POST      /v1/sentinel/circuit-breaker/reset
- GET       /v1/sentinel/circuit-breaker/status
- GET       /v1/sentinel/circuit-breaker/history
- POST      /v1/sentinel/violations
- GET       /v1/sentinel/anomalies/matrix
- GET       /v1/sentinel/anomalies/events
- POST      /v1/sentinel/anomalies/simulate
- GET       /v1/sentinel/dead-mans-switch
- POST      /v1/sentinel/dead-mans-switch/ping
- POST      /v1/sentinel/dead-mans-switch/configure
- POST      /v1/sentinel/quarantine
- GET       /v1/sentinel/quarantine
- GET       /v1/sentinel/quarantine/{agent_id}
- POST      /v1/sentinel/quarantine/challenge
- POST      /v1/sentinel/quarantine/rehabilitate
- GET       /v1/sentinel/quarantine/registry/all
- POST      /v1/sentinel/slashing
- GET       /v1/sentinel/slashing/certificates
- GET       /v1/sentinel/slashing/merkle-root
- POST      /v1/sentinel/slashing/appeals
- POST      /v1/sentinel/slashing/arbitrate
- GET       /v1/sentinel/slashing/certificates/{certificate_id}
- POST      /v1/sentinel/staking/deposit
- GET       /v1/sentinel/staking/{agent_id}
- GET       /v1/sentinel/staking/pool
- POST      /v1/sentinel/containment/emergency
- POST      /v1/sentinel/containment/deescalate
- GET       /v1/sentinel/containment/history
- POST      /v1/sentinel/containment/isolate-node
- GET       /v1/sentinel/status
- GET       /v1/sentinel/metrics
- GET       /v1/sentinel/health

### stamp — 36 endpoints

- POST      /v1/stamp/twins
- GET       /v1/stamp/twins
- GET       /v1/stamp/twins/{twin_id}
- GET       /v1/stamp/verify/{twin_id}
- POST      /v1/stamp/twins/{twin_id}/transfer
- GET       /v1/stamp/twins/{twin_id}/provenance
- GET       /v1/stamp/twins/{twin_id}/certificate
- POST      /v1/stamp/escrow
- GET       /v1/stamp/escrow/{escrow_id}
- POST      /v1/stamp/escrow/{escrow_id}/sign
- POST      /v1/stamp/escrow/{escrow_id}/dispute
- POST      /v1/stamp/escrow/{escrow_id}/arbitrate
- GET       /v1/stamp/escrow
- GET       /v1/stamp/escrow/{escrow_id}/signatures
- POST      /v1/stamp/escrow/{escrow_id}/multisig-simulate
- GET       /v1/stamp/escrow/history
- POST      /v1/stamp/cross-border/manifest
- POST      /v1/stamp/mirror-statement
- POST      /v1/stamp/mirror-statement/evaluate
- GET       /v1/stamp/mirror-statement/{statement_id}
- POST      /v1/stamp/mirror-statement/{statement_id}/stake/top-up
- POST      /v1/stamp/puf-enroll
- POST      /v1/stamp/puf/challenge
- POST      /v1/stamp/puf/verify-response
- GET       /v1/stamp/puf/certificates
- GET       /v1/stamp/puf/certificates/{tag_id}
- POST      /v1/stamp/fx/lock-rate
- GET       /v1/stamp/fx/rates
- GET       /v1/stamp/fx/quotes/{pair:path}
- GET       /v1/stamp/fx/locks
- POST      /v1/stamp/fx/locks/{lock_id}/release
- GET       /v1/stamp/cross-border/tariffs
- POST      /v1/stamp/cross-border/sanctions-check
- GET       /v1/stamp/status
- GET       /v1/stamp/metrics
- GET       /v1/stamp/health

### studio — 19 endpoints

- GET       /v1/studio/agents
- POST      /v1/studio/agents
- GET       /v1/studio/agents/{agent_id}
- PUT       /v1/studio/agents/{agent_id}
- DELETE    /v1/studio/agents/{agent_id}
- POST      /v1/studio/agents/{agent_id}/execute
- POST      /v1/studio/agents/{agent_id}/test-suite
- GET       /v1/studio/agents/{agent_id}/executions
- GET       /v1/studio/agents/{agent_id}/sdk
- POST      /v1/studio/agents/{agent_id}/export-dockerfile
- GET       /v1/studio/templates
- POST      /v1/studio/templates/{template_id}/clone
- POST      /v1/studio/guardrails/simulate
- GET       /v1/studio/guardrails/presets
- POST      /v1/studio/agents/{agent_id}/benchmarks
- GET       /v1/studio/analytics/overview
- POST      /v1/studio/workflows/execute
- GET       /v1/studio/workflows/{workflow_id}
- GET       /v1/studio/workflows

### synod — 25 endpoints

- POST      /v1/synod/deliberate
- GET       /v1/synod/transcripts
- GET       /v1/synod/transcripts/{transcript_id}
- POST      /v1/synod/transcripts/verify
- GET       /v1/synod/deliberation/{transcript_id}/rounds
- GET       /v1/synod/deliberation/{transcript_id}/merkle-proof
- GET       /v1/synod/deliberation/{transcript_id}/export
- POST      /v1/synod/constitutional-audit
- GET       /v1/synod/invariants
- POST      /v1/synod/invariants/verify-batch
- GET       /v1/synod/invariants/violations
- POST      /v1/synod/chamber-debate
- GET       /v1/synod/agents/{agent_id}/profile
- GET       /v1/synod/agents/consensus-matrix
- POST      /v1/synod/quorum/simulate
- GET       /v1/synod/escrow/pending
- POST      /v1/synod/escrow/{escrow_id}/resolve
- GET       /v1/synod/escrow/history
- POST      /v1/synod/scenario/run
- GET       /v1/synod/telemetry
- GET       /v1/synod/merkle-root
- GET       /v1/synod/scenarios
- POST      /v1/synod/scenarios/matrix-run
- GET       /v1/synod/metrics
- GET       /v1/synod/health

### verdict — 40 endpoints

- POST      /v1/disputes
- GET       /v1/disputes
- GET       /v1/disputes/search
- GET       /v1/disputes/{dispute_id}
- PATCH     /v1/disputes/{dispute_id}
- POST      /v1/disputes/{dispute_id}/assign
- GET       /v1/disputes/{dispute_id}/timeline
- POST      /v1/disputes/{dispute_id}/close
- POST      /v1/disputes/{dispute_id}/evidence
- POST      /v1/disputes/{dispute_id}/evidence/batch
- GET       /v1/disputes/{dispute_id}/evidence
- POST      /v1/disputes/{dispute_id}/verify-pool
- GET       /v1/evidence/{evidence_id}
- POST      /v1/evidence/{evidence_id}/verify
- DELETE    /v1/evidence/{evidence_id}
- POST      /v1/disputes/{dispute_id}/simulate
- POST      /v1/disputes/{dispute_id}/rule
- POST      /v1/disputes/batch-rule
- POST      /v1/disputes/{dispute_id}/appeal
- GET       /v1/appeals
- POST      /v1/disputes/{dispute_id}/appeal/rule
- GET       /v1/disputes/{dispute_id}/summary
- GET       /v1/categories
- GET       /v1/verdicts
- GET       /v1/verdicts/{verdict_id}
- POST      /v1/verdicts/{verdict_id}/verify
- GET       /v1/verdicts/{verdict_id}/export
- GET       /v1/verdicts/{verdict_id}/provenance
- GET       /v1/chain/verify
- GET       /v1/disputes/{dispute_id}/precedents
- GET       /v1/precedents/search
- POST      /v1/disputes/{dispute_id}/cite
- GET       /v1/disputes/{dispute_id}/citations
- POST      /v1/verdicts/{verdict_id}/zkml/prove
- POST      /v1/verdicts/{verdict_id}/zkml/verify
- GET       /v1/stats/summary
- GET       /v1/stats/categories
- GET       /v1/stats/timeseries
- GET       /v1/stats/arbiters
- GET       /v1/stats/evidence

### waitlist — 29 endpoints

- POST      /v1/waitlist/join
- GET       /v1/waitlist/stats
- GET       /v1/waitlist/ticket/{ticket_id}
- POST      /v1/waitlist/ticket/lookup
- GET       /v1/waitlist/referral/{referral_code}
- POST      /v1/waitlist/enterprise-survey
- GET       /v1/waitlist/enterprise-pipeline
- GET       /v1/waitlist/compliance-frameworks
- POST      /v1/waitlist/cohorts/invite
- POST      /v1/waitlist/redeem-invite
- GET       /v1/waitlist/cohorts
- POST      /v1/waitlist/cohorts
- GET       /v1/waitlist/pow/challenge
- POST      /v1/waitlist/pow/verify
- GET       /v1/waitlist/leaderboard
- GET       /v1/waitlist/analytics/demographics
- POST      /v1/waitlist/admin/purge-spammers
- POST      /v1/waitlist/ticket/{ticket_id}/verify-signature
- GET       /v1/waitlist/ticket/{ticket_id}/badge
- POST      /v1/waitlist/ticket/{ticket_id}/resend-confirmation
- PATCH     /v1/waitlist/ticket/{ticket_id}
- POST      /v1/waitlist/ticket/{ticket_id}/vip-boost
- GET       /v1/waitlist/faq
- GET       /v1/waitlist/export/csv
- GET       /v1/waitlist/health
- POST      /v1/waitlist/simulate-load
- POST      /v1/waitlist/webhooks
- GET       /v1/waitlist/webhooks
- DELETE    /v1/waitlist/webhooks/{webhook_id}

### websocket — 27 endpoints

- WS        /v1/ws/live
- WS        /v1/ws/conclave
- WS        /v1/ws/synod
- WS        /v1/ws/sentinel
- WS        /v1/ws/machina
- POST      /v1/ws/broadcast
- POST      /v1/ws/emit/receipt
- POST      /v1/ws/emit/defcon
- POST      /v1/ws/emit/heartbeat
- GET       /v1/ws/clients
- DELETE    /v1/ws/clients/{client_id}
- GET       /v1/ws/filters/redaction-rules
- POST      /v1/ws/filters/redaction-rules
- POST      /v1/ws/filters/simulate
- GET       /v1/ws/replay/{channel}
- POST      /v1/ws/replay/{channel}/purge
- GET       /v1/ws/stats/channels
- POST      /v1/ws/health/sweep
- GET       /v1/ws/health/overview
- POST      /v1/ws/simulator/start
- POST      /v1/ws/simulator/stop
- GET       /v1/ws/simulator/status
- POST      /v1/ws/channels/create
- DELETE    /v1/ws/channels/{channel_name}
- GET       /v1/ws/topology/cockpit
- GET       /v1/ws/alerts/active
- POST      /v1/ws/alerts/ack

---

## APPENDIX B — DATABASE TABLES (39)

**models/core.py (7):** `execution_receipts` · `escrow_actions` · `policy_invariants` · `waitlist_entries` · `mock_accounts` · `mock_erp_orders` · `mock_erp_vendors`

**models/identity.py (5):** `identity_users` · `identity_sessions` · `identity_api_keys` · `identity_audit_events` · `identity_login_attempts`

**models/sovereign.py (3):** `synod_transcripts` · `chronicle_audit_events` · `system_fleet_state`

**models/economy.py (23):**
- Verdict (5): `verdict_disputes` · `verdict_evidence` · `verdict_records` · `verdict_timeline` · `verdict_citations`
- Custody (8): `custody_wallets` · `custody_holds` · `custody_settlements` · `custody_payouts` · `custody_ledger` · `custody_policies` · `custody_policy_history` · `custody_withdrawals`
- Herald (5): `herald_broadcasts` · `herald_subscriptions` · `herald_deliveries` · `herald_webhooks` · `herald_templates`
- Agora (5): `agora_listings` · `agora_orders` · `agora_order_events` · `agora_ratings` · `agora_quotes`

**models/studio.py (1):** `studio_agent_guardrails`

---

## APPENDIX C — KEYBOARD & COMMAND MAP

| Input | Action |
|---|---|
| `1`–`9`, `0` | Focus first ten rail modules (1 GENESIS · 2 ORACLE · 3 CITADEL · 4 CORE · 5 SENTINEL · 6 VERDICT · 7 CUSTODIAN · 8 STAMP · 9 SYNOD · 0 CHRONICLE) |
| `?` | Toggle the help sheet |
| `Esc` | Close help / focused module / overlays |
| `⌘K` / `Ctrl+K` | Command palette (fuzzy: modules, pages, actions, receipt IDs, recents) |
| Boot story | `→` `←` navigate · `Space`/`Enter` advance · `R` replay |
| Palette commands | FOCUS every module · LANDING · ORIGIN STORY · COCKPIT · THE CODEX · START TUTORIAL · TOGGLE FULLSCREEN · copy receipt IDs |

---

*HARMOS PROJECT BLUEPRINT — FINAL CONSOLIDATED EDITION · 2026-10-20 — end of document. USPTO #63/915,788 · Three sovereigns. One quorum. Promises don't settle — proofs do.*
