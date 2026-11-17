# Harmos AI v4.0 — Project Manifest
> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.
# USPTO Provisional #63/915,788 (filed; utility not yet made)
# Updated: Phase 2B Repo Hygiene · Spectral Sovereign era

## Repository Structure (post-cleanup, 2026-09-24)
```
C:\Harmos AI\
├── apps/
│   └── gateway/          # THE runtime backend — FastAPI verification
│                         #   gateway (:8002, ~90 routes, API-only)
├── packages/
│   └── crypto_core/      # ML-DSA-87 signing, Merkle, zkML, Citadel
├── harmos-frontend-v2/   # THE production frontend — HARMOS Q-DECK
│                         #   Svelte 5 + TS + Vite + Three.js + GSAP
│                         #   Spectral Sovereign design system v4.1
├── harmos-backend/       # SPEC/blueprint backend (230 routes) — the
│                         #   authoritative API spec for Phases 11-14
│                         #   and the gateway parity roadmap. NOT runtime.
├── harmos-sdk/           # TypeScript SDK (npm)
├── harmos-sdk-python/    # Python SDK (pip)
├── harmos-infra/         # Kubernetes · Terraform · CI · k6
├── harmos-pitch/         # Investor materials
│   └── docs/             # HARMOS_MASTER_BLUEPRINT.pdf (data room asset)
├── docker-compose.yml    # gateway (:8002) + Q-DECK dist via nginx (:3000)
├── Dockerfile            # API-only gateway image (no legacy web payload)
├── launch.ps1            # unified launcher: gateway + Q-DECK + browser
├── run_gateway.py        # single-command gateway runner
├── ecosystem.config.js   # PM2 process definition
├── .github/workflows/ci.yml  # CI: 6 jobs (lint, typecheck, audit, migrations, test, docker)
└── README.md / CODE_STANDARD* (law lives in harmos-frontend-v2/)
```

## Removed in Phase 2B (recoverable via git history)
- `harmos-frontend/` — v1 React/Next prototype (superseded by Q-DECK)
- `apps/web/` — legacy static HUD (gateway now API-only)
- All `__pycache__/` caches, blueprint HTML + build script, launch.bat,
  stray dev logs

## Quick Start
1. `python -m uvicorn apps.gateway.main:app --port 8002` (or ./launch.ps1)
2. `cd harmos-frontend-v2 && npm install && npm run dev` → :3000
3. Production: `npm run build` in harmos-frontend-v2, then
   `docker compose up` (gateway :8002 + Q-DECK :3000)

## The Product
HARMOS Q-DECK — Quantum Command. Every tool call an autonomous agent
makes is intercepted by the 5-Agent Conclave, verified against live
ground truth, sealed with ML-DSA-87 post-quantum signatures, and designed to be anchored (zero anchors exist yet; ledger Appendix J)
into an append-only Merkle DAG, and governed by the Tri-Agent Synod
(Harmos · Noorix · Aegis — 2-of-3 quorum, Aegis holds unconditional
veto). Three sovereigns. One quorum. One standard.

## Architect
Wali Ahmad — Founder & Principal Sovereign Architect
USPTO Provisional #63/915,788 (filed; utility not yet made)

---
> **2026-11-17 update:** `packages/crypto_core` was deleted by founder ruling. References above are historical. See `docs/adr/ADR-2026-11-17-crypto-core-deletion.md` (archive tag `archive/crypto_core-final`). Production crypto doctrine: `harmos.lib` single tree.
