> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# HARMOS Q-DECK · CODE STANDARD — THE LAW OF THE REPO

> **This document is binding for every file created, edited, or rewritten
> in this project — by humans, by AI agents, by anyone. If a change
> conflicts with this document, the change is wrong until this document
> is amended.**

Project: HARMOS Q-DECK — Quantum Command  
Stack: Svelte 5 (runes) · TypeScript (strict) · Vite 6 · Three.js · GSAP  
Patent: USPTO Provisional #63/915,788 · Author: Wali Ahmad — Harmos  
Design language: **Spectral Sovereign** (see §3)

---

## §1 · HOUSE RULES — NON-NEGOTIABLE

1. **NO MVP. PRODUCTION GRADE ONLY.** Every file ships as if a paying
   defense customer audits it tomorrow.
2. **PRODUCTION GRADE IS MEASURED, NOT COUNTED (D122, 2026-11-09).**
   Files have NO line floor. Completeness is enforced by these
   governors instead:
   - Functions: ≤ 80 lines hard ceiling; ~50 preferred. Long
     functions are the defect correlate this project measured
     (merkle.py's 226-line critical function is P0-01; verify.py's
     78-line largest function passed).
   - Anti-stub: Section 32 H1–H14 plus the full state matrix
     (§4). A stub can be long (F39: 561 lines that scored zero);
     the matrix catches what a count cannot.
   - Review triggers, not requirements: a file over 500 lines
     names ONE cohesive responsibility at review or splits; a new
     file under 50 lines justifies itself or merges. Questions at
     review - never padding.
   - Completion is proof-based: battery, assertions, a regression
     test (C17). A padded 500-line file fails review; a proven
     300-line component passes it.
   - Crypto paths stay SMALL: the smallest reviewable module wins
     (BoringCrypto principle). Never pad a security path to reach
     a number.
3. **Report after every phase.** Phases run strictly in order. After
   each phase: files touched, feature checklist, build status,
   decisions/surprises, next-phase preview.
4. **Zero new runtime dependencies** without an explicit written
   decision recorded in this document's changelog.
5. **Zero silent failure.** Every caught error either recovers, falls
   back to a clearly-labeled state, or surfaces honestly to the
   operator. `catch {}` must contain a comment explaining why it is safe.
6. **Zero regression.** Legacy class names, CSS custom properties, and
   exported function signatures are preserved across refactors. New
   design capabilities are opt-in until each consumer adopts them.
7. **Reduced motion is a first-class mode.** Every animation (CSS and
   JS) must check `prefers-reduced-motion` and degrade to a final,
   fully-legible state. The deck must be 100% operable with all motion
   disabled.

---

## §2 · THE 18-PHASE BUILD PROTOCOL

Phases execute strictly in order. One phase at a time. Build + verify
after each. No scope bleed into later phases.

| # | Phase | Key deliverables |
|---|-------|------------------|
| 0 | Preflight | Baseline build lock, workspace check |
| 1 | Design system | app.css v4.x tokens/materials/utilities, index.html shell, CODE_STANDARD.md |
| 2 | Motion engine | deckClock heartbeat, all 14 audited matrix gaps, 3D hero drift |
| 3 | Boot screen | Spectral convergence, type-on headline, module spin-up lines |
| 4 | Landing | Branding, hero, pricing, waitlist, ×10 card bug fix |
| 5 | Cockpit chrome | TopBar, ticker, command palette (⌘K), backdrop |
| 6 | HUD rails | 10 module cards: scramble stats, provenance chips, sparklines |
| 7 | Realm Theater | Real topology pins, DEFCON WS drive, blast-radius, hero drift |
| 8 | Conclave console | Pipeline chips, verdict states, escrow, forensics drawer |
| 9 | System deck | 4 deep cells: operator/ledger/economy/channels, count-up |
| 10 | Focus overlay | Blur-in, bracket draw, inline result cards, deep actions |
| 11 | Auth page | Login, MFA wizard, sessions, API keys, elevate |
| 12 | Studio page | Agent CRUD, templates, execute, benchmarks, SDK export |
| 13 | Chronicle Explorer | DAG canvas, inclusion proofs, verifiable ML, anchors, channels |
| 14 | Realtime layer | 5-channel WS manager, backoff, degradation ladder |
| 15 | A+ craft layer | States, provenance, keyboard, a11y pass, sound design hook |
| 16 | Bug fixes | Known bug sweep, rename sweep, dead-code wiring |
| 17 | Verification | Full build, smoke test all pages, reduced-motion pass |
| 18 | Delivery | Change summary, parity gap doc, run instructions |

### Per-phase report format (binding)
```
✅ PHASE N — COMPLETE
Files touched: ...
What was built: (checklist)
Build status: clean | errors fixed
Decisions & surprises: ...
Next up: PHASE N+1 preview
```

---

## §3 · DESIGN LANGUAGE — SPECTRAL SOVEREIGN

The product story is the aesthetic: **three AI sovereigns — Harmos,
Noorix, Aegis — in a 2-of-3 trust quorum.** The triad spectrum
(cyan → violet → amber) is woven through every surface. The sovereigns
are physically present: cyan leads the top-left corner node of every
panel; amber anchors the bottom-right.

Never approximate the triad values. Never use signal colors
 Decoratively. Emerald means live. Amber means caution. Scarlet means
 threat. Cyan means proof.

---

## §4 · FILE-TYPE STANDARDS (how the 500-line rule applies)

### Components (`.svelte`)
A complete component covers ALL of:
- Script: typed props ($props), $state, $derived, $effect; error
  handling on every await; onDestroy cleanup of timers/observers/listeners.
- Markup: semantic elements, ARIA roles/labels, `data-tour` hooks.
- Full state matrix: loading (skeleton), empty (CTA), error (retry),
  success, offline/SIM, reduced-motion.
- Scoped styles adopting global tokens (never hardcode hex).
- Provenance chip on every data surface (LIVE / SIM / MOCK).
- Header comment: purpose, matrix items served, endpoints consumed.

### Libraries (`.svelte.ts` / `.ts`)
- Typed public API, JSDoc on every export, explicit error semantics,
  timer/listener lifecycle management, testable pure functions where
  possible, header comment with usage example.

### Styles (`app.css`)
- Tokens first, materials second, utilities third, keyframes fourth,
  reduced-motion gate LAST (always the final block).
- GPU-only animation properties. Every utility cites its matrix item.

### Documents (`.md`)
- Complete reference tables, real examples, no vague prose.

## §5 · DESIGN TOKEN REFERENCE (app.css §1 / §1b)

### Canvas — obsidian-sapphire
| Token | Value | Usage |
|---|---|---|
| `--bg` | `#070b12` | page canvas |
| `--bg-deep` | `#05070c` | deepest wells, boot, inputs |
| `--bg-raise` | `#0b1119` | raised wells |
| `--bg-card` | `#0d1520` | resting card fill |
| `--bg-card-hi` | `#121b28` | hovered card fill |

### Ink
| `--ink` | `#e6edf4` | primary text |
| `--ink-dim` | `#93a3b4` | secondary text |
| `--ink-faint` | `#56636f` | labels, micro copy |

### Semantic signals (discipline: never decorative)
| Token | Color | Meaning |
|---|---|---|
| `--intel` | `#3df08a` emerald | live / OK / verified |
| `--amber` | `#ffb000` | caution / SIM / hold |
| `--proof` | `#4aeff7` cyan | proof / telemetry |
| `--alert` | `#ff4d5e` scarlet | threat / breach |

### The Synod triad (exact — never approximate)
| Token | Value | Sovereign |
|---|---|---|
| `--harmos` | `#00e5ff` | The Engineer — builds & executes |
| `--noorix` | `#a855f7` | The Intelligence — reasons over evidence |
| `--aegis` | `#f59e0b` | The Watcher — unconditional veto |

### The spectrum device
| `--spectrum` | cyan→violet→amber 135° | full-strength gradients |
| `--spectrum-soft` | same @ ~30% alpha | hairlines, rules, edges |

### Glass & depth
| `--glass-bg` | 160° translucent gradient | panel fill |
| `--glass-blur` | `14px` | backdrop blur |
| `--glass-inner-light` | inset 1px top highlight | material realism |
| `--elev-0…4` | elevation ladder | dialogs over cards over wells |

### Scales
| Ramp | Tokens |
|---|---|
| Type | `--fs-display-xl … --fs-micro` + paired `--lh-*` |
| Spacing | `--sp-0 … --sp-24` (4px grid) |
| Z-index | `--z-backdrop(0) … --z-boot(130)` |
| Radii | `--r-xs … --r-full` |
| Duration | `--dur-instant/fast/base/slow/ambient` |
| Easing | `--ease-out/expo/spring/beat` |
| Data-viz | `--viz-1…6`, `--viz-grid`, `--viz-axis` |

---

## §6 · UTILITY CLASS REFERENCE

### Materials & chrome
| Class | Purpose |
|---|---|
| `.hud-panel` | glass panel + luminous corner nodes (atomic surface) |
| `.hud-panel.amber/.proof/.alert` | tone-recolored nodes |
| `.spectral-border` | opt-in gradient hairline (padding/border-box) |
| `.glass` | raw glass surface for custom frames |
| `.card-lift` | hover −2px lift with elevation |
| `.hud-head/.hud-title/.hud-sub/.hud-rule` | panel header kit |
| `.warroom-bg`, `.warroom-grid` | obsidian + aurora + lattice backdrop |

### Signals & provenance
| `.badge-intel/amber/proof/alert/mute` | status badges |
| `.pulse-dot` (+tones) | breathing signal dots |
| `.deck-pulse` | deckClock-synchronized heartbeat (needs Phase 2 JS) |
| `.q-sync` | free-running 2s breathing |
| `.chip-live/.chip-sim/.chip-mock` | data provenance honesty chips |
| `.skeleton` | loading shimmer |

### Buttons & inputs
| `.btn-primary` | emerald CTA + charge sweep |
| `.btn-ghost` (+`.proof`) | cyan operator control |
| `.btn-sm` | compact mono variant |
| `.field` | operator input, Harmos-cyan focus |
| `.kbd` | keyboard hint chip (⌘K palette) |

### Layout layer
| `.flex`, `.flex-col`, `.flex-wrap`, `.flex-1` | flex primitives |
| `.items-*`, `.justify-*` | alignment |
| `.grid`, `.grid-cols-2/3/4`, `.col-span-full` | grid primitives |
| `.gap-1…8` | spacing-scale gaps |
| `.relative/.absolute/.fixed/.inset-0` | positioning |
| `.w-full/.h-full/.min-w-0/.min-h-0` | sizing |
| `.overflow-hidden/.overflow-auto` | clipping |
| `.truncate`, `.clamp-1/2/3` | text truncation |
| `.tabular-nums` | jitter-free numeric columns |
| `.divider` | spectral hairline |
| `.safe-pad` | notched-device guard |
| `.hidden-mobile`, `.only-mobile` | responsive visibility |
| `.visually-hidden` | screen-reader-only |
| `.t-display-xl … .t-micro` | type ramp helpers |
| `.text-intel/amber/proof/alert/dim/faint` | semantic text |
| `.spectral-text` | gradient text |
| `.micro` | [ BRACKETED ] label with cyan thread |

### Component base materials
| `.hud-table` (+`.num/.pos/.neg`) | receipts, orderbook, invoices |
| `.tab-strip`, `.tab` (+`.active`) | channel/view tabs |
| `.toast` (+tones) | command feedback |
| `.modal-backdrop`, `.modal-card` | dialog frames |
| `.ring-gauge` (via `--p`) | credits / freshness dials |
| `.meter` + `.meter-fill` | fuel / entropy bars |
| `.tip` (via `data-tip`) | zero-JS tooltip |
| `.spark-frame` | sparkline containers |

### Data-viz surface
| `.viz-grid-bg` | chart lattice |
| `.dag-node` (+`.root/.leaf/.active`), `.dag-edge` (+`.lit`) | Explorer DAG |
| `.depth-bar` (+`.ask`) | orderbook depth |
| `.heat-cell` (+`.s1…s4`) | anomaly matrix |
| `.tape-row` (+`.buy/.sell`) | trades tape |

## §7 · THE 42-ITEM FEATURE × ANIMATION MATRIX

Every item is implemented as an opt-in utility (app.css §13) or a
component behavior. Gated by the §15 reduced-motion rule.

| # | Surface | Animation | Utility / owner |
|---|---|---|---|
| 1 | Boot sigil | staggered elastic scale 0/120/240ms | BootSequence |
| 2 | Boot headline | type-on + RGB-split flicker | `.headline-type` |
| 3 | Boot lines | slide-in-left + ▸ blink ×2 | `.mod-in`, `.blink-in` |
| 4 | Corner brackets | 2.4s breathing | `.breathe` |
| 5 | Progress rail | width grow + shimmer sweep | `.shimmer` |
| 6 | Gateway badge | flip-settle PROBING→LIVE/SIM | `.flip-in` |
| 7 | Exit buttons | fade-rise on 100% | BootSequence |
| 8 | Map intro | GSAP dolly 4.1→2.6 + dot fade | warroom.ts |
| 9 | Map pins | halo pulse 0.8→1.6 / 0.18→0.58 | warroom.ts |
| 10 | Arc traffic | packets + feed-event pulses | warroom.ts |
| 11 | Radar sweep | wedge + ring 0.9 rad/s | warroom.ts |
| 12 | Synod hub | 3 seats orbit, Aegis lags; hub 0.25 rad/s | warroom.ts |
| 13 | DEFCON strip | posture-colored breathing | WarRoomMap |
| 14 | Corner label | DOM radar tick echo | `.radar-tick` |
| 15 | Quorum dots | shared deckClock rhythm | `.deck-pulse` |
| 16 | Rail cards | 1px scanline every 6s, staggered | `.sweep` |
| 17 | Live stats | 120ms char scramble → value | ModulePanel JS |
| 18 | Status dots | pulse glow, tinted per module | `.breathe` + inline color |
| 19 | FOCUS hover | bracket flare + card lift 2px | `.bracket-flash`, `.card-lift` |
| 20 | Brief brackets | [ ] slide outward | `.brief-hover` |
| 21 | Pipeline chips | idle 8s hop; evaluate 260ms walk | `.packet-hop` + JS walk |
| 22 | Verdict | green settle / amber pulse ×3 | `.settle`, `.hold-pulse` |
| 23 | Receipt ID | char-by-char type-on | `.type-on` |
| 24 | Escrow rows | slide-in + charge hover | `.row-in` + `.btn-ghost` |
| 25 | Deck cards | count-up 0→N + lift + flash | SystemDeck JS + §5 |
| 26 | Field rows | staggered fade-slide | `.row-in` + `--row-delay` |
| 27 | Live refresh | amber→green settle | `.settle` |
| 28 | Ticker entry | clip-wipe + color settle | `.hud-in`, `.settle` |
| 29 | Token labels | letter-spacing expand | `.tok-in` |
| 30 | Tag chip | deckClock-synced dot | `.deck-pulse` |
| 31 | Focus overlay | wipe + bracket draw + blur-in | `.wipe-in`, `.bracket-draw`, `.blur-in` |
| 32 | Action buttons | charge-shine L→R | `.btn-ghost::after` |
| 33 | Status line | OK settle / UNREACHABLE blink ×2 | `.settle`, `.blink-twice` |
| 34 | Hero map | idle camera drift ±0.15 rad / 12s | warroom.ts drift |
| 35 | Module grid | scroll reveal stagger | `.reveal` + reveal.ts |
| 36 | Triad seats | breathing in quorum order | `.triad-breathe` |
| 37 | Hero headline | gradient shimmer on hover | `.q-shimmer` |
| 38 | Pricing badge | 2s pulse | `.breathe` |
| 39 | Primary buttons | charge sweep 150ms | `.btn-*::after` |
| 40 | Sparkline | glow-trail dot | `.spark-dot` |
| 41 | LIVE/SIM badge | deckClock-synced dot | `.deck-pulse` |
| 42 | Page backdrop | 60s vertical scanline drift | `.drift-slow` |

---

## §8 · MOTION CONTRACT

1. **GPU-only**: `transform`, `opacity`, `clip-path`, `filter`.
   Animating `width/height/top/left` is forbidden (boot progress bar
   width is the single grandfathered exception — 4px rail, 130ms steps).
2. **Shared heartbeat**: elements that pulse together use
   `.deck-pulse` (Phase 2 deckClock writes `data-deckbeat` on `<html>`
   every second). Free-running ambient loops use `.breathe`/`.q-sync`.
3. **Reduced motion**: §15 gate zeroes all keyframes; JS animations
   (scramble, count-up, GSAP) MUST query
   `matchMedia("(prefers-reduced-motion: reduce)")` and skip to final
   state. No exceptions.
4. **The 3D loop** (warroom.ts) pauses on `visibilitychange` and
   honors reduced-motion for intro/drift tweens.

---

## §9 · ACCESSIBILITY CONTRACT

- `:focus-visible` proof-cyan rings ship globally (WCAG 2.4.7).
- Live regions: ticker uses `aria-live="polite"`; verdicts announce.
- `.visually-hidden` for icon-only buttons.
- Every data surface carries a provenance chip — honesty is a11y.
- Color never encodes meaning alone: emerald/amber/scarlet always pair
  with text or icon labels.
- Keyboard: ESC closes overlays; ⌘K opens palette; arrows navigate
  menus; tab order follows DOM order (no positive tabindex).
- Contrast: ink on obsidian ≥ 12:1; faint text reserved for ≥9px labels.

---

## §10 · PERFORMANCE CONTRACT

- Routes lazy-loaded (App.svelte dynamic imports) — keep it that way.
- Three.js + GSAP live in separate vendor chunks (vite.config manualChunks).
- Backdrop-filter limited to panels; never on large scroll surfaces.
- `will-change` only on actively animating overlay elements, removed
  after animation.
- Canvas (sparkline, DAG) sized ×devicePixelRatio capped at 2.
- Budget: main chunk ≤ 60KB gzip, three-engine ≤ 140KB gzip lazy.

---

## §11 · CODE STYLE (Svelte 5 + TypeScript)

- Runes only: `$state`, `$derived`, `$effect`, `$props` — no stores.
- Strict TS: no `any` at boundaries with known shapes; `unknown` +
  narrowing for gateway payloads (they are heterogeneous).
- Naming: PascalCase components, camelCase functions,
  SCREAMING_SNAKE module constants, PascalCase types.
- Every file opens with the standard header comment: purpose, matrix
  items served, endpoints consumed, patent line.
- Cleanup discipline: every `setInterval`/listener/observer gets an
  explicit teardown in `onDestroy` or a returned disposer.
- `catch` blocks must either recover or comment why swallowing is safe.
- Gateway calls go through `src/lib/api.ts` wrappers only — no raw
  fetch outside `api.ts` and `live.svelte.ts`.

---

## §12 · BACKEND FEATURE → DISPLAY MAP (authoritative)

Gateway = running app (:8002, ~90 routes). Blueprint =
`harmos-backend/src/harmos/api/v1/*` (~230 routes). Status legend:
LIVE = gateway serves it · SPEC = blueprint router exists · MOCK =
frontend fabricates with an honest chip.

| Module | Feature | Status | Display surface |
|---|---|---|---|
| Conclave | evaluate · receipts · verify · escrow · policies · manifest | LIVE | Console + Explorer |
| Conclave | telemetry · metrics · forensics · batch-verify · merkle-proof | SPEC | Explorer drawer |
| Synod | deliberate · transcripts · constitutional-audit · debate | LIVE | SYNOD module + FOCUS |
| Synod | invariants · quorum-simulate · consensus-matrix | SPEC | SYNOD card + map dots |
| Oracle | route · epistemic-score · topology | LIVE | ORACLE card + FOCUS |
| Oracle | drift-scan · search · deep-reasoning · RAG docs | SPEC | ORACLE FOCUS console |
| Citadel | attestation · PCR · extend-PCR · rotate-keys | LIVE | CITADEL card + FOCUS |
| Citadel | seal · unseal · puf-challenge · entropy · verify | LIVE/SPEC | CITADEL FOCUS |
| Stamp | twins · verify · escrow · sign · FX rates · cross-border | LIVE | STAMP card + FOCUS |
| Stamp | mirror-statement · PUF enroll · multi-currency | LIVE | STAMP FOCUS |
| Sentinel | breakers · watchdog · heartbeats | LIVE | SENTINEL card + FOCUS |
| Sentinel | DMS · anomalies · slashing · staking · containment · TPM | SPEC | SENTINEL SOC console |
| Chronicle | channels · events · zkml · merkle-dag · inclusion · anchors | LIVE | Explorer page |
| Conduit | peers · topology · kademlia · BFT · CRDT | LIVE/SPEC | CONDUIT card + FOCUS |
| Genesis | sandboxes · validate · syscalls · fuel · memory | LIVE/SPEC | GENESIS card + FOCUS |
| Studio | agents CRUD · execute · export-sdk · templates · benchmarks | LIVE/SPEC | Studio page |
| Machina | passports · channels · SLA · orderbook · standard certs | LIVE/SPEC | ECONOMY cell + tape |
| Fleet | status · containment | LIVE | REALM card + DEFCON strip |
| Fleet | nodes · blast-radius · defcon · killswitch · audit | SPEC | REALM FOCUS (gated) |
| Auth | operator/founder login | LIVE | Auth page |
| Auth | sessions · api-keys · MFA · permissions · elevate | SPEC | OPERATOR cell |
| Billing | usage · invoices · credits · staking · settlement | SPEC | LEDGER cell |
| Channels | ws clients · stats · alerts · health | SPEC | CHANNELS cell |
| Waitlist | join · stats | LIVE | Landing growth section |
| Waitlist | ticket lookup · referral · leaderboard · cohorts | SPEC | Landing growth section |

## §13 · SURFACE GRADING CONTRACT (target: every surface A+)

| Surface | Redesign floor | A+ requires |
|---|---|---|
| Boot | spectral visuals | real per-module probe lights |
| Landing | branding + hero | ticket lookup, referral, live count |
| TopBar | glass + sync badge | ⌘K palette, role chip |
| Rails | glass + scramble | provenance chips, sparklines, skeletons |
| Map | obsidian tint | real topology, WS DEFCON, blast-radius |
| Console | pipeline + verdict | forensics drawer, escrow history |
| Deck | count-up + tabs | deep cells: sessions, invoices, tape |
| Ticker | wipe + sync dot | WS stream, aria-live, token filter |
| Focus | blur-in + draw | inline result cards, JSON disclosure |
| Auth/Studio/Explorer | full pages | MFA wizard, benchmarks, DAG proofs |

---

## §14 · PER-PHASE VERIFICATION CHECKLIST (run every phase)

```
[ ] npm run build — zero errors, zero new warnings
[ ] Chunk sizes within budget (performance contract)
[ ] No console.error/warn in dev smoke run
[ ] Reduced-motion pass — final states render legibly
[ ] Keyboard-only pass on touched surfaces
[ ] Provenance chips present on any new data surface
[ ] Function-length audit: no function over 80 lines; files >500 named cohesive or split; <50 justified (D122)
[ ] Phase report filed in the fixed format
```

---

## §15 · GATEWAY PARITY GAP LIST (UI expects · gateway :8002 lacks)

```
WS      /v1/ws/live · /ws/conclave · /ws/synod · /ws/sentinel · /ws/machina
AUTH    /v1/auth/me · /sessions · /api-keys · /permissions · /audit-log
BILL    /v1/billing/usage · /subscription · /invoices · /credits/balance
FLEET   /v1/fleet/nodes · /blast-radius · /defcon/{level} · /audit-trail
        /v1/fleet/emergency/killswitch
SENT    /v1/sentinel/dead-mans-switch · /anomalies/matrix · /slashing/*
        /v1/sentinel/staking/pool
SYNOD   /v1/synod/invariants · /quorum/simulate · /merkle-root · /telemetry
CONCL   /v1/conclave/telemetry · /metrics
ORACLE  /v1/oracle/drift-scan · /search · /epistemic
GEN     /v1/genesis/stats/overview · /sandboxes/spawn · /syscalls/*
        /v1/genesis/fuel/meter · /memory/stats
STUDIO  /v1/studio/workflows · /guardrails/presets · /analytics/overview
MACH    /v1/machina/passports · /sla · /exchange/trades · /stats/network
```

Until then, affected surfaces show SIM/MOCK chips — by design, never by
accident.

---

## §16 · RUN & VERIFY COMMANDS

```
# Dev cockpit (port 3000, gateway proxy :8002)
npm run dev

# Production build + preview
npm run build
npm run preview

# Gateway (separate terminal, from repo root)
npm run start:gateway

# Full backend test gate
npm run test
```

---

## §17 · CHANGELOG

| Date | Phase | Change |
|---|---|---|
| 2026-09-24 | 1 | Spectral Sovereign design system v4.0 shipped (718 lines) |
| 2026-09-24 | 1v2 | Standard enacted: all files >= 500 lines. app.css v4.1 |
|            |     | (1,341 lines: tokens+ramps, layout layer, component |
|            |     | materials, data-viz, hardening, consolidated gates). |
|            |     | index.html v2 (SEO/OG/JSON-LD/PWA/critical boot shell). |
|            |     | CODE_STANDARD.md created — this law. |

---

**Three sovereigns. One quorum. One standard.**
---

## APPENDIX A · THE 500-LINE LEDGER — LIVE TRACKING

Every file the build touches, its phase, and its line count at last
audit. Updated in every phase report. This is how the house rule stays
honest across all 18 phases.

| File | Phase | Lines | Status |
|---|---|---|---|
| src/app.css | 1 | 1341 | SHIPPED v4.1 |
| index.html | 1 | 533 | SHIPPED v2 |
| CODE_STANDARD.md | 1 | this file | SHIPPED v1 |
| src/lib/live.svelte.ts | 2 | 502 | SHIPPED — deckbeat + provenance + latency + dedupe |
| src/lib/three/warroom.ts | 2 | 513 | SHIPPED — drift engine + resetView + budgets |
| src/lib/motion.svelte.ts | 2 | 557 | SHIPPED — scramble/countUp/tween/sequencer/rAF |
| src/components/BootSequence.svelte | 3 | 582 | SHIPPED — convergence sigil + probe lights + spectral rail + narration hook |
| src/components/OriginBrief.svelte | 4B | 637 | SHIPPED — 7-scene animated explainer + audience toggle + storyboard mode |
| src/routes/Landing.svelte | 4 | 500 | SHIPPED — x10 bug FIXED, spectral hero, deep-link FOCUS, countUp queue |
| src/components/TopBar.svelte | 2 | 501 | SHIPPED — deckbeat badge + stats + palette hook |
| src/components/EventTicker.svelte | 2 | 501 | SHIPPED — deckbeat tag + inspector + pin + filters |
| src/components/CommandPalette.svelte | 5 | 500 | SHIPPED — ⌘K fuzzy palette + recents + receipts copy |
| src/routes/Cockpit.svelte | 5 | 500 | SHIPPED — palette mount + digit shortcuts + ? cheat-sheet + offline banner |
| src/components/ModulePanel.svelte | 2 | 500 | SHIPPED — scramble #17 + flare #19 + sparkline |
| src/lib/moduleStats.svelte.ts | 6 | pending | queued |
| src/components/WarRoomMap.svelte | 2 | 500 | SHIPPED — quorum deckbeat + controls + legend |
| src/components/ConclaveConsole.svelte | 2+8 | 501 | SHIPPED — #22 hold-pulse + stage timeline + receipts |
| src/components/SystemDeck.svelte | 2+9 | 500 | SHIPPED — #25 count-up + cycle meter + per-surface provenance |
| src/components/FocusOverlay.svelte | 2+10 | 500 | SHIPPED — #31 blur-in/bracket-draw + evidence cards + history log |
| src/routes/Auth.svelte | 11 | new | queued |
| src/routes/Studio.svelte | 12 | new | queued |
| src/routes/Explorer.svelte | 13 | new | queued |
| src/App.svelte | 16 | pending | queued |

---

## APPENDIX B · BINDING ACKNOWLEDGMENT

By building in this repository — human or AI — you acknowledge:

1. You have read CODE_STANDARD.md in full.
2. Your changes obey §1 house rules, including the 500-line
   production-grade floor and the per-phase report protocol.
3. Reduced-motion, provenance, and state-matrix coverage are not
   optional extras; they are the definition of done.

*End of standard.*
