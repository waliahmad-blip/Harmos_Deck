# HARMOS Q-DECK — FRONTEND DEEP AUDIT + FRONTEND-AI WIRING PROMPT

Snapshot: 2026-12-23 · repo `harmos-frontend-v2` · produced from read-only probes
(route inventory, `api.*` usage map, raw-`fetch` scan, backend route list).
This audit changed no code.

---

## 0. HARD SCOPE FENCE — THE FRONTEND AI MUST OBEY THIS FIRST

**MAY edit (frontend only):**
- `harmos-frontend-v2/src/**`
- `harmos-frontend-v2/scripts/**`
- `harmos-frontend-v2/docs/**`
- `harmos-frontend-v2/index.html`, `vite.config.ts`, `package.json` (scripts only)

**MUST NOT touch, read-modify, format, or "fix":**
- `harmos-backend/**` — **never**
- `harmos-kun-rs/**`, `harmos-kun-cuda/**` — **never**
- `harmos-backend/dev/kun/**` (records, figure JSON, KATs) — **never**
- `harmos-backend/tests/test_identity_funnel.py`, `harmos-backend/tests/test_synod_live.py` — **never**
- any soundness number, any claim string, any gate

**If a screen needs a backend change: DO NOT MAKE IT.**
Write it under "BACKEND REQUESTS" in your report and stop on that item.

---

## 1. STACK + BOOT CHAIN (verified)

Svelte 5 + Vite 6, TypeScript, `three` + `gsap` only.
`index.html` → `src/main.ts` → `App.svelte`.
`App.svelte` owns the screen map (`SCREENS: Record<string, Lazy>`, ~30 entries,
dynamic `import()` per screen) and the **observer-mode gatekeeper**:
- default posture is LOCKED; a capture-phase handler swallows any ACTION click
  that is not tagged `[data-nav]`, `a[href^="#"]`, `a[target="_blank"]`, `[data-tour-ui]`
- `BootSequence` → `GateLock` / `LockOverlay` → `Landing`
- cold start with no session renders the deck **read-only** until `unlock`
Vite proxies `/v1`, `/healthz`, `/api` → `http://127.0.0.1:8002`.

## 2. THE SEAMS (verified)

- **`src/lib/api.ts` is THE single API seam** (comment in-file: "this file is the
  ONLY place raw fetch() is allowed"). Base: `VITE_API_URL` ?? same-host.
  WS: `wsStream()` → `/v1/ws/live`. Export surface includes `login`, `getHealth`,
  `getFleetStatus`, `getUsage`, `getReceipts`, `evaluate`, `request`, token
  get/set/clear, `uploadPut`.
- **`src/lib/ask.api.ts` is a SECOND seam** for the Ask product with its own
  base resolution (`__ASK_API_BASE__` → `VITE_API_URL` → same-host).
- **`src/lib/live.svelte.ts`** owns provenance: `live | sim | mock`, WS +
  polling through `/v1/ws/live` and `/v1/conclave/telemetry`, `/healthz` probe.
- **`src/lib/mock.ts`** is the offline fallback — every mock surface must be
  labelled; a mock row must never assert evidence.

## 3. ROUTE INVENTORY — 68 screens (verified list)

Core: `Landing`, `Auth`, `Cockpit`, `Studio`, `Explorer`, `OperatorProfile`,
`Codex`, `TreesView`, `VerifyHome`, `ProofCheck`, `ProofForge`, `Waitlist`
Modules: `SynodModule`, `OracleModule`, `GenesisModule`, `CitadelModule`,
`ConduitModule`, `MachinaModule`, `StampModule`, `FleetModule`, `SentinelModule`,
`VerdictModule`, `CustodianModule`, `HeraldModule`, `AgoraModule`,
`MarketplaceAdmin`
Ask: `ask/AskHome`, `ask/AnswerCard`, `ask/AskWatchtower`, `ask/EvidenceDrawer`,
`ask/PublicReceipt`, `ask/RepairBlock`, `ask/VerdictStrip`
Bazar (largest surface): `bazar/BazarApp`, `EnterGate`, `Join`, `Square`,
`ListingCard`, `SellListing`, `EditListing`, `DealsInbox`, `DealRoom`,
`DealInvite`, `DisputeRoom`, `AppealRoom`, `CourtDocket`, `FlagsCabinet`,
`FlagDetail`, `RealmPage`, `RealmDashboard`, `RealmDisputes`, `RealmRoster`,
`RealmStudio`, `RealmWidgets`, `FoundRealm`, `HeraldPassport`, `MyPassport`,
`ProfileEdit`, `SettingsPage`, `SentinelConsole`, `SynodBench`,
`DelegationBundle`, `ObserverVeil`, plus widgets `bazar/w/{ChainRiver,CourtReveal,DropZone,TrustTags,VerdictBadge,WardConstellation}`

## 4. WIRING MATRIX — evidence from the probe (VERIFIED means seen in the grep)

| screen | api.* used | direct fetch | status |
|---|---|---|---|
| `Auth` | `api.login`, `api.request`, `api.setToken` | — | **WIRED** (sign-in path) |
| `FleetModule` | `api.getFleetStatus`, `api.hasToken` | — | **WIRED** (partly) |
| `MarketplaceAdmin` | `api.request` | — | **WIRED** (partly) |
| `SentinelModule` | `api.request` | — | **WIRED** (partly) |
| `Studio` | `api.request` | — | **WIRED** (partly) |
| `Waitlist` | `api.request` | — | **WIRED** (partly) |
| `OperatorProfile` | `api.setToken/clearToken/hasToken` | — | session only — verify profile read |
| `CitadelModule`, `MachinaModule`, `SynodModule` | `api.hasToken` only | — | **gate only** — verify data calls |
| `Explorer` | imports `api.ts` only | — | **verify** |
| all other ~58 screens | — none — | — | **NEEDS-CHECK**: store-mediated or static |

**Direct `fetch()` outside the seam (violations):**
`src/components/ConsistencyPanel.svelte` (`/v1/trees`),
`src/components/GateLock.svelte` (`/healthz`, `/v1/auth/glyph/verify`),
`src/components/HarmosAgent.svelte` (`/v1/presenter/*`),
`src/routes/bazar/Join.svelte`.

## 5. GAPS, PRIORITISED

**P0 — blocks boot / auth / money**
1. Trace every LOCKED→unlocked transition; confirm `GateLock` fail-closed path
   and that `GateLock`'s raw fetch paths go through the seam (see P1-1).
2. `Auth` token lifecycle: `setToken/clearToken/hasToken` across reload;
   confirm no screen renders "authenticated" on a stale token.

**P1 — the deck shows something that is not live data**
3. The four raw-`fetch` components bypass token handling + base-url contract.
   Route them through `api.ts` (or `ask.api.ts` where it is the Ask product).
4. ~58 screens show **no** `api.*` call. For each: find its store, confirm the
   store calls the backend, confirm the screen labels provenance
   (`live | sim | mock`) and never renders a mock row as evidence.
5. Backend has ~200 routes (billing, custodian, sentinel, fleet, genesis,
   machina, stamp, conduit, citadel, oracle, verdict, herald, agora, synod,
   studio, waitlist, bazar, trees, proof, marketplace, ask, agent, presenter,
   ws, receipts) — build the reverse map **route → screen** and list every
   backend endpoint with **no** screen consuming it.

**P2 — polish**
6. `mock.ts` fallback labelling; `plain-language-scan` clean; motion registry.
7. `ask.api.ts` duplicate seam: keep, but document the boundary.

## 6. THE KUN SURFACE (missing entirely today)

`grep -ri kun src` hits only `src/lib/api-contract.ts`. There is **no KUN
screen** in the deck.

Backend contract (already live, do not change):
- `GET /v1/kun/claim-status` → registry-derived rows; for `KUN-Q300-EXP`
  `status: "NOT_CERTIFIABLE"`, reason contains **"claim withdrawn"**,
  `verifier_gate: "batched_v4.batched_verify_v4"`.
- ceilings: `v4_quantum_ceiling_bits` (assumed) and
  `v4_measured_quantum_ceiling_bits` (read live from registry; LAST KNOWN fallback in `src/lib/kunNumbers.ts`), plus
  `q300_allowlist_blocker` (non-null string).

**COPY RULES (non-negotiable):** the KUN panel must state, verbatim in
substance: *"Figure published: read from live registry (or `src/lib/kunNumbers.ts` LAST KNOWN fallback). Claim withdrawn: the
capacity-2048 sponge margin, the v4 query-index derivation audit and the
batched-layer proofs are open."* It must **never** render a certified-looking
certified ceiling claim, and must never hide `NOT_CERTIFIABLE`.

## 7. THE PROMPT — COPY THIS TO THE FRONTEND AI

> You are the frontend engineer for HARMOS Q-DECK (Svelte 5 + Vite, repo
> `harmos-frontend-v2`).
>
> **You may only change files inside `harmos-frontend-v2/`. You must NOT edit,
> format or "fix" anything in `harmos-backend/`, `harmos-kun-rs/`,
> `harmos-kun-cuda/`, or any file outside `harmos-frontend-v2/`. If something
> requires a backend change, write it under "BACKEND REQUESTS" and move on.**
>
> Task, in order:
> 1. For EVERY screen in `src/routes/**` (list in §3 of the audit file), produce
>    a line in `docs/FRONTEND_WIRING_MATRIX.md`: screen → store(s) → `api.*`
>    method → backend path → **WIRED / MOCK-ONLY / MISSING / DIRECT-FETCH**.
>    Use the audit file §4 as the starting evidence and verify each line by
>    reading the code — never mark WIRED without a call path.
> 2. Remove every raw `fetch()` outside `src/lib/api.ts` and
>    `src/lib/ask.api.ts` (`ConsistencyPanel`, `GateLock`, `HarmosAgent`,
>    `bazar/Join`) by routing them through the seam.
> 3. For every screen that shows data: ensure loading / empty / error state and
>    a visible provenance chip (`live | sim | mock`). A mock row must never
>    look like evidence.
> 4. Add the KUN screen wired to `GET /v1/kun/claim-status`, with the copy rules
>    of §6 exactly. It must show `NOT_CERTIFIABLE` and "claim withdrawn".
> 5. Keep `npm run check` green. Do not weaken or delete any check in
>    `scripts/*.mjs`.
>
> **Definition of done:** `npm run check` exits 0; `npm run build` succeeds;
> the wiring matrix file exists and has one row per screen; no `TODO`/`FIXME`
> introduced; no raw `fetch` outside the two seams; no file outside
> `harmos-frontend-v2/` modified (`git status --porcelain` proves it).
>
> Report back: the matrix, the list of screens you could not wire, and the
> BACKEND REQUESTS list. Nothing else.

## 8. COMMANDS THE FRONTEND AI MAY RUN

```bash
cd harmos-frontend-v2
npm run check          # svelte-check + tsc + all node --test gates
npm run build          # must succeed
git status --porcelain # must show ONLY harmos-frontend-v2/ paths

---

## 9. ADDENDUM — the checks that will police your change (read before editing)

`npm run check` is not a typecheck: it is svelte-check + tsc + ~30 `node --test`
scripts. The ones that bite when a NEW screen is added:

- `single-router.test.mjs` — exactly ONE router. Do not add a second.
- `route-resolution.test.mjs`, `deep-link.test.mjs`, `join-deeplink.test.mjs` —
  URL/hash resolution contracts. Reuse the existing resolver.
- `nav-reachable.test.mjs` — **every screen must be reachable from the nav**. A
  new KUN screen needs an entry in `DeckDock.svelte` / `ModuleDock.svelte` /
  `ModuleGrid.svelte`, or this test fails.
- `module-coverage.test.mjs` — every module must have a screen.
- `plane-coverage.test.mjs`, `landed-integrity.test.mjs` — plane/landing integrity.
- `behavior-render.test.mjs`, `interaction.test.mjs` — screens must actually
  render and respond under happy-dom.
- `motion-registry-check.mjs` — any new animated component must be registered in
  the motion registry.
- `evidence-ratchet-check.mjs` — evidence components are a RATCHET: never reduce.
- `plain-language-scan.mjs` (+ its test) — copy style gate. The KUN copy must pass it.
- `token-purity.test.mjs` — the token lives only in the sanctioned place; a new
  screen must not stash it anywhere else.
- Also in `check`: `boot-state`, `boot-status`, `ceremony-errors`, `ceremony-form`,
  `webauthn-codec`, `escrow-paths`, `withdrawal-cosign`, `mldsa-key`,
  `speech-text`, `news-shape`, `proof-forge`, `proof-verdict`, `freshness`,
  `evidence-components`, `upload-hash`, `backend-sync`, `global-polish`,
  `dms-access`, `f8-wiring`, `identity-events`, `identity-ledger-mount`,
  `ask-refusal`, `bazar-routes`, `marketplace-grade`.

Audit scripts present but NOT in `check` — read them before touching their area:
`scripts/deep-audit.mjs`, `scripts/digest-refusal-audit.mjs`,
`scripts/public-verify-audit.mjs`, `scripts/seal-claim-audit.mjs`,
`scripts/live-smoke.mjs`.

THREE SEPARATE AUTH/SESSION SURFACES — do not cross them:
1. **deck**: `GateLock` + `LockOverlay` + `api.setToken/hasToken/clearToken`
2. **bazar**: `src/lib/bazarSession.ts` + `EnterGate`/`ObserverVeil`/`Join`
   (its own session; `Join.svelte` is one of the raw-`fetch` offenders)
3. **ask**: `src/lib/ask.svelte.ts` bridges the `BAZAR_SESSION_KEY`
   localStorage record into `askApi.setHeraldToken`

The KUN screen must: read `GET /v1/kun/claim-status` through `api.ts` (not raw
fetch), show `NOT_CERTIFIABLE` + "claim withdrawn", render the figure (live if exposed, else `src/lib/kunNumbers.ts` LAST KNOWN) and
the live measured ceiling, and state the three open items (capacity-2048 sponge
margin, v4 index-derivation audit, batched-layer proofs). It must not render any
certified-looking ceiling claim.

If a `KunClaims.svelte` exists anywhere in the repo, reuse it; do not create a
second component with the same purpose.

---

## 10. PATHS, PORTS, RUN COMMANDS — exact

Repo root: `/data/Omen/AI_Projects/Harmos AI`
Frontend (the ONLY tree you edit): `/data/Omen/AI_Projects/Harmos AI/harmos-frontend-v2`
Backend (READ-ONLY for you):       `/data/Omen/AI_Projects/Harmos AI/harmos-backend`

**PORTS**
- frontend dev/preview: **3001** (`vite.config.ts` `server.port: 3001`;
  `preview --host 0.0.0.0 --port 3001 --strictPort`)
- backend gateway: **8002** — the Vite proxy forwards `/v1`, `/healthz`, `/api`
  to `http://127.0.0.1:8002` (with `ws: true` for `/v1`)
- HTTPS is enabled for the LAN preview from `~/.config/harmos/tls/harmos-frontend.{key,crt}`
  (the microphone needs a secure origin). Never copy the cert into the repo.

**RUN**
```bash
cd harmos-frontend-v2
npm run dev        # vite on 3001, proxying to 8002
npm run check      # svelte-check + tsc + ~30 node --test gates  (the arbiter)
npm run build      # build = npm run check && vite build
WATCH OUT

harmos-frontend-v2/backend/ is a FRONTEND-SIDE folder (deploy functions).
It is NOT the Harmos backend. Do not confuse them; do not "sync" them.
netlify.toml carries the deploy/redirect rules — a new route must survive
the SPA fallback there too.
harmos-frontend-v2/src/lib/api.ts base = VITE_API_URL ?? same-host (so in
dev the Vite proxy is the path to 8002). ask.api.ts resolves its base
separately (__ASK_API_BASE__ → VITE_API_URL → same-host).
11. THE TREE / MERKLE SURFACE (what exists, and what you may NOT invent)
The backend keeps an append-only Merkle audit ledger; receipts are leaves.
The frontend never computes a root and never claims a verified root — it
displays what the backend returns and verifies inclusion proofs with the
existing codec.

Screens that already touch trees / Merkle:

src/routes/ProofCheck.svelte, src/routes/VerifyHome.svelte,
src/routes/ProofForge.svelte — receipt / proof verdict surfaces
src/routes/TreesView.svelte — the tree view
src/routes/ask/PublicReceipt.svelte + ask/EvidenceDrawer.svelte — public
receipt + evidence drawer (evidence roots, receipt hash)
src/components/ConsistencyPanel.svelte — calls fetch("/v1/trees")
directly (violation, see P1-3)
src/routes/bazar/w/ChainRiver.svelte — bazar chain/leaf visualization
Backend endpoints in this family (READ-ONLY, do not change):

GET /v1/trees — tree state used by ConsistencyPanel
GET /v1/merkle/status — ledger root / tree state
GET /v1/proof/summary — ledger counts, roots, signer probe
GET /v1/receipts/{receipt_id}/merkle-proof — receipt inclusion proof
GET /v1/conclave/receipts/{receipt_id}/merkle-proof — same for conclave
GET /v1/chronicle/merkle-dag — the chronicle Merkle-DAG
GET /v1/sentinel/slashing/merkle-root — slashing tree root
GET /v1/query/{query_id}/evidence — ask evidence root/leaves
GET /v1/verify/{receipt_id} and GET /v1/proof/{receipt_id} — public verify
Codec / rules already in the repo:

scripts/rfc6962.test.mjs — RFC 6962-style inclusion + consistency proof
codec. Reuse it; do not write a second Merkle verifier.
src/lib/verifyProof.ts — the proof-verdict copy filler
scripts/proof-verdict.test.mjs, scripts/public-verify-audit.mjs,
scripts/seal-claim-audit.mjs — the audit scripts around this area.
Rules: show roots as hex from the API; show "inclusion verified" ONLY after
the codec passes on a proof the API returned; never render a mock tree as
evidence (provenance chip must say live | sim | mock); never claim a root was
"recomputed client-side".

12. THE FULL BACKEND ENDPOINT FAMILIES (map every screen against this)
agent · appeals · auth (api-keys, audit-log, me, permissions, sessions) ·
billing (plans, usage, invoices, subscriptions, sovereign-pool, staking,
metering) · capability · chronicle · citadel (attestation, audit, drbg, entropy,
gf256, pcr, puf, seal, zeroize) · conclave (escrow, forensics, receipts,
telemetry, scenarios, metrics, health) · conduit (peers, topology, kademlia) ·
consistency · cosigners · deals & disputes & evidence (bazar core) · escrow ·
events · fleet (agents, audit-trail, blast-radius, canary, circuit-breakers,
invariants, mesh, nodes, snapshots, status) · genesis (sandboxes, wasm, wasi,
benchmark, engine, memory, syscalls) · health · herald · keys · listings ·
machina (channels, exchange, passports, sla, standard, stats, telemetry) ·
manifest · mcp · merkle/status · meta (engine, health, policy, schema-report,
verdict-legend) · models · notifications · oracle (route, epistemic, rag,
cache, drift, risk-tiers, topology) · policies · precedents · presenter
(health, speak, ask, transcribe) · proof · query · realms · receipts · sentinel
(anomalies, circuit-breaker, containment, dead-mans-switch, flags, heartbeats,
metrics, quarantine, slashing, staking, status, tpm, treasury, wards, watchdog) ·
signers · stamp (escrow, fx, status, twins, verify) · stats · studio · summary ·
uploads · verdicts · verify · waitlist (join, stats, ticket, cohorts, pow,
leaderboard, analytics, faq, export, health, webhooks) · ws (channels, clients)
· ask · trees · marketplace · kun/claim-status

Screens with NO api.* call today must be traced: if a store feeds them, the
matrix row says so; if nothing feeds them, the row says MISSING.

---

## 13. HOW YOU WORK — DELIVERY PROTOCOL (read BEFORE answering anything)

You have **no shell**. The human runs every command and pastes the output back.
You never assume a result you have not seen.

1. **ONE big block per step.** A step is: preflight (git HEAD + clean tree) →
   read-only audit → the plan → pre-write syntax check → write → focused test →
   `npm run check` → `git diff --stat` → **commit**. No fragments.
2. **Never put `exit`, `set -e` or a bare `cd` in an interactive shell block.**
   Write the step to a file, syntax-check it, then run it:
       cat > /tmp/fe_step.sh <<'OUTER'
       ... the step ...
       OUTER
       bash -n /tmp/fe_step.sh && bash /tmp/fe_step.sh
   and the outer block ends with `true`.
3. **Every block carries its own rollback.** At the top record
   `HEAD_BEFORE=$(git -C "$R" rev-parse --short HEAD)`; put
       rollback() { git -C "$R" checkout -- <paths>; rm -f <new files>; }
   in the block and call it on EVERY failure path. Hard fallback:
   `git reset --hard $HEAD_BEFORE`.
   **NEVER** `git clean -fdx` (it deletes `node_modules`), never `rm -rf src`,
   never `--force` push, never amend a pushed commit.
4. **Never assume a test passed.** Commands that may exit non-zero by design get
   `|| true`; read the log. Anything long prints a start time and a
   `tail -f /tmp/<log>` path (`npm run check` is long).
5. **Wait for the pasted output before the next step.** If a step aborts: say so,
   keep the count honest, fix the WHOLE class in one pass — no repeat loops.
6. **The human's tree is never left dirty by a failed step** — rollback restores
   byte-exact and removes new files.
7. **Do not close, kill, `exec` or restart the human's terminal**, and do not
   background a process whose end you cannot see.
8. Verify before you claim: read the file you are about to change; never mark a
   screen WIRED without a call path you have seen.

## 14. WHAT YOU REPORT BACK (fixed format, every step)

- **STEP n** — files changed, what the verification said (counts).
- **WIRING MATRIX** rows that changed (screen → store → api method → backend path → verdict).
- **BACKEND REQUESTS** — anything that needs a backend change (you never make it).
- **WHAT I COULD NOT WIRE** — and why.
- **ROLLBACK** — the HEAD before the step that just landed.

## 15. DEFINITION OF DONE (frontend only, one place)

- `npm run check` exits 0 and `npm run build` succeeds.
- `docs/FRONTEND_WIRING_MATRIX.md` exists, one row per screen listed in §3.
- No raw `fetch()` outside `src/lib/api.ts` / `src/lib/ask.api.ts`.
- No new TODO/FIXME; every data screen has loading / empty / error + provenance chip.
- The KUN screen reads `GET /v1/kun/claim-status` and renders: `NOT_CERTIFIABLE`,
  "claim withdrawn", figure via live registry / `src/lib/kunNumbers.ts` LAST KNOWN, measured ceiling via live registry, and the three
  open items (capacity-2048 sponge margin, v4 index-derivation audit,
  batched-layer proofs). It must not render a certified-looking claim.
- `git status --porcelain` shows ONLY `harmos-frontend-v2/` paths.
- One commit per step, with the previous HEAD written down for rollback.
