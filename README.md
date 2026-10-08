# HARMOS Q-DECK

**Sovereign, quantum-secure, decentralized intelligence OS — command console.**

`v3.0.0` · Svelte 5 + Vite · USPTO #63/915,788 · Private repository

---

## What this is

HARMOS is a single-operator command deck for a sovereign AI infrastructure: governance, intelligence, creation, security, transport, economy, attestation and fleet — rendered as one glassmorphic deep-console interface. Every module page is a live operations console, not a dashboard mockup: panels stream telemetry, controls mutate simulated state, and the whole deck is gated behind a sovereign lock.

This repository is the **frontend** (`harmos-frontend-v2`). It runs fully self-contained in `SIM` mode — every endpoint, feed and telemetry stream is simulated in-browser with honest `LIVE`/`SIM` chips on screen. When the Harmos verification gateway (FastAPI, `:8002`) is running, the same UI flips to `LIVE` over the wire with zero code changes.

---

## The gate

- **Boot sequence** — four-beat sovereign story; click through to the lock.
- **Glyph matrix** — a 12-glyph lock. The sovereign sequence is **not in this repository**; it is issued offline to the operator. After one correct entry the machine is **sealed** into the browser (`localStorage`), and every later launch from that address opens the deck without re-entry. Access from any other address still demands the sequence.
- To re-arm the lock on a sealed machine, run in the browser console:

```js
localStorage.removeItem("harmos.trusted-device");
```

## The deck

| Module | Route | Console |
|---|---|---|
| Landing | `/` | Hero — sovereign triad, live status strip, module orbit |
| Q-Deck (cockpit) | `/cockpit` | Command grid, focused-module overlay, live feeds |
| Synod | `/synod` | Governance — 1075-line console |
| Oracle | `/oracle` | Semantic intelligence — 1140-line console |
| Genesis | `/genesis` | Agent/sandbox creation — WASM spawn, fuel metering |
| Citadel | `/citadel` | Security — TEE attestation, PCR registers |
| Conduit | `/conduit` | Transport — mesh, KEM roundtrip, BFT, sanitizer |
| Machina | `/machina` | Economy — passports, channels, order book, SLA |
| Stamp | `/stamp` | Attestation — certificates, revocation |
| Fleet | `/fleet` | Orchestration — fleet management |

Every page carries a **RETURN TO DECK** rail tab on the left screen edge (resting state is a 20px handle that cannot overlap content; the label expands on hover).

---

## Tech stack

- **Svelte 5** — runes (`$state` / `$derived` / `$effect`), no component boilerplate
- **Vite 6** — dev server & preview
- **TypeScript** — strict, checked with `svelte-check` (0 errors, 0 warnings)
- **Zero UI dependencies** — no component library; CSS keyframes + inline SVG only
- **Three.js / GSAP** available in the toolchain for canvas work
- **Hash router** (`src/lib/router.svelte.ts`) — zero-dependency, two routes deep

## Design system

| Token | Value |
|---|---|
| Background | `#020406` |
| Harmos cyan | `#00e5ff` |
| Noorix violet | `#a855f7` |
| Aegis amber | `#f59e0b` |
| Live green / alert red | `#22c55e` / `#ef4444` |
| Type | Orbitron (display) · JetBrains Mono (data) |

`prefers-reduced-motion` is respected across all animations.

---

## Getting started

```bash
npm install
npm run dev        # http://localhost:5173 (or next free port)
```

Other scripts:

```bash
npm run build      # type-check + production build → dist/
npm run preview    # serve the production build
npm run check      # svelte-check only
```

## Connecting the gateway (LIVE mode)

By default the API layer (`src/lib/api.ts`) speaks to the FastAPI verification gateway at `127.0.0.1:8002` through the dev/preview server proxy. To point at a gateway directly:

```bash
VITE_API_URL=http://127.0.0.1:8002 npm run dev
```

Every panel stays honest about its state: `SIM` when simulated, `LIVE` when served by the gateway.

---

## Project structure

```
src/
├── App.svelte                  # gate branch + route table + DeckDock mount
├── main.ts
├── components/
│   ├── BootSequence.svelte     # four-beat sovereign story
│   ├── GateLock.svelte         # glyph matrix + trusted-device seal
│   ├── DeckDock.svelte         # RETURN TO DECK rail tab (all pages)
│   ├── ModulePanel.svelte      # cockpit card + scramble engine
│   └── QuickActionOrb.svelte   # command orb
├── lib/
│   ├── api.ts                  # gateway client (SIM fallbacks, LIVE routes)
│   ├── router.svelte.ts        # hash router
│   ├── gateState.svelte.ts     # gate phase / unlock state
│   ├── live.svelte.ts          # shared live engine (link, clock, feeds)
│   └── cockpit.svelte.ts       # module registry + focus state
└── routes/                     # one deep console per module
```

## Conventions

- **Honesty first** — nothing pretends to be live. Chips say `SIM` or `LIVE`.
- **Gateway-first API** — every client method tries the gateway, degrades to sim.
- **Reactivity rules** — effects never read a `$state` they write (plain mirrors for history); `bind:this` only into reactive containers.
- **No dead files** — anything in `src/` is wired. `.bak`/`*_before_*` variants are never committed.

---

## License / notice

Patent pending — USPTO #63/915,788. Private source.
