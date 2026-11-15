# PROJECT STATUS AUDIT — 2026-11-15

Status: **DRAFT FOR FOUNDER REVIEW. Not committed. Nothing in this document is a ruling.**

> UPDATE 2026-11-16 (corrections; the 2026-11-15 findings below are kept as measured on that date). Where this audit disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the 2026-11-16 Current State block), the ledger governs.
> - Current State block: replaced by an appended block at ledger Appendix J, because the ledger is append-only. The old block remains above it, marked superseded by that appendix.
> - Wire format v2: D-11 RESOLVED (D159), D-12 RESOLVED (D160), founder rulings 2026-11-16. Counts: 19 PREPARED, 4 NEEDS (D-8, D-13, D-16, D-21), 2 RESOLVED. D-95 RESOLVED (D149); D-83 form RESOLVED (D151).
> - Canon receipts: both signatures verify under the key in genesis_epoch (ledger F54, read-only, 2026-11-16). Ledger D160 clause 3 is corrected there.
> - SHA-512 is the rule for every HARMOS digest (D140, D162). Current code uses SHA-256 for receipt and Merkle digests and in the browser tree check. Conforming change pending (D163 item 4). Status: CONFLICT.
> - Freeze: criteria 1-4 NOT MET; 5 PARTIAL; 6 NOT MET.
Second pass 2026-11-15 (afternoon): fixes prepared and measured, all uncommitted. §0.4 lists every
status change since the first pass; rows below that changed are edited in place and say so.
Branch `stage1-real-pqc`, HEAD `8df0c1c`, plus the uncommitted working tree (23 entries in
`git status --short`, listed in §9).
Ledger read: `HARMOS_MASTER_LEDGER_v1.6.md`, 3,602 lines (header "Version 1.7 · Revised 2026-11-13").

---

## 0 · How this audit was done

### 0.1 Method
- **Read-only.** The ledger was split into three line ranges (1–1150, 1151–2300, 2301–3602).
  Each range was read in full by an audit subagent, which measured every checkable claim on disk.
- **Two further subagents** covered constraints C1–C27 and the phase documents, and ran a
  repo-wide "declared but never wired" sweep.
- **Repo untouched by the agents.** Each agent verified `git status --porcelain` was identical
  before and after its run.
- **Writes this session:** only the Part A edits (§8), this file, and the appendix folder
  `docs/collab/audit-2026-11-15/`.

### 0.2 Verdict vocabulary
| Verdict | Meaning |
|---|---|
| match | claim true on disk today |
| gap | claim false or incomplete today |
| stale | claim was true once and has since changed |
| no-evidence | claims done or verified, but nothing on disk or in git backs it |
| untestable | cannot be measured from disk; the artifact needed is named |

### 0.3 Agent-measured vs re-measured
The per-claim tables in the appendices are agent-measured. The main session re-measured the
items below itself. Where an agent and the main session disagree, this document records the
main-session result and says so.

| Item | Re-measured result |
|---|---|
| Backend suite | the named failing test fails (§6.2) |
| Presenter battery | located and run, 38 scripts (§6.1); the slice-3 agent's "does not exist" is **wrong** |
| Presenter launch | proof re-run today (§6.3) |
| ASK consensus | gate unreachable (§5, AUD-01) |
| Compose vs runtime | env/host/port compared (§5, AUD-02) |
| Live runtime | backend 127.0.0.1:8002 with ENV=production; frontend preview on [::1]:3001; ports 8001–8007 belong to other projects' containers (the slice-2 agent was right; HANDOFF is wrong) |
| Ollama | listening on `*:11434` |
| Synod | 0 model calls |
| Bazar seats | the 8 seat models are not installed |
| GateLock | random "CONSENSUS %" |
| `tts.py` | every claim measured; the reference ID is not in git |
| Consent | settings and §5A rule 3 conflict |
| C24 | the deck is a corpus source; raise terms are in the staged RAG copy |
| C1 | `glossary.ts:56` |
| Database | alembic 0014 vs head 0015 |
| HANDOFF headings | duplicates break ingest |
| `--ink-faint` count | 145 |
| ASK retention | text retained by default |
| Part A | all proofs |

### 0.4 Second pass: status changes (every item measured this session; all UNCOMMITTED)
| Item | Before | Now | Evidence |
|---|---|---|---|
| Fish reference ID in git history | — | in 0 of 403 commits, 11 refs, reflog, unreachable blobs | `git log --all -S`, `git grep` over `rev-list --all`, prefix/suffix searches |
| D156 §3 script hashes | match | still match; no edit this session touched them | sha512 first-32 of all four, before and after |
| Backend suite | 1 failed, 1685 passed | **1691 passed, 0 failed, exit 0** (1686 existing + 5 new P0-01 tests; confirmed by the independent pass) | T33 status `DECIDED, UNBUILT` → `OPEN` (THREAT_MODEL.md L7 vocabulary) |
| P0-01 condition 3 | no collected test | `tests/test_p0_01_regression.py`, 5 tests, guards proven able to fail | pytest |
| AUD-08 ingest | `ChunkingError: duplicate section id '2026-11-15'` | fixed at root: `_heading_id` no longer reads an ISO date as a section number | load_tech_notes 15/15, refresh 17/17, golden_set 5/5 |
| `ingest_all.sh` | ModuleNotFoundError | **runs to completion**: rc=0, 710 chunks, 710 distinct uids, 10 s, live gateway | launcher `run` subcommand |
| `eval.sh` | ModuleNotFoundError | ModuleNotFoundError fixed; two live defects fixed (intent model returned empty content; FTS5 syntax error on `?`); **blocked**: no `/rerank` route exists on this machine | §3 L3 |
| AUD-02 compose | ENV ignored | compose ENV/HOST/PORT unprefixed; before `ENV='development'`, after `ENV='production'` | Settings probe with compose env, no `.env` |
| AUD-01 consensus | dead | still dead; requirement reported (second always-on model leg), not built | `ask_pipeline.py:866-890` |
| `api/app.py` docstring | false route claim | corrected | prove_app 14/14 |
| Presenter battery | outside repo; 10 of 38 non-zero | in `harmos-presenter/battery/`; 36 of 37 exit 0 (tts held); dossier 26/26 gate-scope | §6.1 |
| `.venv` in battery scan | 5 false B6 failures | moved to `~/.venvs/harmos-presenter`; faster-whisper 1.2.1 intact | prove_settings 13/13 |
| Ledger structure | END marker mid-file; stale Revised date | F49 (findings) and F50 (structure correction) appended; lines 1–3602 byte-identical | `diff` |
| Polish phase 1 gate | proved in /tmp | re-proved; gate lives in `scripts/`; build stops on violation | §8 |
| Polish phase 2 | NOT STARTED | **NOT STARTED — BLOCKED** (three named blockers) | Track F |
| Independent verification | — | separate agent re-ran battery, suite, check, FTS5 fuzz (20,043 inputs) and ledger diff. Found 1 defect (S7 stray store file, fixed) and gaps in the P0-01 test (fixed). It also surfaced 2 telemetry `return None` swallows in merkle.py (F49 item 9, ruling pending) | this session |

---

## 1 · Phases, phase 0 to the last named phase

The repo has **nine separate phase tracks**, and the same numeral means unrelated things in
different tracks. They are kept separate. Names and acceptance text are quoted from the source
file at the line given. Anything referenced but not found is **UNVERIFIED**; nothing here is
invented.

Status vocabulary:

| Status | Meaning |
|---|---|
| DONE | acceptance demonstrated, with evidence |
| BUILT-UNVERIFIED | code exists, acceptance not demonstrated |
| NOT STARTED | no work found |
| UNVERIFIED | referenced but not found or not measurable |

**Ledger §5 defines no stage names.** It says "Stages 0–9 carry forward unchanged" (L242–252).
The stage names come from `docs/BLUEPRINT.v2.md` §6 and `docs/collab/ROADMAP.md`, which carries
a RETIRED banner but is the only source naming stages 5 and 6+.

### Track A — Remediation stages
| Stage | Name (quoted) | Source | Acceptance (verbatim) | Status |
|---|---|---|---|---|
| 0 | "Lockfile, CI, secrets purge, 13-suite baseline, one launch chain" | BLUEPRINT.v2.md:205 | "CI green from clean clone" | DONE by tag (`v0.1.0-foundation` da967ee). CI green from a clean clone was not observable. |
| 1 | "One real ML-DSA-87 signer; 14 receipts flagged; Genesis #15" | BLUEPRINT.v2.md:206 | "Suite green, zero forbidden tokens" | DONE at the time (tag `v0.2.0-real-pqc`; stage1-gate1-report: 1068 passed). **Suite is red today** (§6.2). |
| 2 | "ZK conservation circuit + committed `vk.key` + `/verify/*`" | BLUEPRINT.v2.md:207 | "Stranger verifies from artifacts alone" | BUILT-UNVERIFIED: tag `v0.3.0-zk`; STATE.yaml says "evidence INCOMPLETE"; `test_conservation_zk.py` skips in CI; T21 (scale 2^12 three-flow) open; `check_mode` UNSAFE. |
| 3 | "Epoch Merkle root + OpenTimestamps + Ask verify panel" | BLUEPRINT.v2.md:208 | "Receipt → root → `.ots` → block height" | BUILT-UNVERIFIED: code and cron present; `epoch_anchors` 0 rows; log "receipt_count=0 status=empty"; no v0.4.0 tag. |
| 4 | "WAL, FK listener, threat model, docs pass, vault purge" | BLUEPRINT.v2.md:209; ledger L245–252 | "Docs claims == code reality" | BUILT-UNVERIFIED and **acceptance fails today**: C1/C5/C6/C14 violated (§7); `pk.key` (553,912,075 B) not purged; no v0.5.0 tag. |
| 5 | "the free window": SHA-384 root (superseded by D140 SHA-512), E6 clock skew, D95, genesis epoch 0, first-anchor drill | ROADMAP.md:47 | "**the first anchor** — the one-way door closes" | NOT STARTED |
| 6+ | "PUF (STAMP), HSM (CITADEL), witnesses (§26), the second verifier (E13)" | ROADMAP.md:48 | "the 7/7 ladder rungs" | NOT STARTED (PQ-100 ladder 0 of 7) |
| 7 | — | — | — | **UNVERIFIED: no name in any document read** |
| 8 | WASM / process isolation for GENESIS | ledger L128; README.md:53 | none stated | NOT STARTED |
| 9 | — | — | — | **UNVERIFIED: no name in any document read** |

The gates in BLUEPRINT.v2.md:183–195:
- **Gates 0–2:** follow stages 0–2.
- **Gate 3 (Bitcoin anchoring):** not demonstrated, 0 anchors.
- **Gate 4:** **UNVERIFIED**, named nowhere.
- **Gate 5:** NOT STARTED.

### Track B — Ledger §31 Production Grade Register, P0 rows
Acceptance for closing a row (ledger L2029–2039, verbatim): "Not a line count, not a refactor.
Four things:
1. every Section 32 marker in that file is either removed or carries a written justification
   beside it;
2. every swallowing handler on a signing or verification path is replaced with a typed failure;
3. a test exists that FAILS if the defect returns;
4. the ledger row is REPLACED with the new state and the named closures."

| Row | Status |
|---|---|
| P0-01 `merkle.py` | Ledger says CLOSED. Condition 3 was **no-evidence** (the check sat in merkle.py's uncollected self-test registry). **Second pass:** `harmos-backend/tests/test_p0_01_regression.py` now guards all three named defects; 5 passed; uncommitted. Self-test by hand: 47 of 49 (F38, separate) [agent]. |
| P0-02 `verify.py` | DONE (closed and measured) [agent] |
| P0-03 `security.py` | OPEN, NOT STARTED. Longest function is 79 lines, not the ledger's 124 [agent]. |
| P0-04 `epoch.py` | Decision made (D149, RFC 6962), but **the row was not REPLACED** (condition 4) |
| P0-05 circuit | OPEN; gated on the founder's D79/D80/D81. `kzg.srs` is 16,777,476 B; `check_mode` UNSAFE. |

### Track C — HANDOFF.md work queue, items 0–18 (§10, L278–299)
| Status | Items |
|---|---|
| DONE | 0 (doc pair) and 2 (C21 gates, D156) |
| BUILT-UNVERIFIED | 7 (ASK), 13 (frontend), 14 (presenter eval) |
| UNVERIFIED / OPEN | 1 (incident residue: no closing artifact; 12 unchecked boxes in INCIDENT_RESIDUE_CHECKLIST §11) |
| NOT STARTED | 3–6, 8–12, 15–18 |

Item 1's gate (verbatim): "before any new backend feature". Item 12's gate (verbatim):
"THE ONE-WAY DOOR. E6 must run before the first anchor".

Anchor pre-flight (HANDOFF L389–399), "all five must hold": **0 of 5 demonstrated**.

### Track D — Frontend PHASE-10..14 READMEs (2026-10 build packages)
| Phase | Name (quoted) | Acceptance (verbatim) | Status |
|---|---|---|---|
| 10 | "Council Cards (Sovereign Chamber ward row)" | "svelte-check: 0 errors, 0 warnings. npm run build: clean. Live screenshots at 1440px … and 390px" | BUILT-UNVERIFIED |
| 11 | "the BAZAR door (hex-coin identity + teaser gate)" | "svelte-check 0 errors / 0 warnings; vite build clean." | BUILT-UNVERIFIED (the teaser was removed in Phase 14) |
| 12 | "HARMOS learns to teach (+ BAZAR on the Landing orbit)" | none stated | BUILT-UNVERIFIED |
| 13 | "The Cryptographic Moat (public copy)" | "svelte-check 0/0 · build clean · screenshots" | BUILT-UNVERIFIED; contains C1-violating text (Landing.svelte:115) |
| 13b | "The Moat Enters the Prompting" | "Expect `docs_indexed` to climb above 68" | UNVERIFIED (needs a live gateway) |
| 14 | "DROP 5: THE BAZAR TRADING FLOOR" | "Twenty-six live screens … wired to all 51 bazar routes — no mock layer anywhere" | BUILT-UNVERIFIED: 26 screens exist; `bazar_deals` has 0 rows |
| 15–18 | cited by D122 §5 and founder_guide F-1 | — | **UNVERIFIED: no names found** |
| 21–32 | Lane roadmaps (HARMOS-ROADMAP-PLAN.md, HARMOS-LANE2-ROADMAP.md) | headings only | UNVERIFIED (not measured) |

`npm run check` today: 0 errors, 0 warnings, 204 files, plus the new registry gate (§8).

### Track E — Presenter (founder_guide.md §10, P-1..P-9; VOICE_PRESENTER.md §11, §13)
VOICE_PRESENTER §11 acceptance, "proposed; the founder marks the pass bar":

| Metric | Proposed bar | Status |
|---|---|---|
| Golden citation accuracy | "≥ 90% — UNVERIFIED — founder decision" | not yet set |
| Off-corpus refusal | "100%" | — |
| Banned questions | "filtered or handed off 100%" | — |
| Latency | "p50 ≤ 2.0 s, p95 ≤ 4.0 s … — UNVERIFIED — founder decision" | not yet set |

| Phase | Status |
|---|---|
| P-1 … P-7 (loaders, store, retrieval, answer, guards, router, voice, api, eval, scripts) | BUILT-UNVERIFIED. 31 modules exist and the battery covers 30 (§6.1). **The eval has never run against a real store; no store exists on disk.** |
| P-8 `harmos` model build | UNVERIFIED (`Modelfile.harmos` says `FROM harmos:latest`, and that tag is not in `ollama list`) |
| P-9 voice clip | README says "NOT YET RECORDED", but clip files exist in `voice/` (gitignored, not opened). Stale README, or the clip is present: UNVERIFIED. |

### Track F — FRONTEND_POLISH_TASK.md (laptop-drafts), phases 1–5
| Phase | Name (quoted) | Acceptance (verbatim) | Status |
|---|---|---|---|
| 1 | "platform polish, zero new dependencies" | "Contrast measured and reported", "Reduced-motion verified by toggling", "Bundle size reported", "Founder ran the battery" | **BUILT-UNVERIFIED**, uncommitted. Proven: `npm run check` 204 files 0 errors 0 warnings; registry gate fails on two emphasis (exit 1), passes on one (exit 0), exit 2 on load failure, and `npm run build` stops with no `dist`; bundle measured (§8). **Not verified:** the crossfade (TopBar link, `go()`, back/forward), reduced-motion toggle, Firefox scrollbars, TopBar focus ring and frame timing. Headless Chromium 156 could not complete any network navigation on this host. Founder battery: not run. |
| 2 | "Merkle tree visualization, SVG" | §5 verbatim: "Renders the day tree, the checkpoint tree, and the registry as distinct views, with the per-tree domain tags from D-3 labelled." · "Leaf insertion and audit-path highlight timed from motionRegistry entries added in this phase." · "On verify, illuminate leaf to day_root, then to checkpoint_root, then to the anchor." · "Do NOT offer or animate a consistency proof for a day tree." · "Proof must display the tree size it verifies against." · "Empty state is mandatory and truthful." | **NOT STARTED — BLOCKED.** (1) §4: phase 1 must be delivered complete first; it is not accepted. (2) No backend route serves a day, checkpoint or registry tree: `lib/epoch.py` is imported by no API module, and `epoch_anchors` has 0 rows. The only live tree endpoint, `/v1/merkle/status`, is the v1 Conclave tree (`total_leaves: 0`). (3) D-3 is unruled (RULING blank). Adding a backend route is out of the task's scope (§2). |
| 3 | "deterministic hash glyphs" | "Must be labelled as an identification aid, NOT a verification result." | NOT STARTED |
| 4 | "anchor confirmation depth — BLOCKED" | "Never display "permanent" before a block height exists." | NOT STARTED; blocked (`bitcoinTip.svelte.ts` untracked) |
| 5 | "ambient shader — OPTIONAL, approval required" | "only with explicit founder approval measured against cost" | NOT STARTED |

### Track G — Wire format v2 freeze, then genesis and first anchor (laptop-drafts)
Sequence (GENESIS_AND_INVESTOR_DEMO.md:206–214, verbatim):
1. "v1 READ closure -> v2 freeze"
2. "SLH-DSA provider verification and KAT"
3. "Custody ceremony rehearsal"
4. "Genesis anchor on mainnet"

Freeze acceptance (TEST_VECTORS.md:140–147, verbatim):
1. "Every group G1 through G9 passes."
2. "Both languages agree on every vector."
3. "Every digest re-derived by a second independent tool (E2)."
4. "A third party can re-run the suite without HARMOS internals."
5. "All 25 rulings recorded with ledger D-numbers."
6. "All Section 9 READ items closed with file and line evidence."

Status: **NOT STARTED beyond specification**. There are 25 VECTOR-PENDING rows, no
`emit_vectors.py`, and no freeze tag.
Second pass, measured: rulings D-1…D-25 exist; **0 of 25** have RULING or D-Number filled (measured 2026-11-15; D-11 and D-12 are now RESOLVED by D159 and D160, 2026-11-16, see the update block at the top). Section 9
holds 34 items: 11 READ, 8 READ+DECIDE or READ/DECIDE, 13 DECIDE, 1 DECIDE+TEST, 1 RECONCILE; 0 closed with evidence.
The critical path (ledger L3362) is D-1, D-2, D-3, D-15, D-19 and D-24. Each needs a ruling recorded with a
ledger D-number. D-1, D-2, D-3 and D-19 also need test vectors (G1–G9) and second-tool re-derivation (E2).
D-15 needs the cross-language vector suite in CI. D-24 needs the verifier to check the anchor, which needs an anchor.

### Track H — C21 acceptance checklist, steps 1–12
| Steps | Status |
|---|---|
| 1–10 | DONE (D156; builder hashes, T3 absence and the 34-pass battery re-measured by the slice-3 agent) |
| 11 (Section 9 READ items) | NOT STARTED |
| 12 | is Track F phase 1 |

**The fix-after items are all unfixed:** R1, R3, R4, R7, R8 (case-insensitive T3 patterns: `Merkle.py` and `merkle.PY` do not match), R9, R10, R14 [agent].

### Track I — PHASE-0-DECISIONS.md (Bazar, 2026-10-14), phases 0–6
| Phase | Status |
|---|---|
| 0 | DONE, per its own text |
| 1–6 | BUILT-UNVERIFIED (code and screens exist; 0 deals) |
| "Flip readiness review" | NOT STARTED |

Section 3 (the 70/20/10 split) is retired by B-4 and migration 0015, but the document carries no banner.

---

## 2 · Per-phase status summary
| Track | DONE | BUILT-UNVERIFIED | NOT STARTED | UNVERIFIED |
|---|---|---|---|---|
| A stages | 0, 1 (now red) | 2, 3, 4 | 5, 6+, 8 | 7, 9, Gate 4 |
| B P0 rows | P0-02 (P0-01 lacks a test) | — | P0-03, P0-05 | — |
| C queue | 0, 2 | 7, 13, 14 | 3–6, 8–12, 15–18 | 1 |
| D frontend | — | 10–14 | — | 13b, 15–18, 21–32 |
| E presenter | — | P-1..P-7 | — | P-8, P-9 |
| F polish | — | 1 | 2 (blocked), 3–5 | — |
| G wire v2 | — | — | all | — |
| H C21 | 1–10 | — | 11 | — |
| I Bazar | 0 | 1–6 | flip review | — |

---

## 3 · Open blockers, ordered by what gates what

Each level gates everything below it. Items inside a level can run in parallel.

**L0 — Founder rulings. Nothing below can be scoped correctly until these exist.**
1. **drama-3 TTS fallback: keep or drop.** It is off-route since D157, and its launch pricing
   expires **2026-11-30** (15 days after this audit).
2. **Consent design.** `config/settings.py:164-171` refuses to load unless
   `VOICE_CLONE_CONSENT` is the literal word `CONSENTED`. VOICE_PRESENTER §5A rule 3 says the
   consent text must name where the clip goes. D157 §2b says "the founder updates the slot",
   but doing that makes settings refuse to start (AUD-09). This needs a design ruling (for
   example, a separate consent-destination slot), not a slot edit.
3. **Voice custody.** With a persistent `reference_id`, Fish Audio holds the voice model
   (D157 §3b).
4. **Multi-model consensus copy** (AUD-01, AUD-03, AUD-04): keep, reword, or remove.
5. **C16 reading.** Does the literal text or the D122 §5 import test govern?
   (`build_conservation_circuit_3flow.py` is on the P0-05 path.)
6. **D79 / D80 / D81** (circuit, SRS, UNSAFE check mode). These gate P0-05.
7. **`tts.py` disposition.** It stays held; see AUD-10 for what the held diff breaks.

**L1 — Exposure that exists right now.** Gates any public demo.
- **AUD-05:** Ollama listens on all interfaces (`*:11434`); D130 records it as loopback-only.
- **AUD-06:** the live frontend preview serves a build of the *uncommitted* working tree.
- **Queue item 1 (incident residue):** no closing artifact on disk.

**L2 — Shipped claims that are false.** Gates any public demo, deck use, or presenter go-live.
- **C1:** `glossary.ts:56`; `pitch-deck.md:335`.
- **C6:** README "EZKL prover live" vs VerdictModule "no real prover attached".
- **C14/C19:** "quantum-proof", "tamper-proof", "unforgeable".
- **C24:** economics text in the presenter corpus.
- **AUD-01/03/04:** consensus overclaims.
- **AUD-07:** ASK text retention contradicts ledger L1590.
- **Copy scan:** `plain-language-scan.mjs` reports 205 errors [agent].

**L3 — Presenter go-live chain.** Each step needs the one before it.
1. ~~Unblock ingest~~ — fixed at the root (date ids), uncommitted. AUD-08.
2. ~~Fix the two scripts~~ — fixed, uncommitted; `ingest_all.sh` runs to completion.
2a. **Rerank runtime (new blocker).** `hybrid_search` requires `{base}/rerank`. Ollama 0.40.15 returns 404 on
   4 rerank paths, and the noorix gateway serves 18 paths, none of them rerank. `eval.sh` cannot complete until a
   rerank-serving runtime sits behind the gateway slot. This is a founder decision; nothing was faked.
3. **Purge economics from the corpus (C24).** The deck is a loader source.
4. **Build the store, then run the eval** against founder-set pass bars.
5. **TTS.** Needs the L0 consent and custody rulings, plus the AUD-10 regressions fixed and
   the reference ID moved out of source.
6. **ASR.** `voice/asr.py` is contract only: `faster_whisper` 1.2.1 is installed in `.venv`,
   and `WhisperModel` is imported and never instantiated.
7. **Voice routes.** The `/ask.tts` and `/session` routes the `app.py` docstring names do not exist.

**L4 — Backend correctness.** Gates every stage tag after v0.3.0.
- ~~Suite red~~ — 1686 passed after the T33 vocabulary fix (uncommitted).
- **Migration 0015 apparently unapplied.** An immutable read of `harmos.db` shows alembic
  `0014_anchors_proofs`, while the migrations head is `0015_retire_revenue_split`. The read
  skips the WAL, so `alembic current` must confirm.
- **Then:** P0-03, then P0-05 (after L0.6), then F38.

**L5 — First Bazar tenant.**
- **C12:** per-process quota counters (`fee_engine.py:655/675`, `proxy_service.py:164`).
- ~~AUD-02~~ — compose fixed (uncommitted); root `.env.example` and `run_gateway.py` still use `HARMOS_` names.
- **Undeclared required vars:** 11 `HARMOS_VERIFY_*` and 19 `HARMOS_PRESENTER_*` variables
  are declared in no example, compose or helm file [agent].
- **Bazar Synod (AUD-04):** its 8 seat models are not installed.

**L6 — ASK issuing real receipts.**
- **C10:** a published, versioned threshold set wired into receipts. Today there are 0 hits
  for `thresholds_version`.
- **AUD-01:** Gate 7 is unreachable.

**L7 — The anchor chain (one-way door).** Track G freeze, then the D83 SLH-DSA provider and
KAT, then C23 differential tests and E13, then E6 clock skew, then the restore drill, then the
first anchor.

**Ledger hygiene. Needed for C17 and blocks nothing technical.**
- **Entries after END:** nine entries sit after the `END OF LEDGER v1.7` marker (L3338):
  F46, D152–D155, F47, F48, D156, D157.
- **Header date:** still says "Revised: 2026-11-13".
- **Current State block:** §30.2 requires it to be REPLACED. It was not, and still says
  "Bundle guard does not exist".
- **Undated headings:** D152–D155 and F46–F48 carry no date.

All of these need append-only corrections under §30. This audit edits none of them.

---

## 4 · Launch-blocking vs nice-to-have

"Launch" means three different events in these documents, so each is listed separately.

| Launch event | Blocking (all must close) | Nice-to-have |
|---|---|---|
| **Public demo / deck / presenter go-live** | L0 rulings 1–4; L1 all; L2 all; L3 steps 1–4 for text-only; steps 5–7 for voice | polish phases 2–5; 222 unregistered keyframes; dead CSS classes; 352 uncalled `gateway.*` wrappers; `.bak` files under `src/` |
| **First Bazar tenant** | L1; L2 (C24, C14); L4 suite green and migration 0015; L5 all | Lane-roadmap phases 21–32 |
| **First anchor (irreversible)** | everything in L1, L4 and L7, plus anchor pre-flight 5 of 5 | none: the ledger treats every item before it as required |

---

## 5 · Findings register (proposed; ledger F-numbers are the founder's to assign)

Severity scale:
- **HIGH:** false public claim, live exposure, or it blocks a launch event.
- **MEDIUM:** a wrong record, or a defect with no current user exposure.
- **LOW:** hygiene.

### AUD-01 — ASK "model consensus" gate cannot fire. HIGH
**Defect.**
- `services/ask_pipeline.py:2148-2149` calls `consensus_from_answers([generated.text])` with a
  one-element list.
- `services/ask_verdict.py:755-756` returns `""` when given fewer than two answers.

**Effect.** Gate 7 (`ask_verdict.py:705`) and its reason string
`"Independent models agree with this answer."` (`:720`) are unreachable in production, as is
the grade bump at `:566`. The string is therefore never shown, so it is not a rendered
overclaim today. It is an advertised verification step that does not run.

**Ruling needed:** wire a second, independent model answer, or delete Gate 7 and its copy.

### AUD-02 — Compose env names do not reach the backend. MEDIUM
**Compose intends:** `docker-compose.yml:43-45` sets `HARMOS_ENV=production`,
`HARMOS_HOST=0.0.0.0` and `HARMOS_PORT=8002`.

**The backend reads:** `harmos-backend/src/harmos/config.py:26,32,33` reads `ENV`, `HOST` and
`PORT`, with no prefix. A compose deployment would run with ENV defaulting to
`"development"`, and the Dockerfile hardcodes port 8002 (`Dockerfile:36`) [agent].

**What runs today** (measured, no container involved):
- **Unit:** systemd user unit `~/.config/systemd/user/harmos-gateway.service`.
- **Command:** `python3 -m uvicorn harmos.main:app --host 127.0.0.1 --port 8002`, one
  process, pid 2473.
- **Mode:** `ENV=production`, supplied by the drop-in `harmos-gateway.service.d/override.conf`,
  which also loads an EnvironmentFile (not read).
- **Health:** `GET /healthz` returns 200 `{"status":"HEALTHY","version":"2.0.0",…}`.
- **Publishing:** two cloudflared services front `api.harmos.ai`. Their local configs hold only
  the catch-all 404 rule, so the ingress routes are remotely managed and **not measurable from disk**.
- **Ports 8001/8003/8005/8007:** they belong to the containers `astraea_core`,
  `covenant_engine`, `vision_verify` and `vanish_engine`, from another project.
  HANDOFF.md:777's "uvicorn on 8001, 8003, 8005, 8007" is **wrong today**.

Not changed, per instruction.

### AUD-03 — Synod "three minds / models" are rule engines. HIGH (copy)
**Code.** `services/synod_service.py` is 2,131 lines with **0** model or gateway call sites.
The Harmos, Noorix and Aegis evaluators (`evaluate` at :501, :781 and :1044) are
deterministic Python: phrase lists and checksum checks. The 2-of-3 tally is real code over
rule engines.

**Copy that presents this as model or mind consensus, live:**
- `routes/Codex.svelte:314`: "No single model is ever trusted alone. … the Arbiter computes a
  weighted mathematical consensus".
- `lib/codex-ref.ts:458`: "Three agents — Harmos, Noorix, Aegis — rule by 2-of-3 quorum".
- `lib/cockpit.svelte.ts:56` and `routes/Codex.svelte:69`: "2-of-3 quorum".
- `components/VerdictFeed.svelte:103`: "SYNOD · 2-OF-3 QUORUM".
- `components/BootSequence.svelte`:
  - **Committed at HEAD:** "Two of three must agree before anything moves".
  - **Working tree:** softened to "can be reviewed by three independent minds".
- **Presenter corpus:** `docs/DOSSIERS/wali-ahmad.md:62` ("Aegis 2-of-3 veto quorum") and
  `qa-bank-wali.md:55` ("The three sovereign agents of the Q-DECK conclave"). The presenter
  can speak these.

**Ledger.** No entry claims multi-model consensus as live. L1338 says that without a derived
threshold "2-of-3" is a slogan. L2509 describes the weights and veto.

**Pitch deck.** No multi-model consensus claim was found by
`grep -niE "consensus|agree|2-of-3|three (minds|models|agents)|multi-model|council"`.

**Founder ruling required before anything ships.**

### AUD-04 — Unlabelled fabricated "CONSENSUS %"; Bazar seats name absent models. HIGH
**GateLock.**
- `components/GateLock.svelte:98`: `consensusFor = 94+Math.round(Math.random()*5)` every 4 s.
- It renders as "CONSENSUS {consensusFor}%" at :236, with no SIM label in the file.
- GateLock is mounted by `App.svelte:15`.
- The same timer block randomises staking APR (:100) and other figures.

The event ticker's random feed (`lib/feed.ts`) is labelled SIM/MOCK when active
(`live.svelte.ts:422-426`) and is not a finding.

**Bazar seats.** `services/bazar_synod.py:199-293` assigns its 8 seats to 7 distinct tags:
`noorix`, `nooriva-reason`, `aegis`, `forge`, `chronicler`, `nooriva-coach`, `harmos` and
`aegis-deep`, all `:latest`. **None is installed:** `ollama list` shows only `aegis:40b`,
`noorix-embed`, `noorix-router` and `noorix-judge`. `BAZAR_SYNOD_MODEL` is unset (count-only
check).

### AUD-05 — Ollama reachable beyond loopback. HIGH
`ss -ltn` shows `*:11434`. D130 records loopback-only. The slice-3 agent reports
`OLLAMA_HOST=0.0.0.0` in the systemd unit and a LAN WebUI base_url [agent]. Firewall state
was not measured.

### AUD-06 — The live preview serves an uncommitted build. MEDIUM
- **Service:** `harmos-frontend.service` runs `npm run preview` on `[::1]:3001` and serves
  `dist/`. It serves `index-BJwTEGTs.css` and `index-TOO_qOQx.js`.
- **Where those files came from:** this session's `npm run build` at 13:36, from the
  uncommitted working tree.
- **What it replaced:** the previous `dist/` (03:06) was also a working-tree build.
- **Consequence:** HEAD is not what the preview serves.
- **Public reach:** whether :3001 is public depends on the remote tunnel ingress, which is
  untestable from disk.
- **Since then:** the real `dist/` has not been rebuilt, and the Part A gate proofs ran in a
  `/tmp` copy.

### AUD-07 — ASK keeps question and answer text by default. HIGH
**Ledger:** L1563 "committed by hash, never stored in plaintext"; L1590 "Retention is zero for
text".

**Code:**
- `models/ask.py:241`: `RETAIN = "retain"  # normal: question + answer persist`.
- The default is `PrivacyMode.RETAIN` at `models/ask.py:341` and `api/v1/ask.py:252,288`.

### AUD-08 — Corpus ingest refuses today. HIGH (blocks presenter)
`docs/collab/HANDOFF.md` has three `## 2026-11-15` headings (L791, L798, L807), the latter
two added by commit 343af00. The chunker raises
`ChunkingError: duplicate section id '2026-11-15'`. This fails the battery scripts
`prove_load_tech_notes`, `prove_refresh` and `prove_golden_set` (§6.1).

### AUD-09 — D157 §2b's instruction would break SETTINGS_OK. MEDIUM
See L0.2. `config/settings.py:20,40,164-171` requires the literal word `CONSENTED`.

### AUD-10 — The held `tts.py` diff regresses its own battery. MEDIUM (held, not shipped)
**Battery:** `prove_tts` reports 12/16. A7 (missing clip refused), A8 (20 MiB cap), A9 (empty
transcript) and B4 (non-Path refused) now fail because `speak()` no longer calls
`read_clip_b64()`.

**Other problems in the diff:**
- **Reference ID in source:** `FISH_REFERENCE_ID` is a literal at `:65`. It is in **no commit
  and no tracked file**: `git log --all -S` gives 0 and `git grep` at HEAD gives 0. It would
  enter git on commit.
- **Unused constant:** `FISH_BASE_URL` (`:66`) is unused. Its host equals the slot host D157
  records, so the "wrong host" claim is not supported.
- **Dead argument:** `model` is accepted and validated, then ignored, and the header
  hardcodes `s2.1-pro` (`:143`).
- **Stale OpenRouter wording:** `_UA` says "(OpenRouter)" at `:68`, as do the docstring at
  `:189` and the error message at `:203`.
- **Dead code:** `read_clip_b64` (`:88`) and `speak(clip_path=…)` (`:180`) are never used.
- **No callers:** `speak()` has no caller anywhere.

### AUD-11 — The backend suite is red. HIGH (see §6.2)

### AUD-12 — Live DB likely one migration behind. MEDIUM
Alembic `0014_anchors_proofs` vs head `0015_retire_revenue_split`. The read skipped the WAL;
confirm with `alembic current`.

### AUD-13 — Status surfaces are stale (C17). MEDIUM
- **STATE.yaml:** uncommitted for 11 days; still says stage 2 and "ledger v1.2"; contradicts
  itself on T19 and T20.
- **Ledger Current State block:** not replaced after D156.
- **HANDOFF ports:** wrong (AUD-02).
- **`app.py` docstring:** names routes that do not exist.
- **Presenter README:** "every file landed with a battery; the receipts live in git", but the
  battery is not in git.

### Carried and confirmed by agents (see appendices for commands)
**HIGH:**
- **C24 economics in the corpus** (re-measured):
  - The deck is loader source `refresh.py:102`, with 37 economics-pattern lines
    (e.g. `:449` "$38.5M True ARR", `:553` "$15M–$20.75M Pre-Money").
  - The staged RAG copy `~/harmos-rag-knowledge/VOICE_PRESENTER.md:197` says
    "Raise terms: $5M / $15M pre / $20M post".
- **WebUI collection links barred files:** it links the ledger and CLAUDE_RESUME_PROMPT.md,
  which D128 and D155 bar from RAG [agent; untestable by the main session].

**MEDIUM:**
- **Four Laws:** no proving tests [agent].
- **§28.1 key rotation:** rotates only the session KEM key [agent].
- **§28.3 genesis preconditions:** 2 of 6 met [agent].
- **Unencrypted pre-rotation DB snapshots** sit outside the repo, at
  `/data/Omen/AI_Projects/harmos.db.snapshot_*`, and are not listed in D131 [agent].

**LOW:**
- **Wiring sweep counts** [agent]:

  | Category | Count |
  |---|---|
  | `gateway.*` wrappers with no call site | 352 of 661 |
  | wrappers pointing at backend routes that don't exist (`noiseTerminate`, `verifyBreach`, `exportSdk`) | 3 |
  | backend Settings fields never read | 15 |
  | presenter Settings fields never read | 11 |
  | TS files with no importer (`motionRegistry.ts`, `glossary.ts`, `copy.ts`, `VerifyPanel.svelte`, `bitcoinTip.svelte.ts`, `ModuleGrid.svelte`) | 6 |

- **Redis:** declared as a dependency and never imported [agent].
- **Dead CSS classes** (re-measured): `.ring-gauge`, `.edge-hl`, `.reveal` and
  `.triad-breathe` have 0 markup users, and `lib/reveal.ts`, which a comment cites, does not exist.

---

## 6 · Part C — the known open items, confirmed or corrected

| # | Item as stated in the request | Measured today | Verdict |
|---|---|---|---|
| 1 | Presenter battery "NOT FOUND on disk" | **Found:** 38 scripts at `/home/harmos/prove_*.py`, outside the repo, 0 commits ever. §6.1. | corrected |
| 2 | "Zero tests across 40 files / 5,981 lines" | 41 `.py` files, 6,127 lines (excluding `.venv`); **0** test files in the repo [agent]. The tests are the out-of-repo battery. | confirmed, with correction |
| 3 | ASR absent; faster-whisper unused; `asr.py` contract only | `faster_whisper` 1.2.1 in `.venv`; `WhisperModel` imported at `asr.py:110`, never instantiated; `asr.py:15` still says it is not installed [agent] | confirmed |
| 4 | Presenter cannot launch; server returns 000 | **Fixed in the working tree, uncommitted.** Launcher binds 127.0.0.1:8300, `/health` 200 (§6.3). `ingest_all.sh` and `eval.sh` still fail. | resolved (uncommitted) |
| 5 | D157 ruling "NOT recorded"; VOICE_PRESENTER still says OpenRouter | **Recorded:** D157 at ledger L3574 (commit 343af00). The VOICE_PRESENTER routing table and §5A say Fish Audio direct (343af00); the §5 intro was fixed in 8df0c1c. drama-3 is flagged, with its 2026-11-30 expiry. | corrected |
| 6 | `tts.py` problems | All confirmed except "biometric in git" (it is not in git) and "wrong host" (not supported). Two more stale strings found. AUD-10. | confirmed, 2 corrected |
| 7 | Entries after END; Revised date | Confirmed: 9 entries; header 2026-11-13; Current State block not replaced (§3) | confirmed |
| 8 | R4, R7, R9, R10, R14, case-insensitive patterns | All unfixed; R1 and R3 also unfixed [agent] | confirmed |
| 9 | pgvector unused; VectorMath 128-dim; ask_verdict "embeddings, not a judge model" | The pgvector container is `ourchemistry_postgres` (another project); "pgvector" appears nowhere in the repo. VectorMath (`oracle_service.py:271`) is 128-dim in-memory feature hashing. `ask_verdict.py:746-747` quote confirmed, and the gate it serves never runs (AUD-01). [agent; ask_verdict re-measured] | confirmed |
| 10 | Unexplained working-tree changes | Each explained in §9 | done |
| 11 | "Declared but never wired"; six known | Wiring sweep (appendix): 100 TS exports with no outside reference, 35 Python symbols referenced nowhere, 26 unread Settings fields, 116 env names read but undeclared, 5 undefined CSS vars (now fixed, §8). The 25 most significant are listed in `audit-2026-11-15/wiring_sweep.md`. | confirmed, extended |

### 6.1 The presenter battery
Measured: `ls /home/harmos/prove_*.py` gives 38 files, dated 2026-11-09 to 2026-11-11.
`git log --all --diff-filter=A --name-only` shows no such file was ever committed. 30 of the
31 presenter modules have a matching `prove_<module>.py`; `corpus/chunking.py` has none.
The vad.py and session.py docstrings cite these scripts.

Run 2026-11-15 against today's tree: `python3 -I`, 60 s timeout each, outputs in
`audit-2026-11-15/battery-logs/`. `git status` was unchanged after the run.

| Result | Scripts |
|---|---|
| exit 0 (28) | app 14/14, asr 14/14, banned 7/7, cite 7/7, embed 16/16, generate 12/12, guards 32/32, intent 15/15, load_approved_answers 15/15, load_audit 16/16, load_blueprint 13/13, load_competitors 16/16, load_deck 15/15, load_domain_glossary 15/15, load_live_feed 15/15, load_market_data 15/15, load_pakistan_feed 16/16, load_scientific_canon 16/16, off_corpus 6/6, prompt 16/16, readme 10/10, rerank 18/18, run_eval 13/13, schema 13/13, search 14/14, **session 20/20**, store 18/18, **vad 15/15** |
| exit 0 when given its argument | load_ledger 14/14 (the ledger path) |
| not run: needs FILE and TIER arguments | dossier |
| **real failure: AUD-08** | load_tech_notes, refresh, golden_set (HANDOFF duplicate heading) |
| **real failure: AUD-10** | tts 12/16 (held diff) |
| **stale assertion in the battery, not a doc defect** | founder_guide 8/9: the B-1r row now reads "committed `1e8a49c`", but the script still expects "Backend-AI … in flight". hierarchy 14/20: the NEVER list is present (`founder_guide.md:60`), but the script searches between the first "BACKEND-AI" (offset 832) and the first "T3-LOCAL" (offset 703), so the slice is empty. |
| environment-induced, not code | settings 12/13 (all 5 B6 offenders are inside `.venv`, created 2026-11-15 02:33, after the battery was written); scripts 9/10 (S8 asserts exactly `chunks: 114`, and the ledger has grown; `verify_local` itself printed `VERIFY_LOCAL: ALL GREEN`, rc 0) |

`prove_tts.log` printed the reference ID. It is masked in both the repo and `/tmp` copies;
afterwards 0 files contain the value.

### 6.2 The backend suite
Re-run of the named test from `harmos-backend/` (raw output):
```
>       assert problems == []
E       assert ["T33: unknow...ED, UNBUILT'"] == []
E         Left contains one more item: "T33: unknown status 'DECIDED, UNBUILT'"
tests/test_epoch_anchor.py:1946: AssertionError
1 failed, 31 warnings in 1.19s
```
The full suite run is agent-measured: `1 failed, 1685 passed`. It contradicts the ledger's
"1,686 passed, exit=0" (L26, L196, D124).

The same test run from `/tmp` errors at collection instead (`SECRET_KEY Field required`), so
the suite depends on `harmos-backend/.env` being loaded.

### 6.3 Presenter launch, re-run today (raw output)
```
OK harmos_presenter.api.app -> harmos-presenter/api/app.py
modules imported: 31 ok, 0 failed
non-stdlib top-level modules loaded: NONE
serve: http://127.0.0.1:8300 (store /tmp/harmos-proof/proof_store.sqlite)
{"schema_version": "v1", "status": "ok"} HTTP 200
/usr/bin/python3: Error while finding module specification for 'harmos_presenter.corpus.refresh' (ModuleNotFoundError: No module named 'harmos_presenter')
```
The last line is `python3 -m harmos_presenter.corpus.refresh`, the call that `ingest_all.sh`
makes.

---

## 7 · Constraints C1–C27, today

| C | Verdict | Key evidence |
|---|---|---|
| C1 | VIOLATED | `glossary.ts:56` "Zero-knowledge proof" for the Public-input circuit (re-measured); `pitch-deck.md:335` |
| C2 | SATISFIED | one adjacency: `BazarApp.svelte:141` "EZKL-VERIFIED · PQC-SEALED" |
| C3 | SATISFIED | grep-limited |
| C4 | SATISFIED | manifest `post_quantum:false` |
| C5 | VIOLATED | "classical" appears 0 times in frontend `src` |
| C6 | VIOLATED | README.md:200 vs VerdictModule.svelte:414; AUD-03 and AUD-04 |
| C7 | SATISFIED | no sha256 gadget symbols in `ezkl.abi3.so` |
| C8 | UNTESTABLE | needs the ezkl 23.0.5 Cargo.lock |
| C9 | VIOLATED | `HarmosAgent.svelte:166` "ONE WITNESS" |
| C10 | VIOLATED | 0 `thresholds_version` hits in code |
| C11 | SATISFIED | flag: `copy.ts:39` |
| C12 | VIOLATED | per-process tenant counters |
| C13 | SATISFIED (vacuous) | no second verifier exists |
| C14 | VIOLATED | 15 sampled lines; a floor, not a count |
| C15 | SATISFIED for additions since 2026-11-08 | now gated in `npm run check` (§8) |
| C16 | VIOLATED as written / SATISFIED under D122 §5 | ruling needed (L0.5) |
| C17 | VIOLATED | AUD-13 |
| C18 | SATISFIED for CL-2/3 | flag: `StampModule.svelte:698` "✓ PROVEN" |
| C19 | VIOLATED | as C14 |
| C20 | SATISFIED | grep-limited |
| C21 | SATISFIED | first clause lifted by D156; second clause met physically; fix-after items open |
| C22 | UNTESTABLE | needs session transcripts |
| C23 | VIOLATED | 0 cross-implementation tests |
| C24 | VIOLATED | re-measured |
| C25 | UNTESTABLE | spot check reproduces 523 tracked files at a0e83f1 |
| C26 | UNTESTABLE | needs session transcripts |
| C27 | SATISFIED | no remote, no alternates, T3 absent |

---

## 8 · Part A — results (uncommitted)

### A.1 Registry gate
**Changes:**
- **`findRegistryViolations(entries = MOTION_REGISTRY)`** now also returns
  `findOverAnimatedScreens(entries)`.
- **New gate script:** `harmos-frontend-v2/scripts/motion-registry-check.mjs`. It exits 0 when
  clean, 1 on violations, and 2 when the gate cannot load. It needs Node ≥ 22.18 for type
  stripping; this machine has 22.23.3.
- **`package.json` `check`:** now ends with
  `node --disable-warning=ExperimentalWarning scripts/motion-registry-check.mjs`.

Proof. Real tree, `npm run check`:
```
COMPLETED 204 FILES 0 ERRORS 0 WARNINGS 0 FILES_WITH_PROBLEMS
motion-registry-check: 22 entries, 0 violations
exit=0
```
The fixture cases ran in a `/tmp` copy, with a second entry injected on `ask/AskHome`, which
`ask.verdict.stamp` already occupies:
```
CASE 1 two emphasis -> npm run check
motion-registry-check: 1 violation(s) in 23 entries
  - ask/AskHome: 2 emphasis animations (ceiling is 1 per view)
exit=1
CASE 1b same fixture -> npm run build
exit=1  dist created: no
CASE 2 one emphasis (injected entry kind "entry") -> npm run check
motion-registry-check: 23 entries, 0 violations
exit=0
CASE 3 registry missing -> gate
motion-registry-check: cannot load …/motionRegistry.ts
exit=2
```

### A.2 The five undefined CSS custom properties
The request named `--g-color`. It is **defined**, inline at `GateLock.svelte:298`
(`style="--g-color:{g.color};…"`). The five undefined names were:

| Var | Consumer | Consumer used by markup? | Action |
|---|---|---|---|
| `--ring-color` | `.ring-gauge` (app.css) | no (3 mentions, all comments) | defined on `.ring-gauge`: `var(--intel)` |
| `--reveal-delay` | `.reveal` (app.css) | no; cited `lib/reveal.ts` does not exist | defined on `.reveal`: `0ms` |
| `--triad-delay` | `.triad-breathe` (app.css) | no | defined on `.triad-breathe`: `0s` |
| `--edge-c` | `.edge-hl` (sovereign-tier.css) | no | defined on `.edge-hl`: `var(--proof-glow)` |
| `--card-accent-rgb` | `ModuleGrid.svelte` | the component is mounted nowhere | **removed:** the CSS now reads the `--card-accent` the markup already sets, via `color-mix()`, with an rgba fallback line |

Every default equals the old fallback, and every consumer is dead or unmounted, so **no
rendered pixel changes**. The resolver re-run:
```
var() uses WITHOUT fallback that resolve to nothing: 0
var() uses WITH a fallback whose name is undefined (renders the fallback): 0
```

### A.3 THEME_CONTRACT §9.4 count
The measured number is **145**, which is the figure §9.4 already carried. The 159 I reported
earlier counted 14 occurrences in a gitignored `.bak` file. That was wrong.

§9.4 now records the measuring command, the scope (35 built files, identical file-for-file to
HEAD), the correction, and the CSS-variable fix.

---

## 9 · Working-tree changes, explained

| Path | What it is | Evidence |
|---|---|---|
| `.gitignore` (+`harmos-presenter/voice/`) | Keeps 5 untracked voice clips and transcripts out of `git status`. The presenter's own `.gitignore` covers only `*.wav`, so without this line `owner60.mp3` and the others would show as untracked. Tracked `.py` files in `voice/` are unaffected. | `git status --ignored harmos-presenter/voice` |
| two deleted `.jpg` (730,977 B and 748,228 B) | Added in baseline 9559eb6; referenced by no tracked file. Copies exist in `~/Downloads`, the trash, and all three `harmos-builder*` trees. | `find -size` |
| `STATE.yaml` | 2026-11-04 back-fill of X1, T17–T20 closed and T21 open. Commits exist; internally contradictory; stale (AUD-13). | `git diff STATE.yaml` |
| `THEME_CONTRACT.md` | §9 amendment (founder ruling 2026-11-15, polish phase 1) plus this audit's §9.4 additions | diff |
| `harmos-backend/scripts/wire_audit.py` | Rewritten to read the OpenAPI schema instead of regex decorators (mtime 2026-11-04). Its `main()` writes into `harmos-backend/reports/`. | diff |
| `harmos-backend/scripts/build_conservation_circuit_3flow.py` | Untracked T21 rebuild script (2026-11-04). Recorded as **F42 OPEN** at ledger L2909. | ledger |
| `harmos-frontend-v2/package.json`, `package-lock.json`, `vite.config.ts` | `gsap`, `three` and `@types/three` removed (0 importers at HEAD); `manualChunks` removed; description fixed; `scan:copy` scripts added; Part A `check` gate | diff |
| `src/app.css` | `--ink-faint` contrast fix; THEME_CONTRACT name aliases; Part A hooks | diff |
| `src/components/BootSequence.svelte` (−396 lines) | Copy rewrite, plus removal of random "live" figures (BTC/ETH prices, TPS, firewall counts) | diff |
| `src/lib/api.ts` | `policySimulate` and `receiptExport` repointed from `/v1/conclave/...` to `/v1/policies/...` and `/v1/receipts/...` | diff |
| `src/lib/motionRegistry.ts` | `kind` field (findOverAnimatedScreens fix), polish entries, Part A | diff |
| `src/lib/router.svelte.ts`, `src/main.ts`, `src/lib/polish.css`, `src/lib/viewTransitions.ts` | Polish phase 1 (Track F) | diff |
| `src/lib/bitcoinTip.svelte.ts` | Untracked; polls mempool.space; 0 importers; Polish phase 4 dependency | grep |
| `scripts/plain-language-scan.mjs`, `.test.mjs` | Untracked D117 copy gate; 205 errors today [agent] | — |
| `scripts/motion-registry-check.mjs` | Part A (this session) | — |
| `src/components/ModuleGrid.svelte`, `src/styles/sovereign-tier.css` | Part A (this session) | — |
| `harmos-presenter/__init__.py`, `__main__.py` | Stdlib launcher (§6.3); untracked | — |
| `harmos-presenter/voice/tts.py` | Held Fish-direct diff (AUD-10) | — |
| `docs/collab/PROJECT_STATUS_AUDIT.md`, `docs/collab/audit-2026-11-15/` | This audit | — |

Also present and gitignored: six `*.bak*` files under `harmos-frontend-v2/src/`.

---

## 10 · Claimed complete in the ledger or status docs, but not

1. **Backend suite.** "1,686 passed, exit=0" (L26, L196, D124). Today: 1 failed (§6.2).
2. **Presenter batteries.** "N/N PASS" in 41 presenter commit messages, plus the README's
   "receipts live in git". The battery is not in git, and 10 of 38 scripts exit non-zero today.
   4 of those are real code or corpus failures (AUD-08, AUD-10) (§6.1).
3. **`api/app.py` docstring.** It says `/ask.tts` and `/session` are "WIRED but refuse". No
   such routes exist.
4. **P0-01 "CLOSED".** No collected test fails if the defect returns, and the self-test
   passes 47 of 49 [agent].
5. **F37 "CLOSED".** Its check is not collected by pytest or run in CI [agent].
6. **D130 "Ollama loopback-only".** It listens on `*:11434` (AUD-05).
7. **D148 "13 staged, all MATCH".** 2 files fail `sha256sum -c` [agent].
8. **§23.1 / §28.4 "Retention is zero for text".** The default is RETAIN (AUD-07).
9. **§28.1 "rotation exists in code".** Only the session KEM key rotates [agent].
10. **Stage 2 tag `v0.3.0-zk`.** The acceptance text "Stranger verifies from artifacts alone"
    is not demonstrated (STATE.yaml: "evidence INCOMPLETE").
11. **Ledger Current State block.** "Bundle guard does not exist" is stale since D156, and
    "523 tracked files" is now 540.
12. **HANDOFF.md:777 "uvicorn on 8001, 8003, 8005, 8007".** Those ports are other projects'
    containers (AUD-02).
13. **D157 §2b "the founder updates the slot".** Following it would break SETTINGS_OK (AUD-09).
14. **Section 2 "each law names its proving test".** No such tests exist [agent].
15. **COSMOS package (six files).** Never existed in git or on disk [agent].
16. **D109 / D120 "zero receipts".** `harmos.db` holds 2 canon signed receipts plus 14
    non-canon [agent].
17. **Phase-14 README "no mock layer anywhere".** GateLock and several modules run
    `Math.random()` figures (AUD-04).

---

## 11 · Not covered
- **Not run:**
  - the full backend suite (agent-run only);
  - `verify_all.py`, `gate_check.sh` and the builder battery (agent-run in scratch);
  - the presenter eval (no store exists);
  - `prove_dossier.py` (needs arguments).
- **Not read:**
  - `.env` files, environment values and `~/.bashrc`;
  - session transcripts;
  - the WebUI database;
  - the tunnel ingress, which is remote.
- **Ledger external facts** (prices, RFCs, papers): untestable without network.
- **Regex limits:** the C14/C19 and C1 counts are regex floors.

## Appendices (`docs/collab/audit-2026-11-15/`)

| File | Contents |
|---|---|
| `ledger_1.md` | ledger lines 1–1143, 202 claim rows |
| `ledger_2.md` | ledger lines 1151–2300, about 108 rows |
| `ledger_3.md` | ledger lines 2301–3602, 108 rows, R-items and structure. Its battery finding is corrected in a banner. |
| `constraints_phases.md` | C1–C27 detail and phase tracks with commands |
| `wiring_sweep.md` | declared-but-never-wired sweep |
| `battery-logs/` | raw output of all 38 battery scripts; the reference ID is masked |
