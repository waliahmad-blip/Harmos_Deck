# HANDOFF — the baton

Revision: 2026-11-13 · the two-seat rewrite · Part 1 of 2 (sections 1–8).
Updated by whoever finishes a stage. A session that ends without updating this
file leaves the next session guessing. Every value below is current as of this
date or names its commit.

Carried-class citations: D28, D36, D43, D51, F17 cite ledger v1.4, never
committed — carried, not wrong; do not re-investigate.

Corpus rules, binding: nothing enters the knowledge set without its battery ·
no escaped pipes in table cells (check 6b, table rows only — math-mode norms
are legitimate) · patch anchors read from disk, never memory · a changed fact
gets a dependency sweep · refresh the knowledge copy after every corpus change.

---

## 1 · NOW · 2026-11-13

| Field | Value |
|---|---|
| Position | Stage 4 hardening · branch `main` (current facts: roadmap section 2) (measured 2026-11-16 by git log; moves with every commit — trust git log, not this row). Commit order: run git log |
| Suite | 1,686 passed, 32 warnings, exit=0 — bare shell, re-gated 2026-11-12 (1,682 baseline + 4 B-4 regression tests, zero deletions; D124) |
| Ledger | `HARMOS_MASTER_LEDGER_v1.6.md` · Version 1.7 · Appendix A–J · D1–D163 · C1–C27 · E1–E14 · F1–F54. Relay retired in §19/§21, P0-01 CLOSED in §31, SHA-512 binding (D140), D83 form closed (D151), D95 resolved (D149), every HARMOS digest SHA-512 (D140, D162). Filename still v1.6 — rename is a founder call. Line count: read from disk (C25) |
| Contract digest | `b1d7750d5b9041c3c9dde4ff58699237b3a92402c974f441dc97b219ca88914d` — re-verify with `sha256sum` before trusting |
| PQ-100 ladder | 0 of 7 (D120) — published as measured |
| Receipts / anchors | 16 rows in execution_receipts (14 pre_genesis_non_canon stubs, unsigned; 2 canon legacy receipts, signatures verify, F54) · zero ASK receipts · zero anchors. Nothing is permanent yet. Count VERIFIED 2026-11-16 (founder measurement, D159; F54 re-check) |
| Titles, canon | Wali Ahmad — Co-Founder & CEO · Noorish Sabah — Co-Founder & President (founder addendum 2026-11-08; ledger §0 corrected) |

The contract digest MUST equal `sha256sum docs/collab/CONTRACT.md`. A mismatch
is a boundary change without a CR.

INCIDENT RESIDUE — OPEN (founder addendum 2026-11-12):
- Stripe webhook secret: fixed in source, still needs the env-slot move and a rotation.
- DEBUG environment check: unfixed.
- Two pre-rotation DB backups on disk holding the old bcrypt hash: founder delete-or-encrypt decision.
- JWT signing-secret rotation: recommended; kills every issued token at once.
Blast-radius rule: anything that ever entered a cloud transcript is burned, not
just the four items above. Git history may hold the retired credential.

---

## 2 · THE TWO SEATS (maximum three screens)

| Screen | Seat | Model | Scope | Tools | RAG | Boundary |
|---|---|---|---|---|---|---|
| 1 | BUILDER | Claude Haiku 5.5 (cloud) | ALL non-T3 code: backend routes, services, schemas, migrations, tests. Then ALL frontend. Presenter: client module and H button only | Claude Code harness, ask-before-acting | reference corpus only | NEVER reads T3 source; exclusion is mechanical, not a deny list |
| 2 | ADVISOR | cloud frontier (this chat) | design, specs, review, complex maths (KUN, PQ, bounds). NO code edits | none on the repo | ledger WHOLE + handoff + specs | never receives T3 source |
| 3 | LOCAL | one local model, only if needed | T3 crypto edits only | hand edits | none | opens only for a T3 task; idle otherwise |

Harness: Claude Code 2.1.323, INSTALLED at ~/.npm-global/bin/claude (npm global
prefix moved to $HOME/.npm-global after EACCES). NOT WIRED — no endpoint, no
permission mode set. C21 still bars the first cloud task until the T3-excluded
worktree and the bundle guard exist. The founder is the only executor.
Backup builder: escalate one hard task to Sonnet 5.5 (same platform); GPT-6 Luna
is the same-price alternative. Keep every builder prompt under 100K tokens
(Haiku 5.5 price cliff).
Optional dedicated maths window (Gemini 4 Argon via the Vertex credit, or Opus
5.5): a founder option, NOT opened by default. Screen minimum governs.
Open WebUI is background infrastructure (RAG, local models, presenter). It is
not a work screen.

---

## 3 · LOCAL INSTRUMENTS (Screen 3 and background services)

- T3 CODER: `noorix-coder:latest` (existing, 20 GB). Crypto source edits are HAND
  EDITS ONLY (D30 item 4). Never cloud. Upgrade candidate Qwen3-Coder-Next-80B-A3B
  is a founder decision, NOT taken.
- `aegis:40b`: optional local review instrument. WebUI preset stays EMPTY — the
  Modelfile owns the SYSTEM block. It is not a seat; the veto is the battery plus
  the founder.
- Background services, not screens: `noorix-embed` (BGE-M3, 1024-dim) for RAG;
  the presenter brain (later, per VOICE_PRESENTER); the noorix-gateway shim.
- The remaining noorix role tags (router, social, arabic, vision, planner,
  meta-judge, guard, code-fallback) are NOT seats in this workflow. They remain
  on disk. No deletion without a founder decision. C13 still binds: models
  sharing a blob never corroborate each other.

---

## 4 · TRIAD MAPPING — PROPOSED, pending the ledger appendix

CANON UNTIL AMENDED: QDECK-CONCLAVE and harmos-system-prompt.md — three
sovereigns, weights 45/32/23, AFFIRM / DISSENT / VETO, unconditional veto.

Proposed working mapping (becomes binding only on the Part 3 appendix):
- HARMOS, the Engineer (45%) → the BUILDER seat.
- NOORIX, the Intelligence (32%) → the ADVISOR seat.
- AEGIS, the Watcher (23%) → the BATTERY plus the FOUNDER VETO.
Conclave rule: builder AFFIRM + advisor AFFIRM + battery green; the founder's
VETO overrides any quorum. Positions are recorded in the CR block or review row.

Q1, Q3, Q4, Q5 remain FOUNDER-GATED. Q4 (conclave wired or designed) closes with
one bare-shell pytest run of `test_conclave_live.py`.

---

## 5 · P0 ROWS (C16 state)

| Row | File | State |
|---|---|---|
| P0-01 | `src/harmos/lib/merkle.py` | CLOSED — e8af43b (duplicate DDL deleted; `check_schema_matches_migrations()` added, line numbers read from disk before any patch). The 226-line function is nonexistent per the 2026-11-10 AST sweep. `verify_multi_inclusion` cut 82→49 in 1e8a49c, zero behavior change, cross-check PASSED |
| P0-02 | `src/harmos/api/v1/verify.py` | CLOSED — F39 wired by 50b6dfe |
| P0-03 | `src/harmos/core/security.py` | OPEN — never measured, no named invariants |
| P0-04 | `src/harmos/lib/epoch.py` | DECISION — D95, before the first anchor |
| P0-05 | circuits + `provers/ezkl_engine.py` | OPEN — D79/D80/D81 decide whether it stays |

C16, SCOPED BY D122 §5: bars new feature files IMPORTING from an open-P0 module.
P0-03 and P0-05 are open, so anything importing them is barred. Frontend phases
11–18 and the D117 claim gate build on no P0 path and may proceed in parallel.
The old blanket "C16 bars everything" reading is retired.

Open finding on the T3 path: F38 — KeyFingerprint accepts 16 hex while an
ML-DSA-87 public key hashes to 64. Two self-tests fail. Proven pre-existing. OPEN.

---

## 6 · CLOSED THIS SESSION (repo, with commits)

| Item | Evidence |
|---|---|
| Admin credential retired | 8ba6d18 — argon2id from a required env slot, fail-closed, rotation proven (200 login, structural checks, exposed token flushed by restart) |
| B-4 BACKEND complete | 450bdb6 — migration `0015_retire_revenue_split` drops the three split columns; models, schemas, service and agent prompt cleaned; 4 regression tests; suite 1,686, exit=0 |
| Relay corrected | 372bbc1 — CR-0001 withdrawn in full; CR-0002 authoritative (the treasury response is 2 fields) |
| HANDOFF row + ledger D124 | 18496dd / ce54eb4 — suite baseline 1,682 → 1,686, +4 tests, zero deletions |

B-4 FRONTEND half: status UNVERIFIED. The addendum names only the backend.
Confirm before closing queue item 6b. The frontend owes CR-0002 (2-field
treasury response).
Prior-session closures (the 2026-11-11 collab-corpus programme) are recorded in
ledger v1.6 and in git history; not repeated here.

---

## 7 · INFRASTRUCTURE CHANGED THIS SESSION (no repo commit; read-back named)

These are infrastructure changes, not C17 completions. Evidence is named; nothing
here is claimed as a gated repo task.

- Ollama bridge FIXED: new container `ollama-relay-webui` (host network, restart
  unless-stopped) forwards 172.28.0.1:11435 → 127.0.0.1:11434. Ollama stays on
  loopback; no network exposure. The old relay and the other projects are
  untouched. Evidence: listener on 172.28.0.1:11435, version reply, container
  reach 200.
- WebUI connections cleaned: removed the two dead Ollama URLs
  (host.docker.internal:11434 and 172.17.0.1:11435); added the working relay;
  17 models visible. OpenRouter connection disabled — local only. The
  noorix-gateway shim (`services/shim.py`, 172.28.0.1:8200) identified and KEPT.
- RAG embedding: `noorix-embed` verified at 1024 dims through the relay; Documents
  engine set to Ollama. The endpoint correction (172.17.0.1:11435 →
  172.28.0.1:11435) is ISSUED; application UNVERIFIED — read it back before any
  re-index.
- Model audit: 12 Modelfiles saved to `~/harmos-setup/*.modelfile`. Only
  `aegis_40b` and `noorix-meta-judge-24b` carry SYSTEM prompts; the rest are base
  plus parameters.
- Backups taken: `~/open-webui-inspect.json`, `~/open-webui.env` (chmod 600).
- Corpus audit: full doc inventory listed; the 31-file RAG set is a subset of a
  larger tree. The lean-corpus plan is drafted, pending founder approval.

---

### 7.1 SESSION DELTA — later 2026-11-13, measured

- WebUI presets PURGED: 11 rows to 0. Four carried live retired-workflow prompts
  (BACKEND 18,725 chars, DOCS 8,553, FRONTEND 4,973, T3-FAST 2,411 = 34,662).
  DB backed up first. The corpus wipe alone had not touched them.
- `.fix_presets.py` REMOVED. It read MODEL_PROMPTS.md and republished the four
  retired blocks as presets plus a Muse Ember persona. Muse Ember was absent
  from the model table, so it never ran. It is NOT the .fix_backups producer —
  falsified by grep: no shutil, no backup, no docker call. F40 stays UNKNOWN.
- MODELS: noorix-code-fallback and noorix-harmos-32b-coder deleted, same blob
  340562ab9d96: 23 GB disk and 28 GB VRAM freed. 17 tags to 15.
- gpt-oss:120b PULLED. Adopted as local T3 reviewer on C13 lineage grounds: the
  T3 coder is Qwen lineage, so a Qwen reviewer shares its assumptions. Fit is
  documented on dual-3090-class hardware; Nemotron's stated optimal hardware is
  eight times this box.
- CLAUDE CODE INSTALLED: 2.1.323. Not wired.
- FOUNDER DECISION: SHA-512, Option A. Every digest in a HARMOS object moves,
  not the root alone — a leaf collision at 2^85.3 forges a payload binding and
  a wider root cannot see it. OID 2.16.840.1.101.3.4.2.3. Bitcoin's internal
  SHA-256 stays. D85 §3 and §17's receipt-digest row are amended by append;
  the D-entry is owed in Appendix H.
- LEDGER now Version 1.7. Stale worktree pruned.
- STILL GATED: C21. Claude Code being installed does not lift it.

## 8 · NEXT SINGLE ACTION

RESUME PROBES — run before believing any claim in this file (ledger HANDOVER item 2):

    cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend"
    python scripts/verify_all.py --self-test

Reading order: the ledger Current State block, then APPENDIX G (D125–D139,
F40–F43, C21–C25), then D69 downward, then Sections 17–22, then Appendix A
(18.1, 23–27), then Appendix D (D118), then Appendix E (D120–D121), then the
register. Appendix G IS the two-seat workflow; skipping it loads the retired
five-window relay.

APPENDICES G AND H HAVE LANDED (2026-11-13). The ledger body is now current:
Section 3 (523 tracked, migrations 0015, suite 1,686, 21 test files), Section 17
(hash rows and transport), Section 19 (two seats, SHA-512 trust stack), Section 21
(contract-delta record, relay retired) and Section 31 (P0-01 CLOSED, order
P0-03 first) were all replaced. The five-window relay no longer appears anywhere.

SHA-512 IS BINDING (D140, Option A): every digest in a HARMOS object moves, not
the root alone. D85 §3's root-only wording is withdrawn. Bitcoin's internal
SHA-256 stays. D95 and D83 form remain founder-gated and must be answered in the
same format freeze.

The doc rewrite is COMPLETE. Appendix I (D144-D147, F45, C27) records the
RUNBOOK/REVIEW cancellation, the OpenRouter wiring, the ZDR relaxation with its
read-back still owed, and the sparse-checkout boundary defect. gitleaks 8.16.0 is
installed from the distro repo; its version string is unstamped, so the guard
records the package version, not `gitleaks version`.

Immediately after, in order:
1. Incident residue closure (section 1) — before any new backend feature.
2. The two remaining C21 gates: a SANITIZED builder repo and the bundle guard.
   Claude Code 2.1.323 is installed and wired to OpenRouter; installation is no
   longer the blocker.
3. The backend queue (Part 2, section 10). Backend first, then frontend, same
   two seats.

C21 BOUNDARY DEFECT, found 2026-11-13 before any exposure: git sparse-checkout is
NOT a security boundary. Excluded files remain in the shared object store, so
`git show HEAD:<T3 path>` still resolves from a linked worktree. The builder tree
must be an independent sanitized snapshot — no shared objects, no remote, no
alternates, Bash denied — not a worktree with a deny list.
---

## 9 · BLOCKED ON — founder decisions; no AI takes them

CARRIED (ledger §31, D123 class b):
- D79 — recompile SAFE or record UNSAFE as accepted scope. Everything downstream
  pins to the vk digest. D79 and D81 are ONE work item (a recompile changes the
  SRS requirement).
- D80 — keep the EZKL proof or recompute-and-attest. Option A is the PQ-clean path.
- D95 — MMR or RFC 6962. Free until the first anchored root, impossible after. RESOLVED: RFC 6962 for all three trees (D149).
- D100 residual — the 16 KUN parameters. Composition, q_kun and N resolved by the
  brief; the parameter set is not.
- D83 form — SLH-DSA: wait for the wheel, take a new dependency, or LMS (D84). RESOLVED: required SLH-DSA co-signature, native provider gated (D151).
- D106 — co-founder's public-service status. Legal, before term sheets.
- Supply-chain section — blocked on founder scope plus signer answers.
- Presenter slots — reranker model · clone path (per-request vs persistent
  reference_id) · drama-3 · eval thresholds · the 15–20 investor Q&As.
- Harmos_Deck repo — github.com/waliahmad-blip/Harmos_Deck.git per SESSION-RESUME
  §1; harmos.ai is this repo's deployed frontend. Closes VOICE_PRESENTER §12.
- Corpus decisions — Modelfile.aegis into RAG (y/n) · CODE_STANDARD.md as a corpus
  file (y/n, after its audit).
- Q-DECK triad — Q1 veto built or designed · Q3 names on the deck · Q4 conclave
  wired or designed (one bare-shell pytest run of test_conclave_live.py closes it)
  · Q5 fail-closed policy when Aegis is unavailable. Q2 largely answered by canon
  (sovereigns govern, validators settle) — confirm.

NEW THIS SESSION (2026-11-13):
- Harness: RESOLVED. Claude Code 2.1.323 installed at ~/.npm-global/bin/claude and
  wired to OpenRouter (Haiku, ask-before-acting). Remaining: the two C21 gates.
- Advisor seat identity: this chat, or a dedicated maths window (Gemini 4 Argon
  via the Vertex credit, or Opus 5.5). Screen minimum governs; not opened.
- Local instrument: RESOLVED by D141. gpt-oss:120b pulled as the T3 REVIEWER on
  C13 lineage grounds; noorix-coder stays the author. Nemotron declined for this
  seat. code-fallback and harmos-32b-coder retired. STILL OPEN: aegis:40b keep or
  retire, and the gpt-oss smoke test that earns it the seat.
- Lean corpus: approve the KEEP / RETIRE list in section 12 before any re-index.
- Triad mapping (section 4): PROPOSED. Becomes binding only on the Part 3 appendix.
- Incident residue: the two pre-rotation DB backups — delete or encrypt.
- P0-01 cross-check after 1e8a49c — confirm PASSED.
- B-4 FRONTEND half — done or still open. Git shows no frontend commit.
- Dependency approval (D104 §2 rule): pytest-cov (coverage measurement, small)
  and lizard (function length and complexity against D122, small). Named, not
  installed. Task 2 of the first-task protocol waits on this.
- The eight ghost screens: confirm the BUILD / REMOVE split in §10.1. D115
  permits two resolutions and no third.

---

## 10 · THE WORK QUEUE, IN ORDER

Founder order 2026-11-13: ALL backend files first, then frontend, same two seats.
C16 as scoped by D122 §5 PERMITS frontend in parallel; the founder has chosen
sequence. The permission is recorded, the order is the founder's.

| # | Item | Seat | Gate |
|---|---|---|---|
| 0 | Finish this doc pair: Part 3 ledger appendix, Part 4 status replacements | advisor + founder | ledger wins until amended; the old relay is law until the appendix lands |
| 1 | Incident residue: Stripe env-slot and rotation · DEBUG check · backup decision · JWT signing-secret rotation · git-history scrub · secret scanning in CI | founder + Screen 1 | before any new backend feature |
| 2 | C21 gates: sanitized builder repo (no shared objects, Bash denied) + bundle guard + gitleaks. Claude Code installed and wired | founder | install DONE; no T3 file reachable on disk OR through git objects |
| 3 | P0-03 security.py named invariants | Screen 3, hand edits | regression test per §31.4; C16 lifts only when P0-03 and P0-05 both close |
| 4 | P0-05 circuit disposition: D79 / D80 / D81, plus D102 pk.key provenance and move | founder decides, Screen 3 executes | vk digest re-pinned or scope recorded |
| 5 | F38 KeyFingerprint 16-hex vs 64-hex | Screen 3, hand edits | the two failing self-tests pass |
| 6 | Bazar shared rate store, redis >= 5.1.0 | Screen 1 | C12 blocker; quota enforced once, not per worker |
| 7 | ASK completion: §23.1 ingestion, S4 calibration tables, published threshold set, ask-v1 | Screen 1 | C10 versioned thresholds; C11 wording; UNKNOWN rate published |
| 8 | Operational hygiene: F30 heartbeat · F31 UUID rotation and file-read · F34 TPM group · F26 halo2 version probe · F29 DID real-or-aspirational | Screen 1, founder for TPM | each finding closed with evidence |
| 9 | Coverage measurement (D104, pytest-cov) and the swallowing-handler census on signing, verification, canonicalisation | Screen 1 | which T3-reachable files have ZERO coverage |
| 10 | CI: wire verify_all.py, widen ruff one family at a time | Screen 1 | D74 order; frontend job comes with the frontend phase |
| 11 | E13 second independent verifier, plus canonicalisation golden vectors | Screen 1 spec, independent author | C13 diversity; byte-for-byte verdict agreement |
| 12 | Stage 5 free window: SHA-512 for every HARMOS digest (D140; D85 amended) · SLH-DSA form (D83) · E6 clock skew · D95 · genesis (§28.3) · restore drill (§28.2) · FIRST ANCHOR | founder + Screen 3 | THE ONE-WAY DOOR. E6 must run before the first anchor |
| 13 | Frontend: B-4 frontend half (owes CR-0002, 2-field treasury) · D115 ghost screens · D114 copy consolidation · D117 claim gate · D116 CI · THEME_CONTRACT extraction (D110) · motionRegistry (D111, C15) · phases 11–18 | Screen 1 | theme before screens; one dictionary before the scan |
| 14 | Presenter: eval run (40 golden, 10 refusal, 10 banned), H button go-live | Screen 1 client module only | VOICE_PRESENTER §14 boundary; no citation, no answer |
| 15 | Research track: KUN-PQ (R7), remaining E-series | advisor + Screen 3 | twelve tests are the bar; never blocks the receipt loop |

### 10.1 FIRST-TASK PROTOCOL — whoever takes over runs these three, in this order

Ranked by what each unblocks. All three are READ-ONLY. C16 does not bar an audit.

TASK 2 FIRST — BACKEND DEEP AUDIT. Unblocks: trust in the 1,686 number, and the
list of T3-reachable files with ZERO coverage. D104 §3 says that is the
measurement that matters, not the percentage.

Dependency request first (D104 §2 rule — package, reason, size):
pytest-cov · reason coverage measurement · size small.
lizard · reason function length and complexity against D122's 80-line law · size small.
Neither is installed. Founder approves before the first command runs.

    cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend"
    python -m pytest --cov=src/harmos --cov-branch --cov-report=term-missing -q
    ruff check --select BLE001,S110,S112 --statistics src/
    lizard src/harmos -L 80 -C 15
    git ls-files | grep -E "merkle|security|verify|provers|circuits|artifacts"

Read the coverage report AGAINST the T3 file list. The deliverable is four
numbers: T3 files with zero coverage · functions over 80 lines · swallowing
handlers reachable from signing, verification or canonicalisation (D70 §6, the
narrow rule, not the retired file-wide count) · the deepest function per T3 file.
Parser counts govern (D71 §4). grep counts do not enter the register.

TASK 1 SECOND — FRONTEND AUDIT. Unblocks: the frontend phase and the H9 census
(D115, Section 32). Cheap, read-only, no dependency.

    cd "/data/Omen/AI_Projects/Harmos AI/harmos-frontend-v2"
    grep -rn "AuditsPage\|StatusPage\|HowItWorks\|GlossaryPage\|NotFound\|SignupPage\|ProfilePage\|GenesisMoment" src
    find src -iname "*Page*" -o -iname "*HowItWorks*" -o -iname "*NotFound*" -o -iname "*GenesisMoment*" | sort

D115 permits TWO resolutions per screen and no third: BUILD IT, or REMOVE it
from the build package. DEFER is not a resolution. Advisor recommendation,
founder decides:

| Screen | Resolution | Why |
|---|---|---|
| NotFound | BUILD | the router needs it; trivial |
| StatusPage | BUILD | a trust product owes public status and the ladder table |
| HowItWorks | BUILD | the stranger-verify explainer is the front door |
| GlossaryPage | BUILD | barzakh, isnad, jarh need definitions for a stranger |
| AuditsPage | REMOVE now | depends on an audit-trail surface that does not exist; re-add when it does |
| SignupPage | REMOVE now | ASK is no-account, Bazar is API-key; accounts are an unbuilt scope |
| ProfilePage | REMOVE now | same unbuilt auth dependency as Signup |
| GenesisMoment | REMOVE now | a marketing moment, not a launch gate; a section of HowItWorks suffices |

All eight resolved before any new screen is added (D115 §4).

TASK 3 THIRD — STAGE AUDIT, declared versus delivered. Unblocks: scope honesty
for the seed round, and the H9/H11 census. No command produces this; it is a
reading task.
Method: for each stage 0–9, extract every declared artifact from BLUEPRINT.v2.md,
the stage gate reports and the D-entries; map each to a file on disk or a test;
emit DECLARED / DELIVERED / ABSENT. The absent-never-cite list in section 13 is
the seed of that table. The advisor does the reading; the founder pastes the
stage documents. Specs are shareable, T3 source is not.

### 10.2 E-SERIES PRIORITY against the receipt loop

Quality, not security (D108). None of these adds a security property against an
adversary. Order, highest first, with the queue item each rides:
E13 (item 11) · E6 (item 12, MUST run before the first anchor) · E4 finish
(items 3–5, the signer) · E8 and E9 (item 11) · E1 re-run after P0-03 closes ·
E3 and E10 (item 7, ASK calibration) · E11 and E12 (item 15, KUN) ·
E2, E5, E7, E14 (item 15).
E13 is the highest-value unbuilt item in the project (D101). Without it,
"anyone can verify" is the verified party vouching for itself.

### 10.3 KUN PLACEMENT — last, and never blocking the loop

KUN rides queue item 15. It is the project's most original work and it buys
zero launch value. Four hard notes, binding on any implementation:
1. R7 requires FRI-class plus SHA-384 (D120); KUN-PQ inner hash is SHA-512 per D162 (2026-11-16), superseding the SHA-384 inner hash in D120 R7. A halo2/KZG variant is NOT
   post-quantum; D80 Option D already names that trap.
2. The residual bound is a NUMERICAL ACCEPTANCE TEST, not cryptographic
   soundness. The verifier must recompute the residual deterministically, in
   exact or fixed-point arithmetic.
3. Term 9, (hbar/t_P) ln Omega, is about 10^36 times every other term. In f64
   that is catastrophic cancellation. E11 and E12 exact-arithmetic rules are
   MANDATORY here, not optional.
4. The twelve-test gate is referenced (D120 §5) and NEVER ENUMERATED in the
   ledger. The founder brief lists TEN. Owed: the full twelve, enumerated,
   before any KUN implementation claim. D100 residual (the 16 parameters)
   stays FOUNDER-GATED. D122 governs: functions <= 80 lines, no padding.

### 10.4 ANCHOR PRE-FLIGHT — all five must hold before the first anchor

1. Incident residue closed (section 1).
2. R1 primitive vectors pass: the KAT and the 24 verify self-tests (F39).
3. E13's second verifier agrees byte for byte on the FIRST receipt.
4. E6 clock skew measured against the signed_at-to-anchor gap (D90 §8).
5. The format is suite-agile and frozen: SHA-512 for every HARMOS digest (D140), SLH-DSA co-sign
   (D83 RESOLVED per D151), D95 RESOLVED per D149.
Plus the restore drill once before the first anchored root (§28.2) and the
genesis preconditions (§28.3). After log_id is first used the statement cannot
change. This is the one-way door.

### 10.5 COMPARATOR RE-MEASUREMENT OWED (C19)

D120 §3 records Sigstore/Rekor as "classical — fails R1". Measured 2026-11-13:
Sigstore's post-quantum programme is live (Oct 2026), ML-DSA and SLH-DSA
selected, Rekor v2 on a tile backend. That row is STALE. C19 requires
re-measurement every release, so the ladder table may not be published until
the comparator rows are re-measured. SCITT agent-receipt drafts are also active
and at least one operator already issues agent receipts. Sources and the
correction ride the Part 3 ledger appendix.

### 10.6 HARDENING GAPS FOUND 2026-11-13 — carried to the Part 3 appendix

Not queue items yet, and no decision taken. Recorded so nothing is lost:
ML-DSA single-trace side-channel results (2026) · the libcrux verification
failures (RUSTSEC-2026-0077 and the thirteen escaped vulnerabilities) as the
strongest argument for E13 · Cat-5 transport mismatch (ML-KEM-768 is Cat-3,
CNSA 2.0 wants 1024; RFC 10024 carries the 1024 hybrid) · RFC 10082 composite
ML-DSA · RFC 4998 evidence renewal for multi-decade permanence · EDPB Guidelines
02/2025 final (July 2026) on hashes of personal data and immutability · eIDAS
qualified timestamps and legal admissibility · EU AI Act Article 12 logging ·
NIST threshold call IR 8214C (threshold ML-DSA is research, do not roll your
own) · FIPS 140-3 CMVP lag for ML-DSA modules · OpenTimestamps multi-calendar
and reorg finality policy · the time-honesty limit (a receipt proves
existence-before-block, not act time) · SQLite durability and DR · dependency
pinning, SBOM and wheel provenance · presenter prompt-injection and citation
integrity in the eval · free-ASK abuse and calibration drift in production ·
bus factor one, the founder as sole executor · external crypto audit and the
SOC 2 path before the seed round.

Carried consequences (2026-11-09): studio.py:764 image template does COPY
requirements.txt while the root file was deleted — GENESIS template update owed
when Stage 8 resumes. pk.key confirmed at harmos-backend/artifacts/pk.key,
untouched, live code reads it at ezkl_engine.py:71 — D102 move is P0-05 territory.

NEW FINDING 2026-11-13: `.fix_backups/` has REGENERATED. Eleven directories dated
2026-11-11 and 2026-11-12, each holding `_crlf_probe.txt`, exist on disk after the
founder-confirmed deletion of 2026-11-09. The producer is unexplained. This is the
D107 class returning. List, confirm git holds everything, identify the writer,
then delete. Unowned.

---

### 10.7 RUNG MAP, AND THREE QUEUE ADDITIONS (D120)

The ladder is the claim instrument. Every rung names the queue item that climbs it.

| Rung | Requirement | Queue item | Status today |
|---|---|---|---|
| R1 | ML-DSA-87 receipts | 3, 5, 11 | primitive exists, rung UNPROVEN |
| R2 | SLH-DSA root second family | 12 (D83 form) | decided, unbuilt; no qualified provider (candidate pqcrypto 1.0.0, CANDIDATE, NOT QUALIFIED) |
| R3 | SHA-512 for every HARMOS digest | 12 (D140, D162; D85 amended) | decided, unbuilt; current code SHA-256, conforming change pending (D163 item 4) |
| R4 | hash-only permanence | 12 | design exists, zero anchors |
| R5 | ML-KEM transport | 16 below | wheel present, NOT QUEUED until now |
| R6 | session tokens | 17 below | rotation queued, algorithm UNPROBED |
| R7 | KUN-PQ, FRI-class | 15 | specification, not a circuit |

THREE ADDITIONS, extending the table in section 10:

| # | Item | Seat | Gate |
|---|---|---|---|
| 16 | R5 transport wiring: hybrid ML-KEM TLS. Cat-5 option is SecP384r1MLKEM1024 (RFC 10024); the wheel's X25519MLKEM768 is Cat-3 and does not meet CNSA 2.0. Match transport category to signature category | Screen 1 | hybrid negotiated and read back from a live handshake |
| 17 | R6 algorithm probe: read the JWT alg in use. Forbid alg=none and HS/RS confusion. If symmetric HMAC-SHA384, document it as Grover-safe; if RS or ES, replace | Screen 1 | negative tests: none, confusion, expired, wrong audience |
| 18 | Anchor operational policy: own calendar plus multiple public OpenTimestamps calendars, independent upgrade verification, reorg depth defining anchored versus settled, fee and calendar-outage runbook, public verifier page | founder + Screen 1 | a stranger verifies the first receipt against a Bitcoin explorer without asking us |

Naming note: the instrument is called PQ-100 and carries SEVEN rungs. The name and the count disagree; the count governs. Recorded, not silently renamed.

### 10.8 VERIFICATION LIBRARY RULE — verify, do not trust

No library is trusted because it is labelled formally verified. The 2026 evidence is
concrete: libcrux-ml-dsa shipped a defect that accepted signatures a conforming
verifier rejects (RUSTSEC-2026-0077), and thirteen vulnerabilities escaped formal
verification in the published "Verification Theatre" analysis. Sources ride Part 3.

Binding rules:
1. Mainstream audited implementations only — OpenSSL 3.5, AWS-LC, BoringSSL,
   RustCrypto. Constant-time, hedged signing.
2. Every primitive is checked against ACVP vectors AND cross-implementation
   differential tests, never against its own test suite alone.
3. A verification path may not rest on one implementation's self-attestation.
   This is the strongest argument for E13 (item 11), and it is evidence, not theory.
4. ML-DSA side-channel results from 2026 include non-profiled single-trace key
   recovery and attacks on masked implementations. Signing hardware and library
   choice are a threat-model row, not a procurement detail.

### 10.9 THE DAILY LOOP AND THE BUNDLE GUARD

Five steps, one builder window:
1. Founder pastes ONE task bundle, under 100K tokens: task, relevant contracts,
   failing tests. The ledger goes to the advisor, never into a builder bundle.
2. Builder returns plan, edits, and battery commands.
3. Founder approves and runs, then pastes the battery tail back.
4. Green → builder emits the C17 completion block: gate evidence, status
   replacement, CR block if a rendered surface changed, PGR row, line arithmetic.
5. Founder commits by explicit path, runs the cross-check, flips this file.

Positions AFFIRM / DISSENT / VETO are recorded per task in one review row — the
conclave's isnad, collapsed from six windows into one artifact.

BUNDLE GUARD — mechanical, run before every paste. The builder generates it once
under a Format D permission request; the founder runs it. Specification to hand over:
"Write a Python script that assembles a task context bundle from named files;
REFUSES any path matching merkle.py, security.py, verify.py, provers/, circuits/,
artifacts/; runs gitleaks over the assembled bundle; aborts on any T3 hit or secret
hit; prints the refused paths and exits non-zero."
Dependency request per D104 §2: gitleaks · reason secret scanning of outbound
bundles and CI · size small. Not installed.
Until the guard exists the boundary is honour-system, which section 14 forbids.
OWED BEFORE THE FIRST CLOUD-BUILDER TASK.

### 10.10 VERTEX CREDIT — defensible uses only

$1,000 GenAI App Builder credit, expires Apr 2027. Terms founder-reported, UNVERIFIED.
Permitted: ASK calibration and eval data on synthetic or public inputs · presenter
golden-question and multilingual eval generation · frontend copy drafts · load-test
harness generation.
Forbidden: T3 source, incident-tainted context, secrets. The T3 boundary and the
incident both forbid it, regardless of the credit.
Assignment: queue item 7, the ASK eval pipeline. Use it or lose it.

### 10.11 D95 — ADVISOR INPUT, NOT A DECISION

The choice is no longer blind. RFC 9942 (COSE Receipts) standardises
verifiable-data-structure profiles, and BOTH a CCF/Merkle profile and an MMR profile
exist in draft, so either tree can be exposed through one receipt format.
Advisor recommendation: an RFC 9162-style tree for Certificate Transparency
ecosystem compatibility, exposed via RFC 9942. MMR's structural append-only remains
the cheaper test surface (D95 §3: roughly 220 cases become 40).
FOUNDER-GATED. No AI takes it. Free until the first anchored root, impossible after.

### 10.12 THE ONE THING

Above all else: convert the design into a fact — anchor the first real receipt.
Zero anchors means the entire post-quantum claim is still a drawing. Item 0, the doc
pair, is the immediate step. Item 12, the first anchor, is the organizing goal, and
10.4 is its gate. Everything else — ASK, Bazar, frontend, presenter, KUN — is
subordinate to putting one permanently verifiable receipt into the world.

### 10.13 INDEPENDENT RE-REVIEW QUEUE — closed is not reviewed

CLOSED means a test passes. It does not mean a second intelligence read the file.
Every row below was written or closed by one author and never independently
reviewed. Routing is by boundary, not by convenience.

T3 — LOCAL REVIEWER ONLY (gpt-oss-120b, different lineage per C13). Never cloud:

| File | Why it is on this list |
|---|---|
| src/harmos/lib/merkle.py | P0-01 CLOSED but F38 OPEN; 33 SHA-256 sites; owns signing |
| src/harmos/core/security.py | P0-03 OPEN; never measured; no named invariants |
| src/harmos/api/v1/verify.py | P0-02 CLOSED advisory; 24 self-tests wired by F39, never externally read |
| src/harmos/lib/epoch.py | 172 consistency + 48 differential cases; 3 SHA-256 sites; D95 open |
| src/harmos/lib/anchors_ots.py | permanence path; never independently reviewed |
| src/harmos/provers/ezkl_engine.py | P0-05 OPEN; reads pk.key at :71; no provenance (D102) |
| circuits/ and artifacts/ | P0-05; check_mode UNSAFE; the vk digest is the acceptance test |
| src/harmos/services/citadel_service.py | key custody and rotation; reachable from signing |
| src/harmos/services/chronicle_service.py | 4,142 lines; seals receipts; reachable from signing |

NON-T3 — the cloud advisor may review these now:

| Item | Why |
|---|---|
| B-4 backend diff 450bdb6 | migration 0015 plus models, schemas, service, agent; 4 tests only |
| admin credential 8ba6d18 | argon2id fail-closed; rotation proven by one login |
| presenter chunking.py and settings.py | own battery only; no second reader |
| ask_pipeline, ask_evidence, ask_verdict | IN BUILD; classify T3 adjacency before review |
| frontend B-4 half and the ghost screens | owes CR-0002; D115 unresolved |

WHAT EACH REVIEW MUST PRODUCE, or it is not a review: named invariants · defects
with file and line · one regression test per defect that FAILS if the defect
returns (§31.4) · a replaced row, not a verbal pass.

TRIGGER: T3 rows open when gpt-oss-120b passes one real review task. Non-T3 rows
are open now. P0-01's post-commit cross-check after 1e8a49c is still founder-confirm.

## 11 · WHAT THE NEXT SESSION MUST NOT DO

- Skip the final cross-check. Every file: gate → battery → gated commit →
  cross-check AFTER the commit. Founder's standing order, 2026-11-08, permanent.
- `git add -A`. Commit by explicit path only. The in-flight list is a SNAPSHOT,
  never an authority (F41). Measured 2026-11-13: the tree also carried
  .gitignore, docs/collab/MODEL_PROMPTS.md and harmos-presenter/voice/tts.py
  modified, two unexplained .jpg deletions, and four untracked paths;
  BLUEPRINT.v2.md had left the list. Re-read `git status --short` before every
  commit. tts.py sits in the directory the builder must not touch.
- Cite the constraint set: C1–C25 bind. C21 mechanical T3 exclusion and the
  bundle guard · C22 founder-only executor, approve-before-run · C23 verification
  diversity, ACVP plus cross-implementation · C24 no economics in any retrievable
  corpus · C25 every count produced by a command, never asserted.
- Let the cloud builder read T3 source. The exclusion is MECHANICAL — a working
  tree where those files do not exist. A deny list alone is not the boundary;
  documented bypasses exist.
- Let any AI run a command unapproved. The founder is the only executor.
- Claim "zero-knowledge" or "post-quantum" for the conservation proof (F22, C2).
- Claim "permanent" for an unanchored receipt. Zero anchors today.
- Claim any superlative without its measure, comparator and date (C14, C19).
- Say "accurate" for an ASK verdict, or imply a receipt proves a payload true (C11).
- Say "true", "truth" or PROVEN for a CL-2 or CL-3 claim (C18).
- Type a module count in prose — read plane_count().
- Put the ledger into RAG. It is pasted WHOLE into the advisor window.
- Route noorix-coder ↔ noorix-challenger as corroboration — same blob (C13).
- Clone any voice but the owner's (VOICE_PRESENTER §5A).
- Break the presenter pipeline. The builder touches only its client module and
  the H button (VOICE_PRESENTER §14).
- Re-raise RETIRED findings. Consume a name value as a parameter (C20).
- Ship in-circuit SHA-256 in halo2 (C7), or pin a vk on halo2_gadgets < 0.5.0
  without an explicit check (C8).
- Call an operator-run server a witness (C9). Replicas are replicas.
- Issue a verdict without a published, versioned threshold set (C10).
- Enforce a tenant quota with a per-process counter (C12).
- Accept a second verifier sharing language, author or code with the first (C13).
- Build a screen without a motion registry entry (C15), or a new feature file
  importing an open-P0 module (C16 as scoped by D122).
- Claim completion without the status surface replaced (C17).
- Push a tag without written permission (R16). Invent an endpoint, column, number
  or UUID (R8). Paste a diff block — FIND and REPLACE are verbatim (§30.3).
  Hand-type a D-number (§30.5).
- Batch-script a T3 file. Hand edits only (D30 item 4).
- Re-index RAG before the corpus audit is approved and the embedding endpoint is
  read back from disk.
- Delete a local model, touch the other projects' containers, or expose Ollama to
  the network. It stays on loopback.

---

## 12 · RAG STATE

MEASURED 2026-11-13, by ls and sha256sum. This supersedes the inventory in the
paragraph below, which named only 26 of the 31 files actually present.

- FIVE files are present and were unlisted: BAZAR-AFFILIATE.md,
  VALIDATOR-ECONOMICS.md, CODE_STANDARD.md, founder_guide.md, README_COLLAB.md.
- DEFECT, URGENT: the two ECONOMICS documents are in the retrievable set. The
  presenter's binding law forbids quoting economics figures and routes them to
  the founder. A corpus that contains them makes that law unenforceable —
  retrieval can serve the exact figures the presenter may not say. Remove both.
  Founder decision, owed now.
- CODE_STANDARD.md is present although the predecessor of this section listed it
  as a pending founder decision (y/n, after its audit). The decision is unrecorded.
- HANDOFF.md is in the set, and the knowledge copy is now STALE. Manifest digest
  adf08c758e4c47950c41c47fe6e3be6629074b6dc671aa90ce8569b20dc9daab; the live file
  differs. Retrieval will return the retired five-window routing, the old HEAD
  and the blanket C16. This section declares the handoff NEVER RAG — a policy
  change from the previous list, and it needs founder confirmation.
- ACTIONS OWED, in order: (1) remove HANDOFF.md and the two economics documents
  from the knowledge set; (2) record the CODE_STANDARD decision; (3) regenerate
  the manifest; (4) re-verify against it; (5) only then consider any re-index.
  NO RE-INDEX HAS BEEN PERFORMED. Nothing is deleted without a backup first (R3).

CURRENT ON DISK: 31 files at `/home/harmos/harmos-rag-knowledge/`, verified
2026-11-11. Manifest `/home/harmos/harmos-upload-manifest.sha256`. Settings
applied and read back at that date: markdown header splitter ON, extensions
md/txt/json/ts.

CHANGED THIS SESSION: embedding engine moved off sentence-transformers
all-MiniLM-L6-v2 toward Ollama. `noorix-embed` measured at 1024 dims through the
relay. The Documents embedding endpoint was `http://172.17.0.1:11435` — the dead
bridge. Correction to `http://172.28.0.1:11435` ISSUED. Engine value, model name
and endpoint value are UNVERIFIED — read them back from the UI before any
re-index. NO RE-INDEX HAS BEEN PERFORMED.

PROPOSED LEAN CORPUS — pending founder approval, three knowledge types:
- AUTHORITY: the ledger. Whole-paste to the advisor. NEVER RAG.
- STATE: this handoff. Living, direct paste. NEVER RAG.
- REFERENCE, the RAG set: WIRE_FORMAT · THREAT_MODEL · ASK_CONTRACT · CONTRACT ·
  QUALITY_GATE · VOICE_PRESENTER · PQ-VERIFICATION · PARAMETERS · CBOM.json ·
  CODE_STANDARD (after its audit) · THEME_CONTRACT · motionRegistry.ts ·
  ZK_AND_PQC_ARCHITECTURE (after the F22 wording check).
- RETIRE from RAG, replaced by ONE RUNBOOK: BACKEND_TO_FRONTEND ·
  FRONTEND_TO_BACKEND · COMMAND_PROTOCOL · SESSION_START · RESUME_FORMAT ·
  MODEL_PROMPTS · MODELS · collab README. QDECK-CONCLAVE is rewritten for two
  seats. ROADMAP is superseded by section 10.
- SEPARATE presenter corpus: dossiers, QA banks, voice laws, user guide, theme.
- FOUNDER-ONLY, never in any corpus: harmos-pitch, VALIDATOR-ECONOMICS,
  BAZAR-AFFILIATE.

NEVER INTO RAG (carried, binding): the ledger · T3 source · `.env`, `pqc.env`,
`*.key` · the owner's voice clip (biometric) · the dossiers and QA banks
(presenter corpus, docs/DOSSIERS/) · in-flight worker files.

Corpus rules restated: nothing enters without its battery · no escaped pipes in
table cells · patch anchors read from disk · a changed fact gets a dependency
sweep · refresh the knowledge copy after every corpus change.

---

## 13 · MEASURED CONSTANTS (for the next AI)

- Suite 1,686 passed, 32 warnings, exit=0, bare shell (D124). Coverage UNMEASURED.
- Tracked files 523 (git ls-files, 2026-11-13). Section 3's 416 and the 449
  carried from 2026-11-08 are both superseded. Test files 21 (18 + 3).
- KAT vectors 348,766 B. ML-DSA-87 sig 4,627 B / pk 2,592 B — absolute.
- SLH-DSA-SHA2-256s sig 29,792 B (D83) — assert the length exactly.
- `cryptography` 50.0.2: ML-KEM PRESENT, SLH-DSA ABSENT (import-probed).
- Host OpenSSL 3.0.13: no ML-DSA, no SLH-DSA on CLI paths.
- manifest.json: post_quantum false plus quarantine note (052e4b6);
  check_mode UNSAFE (D79 open).
- Circuit: logrows 17, num_rows 38, scale 8, range ±128 units, inputs and outputs
  Public. SRS 16,777,476 B, exactly 2.0x the 8,388,608 B artifact cap. vk 263,431 B
  digest-pinned. pk.key 553,912,075 B, untracked, live code reads it.
- PQ numbers, classical then quantum: SHA-256 collision 2^128 then 2^85.3 (BHT) ·
  SHA-384 collision 2^192 then 2^128 · SHA-512 collision 2^256 then 2^170.7 · ML-DSA-87 ~2^192 then ~2^128 ·
  BN254 and Ed25519 BROKEN by Shor. Ed25519 is on no signing path (3 hits, all
  comments or a DID URL).
- 18 planes, 14 surfaces — read plane_count(), never type it. 26 route files,
  32 /v1/ prefixes, 73 tables. Migrations head 0015_retire_revenue_split.
- Parser counts govern: BLE001 181, E722 0, T201 6 (D71). 56 swallowing handlers,
  33 in merkle.py — D70 retired as a finding; the narrower rule survives.
- KUN-PQ target: FRI plus Fiat-Shamir, unconditional in the QROM, SHA-512 inner (D162; supersedes the SHA-384 inner hash in D120).
  Twelve tests are the bar.
- E-series: E1–E14 defined, 2 run. E1 exit 3 (the Ω/E_res joint shift is real;
  ψ/φ rescaling is linearised, not a hole). E4 exit 4 INCOMPLETE (masking-vector
  reuse untested). E14 NOT RUN. Quality, not security (D108).
- Highest-value unbuilt: E13, the second verifier (D101). Without it, "anyone can
  verify" is the verified party vouching for itself.
- PQ-100 ladder 0 of 7. Zero ASK receipts, zero anchors.
- ABSENT, never cite as existing: `workspace/bin/ws-check`, `tasks/`, `evidence/`,
  `ABJAD_CHARTER.md`, `SECURITY.md`, `LICENSE`, `CHANGELOG.md`, `emit_vectors.py`.

---

## 14 · THE BOUNDARY

T3 SOURCE — never leaves this machine, no cloud AI reads it:
`src/harmos/lib/merkle.py` · `src/harmos/core/security.py` ·
`src/harmos/api/v1/verify.py` · `provers/` · `circuits/` · `artifacts/`.
Plus every file reachable from signing, verification or canonicalisation
(D30 item 4). Hand edits only, no batch script, ever.

MECHANICAL EXCLUSION, not honour-system: the cloud builder works in a tree where
those paths do not exist. Deny rules alone have been bypassed in documented
cases. If a task needs T3 source, the task STOPS and moves to Screen 3.

SHAREABLE with the advisor: the ledger (whole), this handoff, and the specs —
WIRE_FORMAT, THREAT_MODEL, contracts, PARAMETERS. Specs are not source.

SECRETS — never into any chat, any corpus, any commit: `.env`, `pqc.env`, `*.key`,
tokens, the healthcheck UUID, the Stripe webhook secret, the JWT signing secret.
Anything that ever entered a cloud transcript is burned.

EXECUTION: the founder is the only executor. Approve before every command.
Commit by explicit path. Cross-check after every commit.

---

## 15 · INFRASTRUCTURE — standing map

REPO `/data/Omen/AI_Projects/Harmos AI`, branch `stage1-real-pqc`.
harmos-backend/ (FastAPI, SQLite WAL) · harmos-frontend-v2/ (Svelte 5, Vite 6,
TS 5.7) · harmos-presenter/ (33 files) · harmos-pitch/ (founder-only).

WEBUI: container `open-webui`, image ghcr.io/open-webui/open-webui:main, host
:3000 → container :8080, volume `open-webui` → /app/backend/data, network
`noorix-webui` (172.28.0.0/16, gateway 172.28.0.1), restart unless-stopped.
LAN address http://192.168.18.114:3000.

OLLAMA: host service on 127.0.0.1:11434, v0.40.15. 17 tags, 12 distinct blobs.
Loopback only — never exposed.

RELAYS: `ollama-relay` (172.17.0.1:11435, the original, untouched) ·
`ollama-relay-webui` (172.28.0.1:11435 → 127.0.0.1:11434, added 2026-11-13, host
network, restart unless-stopped). WebUI uses the second.

GATEWAY: noorix-gateway, `/data/Omen/AI_Projects/noorix-gateway/services/shim.py`,
172.28.0.1:8200, client-key gated. Kept.

DO NOT TOUCH — other projects on this box: astraea_core, covenant_engine,
vision_verify, realtime_mesh, vanish_engine, ourchemistry_redis,
ourchemistry_postgres, searxng.

BACKUPS: `~/open-webui-inspect.json`, `~/open-webui.env` (chmod 600),
`~/harmos-setup/*.modelfile` (12 files).

HARDWARE: 2x RTX 3090, 24576 MiB each. 60 GiB RAM. Root 1.8T with 1.3T free,
/data 1.8T with 1.6T free.

CRONS: anchor 20 5 * * *, alarm 17 * * *, replica 25 5 * * * PKT.
WORKERS: uvicorn on 8001, 8003, 8005, 8007 — the per-process rate-limit defect
that C12 blocks the Bazar API on.
## 2026-11-14 — Laptop draft import and current gate status

- Laptop draft corpus copied to docs/collab/laptop-drafts/.
- Sanitized builder measured: 288 tracked files, 58 Python files closure-clean.
- Unclosed evidence measured: 398 tracked files, 168 tracked Python files.
- Guard: BUNDLE_GUARD_OK for the frontend bundle.
- Independent checks: T3_ABSENT, NO_ALTERNATES.
- Ledger updated: F46, D152, D153, D154, D155.
- Wire format v2: 25 rulings adopted by reference to LEDGER_ENTRIES_DRAFT.md.
- RAG: upload manifest created; 13 markdown files plus the final corrected pitch deck PDF.
- Next real work: begin the first product task after explicit commit of these docs.

## 2026-11-15 — C21 evidence recorded, C21 still shut

- Builder boundary re-verified read-only: T3_ABSENT, empty remote, NO_ALTERNATES, 288 files, 58 Python.
- Two unclosed evidence repos exist (-unclosed-evidence, -unclosed-evidence-2), each 398/168.
- Founder battery: 34 passed, 0 failed. Negative guard on real builder: T3 merkle.py rejected, rc=1.
- Ledger: F47 recorded. C21 still shut: script review and rebuild output open. D156 not drafted.

## 2026-11-15 — C21 gate satisfied (D156)

- F48: real rebuild report quoted verbatim (V1–V7 PASS, closure 0 forbidden, one SANITIZED_BUILDER_OK).
- Script review docs/collab/C21_SCRIPT_REVIEW.md signed; R14 (inert Write rules, cosmetic) added in §8.
- Fix-before-lift met: whole-builder gitleaks no leaks rc=0; builder-session canary Read and Grep both denied.
- D156 appended: cloud-builder work permitted on builder HEAD 01bec90 via guarded bundles, 80,000-token cap.
- harmos-presenter/voice/tts.py held uncommitted, pending a separate founder decision (Fish-direct path).
- Next: FRONTEND_POLISH_TASK.md.

## 2026-11-15 — D157 TTS route; presenter launcher

- D157: presenter TTS = Fish Audio DIRECT (founder ruling). VOICE_PRESENTER.md §3/§4/§5/§5A updated.
  Flagged, not decided: consent text names neither route; custody change (Fish holds the voice);
  drama-3 fallback off-route, launch pricing expires 2026-11-30.
- voice/tts.py still held uncommitted.
- Presenter launcher: harmos-presenter/__init__.py + __main__.py (stdlib). `python3 harmos-presenter serve
  --store <store>` binds 127.0.0.1:8300 from settings; GET /health 200 proven on a throwaway store.
  scripts/ingest_all.sh and eval.sh still call `python3 -m harmos_presenter...`, which still fails. Not fixed.

## 2026-11-16 — wire v2 measurements and status

- D95 is RESOLVED per D149 (ledger:3284). D83 FORM is RESOLVED per D151
  (ledger:3309). The statement at :208-209 that both remain founder-gated
  is superseded by this bullet. That line is left intact as a dated record.
- The 2026-11-14 bullet at :787 said 25 rulings adopted by reference. That
  stands. Current position: 19 PREPARED, 4 NEEDS (D-8, D-13, D-16, D-21), 2 RESOLVED (D-11 by D159, D-12 by D160; founder rulings, 2026-11-16).
- MEASURED, founder-executed: execution_receipts holds 16 rows — 14
  pre_genesis_non_canon with empty fingerprints and 36-byte signature
  fields (unsigned stubs), and 2 canon with full 4,627-byte ML-DSA-87
  signatures under fingerprint 1e4f07b9c5944dcf. The count at ledger:21-22
  marked UNVERIFIED is now VERIFIED at 16.
- The 2 canon receipts are legacy-JSON, not format_version 1 objects: their
  signed bodies omit format_version, log_id, sig_ctx, epoch_day, salt,
  content_hash, registry_ref, prev_receipt_hash and proof_descriptor.
  Zero v1-format objects exist. Re-issue under v2 is required by D159
  item 9 and is NOT YET PERFORMED (founder-run; needs the genesis signing seed). Originals stay unchanged.
- genesis_epoch holds one row: epoch 0, ML-DSA-87, 2,592-byte public key,
  recorded 2026-11-02T16:05:25Z, receipts_at_genesis 14 — CORRECT, since
  both canon receipts were signed after it. The genesis key is retained.
- epoch_anchors 0, anchor_proofs 0, ask_receipts 0. Nothing anchored.
  The one-way door is still open. Phase 5 has not begun.
- CORRECTION to :777: uvicorn ports 8001, 8003, 8005 and 8007 belong to
  other projects' containers, not HARMOS (AUD-02).
- THREAT_MODEL T14: the count is 16, VERIFIED 2026-11-16, not "14 plus
  receipt #15". T11 is OPEN, not TESTED: its test asserts no row on an
  empty day, and D-5 (adopted by reference, D153) requires a root. Code not changed.
- F38 confirmed in the stored data: fingerprints are 16 hex. Still OPEN.
- New schema divergence: receipt_id is VARCHAR(64) against v1's u64;
  merkle_leaf_hash and code_manifest_hash are 64 hex (SHA-256) against
  D140's 128. v2 needs column migrations. alembic is at 0014 vs head 0015.
- SLH-DSA: host OpenSSL is 3.0.13, so no system provider. pqcrypto 1.0.0
  examined without installation and contains SlhDsaSha2_256s; sha512
  fa007292…4b6ad6ad6. CANDIDATE, NOT QUALIFIED. Not installed.
- G-4: the drafted verification chain passes for an attacker-supplied registry root (reasoning from the draft, not tested). D-19 alone does not close it. Two
  rulings needed — what the anchor commits to, and the registry trust root.
- D158 is named in commit 3df2de1's subject and is now recorded: ledger Appendix J (2026-11-16), reconstructed from code. Sections 1-4 are UNKNOWN or not reconstructed.
- Freeze: criteria 1-4 NOT MET; 5 PARTIAL; 6 NOT MET (READ items 12, 14, 19, 20, 21 unresolved after reading).
  No emit_vectors.py, no TypeScript canonical encoder, no published suite,
  no v2 normative spec. THE FREEZE TAG IS NOT CREATED.
- D163 (2026-11-16): docs-first pass. Code is deferred. SHA-512 conformance is CONFLICT until the design note and branch work land.

---

## HANDOFF 2026-11-16 — Phase B close-out

Read first: `docs/collab/PROJECT_ROADMAP_AND_STAGES_2026-11-16.md` (roadmap, stage map, resume,
section 11 for late findings). Ledger appendices K to N record the decisions and the incident.

### State at handoff
- Branch: `main` only. Local `main` shares no history with `origin/main`; nothing pushed.
  Origin has 47 commits and 146 changed files that local lacks (L1). Decide the canonical lineage
  before any push, merge, or Phase 2 work.
- Tests: backend 1792 passed, 3 skipped (ZK, needs `HARMOS_ZK_PARAMS_DIR`); crypto core 5 passed;
  presenter TTS 17/17; speak route 5/5; frontend 0 type errors.
- Live database: schema `0015_retire_revenue_split`. Migration 0016 exists in code only.
  Live-DB guard is in `migrations/env.py`: a run against the live file needs
  `HARMOS_ALLOW_LIVE_DB=1` and `HARMOS_LIVE_DB_CONFIRM=harmos.db`; destructive upgrades need
  `HARMOS_ALLOW_DESTRUCTIVE=1`.
- Incident M1: three `bazar_realms` split columns dropped (one row). Recovery is task 3.2.

### Done this session (commit trail in the roadmap, section 9)
Conduit vote signing and verification; Ask verifier over the signed v2 message; frozen core fails
closed; presenter registered as a surface; `vk.pub` rename with a private-key scan; ZK parameters
from `HARMOS_ZK_PARAMS_DIR`; validator key chain and DEV-key gate; migration 0016 (not applied);
alembic live-DB guard; `main` fast-forwarded to the verified presenter work.

### Next, in order (do not start Phase 2 or any live migration first)
1. Founder decides L1 (canonical lineage) and the other open decisions in ledger N5.
2. Wave 1: conduit view-change votes signed and verified (X1, P0), with a distinct FIPS 204 context
   and the chronicle epoch; Ask profile stored and plane ID in the binding (X7); Proxy `EXTERNAL_RECORDED`
   (X8); key-class check on the receipt signer and the deployment variable (X3, X4).
3. Wave 2: trace the 14 legacy signatures (X6); cleanup items L5 to L9.
4. Wave 3, after founder sign-off and a verified backup: apply 0016 on live, write the legacy
   checkpoint row, begin the unversioned-receipt notice.

### Do not
- Push or force-push `main` before L1 is decided.
- Run any alembic command against the live file without both confirmation variables.
- Restart `harmos-gateway.service` without permission.
- Print or commit values from `.env*`, key files, or the signing seed.

### Resume commands
See roadmap section 8. Expected: 1792 passed, 3 skipped; live schema `0015_retire_revenue_split`.


---

## HANDOFF 2026-11-16 — frontend final (later the same day)

- **Live frontend** is `harmos-frontend-v2/`. Final policy: boot screen and audio are the owner's; every other screen, component and style is the Q-DECK version. Your previous versions are in git history at `3a397eb` and earlier.
- **Removed:** the separate `harmos-frontend-qdeck/` folder (archived in `/home/harmos/harmos-snapshot-20261116/`), and the temporary `src/qdeck/` copy and its `/qdeck/` routes.
- **Checks:** 214 files, 0 errors, 0 warnings. Production build passes. Final build hash for the entry chunk: `index-WuCVPZXI.js`.
- **Final frontend URL:**
- **Founder answers:** complete record in roadmap section 13. Six items have no answer in the record and are listed there as open. https://192.168.18.114:3001/ (port 3001, owner's process, not changed). Stale-page error: a page opened before a rebuild requests old chunk names. Reload with the cache cleared.
- **Not done:** merging Q-DECK's screen logic into the owner's boot and audio work, if that is ever wanted. Decision recorded in ledger appendix U.

## Security decisions in force (2026-11-17)

- **Second factor:** 1Password (subscription) is the primary second factor for admin, CODEOWNERS, cloud and root accounts. TOTP fallback in Aegis or Ente Auth. No hardware keys. Earlier YubiKey wording is superseded (ledger appendix AA).

- **Approvals of 2026-11-17:** key-class fail-closed rule; wave order; push to `origin/monorepo-2026-11-17` after a scan; bundle-first stale branch deletion; write freeze and 30-day read sunset. Full record: roadmap section 13 and ledger appendix AB.

- **Push held:** the history of `main` contains a `.env` with real keys, also on `origin/master`. Rotation and a history rewrite come before any push. Details: ledger appendix AC.
