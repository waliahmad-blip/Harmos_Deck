> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

> RETIRED 2026-11-13 (D125). Workflow authority: docs/collab/HANDOFF.md + ledger Appendix G/H. Retained for provenance and the stage audit. Do not execute.

# HARMOS — BLUEPRINT v2

**Status:** DRAFT — awaiting Gate B1 approval
**Compiled:** 2026-10-30
**Supersedes:** `harmos-frontend-v2/PROJECT-BLUEPRINT.md` (2026-10-20) and
`docs/history/audit-2026-10-07/PROJECT-BLUEPRINT-2026-10-12-SUPERSEDED.md`.
Both are retained as history and are marked SUPERSEDED.
**Authority:** HARMOS MASTER LEDGER v1.0. Where this document and the Ledger
disagree, the Ledger wins until amended by a dated decision entry (§16.10).

---

## 1. What HARMOS is

HARMOS is a receipt system for the machine economy — the court, the notary, the
escrow, and the receipt for transactions between AI agents and physical goods.
An agent pays for compute; a container of roses crosses four borders and thirty
organisations. Both produce the same thing: a receipt sealed with a
post-quantum signature and chained into a daily fingerprint.That
fingerprint is anchored into Bitcoin's public record, so the proof outlives the
company. Anyone can verify any receipt, free, without an account, without
asking us. We do not ask you to trust us; we ask you to check us.

---

## 2. Current verified state

Measured on this machine, 2026-10-30. Every number below was produced by a
command in this session, not copied from a document.

| Fact | Value | How measured |
|---|---|---|
| Project root | `/data/Omen/AI_Projects/Harmos AI` | `pwd` |
| Backend of record | `harmos-backend/` | §3 |
| API routers | **26** | `api/v1/router.py:35-60` |
| Migrations | 6, head `0006_proxy_plane` | `ls migrations/versions/` |
| Backend lockfile | none | `ls uv.lock poetry.lock Pipfile.lock` |
| Python (backend) | 129 files / 84,356 lines | `find . -name '*.py'` |
| Database | `harmos.db` at **project root**, 1,748,992 B | `find . -name 'harmos.db*'` |
| Tables | 73 | `PRAGMA` |
| Journal mode | `delete` | `PRAGMA journal_mode` |
| Foreign keys declared | 0 | `pragma_foreign_key_list` |
| Execution receipts | 14, all void | `select count(*)` |
| Python runtime | 3.12.3, real venv | `pyvenv.cfg`, `sys.prefix` |
| cryptography | 50.0.2 | `import cryptography` |
| ML-DSA-87 signature | **4,627 bytes** | round-trip probe |
| ML-DSA-87 public key | 2,592 bytes | §3 |
| Frontend | Svelte 5.19 · Vite 6.1 · TS 5.7.3 | `package.json` |
| Svelte components | **95** | `find src -name '*.svelte'` |
| TypeScript files | **21** | `find src -name '*.ts'` |
| Route entries | 22 (3 prefix + 19 switch) | `App.svelte:85-121` |
| Test suites | **13** (8 in `tests/` + 5 at root) | `ls` |
| Forbidden PQ tokens | **31** | grep, Stage 1 baseline |
| Import-boundary violations | **0** | grep |
| default-secret placeholder | **5 locations** — all removed at Stage 0 | grep |
| Direct-Ollama `:11434` | **6 locations, 5 files** | grep |
| Git | commit `9559eb6`, tag `v0.0-baseline-pre-audit` | `git log` |
| Remote | `Harmos_Deck.git`, branch `baseline-v2` | `git ls-remote` |

**Running services:** `harmos-gateway.service` (:8002, loopback),
`harmos-frontend.service` (:3001), `cloudflared-harmos.service` (public tunnel
to `api.harmos.ai`). A separate `noorix-gateway.service` (:8100) hosts the
agent inference tier.

---

## 3. Corrections table

Every row is a claim that was overstated, with the measurement that corrects it.

| Old claim | Measured reality | Evidence |
|---|---|---|
| "21 routers" | **26** routers registered | `src/harmos/api/v1/router.py:35-60` |
| "108 Svelte files" | **95** | `find src -name '*.svelte'` |
| "26 TypeScript files" | **21** | `find src -name '*.ts'` |
| "Version control: NONE" | Two nested repos with live GitHub remotes | `harmos-backend/.git.pre-baseline`, `harmos-frontend-v2/.git.pre-baseline` |
| "Post-quantum signing works" | Library works (4,627 B verified); **the signer in code is simulated** | `src/harmos/lib/merkle.py:60-75` |
| "SEV-SNP attestation" printed at boot | No such mechanism exists | `src/harmos/main.py` boot log |
| "WASM sandbox" for agents | Does not exist; process isolation is Stage 8 | GENESIS module |
| "Immutable ledger" | SQLite, `journal_mode=delete`, **zero foreign keys** | `PRAGMA` probe |
| "ZK settlement proofs" | Zero artifacts — no `.onnx`, `.ezkl`, `.srs`, `vk.key` | `find` |
| "Bitcoin anchoring" | Zero `.ots` files | `find` |
| "706 endpoints" | Unlaunched; 26 routers, endpoint count unmeasured | — |
| "146 Python files / 86,963 lines" | 129 / 84,356 in `harmos-backend` alone | `find . -name '*.py'` |
| "168 documented panels" | 60 route components; 168 unverified | `find src/routes` |
| "Two routes" in `router.svelte.ts` | Two **values** (`path`, `raw`), not two routes | `src/lib/router.svelte.ts:1` |

**Confirmed, not corrected:** 6 migrations head `0006_proxy_plane`; no backend
lockfile; 13 test suites (8 + 5); Svelte 5 / Vite 6 / TS 5.7; 73 tables;
`journal_mode=delete`; zero FKs; 14 receipts; 4,627-byte signature.

---

## 4. Module status

Tags: `[REAL-VERIFIED]` · `[SIMULATED]` · `[REPLACEMENT-SCHEDULED: stage]` ·
`[PLANNED: stage]` · `[FORBIDDEN-UNTIL-BUILT]`

| # | Module | Plain name | Router | Status |
|---|---|---|---|---|
| 1 | SYNOD | The Review Board | ✓ | `[SIMULATED]` — signer fake |
| 2 | ORACLE | The Safety Check | ✓ | `[SIMULATED]` — signer fake; TEE rows need honest labels |
| 3 | GENESIS | The Safe Workspace | ✓ | `[REPLACEMENT-SCHEDULED: stage8]` — WASM claim false |
| 4 | CITADEL | The Digital Vault | ✓ | `[SIMULATED]` — duplicate signer class; software keys |
| 5 | CORE | The Master Fingerprint | — | `[REAL-VERIFIED]` Merkle SHA-256 [SUPERSEDED by D140/D162: SHA-512; code is SHA-256 = CONFLICT]; anchoring `[PLANNED: stage3]` |
| 6 | SENTINEL | The Automatic Safety Guard | ✓ | `[SIMULATED]` — many fake signature sites |
| 7 | VERDICT | Dispute Resolution | ✓ | `[SIMULATED]` |
| 8 | CUSTODIAN | Payment Protection | ✓ | `[PLANNED: stage6]` — no custody partner signed |
| 9 | STAMP | Proof of Physical Delivery | ✓ | `[PLANNED: pilots]` — PUF deferred |
| 10 | CHRONICLE | The Permanent Record | ✓ | `[SIMULATED]` |
| 11 | CONDUIT | The Private Network | ✓ | `[REAL-VERIFIED]` in-process WebSocket; p2p `[PLANNED]` |
| 12 | REALM | The Control Room | — | `[REAL-VERIFIED]` observability; ZK compliance `[PLANNED]` |
| 13 | MACHINA | Agent Banking & Identity | ✓ | `[PLANNED: stage6]` |
| 14 | FLEET | Emergency Controls | ✓ | `[SIMULATED]` |
| 15 | HERALD | Connect to Your Business Tools | ✓ | `[REAL-VERIFIED]` outbox (0005); signed connector `[PLANNED: stage7]` |
| 16 | AGORA | The Marketplace | ✓ | `[PLANNED]` — tables exist, 0 rows |
| — | Bazar | the verified marketplace | ✓ | `[REAL-VERIFIED]` 26-screen UI; escrow `[PLANNED: stage6]` |
| — | Ask | verify anything, free | ✓ | `[REAL-VERIFIED]` UI; real proofs `[PLANNED: stage3]` |

**CORE and REALM have no router.** They are internal subsystems, not API
surfaces. That is a fact, not an omission.

---

### 4.0 · The four frontend gates — the doors, above the planes

The planes are the system's modules (the 18-plane registry). The GATES
are the frontend's four doors — measured in App.svelte, canon in
ROADMAP §2 and QDECK-CONCLAVE §2z:

| Gate | Route | What it is |
|---|---|---|
| 1 · DECK | boot → observer deck → unlocked deck | the control room (REALM's surface) |
| 2 · BAZAR | `/bazar` — a floor, not a page | the verified marketplace: B2B/B2C/C2C |
| 3 · ASK | `/ask` — Lane 2 | verify the truth of AI answers — any model's answer graded with evidence and a receipt |
| 4 · VERIFY | `/verify/:id` — Lane 1 | the receipt gate: the world verifies receipts anchored on Bitcoin |

Not to be confused with the completion Gates 1–5 in §5 (those mark when
claims become true). The four DOORS exist today: deck, bazar, ask,
verify — all built, zero anchors so far.

### 4.1 Public gateways — Bazar and Ask

Two surfaces sit on top of the 16 modules. They are not modules; they are the
doors the public walks through.

#### Bazar — the verified marketplace

The largest surface in the product: 35 frontend files, a 26-screen sub-router
owned by `BazarApp`, and its own backend router. Every `/bazar/*` path routes
into `BazarApp` (`App.svelte:88`), which owns the sub-router.

| Group | Screens |
|---|---|
| Entry | EnterGate · ObserverVeil · FoundRealm |
| Identity | MyPassport · HeraldPassport · ProfileEdit |
| Market | Square · ListingCard · SellListing · EditListing |
| Deals | DealRoom · DealInvite · DealsInbox |
| Disputes | DisputeRoom · AppealRoom · CourtDocket |
| Realm | RealmPage · RealmDashboard · RealmRoster · RealmStudio · RealmWidgets · RealmDisputes |
| Trust | FlagsCabinet · FlagDetail · SentinelConsole · SynodBench · SettingsPage |
| Widgets (`w/`) | ChainRiver · CourtReveal · DropZone · MerkleRain · TrustTags · VerdictBadge · WardConstellation |

**Status:** `[REAL-VERIFIED]` UI — 26 screens render. Escrow `[PLANNED: stage6]`.
Dispute path `[PLANNED: stage6]`. Fee record `[PLANNED: stage6]`.
**Gate:** one Bazar deal completes with real escrow states + real receipt +
real fee record + real dispute path (Stage 6).

#### Ask — verify anything, free

The flagship demo surface. `/ask` and `/ask/c/:id` render **outside** the deck
shell — no boot wall, no observer gate (`App.svelte:93`). `/verify/:id` is the
public proof page (`App.svelte:96`).

**Status:** `[REAL-VERIFIED]` UI. Real proofs `[PLANNED: stage3]`.
**Gate:** a stranger verifies a receipt end-to-end on the public site, zero
help (Gate 5).

## 5. Claims matrix

| Public claim | Status today | Gate that makes it true |
|---|---|---|
| "Quantum-proof signatures" | SIMULATED | **Gate 1** |
| "ZK settlement proof" | PLANNED | **Gate 2** |
| "Bitcoin anchoring" | PLANNED | **Gate 3** |
| "Free public verification" | UI real, proofs fake | **Gate 3** |
| "CI-gated honesty" | No CI | **Gate 0** |
| "Published audit" | Report exists, unpublished | **Gate 5** |
| "Genesis receipt #15" | Does not exist | **Gate 1** |
| "Escrow" | Demo only | **Stage 6** |
| "Agent passports" | PLANNED | **Stage 6** |
| "Physical binding (STAMP)" | PLANNED | **Pilots** |
| "Sovereign deployable" | Loopback only; public tunnel suspended until Gate 1 | **Gate 5** |

No claim ships ahead of its gate (§16 rule 1).

---

## 6. Roadmap, stages 0–4

| Stage | Deliverable | Gate | Tag |
|---|---|---|---|
| 0 | Lockfile, CI, secrets purge, 13-suite baseline, one launch chain | CI green from clean clone | `v0.1.0` |
| 1 | One real ML-DSA-87 signer; 14 receipts flagged; Genesis #15 | Suite green, zero forbidden tokens | `v0.2.0` |
| 2 | ZK conservation circuit + committed `vk.key` + `/verify/*` | Stranger verifies from artifacts alone | `v0.3.0` |
| 3 | Epoch Merkle root + OpenTimestamps + Ask verify panel | Receipt → root → `.ots` → block height | `v0.4.0` |
| 4 | WAL, FK listener, threat model, docs pass, vault purge | Docs claims == code reality | `v0.5.0` |

---

## 7. How a stranger verifies

Written for three readers at once: an auditor, a court, and a teenager.

1. **Get the receipt id.** It is on the receipt, in the email, or on the slide.
2. **Open `harmos.ai/ask`.** No account, no cost, no email, nothing to install.
3. **Enter the id.** The page does five things, in order:
   - **Signature check** — the receipt's signature is verified against the
     public key committed in our repository. Not a key we hand you; the one in
     the code you can read.
   - **Fingerprint** — the page shows the master key fingerprint. Compare it to
     the one published on `harmos.ai`. If they differ, stop.
   - **Merkle path** — the receipt's hash is walked up to the day's root. Every
     step is shown, so you can recompute it yourself.
   - **Daily root** — the 32-byte fingerprint of that whole day.
   - **Bitcoin block** — the block height where that root was anchored, visible
     on `mempool.space`.

**What this proves:** the receipt existed, unaltered, at or before that block.
**What it does not prove:** that the underlying transaction was wise, legal, or
fair. We prove integrity, not judgement.

**The honest sentence:** receipts stay on our servers. The daily root is
embedded in a Bitcoin transaction. Each receipt carries a proof chaining it to
that root and to a block. We never say "receipts are stored on Bitcoin."

---

## 8. Naming system

Internal codenames are permanent and never change. Display strings are plain
and live in one dictionary (`src/lib/copy.ts`) plus a glossary
(`src/lib/glossary.ts`). Routes, API paths, database columns and patent
codenames never change — this is a display-layer rule only.

| Codename | Display |
|---|---|
| SYNOD | The Review Board |
| ORACLE | The Safety Check |
| GENESIS | The Safe Workspace |
| CITADEL | The Digital Vault |
| CORE | The Master Fingerprint |
| SENTINEL | The Automatic Safety Guard |
| VERDICT | Dispute Resolution |
| CUSTODIAN | Payment Protection |
| STAMP | Proof of Physical Delivery |
| CHRONICLE | The Permanent Record |
| CONDUIT | The Private Network |
| REALM | The Control Room |
| MACHINA | Agent Banking & Identity |
| FLEET | Emergency Controls |
| HERALD | Connect to Your Business Tools |
| AGORA | The Marketplace |
| Bazar | the verified marketplace |
| Ask | verify anything, free |

Numbers get translated, not just formatted: "4,627 bytes — longer than a page
of text."

---

## 9. Non-claims

We do not claim hardware attestation. We do not claim a WASM sandbox. We do not
claim on-chain verification. We do not claim hybrid channels. We do not claim
HSMs.

We do not claim SLH-DSA. Permanence is hash anchoring.

When any of these becomes true it will appear in the claims matrix above, with
a test that proves it.

---

## 10. Appendices

**A. Superseded documents.** `PROJECT-BLUEPRINT.md` (2026-10-20) and
`PROJECT-BLUEPRINT-2026-10-12-SUPERSEDED.md` are retained as history. Neither
is authoritative.

**B. Ledger additions found during Phase A.** Two nested git repos; the
`cloudflared-harmos` public tunnel; two named systemd units; `harmos.db` at
project root; live `/v1/agent/*` endpoints absent from the router inventory;
`/v1/agent/chat` failing silently with 200 OK; the `noorix-gateway` inference
tier; a WAL/FK listener present in code but not taking effect; duplicate docs
across two trees; six direct-Ollama call sites; executable bits on source
files; `code-server` running.

**C. Open questions.** `Harmos_Deck` visibility unverified. `BASE_MANIFEST.json`
entry count is 99, one message said 100. The `:3000` listener is unidentified.
## Stage 2 — ZK Conservation (declared scope)

Status: NOT STARTED. Defined here from the Ledger (F2, D02, Section 2) so the
plan exists before the code, per R8.

Goal: close F2 — EZKL is undeclared and unwired. Deliver real ZK artefacts,
not a hand-rolled proof system.

Scope:
1. Engine: EZKL (halo2/KZG, BN254) behind a router. Engine #1, not the only
   engine, and never described as post-quantum. The BN254 lifetime is finite
   and must be disclosed in the same breath as the claim.
2. Artefacts: a real circuit (.onnx), parameter set (.srs), a committed
   verifying key (vk.key) and a proof.json produced at build time. The Ledger
   records zero ZK artefacts today.
3. Contract: proofs cover liveness/conservation statements only. A ZK proof
   never substitutes for an ML-DSA-87 signature and never appears in a
   receipt binding.
4. Import boundary: runtime code must not import packages/crypto_core. That
   package is frozen research and stays unreachable from served paths; the
   gate must fail the build if the boundary is crossed.
5. Verification: a proof verifies against the committed vk, and a tampered
   proof is rejected. Both are tests, not assertions.

Out of scope: WASM sandbox (F3, deferred), SLH-DSA (not in the installed
library), chain anchoring (Stage 3).

Gate 2 exit criteria: artefacts exist in the repo, vk committed, the router
selects the engine by name, the import-boundary gate is green, proof and
tamper tests are green, and no public claim says post-quantum ZK.

## 11. Bitcoin anchoring procedure (summary of Ledger §13)

Receipts do NOT go on Bitcoin. The daily Merkle ROOT — one 32-byte
fingerprint of the whole day — is embedded in a Bitcoin transaction via
OP_RETURN using the OpenTimestamps standard. Each receipt carries an .ots
proof chaining receipt -> root -> block. Verification terminates inside a
Bitcoin block and is visible on mempool.space.

Calendars (at least two, free, trustless):
  alice.btc.calendar.opentimestamps.org
  bob.btc.calendar.opentimestamps.org

Confirmation wait: ~1-6h, worst ~24h. Then ots upgrade against a PRUNED
BITCOIN NODE (not a block explorer), and ots verify returns the attesting
block number.

Operational shape: scripts/anchor_epoch.py on cron; an anchors table with
proof columns; alarm when an epoch is unanchored >26h, raised through
SENTINEL and tested by a forged stale epoch.

Ask UI chain: receipt id -> signature verified -> key fingerprint -> Merkle
path -> root -> anchor block height.

Tag: v0.4.0-anchored.

## 12. Decision log (summary of Ledger §15; full text there)

D01 Cosmic framing as pattern library and naming only, never cryptography.
D02 EZKL as engine #1 behind a router; BN254 lifetime disclosed; permanence
    is hash anchoring; SLH-DSA deferred, not in the installed library.
D03 One real signer; all simulation classes deleted; anti-regression CI.
D04 Genesis Epoch ceremony: 14 receipts voided and flagged; #15 is first real.
D05 Abjad and symbolic numbers: Class A/B allowed, Class C forbidden.
D06 Blueprint before code; deck never outruns build; claims tied to CI.
D07 Raise set at 5M / 15M pre / 20M post; pre-build raise forbidden.
D08 Team structure: Noorish Co-Founder and CEO; Wali Founder and CTO.
D09 Forbes off slides until active.
D10 Harvard future tense only.
D11 Flaw story reframed as origin story: the ledger begins at receipt #15.
D12 Supply chain as market and pilot, never as shipped product.
D13 Final deck is 10 slides, pure content, email-standalone.
D14 Slogan approved, gated on Stage 3 anchoring being live.
D15 Deck ships only when /audit resolves, receipt #15 exists and Ask is live.
D16-D21 NOT RETRIEVED — read Ledger §15 directly before relying on them.
D22 STATE and resume protocol: STATE.yaml is the forward pan, execution-log
    the history pan; if it is not in STATE.yaml it never happened.
D23 Line floor retired as a number; battery plus anti-filler are the gates.
D24 Batch protocol: probe, fixes.json, check, apply, suite, one commit.
D25 Cross-AI consultation: STUCK means two failed attempts or a question the
    Ledger cannot answer; advisor answers are input, not authority.
D26 One-glance status: scripts/status.sh before any session first action.
D27 Field pilots.
D28-D29 T3 boundary: manual review for anything reachable from signing,
    verification or canonicalisation paths.
D30 Supremacy fixes: line floors struck, git is the version control authority,
    precedence split by reversibility, T3 boundary redefined.

## 17. Inference policy — LOCAL WEIGHTS ONLY (mandatory)

All model inference runs on this server against local weights served by Ollama
through noorix-gateway. No external inference API is used, ever.

Rules:
1. The only permitted inference route is noorix-gateway, reached through the
   local shim at http://172.28.0.1:8200/v1 (named config slot, no default,
   fail closed if unset).
2. Model weights are local. The base is noorix; model tags are set per agent
   (HARMOS_AGENT_MODEL in the systemd override).
3. Direct calls to Ollama on :11434 from application code are FORBIDDEN.
   They bypass the gateway, its auth, its rate limits and its audit trail.
   This is the Phase-A finding recorded as six direct-Ollama sites.
4. No hosted inference endpoint may serve HARMOS's own inference, in source,
   config or environment, and there is no cloud fallback even on failure.
   One exception only: proxy_service customer legs, where a customer's chosen
   provider is proxied on their behalf and the sealed receipt records which
   provider and model served the call.
5. A missing or unreachable local model is a hard error. It is never silently
   substituted with a remote one.

Enforcement: scripts/check_inference_boundary.py fails the build on any
external inference host or direct :11434 reference, allowlisted only for
proxy_service.py (customer legs) and synod_service.py (the egress detector).
Status: written but NOT yet wired into scripts/gate_check.sh — until that row
exists this policy is reviewed by hand, not enforced by CI.


---
> **2026-11-17 update:** `packages/crypto_core` was deleted by founder ruling. References above are historical. See `docs/adr/ADR-2026-11-17-crypto-core-deletion.md` (archive tag `archive/crypto_core-final`). Production crypto doctrine: `harmos.lib` single tree.
