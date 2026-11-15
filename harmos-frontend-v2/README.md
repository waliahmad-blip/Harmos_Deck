# HARMOS

**Sovereign intelligence OS — one gate, two lanes.** Receipts carry ML-DSA-87 signatures. The system is not yet post-quantum end to end: SHA-256 digests remain in code (D140, D162; conforming change pending, D163 item 4), and the zkML proof is BN254, not post-quantum.

`v3.1.0` · Svelte 5 + Vite · USPTO #63/915,788 · Private source

---

## What this is

HARMOS is a single-operator sovereign AI infrastructure, served as one static frontend (`harmos-frontend-v2`) plus one FastAPI verification gateway. The frontend ships **two lanes** behind the same sovereign lock:

- **Lane 1 — The Deck + The Bazar** (`harmos.ai`): the Q-Deck command console — governance, intelligence, creation, security, transport, economy, attestation and fleet — and the **Bazar**, a sovereign marketplace floor rendered in 31 unique design motifs.
- **Lane 2 — Ask** (`#/ask`): the consumer trust plane. Ask anything; answers come back sealed by the verification gateway, with a live trust strip (verifications sealed · cache-hit share · appeals overturned) served from the gateway — never mocked.

Every surface stays honest about its state: `SIM` when simulated, `LIVE` when served by the gateway. The Bazar wall is deliberately bare until real notices are pinned — zero placeholder listings.

---

## The gate

- **Boot sequence** — four-beat sovereign story; click through to the lock.
- **Glyph matrix** — a 12-glyph lock. The sovereign sequence is **not in this repository**; it is issued offline to the operator. After one correct entry the machine is **sealed** into the browser (`localStorage`), and every later launch from that address opens the deck without re-entry. Access from any other address still demands the sequence.
- `#/ask` and the verification routes bypass the story gate by design — the trust plane is public-facing.

To re-arm the lock on a sealed machine, run in the browser console:

```js
localStorage.removeItem("harmos.trusted-device");
```

## Routes

| Route | Console |
|---|---|
| `/` | Landing — hero, live status strip |
| `/cockpit` | Q-Deck command grid, focused-module overlay |
| `/synod` | Governance |
| `/oracle` | Semantic intelligence |
| `/genesis` | Agent/sandbox creation — WASM spawn, fuel metering |
| `/citadel` | Security — TEE attestation, PCR registers |
| `/conduit` | Transport — mesh, KEM roundtrip, BFT, sanitizer |
| `/machina` | Economy — passports, channels, order book, SLA |
| `/stamp` | Attestation — certificates, revocation |
| `/fleet` | Orchestration — fleet management |
| `/auth` `/studio` `/explorer` | Secondary consoles |
| `/bazar` | The Bazar — 31 motifs, gateway status strip, notice wall |
| `/ask` | Lane 2 — consumer trust plane |

(Hash router: `#/cockpit`, `#/bazar`, `#/ask`, …)

Every deck page carries a **RETURN TO DECK** rail tab on the left screen edge.

---

## Deploy map

| Surface | Path |
|---|---|
| `harmos.ai` | Netlify — auto-deploys from `Harmos_Deck` `main` |
| `api.harmos.ai` | cloudflared tunnel → `127.0.0.1:8002` (`harmos-gateway.service`, systemd) |
| Frontend repo | `github.com/waliahmad-blip/Harmos_Deck` — branch `main` |
| Backend repo | private remote `harmos-gateway-live` — branch `master` |

## Documentation

```
PROJECT-BLUEPRINT.md  ← the ONE consolidated blueprint (repo root — the only copy)
docs/
├── blueprint/    PHASE-0-DECISIONS · Lane-1 / Lane-2 roadmaps · setup
├── phases/       Phase 10–14 build logs
├── audits/       HARMOS-DEEP-AUDIT · DEEP-AUDIT-BAZAR
├── design/       PHASE-24-BAZAR-DESIGN-MENU
└── HARMOS-USER-GUIDE.md
```

`PROJECT_STATUS.md` at the root is the living resume reference — current build, open items, standing rules.

---

## Tech stack

- **Svelte 5** — runes (`$state` / `$derived` / `$effect`)
- **Vite 6** · **TypeScript** strict — build gate: `svelte-check` 0 errors / 0 warnings
- **Zero UI dependencies** — CSS keyframes + inline SVG only; component-scoped keyframes, no globals
- Hash router (`src/lib/router.svelte.ts`)
- FastAPI verification gateway (`:8002`), additive-only API contract (`src/lib/api.ts`)

## Design systems

| Lane | Tokens |
|---|---|
| Deck | Void `#020406` · sacred triad — cyan `#00e5ff` / violet `#a855f7` / amber `#f59e0b` · Orbitron + JetBrains Mono |
| Bazar | Void `#020406` · Sovereign Gold scale · Silk Physics motion tokens (`--silk-1..4`) |

`prefers-reduced-motion` is respected across all animations.

---

## Getting started

```bash
npm install
npm run dev        # http://localhost:5173
```

Other scripts:

```bash
npm run check      # svelte-check only — the build gate
npm run build      # type-check + production build → dist/
npm run preview    # serve the production build
```

Point the API layer at a gateway directly:

```bash
VITE_API_URL=http://127.0.0.1:8002 npm run dev
```

## Conventions

- **Honesty first** — nothing pretends to be live. Chips say `SIM` or `LIVE`; no mock is ever presented as real data.
- **Gateway-first API** — every client method tries the gateway, degrades to sim.
- **Reactivity rules** — effects never read a `$state` they write; `bind:this` only into reactive containers.
- **No dead files** — `.bak` / `*_before_*` variants are never committed.
- **Secrets** — `.env` only; never committed, never written into docs.

---

## License / notice

Patent pending — USPTO #63/915,788. Private source.
