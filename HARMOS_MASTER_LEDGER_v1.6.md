# HARMOS MASTER LEDGER — SINGLE SOURCE OF RECORD

Version: 1.6 · Compiled: 2026-11-08
Supersedes: v1.5. This revision appends Appendix A: Section 18.1 (procurement
URLs), Sections 23–27 (ASK, Bazar API, second verifier, witnesses and gossip,
gaps register), D92–D101, E11–E13, C10–C13. Nothing above Appendix A is edited.
The register remains append-only: nothing is deleted, only marked.

Where this ledger and any other document disagree, THIS LEDGER wins until
formally amended by a dated D-entry.

================================================================================
===== BEGIN CURRENT STATE — replace between these markers each session =====
================================================================================

POSITION: Stage 4 hardening. Branch `stage1-real-pqc`, HEAD a62cbc8 (at
block write time, 2026-11-08). v0.4.0-anchored NOT CUT. v0.5.0 NOT CUT.
Zero ASK receipts (ask_receipts 0); zero anchored checkpoints (epoch_anchors 0); the main receipt log carries 16 receipts - 14 pre-genesis non-canon, 2 canon (SESSION-RESUME 2026-11-03; current count UNVERIFIED - re-measure before presenting).

MEASURED THIS SESSION (2026-11-08, by pasted command output)
- Suite: 1,682 passed, 0 failed, exit=0 FROM A BARE SHELL (re-gated this
  date; the 24 verify self-tests are wired in, F39/50b6dfe). Coverage still
  unmeasured (D104).
- cryptography 50.0.2 (uv.lock 400): ML-KEM PRESENT (import-probed),
  SLH-DSA ABSENT — D83's second family needs a dependency or a wait.
- OpenSSL 3.0.13: no ML-DSA, no SLH-DSA to CLI paths. Ollama 0.40.15;
  aegis:40b card has NO thinking key.
- Ed25519 NOT on any signing path (3 hits, all comments or a DID string).
- circuits/settings.json: logrows 17, num_rows 38, check_mode UNSAFE,
  input/output_visibility Public, scale 8, range ±128 units (F23).
- manifest.json: post_quantum false + quarantine note; SRS 16,777,476 B
  (2x over the artifact cap, D81); vk 263,431 B digest-pinned.
- WebUI RAG settings applied and read back: markdown header splitter ON,
  extensions md/txt/json/ts, base_url clean.
- CI: 6 jobs (lint, typecheck, audit, migrations, test, docker) — no
  verify_all, no frontend (D74, D116).
- Tracked files: 449 (the Section 3 row's 416 is stale).

TOP BLOCKERS, IN ORDER
1. F22 — the conservation proof is not zero-knowledge; inputs are Public.
   Every "ZK" on a rendered surface is false. Vocabulary sweep open.
2. F24/D79 — check_mode UNSAFE is a soundness setting, recorded, undecided:
   recompile SAFE (changes the vk digest) or record as accepted scope.
3. P0-01 lib/merkle.py OPEN (schema DDL at :2130); P0-03 security.py OPEN
   (never measured, no named invariants); P0-05 circuit OPEN (D79/D80/D81
   decide whether it stays). C16 bars new feature files until they close.
4. F38 — KeyFingerprint accepts 16 hex; ML-DSA-87 keys hash to 64. Two
   self-tests fail. Proven pre-existing.
5. F25/D85 — SHA-256 collision is ~2^85.3 PQ; the checkpoint root moves to
   SHA-384 (decided, unbuilt; free until the first anchor).

CLOSED THIS SESSION
- The collab corpus: six incomplete files completed, battery-passed,
  committed. Knowledge set: 26 files at /home/harmos/harmos-rag-knowledge/,
  manifest /home/harmos/harmos-upload-manifest.sha256. Never into RAG: the
  ledger (whole-paste into DOCS), T3 source, secrets, dossiers/QA banks.
- Founder decrees D120/D121 + C19/C20 + E14 appended (Appendix E, f2eecdd);
  truth boundary D118/C18 (Appendix D, ac57d3f); titles corrected — Wali
  Ahmad Co-Founder & CEO, Noorish Sabah Co-Founder & President (4cbd95c).
- KUN-CONSTRAINT-SYSTEM v2 (KUN-PQ: FRI/SHA-384, QROM-unconditional) and
  PQ-VERIFICATION (the after-completion programme) authored and committed.
- VOICE_PRESENTER, ROADMAP, QDECK-CONCLAVE (canon: harmos-system-prompt.md
  45/32/23, AFFIRM/DISSENT/VETO), PARAMETERS.md authored and committed;
  both founder dossiers + 161 Q&A committed (presenter corpus, docs/DOSSIERS).
- Audit close-out: AUDIT tables, CBOM C5, ZK-doc F22 reconciliation, QDECK
  canon amendment, patent wording aligned, README suite lines,
  Modelfile.aegis tracked (0c42b25), repo_audit declared in QUALITY_GATE.

HANDOVER, BINDING
1. Read this block, then D69 downward, then Sections 17-22, then Appendix A
   (18.1, 23-27), then Appendix D (D118), then Appendix E (D120-D121), then
   the register.
2. Run `scripts/verify_all.py --self-test` before believing any claim.
3. Never "zero-knowledge" for a public-input circuit. Never "post-quantum"
   for BN254. Never "permanent" for an unanchored receipt.
4. Never a module count in prose — read `plane_count()`. Never a superlative
   without its measure, its comparator and its date (C19).
5. Commit by explicit path only. No `git add -A`. The tree carries other
   workers' in-flight edits: STATE.yaml, BLUEPRINT.v2.md, wire_audit.py,
   package.json, BootSequence.svelte, api.ts.
6. Tag pushes need written permission (R16). When a fact is missing, ask —
   never invent an endpoint, a column, a number, or a UUID (R8).
7. Corpus rules live in docs/collab/HANDOFF.md RAG STATE — binding: nothing
   enters the knowledge set without its battery; no escaped pipes in table
   cells (6b, table lines only — math-mode norm bars are legitimate); patch
   anchors are read from disk, never memory; a changed fact gets a
   dependency sweep; the knowledge copy is refreshed after every corpus change.
8. Before resuming: docs/collab/HANDOFF.md is the queue — upload the 26
   files against the manifest, then the presenter build opens.

================================================================================
===== END CURRENT STATE =====
================================================================================

────────────────────────────────────────────────────────────────────────────────
SECTION 0 — PROJECT IDENTITY  [carried from v1.4, one correction]
────────────────────────────────────────────────────────────────────────────────

Name: HARMOS
Slogan (final, gated): "AI spends. Bitcoin remembers. HARMOS proves it."
Interim slogan: "AI acts. The world verifies."
Positioning: The receipt system for the machine economy.
Core loop: Act → Review → Seal → Verify  /  "Do it. Check it. Lock it. Prove it."
Patent: USPTO #63/915,788 provisional filed. Utility not yet filed.
Entity: Harmos Inc. (Delaware C-Corp). Operations: Lahore, Pakistan.
Raise: $5M seed · $15M pre / $20M post · 24 months.
Founders: Wali Ahmad (Co-Founder & CEO), Noorish Sabah (Co-Founder & President). [Titles corrected 2026-11-08 per the founder's addendum.]

⚠ CORRECTION: the Delaware C-Corp is why a US legal order reaches this project
regardless of where its storage sits. Any "sovereign EU hosting" claim must say
that sovereignty protects the LOG from operator error and local jurisdiction,
not the CORPORATION from US process. Say it precisely or an EU buyer will.

────────────────────────────────────────────────────────────────────────────────
SECTION 1 — MODULE REGISTRY  [CORRECTED: the numeral comes from planes.py]
────────────────────────────────────────────────────────────────────────────────

⚠ Section 1 of v1.4 enumerated "16 modules". That number is RETIRED.
The single source is `src/harmos/lib/planes.py`: **18 planes, 14 surfaces.**
`has_route` is False for all 18. Any numeral on a public surface is computed by
`plane_count()` and never typed.

| Codenames (permanent) | Plain name | Status |
|---|---|---|
| SYNOD | The Review Board | CURRENT |
| ORACLE | The Safety Check | CURRENT |
| GENESIS | The Safe Workspace | IN BUILD (WASM deferred, Stage 8) |
| CITADEL | The Digital Vault | CURRENT (software keys; HSM IN BUILD) |
| CORE | The Master Fingerprint | CURRENT |
| SENTINEL | The Automatic Safety Guard | CURRENT |
| VERDICT | Dispute Resolution | CURRENT |
| CUSTODIAN | Payment Protection | CURRENT (demo rails) |
| STAMP | Proof of Physical Delivery | IN BUILD (PUF, Stage 6) |
| CHRONICLE | The Permanent Record | CURRENT |
| CONDUIT | The Private Network | CURRENT (in-process WS) |
| REALM | The Control Room | CURRENT |
| MACHINA | Agent Banking & Identity | CURRENT |
| FLEET | Emergency Controls | CURRENT |
| HERALD | Connect to Your Business Tools | CURRENT |
| AGORA | The Marketplace | CURRENT (0 rows) |
| BAZAR | the verified marketplace | CURRENT |
| ASK | verify anything, free | CURRENT |

Contested classifications, recorded not resolved: `fleet` may be REALM's
implementation; `billing` may be a plane. So 18 is provisional.

────────────────────────────────────────────────────────────────────────────────
SECTION 2 — THE FOUR LAWS  [GROUNDED: each law now names its symmetry]
────────────────────────────────────────────────────────────────────────────────

NEW IN v1.5. A conservation claim with no named invariance is arbitrary.
Noether's theorem: every continuous symmetry yields a conserved quantity. So
every law below names the symmetry it rests on AND the test that proves the
symmetry holds. A law without a symmetry is a slogan.

| Law | Statement | Symmetry behind it | Test that proves the symmetry |
|---|---|---|---|
| L1 CONSERVATION | value/evidence never created or destroyed | invariance under redistribution across parties | Σin = Σout + Σfees for EVERY permutation of inputs |
| L2 OBSERVER-INVARIANCE | any verifier, anywhere, same verdict | invariance under change of verifier | two independent implementations agree byte-for-byte on the verdict line |
| L3 LEAST ACTION | every incentive state settles to honesty | minimisation of an honest-payoff functional | p·S > G for every rational adversary class |
| L4 ENTROPY PRICED | observation costs | Landauer floor kT·ln2 = 2.87e-21 J/bit at 300 K | metered bit count × floor, asserted |

MASTER RULE: DOMINATED DECEPTION — nowhere, at any scale, does lying pay.

⚠ CORRECTION — SECTION 2's SIGNATURE PYRAMID IS STALE. v1.4 §2 listed an
Ed25519 leaf leg at ~50 µs "every seal". MEASURED 2026-11-08: Ed25519 appears
in exactly three places, none of them a signing path
(chronicle_service.py:839, :2935 comments about Solana PDAs; api/v1/machina.py:201
a W3C ed25519-2020 DID verification-method URL). T2's single-signer rule holds.
The pyramid row must be rewritten to:

  receipt (leaf)        → ML-DSA-87, every seal
  daily epoch root      → ML-DSA-87 + SLH-DSA-SHA2-256s (independent assumption)
  permanence            → hash anchoring to Bitcoin (no number-theory assumption)

Two assumption families on the root, not one. See Section 17.

────────────────────────────────────────────────────────────────────────────────
SECTION 3 — VERIFIED TECHNICAL STATE  [replaced; v1.4 §3 was stale in 6 rows]
────────────────────────────────────────────────────────────────────────────────

| Fact | Value | Source |
|---|---|---|
| Repo root | "/data/Omen/AI_Projects/Harmos AI" — one repo | D58 §17 |
| Tracked files | 416 | git ls-files, 2026-11-08 |
| Python | 172 files, 118,109 lines | measured |
| Svelte / TS | 108 files / 47,321 lines; 26 files / 8,292 lines | §3 v1.4 |
| Backend framework | FastAPI monolith; 26 route files, 32 /v1/ prefixes | measured |
| Router #22 | verify.py — MOUNTED at fbe36a0, rate-limited at 064683f | D32, D40 |
| DB | SQLite, WAL, FK enforced on every connection | D45, D50 |
| Migrations | head 0014_anchors_proofs; 0013 reserved for offline queue | D38 §4 |
| Lockfile | uv.lock 499,334 B; used by CI and Dockerfile | D48 §2 |
| CI | .github/workflows/ci.yml, 113 lines, 6 jobs, NO verify_all, NO frontend | D74 |
| Tests on disk | 22 test files; 1405 collected from a bare shell | D69 |
| Suite status | green from a bare shell: 1655 collected, 1655 passed, 0 errors | D69 section 5 |
| KAT vectors | tests/vectors/mldsa87_kat.json 348,766 B | measured |
| Circuit | logrows 17, num_rows 38, scale 2^8, check_mode UNSAFE | measured |
| vk.key | 263,431 B, sha256 6756b823…96fd1dc0, TRACKED | D42 §1 |
| kzg.srs | 16,777,476 B = 2^19 G1 points, sha256 41509f38…7655db7, untracked | D42 §1 |
| pk.key | 553,912,075 B = 528 MiB, untracked, still in tree | D63 §6 |
| Artifact cap | HARMOS_VERIFY_MAX_ARTIFACT_BYTES=8388608 (.env:38) | measured |
| Cap vs SRS | 16,777,476 / 8,388,608 = exactly 2.0× OVER | measured |
| ML-DSA-87 | sig 4,627 B / 9,254 hex; pk 2,592 B / 5,184 hex | T1, absolute |
| Host OpenSSL | 3.0.13 — NO ML-DSA, NO SLH-DSA to CLI paths | measured 2026-11-08 |
| TPM | /dev/tpm0, /dev/tpmrm0; firmware MSFT0101; `harmos` not in group tss | measured |
| Receipts | ask_receipts 0, epoch_anchors 0, anchor_proofs 0 | D45 §4 |
| Crons | anchor 20 5 * * *, alarm 17 * * *, replica 25 5 * * * PKT | D56, D60 |
| Crons fired | anchor_epoch.log 531 B at 2026-11-08 05:20, state=empty_epoch | D73 §4 |
| Alarm log | check_anchors.log 0 bytes — ambiguous by construction | D73 §3 |

────────────────────────────────────────────────────────────────────────────────
SECTION 4 — FINDINGS LEDGER  [F1–F21 carried; F22–F36 new]
────────────────────────────────────────────────────────────────────────────────

F1–F21 carry forward unchanged from v1.4. F2 is closed by D42 §7.

NEW FINDINGS, v1.5:

| ID | Finding | Severity | Evidence | Action |
|---|---|---|---|---|
| F22 | Conservation proof is NOT zero-knowledge — inputs and outputs Public | CRITICAL | settings.json | Vocabulary sweep; see D75 |
| F23 | Arithmetic range is ±128 units at scale 8; no ledger row states it | HIGH | lookup_range/input_scale | D78 |
| F24 | check_mode "UNSAFE" is a soundness relaxation, recorded nowhere | HIGH | settings.json | D79 |
| F25 | SHA-256 collision gives ~2^85 post-quantum; §8 overstates it | HIGH | BHT 2^(n/3) | D76, D85 |
| F26 | halo2 dependency versions invisible — EZKL is a binary wheel | HIGH | uv.lock grep empty | D88: strings or release notes |
| F27 | halo2_gadgets 0.6.0 REMOVED the SHA256 gadget (3 soundness defects; carry range "confirmed exploitable") | HIGH | release note | C7 as a build gate |
| F28 | NIST IR 8547 cited nowhere in the project | MEDIUM | grep | D82 |
| F29 | api/v1/machina.py:201 publishes an ed25519-2020 DID verification method | MEDIUM | measured | Confirm aspirational or real |
| F30 | check_anchors.log 0 bytes cannot distinguish healthy from dead | MEDIUM | D73 §3 | Heartbeat line per run |
| F31 | Healthchecks ping UUID in cleartext in the anchor cron | MEDIUM | crontab line 5 | Rotate; read from file as replica does |
| F32 | CI runs six jobs, none is verify_all.py; ruff select is E9,F63,F7,F82 | HIGH | D74 | Wire the gate first |
| F33 | CLOSED 2026-11-08 - conftest.py at backend root; suite runs with pqc.env absent | - | D69 | none |
| F34 | TPM present but `harmos` not in group `tss`; tpm2-tools ambiguous | MEDIUM | measured | Permission request before sealing |
| F35 | 33 of 56 swallowing handlers are in lib/merkle.py, the crypto core | HIGH | D70 | Triage in that file first |
| F36 | 181 BLE001 blind-except, 0 bare E722, 6 T201 prints | MEDIUM | D71 | Triage, do not mass-fix |
| F37 | lib/merkle.py carried a second schema authority for citadel_keys whose SQL named columns that do not exist in the live table. KeyRegistry.register() would raise no such column: mech on first call. Zero external callers. Its test asserted the SQL string against a fake session, never a database. | HIGH as a capability, LOW as code: WIRE_FORMAT section 9 steps 17-19 specify registry verification with four error codes, and no working backing store existed. citadel_keys holds 0 rows. | lib/merkle.py KeyRegistry (deleted e8af43b) | check_schema_matches_migrations (new) | CLOSED 2026-11-08 |
| F38 | KeyFingerprint rejects any fingerprint that is not 16 lowercase hex characters, while an ML-DSA-87 public key hashes to 64 hex. signed_manifest_roundtrip and signed_manifest_tamper fail on this. Proved PRE-EXISTING: the 51/53 baseline from the pre-P0-01 backup shows the identical two failures. | A fingerprint representation narrower than the hash it names. Any manifest signing path that reaches it fails, and the suite never covered it because merkle self-tests are not collected by pytest. | lib/merkle.py KeyFingerprint | none | OPEN |
| F39 | verify.py carried 561 lines of self-test code in 24 SELF_TESTS entries, reachable only by running the module by hand. Measured: nothing in tests/ calls them, so those 561 lines contributed ZERO to the quoted 1,655. | Evidence that looks like coverage and is not, the same class as E4 INCOMPLETE and D70 count. | tests/test_verify_selftests.py (50b6dfe) | 27 tests, suite 1655 to 1682 | CLOSED 2026-11-08 |

────────────────────────────────────────────────────────────────────────────────
SECTION 5 — REMEDIATION STAGES  [carried; Stage 4 open items updated]
────────────────────────────────────────────────────────────────────────────────

Stages 0–9 carry forward unchanged. Stage 4 open items are now:

1. Tag v0.5.0, annotated, naming CURRENT and IN BUILD separately.
2. Vault purge: pk.key 528 MiB still in tree.
3. harmos-backend/README.md still claims to be the frontend at v3.0.0.
4. [NEW] Vocabulary sweep for F22 — the word "ZK" off every rendered surface.
5. [NEW] Decide D79: recompile safe, or record UNSAFE as accepted scope.
6. [NEW] Regenerate the SRS at the correct size (D72 §4).

────────────────────────────────────────────────────────────────────────────────
SECTION 6 — FILE LEDGERS / TOUCH LISTS  [carried; "62/26/28" are LABELS]
────────────────────────────────────────────────────────────────────────────────

Per D37 §1, the "28" is a label and the list governs: EDIT enumerates ~32 files
because four are pairs, plus ask_repair.py and api/v1/router.py from D34 §7.

NEW FILES DECLARED IN v1.5 (LATE-REGISTERED, per the register's own habit of
recording undeclared additions after the fact):

  docs/CBOM.json                       CycloneDX cryptographic BOM (D86)
  docs/DECISIONS/PROOF-SYSTEM.md       the four-decision record (D77)
  docs/collab/CONTRACT.md              frozen two-AI interface (v1.5 §21)
  docs/collab/BACKEND_TO_FRONTEND.md   the relay
  docs/collab/FRONTEND_TO_BACKEND.md   the reverse relay
  docs/collab/COMMAND_PROTOCOL.md      formats A–D
  docs/collab/SESSION_START.md         four re-sync probes
  harmos-backend/conftest.py            fixture env at backend root (D69 section 4)
  scripts/rank_test.py                 E1 Jacobian rank test (D90)
  scripts/nonce_analysis.py            E4 signer nonce analysis (D90)

COSMOS / SYMBOLIC PACKAGE — carried from v1.4 §6, with one conflict recorded:

  v1.4 declares: cosmos/abjad.py, cosmos/constants.py, cosmos/ceremony.py,
  tests/cosmos/test_abjad_quarantine.py, scripts/cosmos_audit.py,
  docs/cosmos/ABJAD_CHARTER.md — internal-only, zero security role.

  ⚠ THE ONE CONFLICT: a proposal reaching this project derived a SEED from
  abjad sums. D05 and v1.4 §6 make the genesis salt PHYSICS-ONLY and forbid
  every Class C derivation. Both cannot hold. D05 governs; the seed proposal
  is rejected as Class C. Recorded here so it is not re-proposed.

────────────────────────────────────────────────────────────────────────────────
SECTION 7 — WORK ORDER RULES  [R1–R16 carried]
────────────────────────────────────────────────────────────────────────────────

R1 no invention · R2 status tags · R3 no destructive ops before backup ·
R4 one stage at a time · R5 small commits · R6 stop if uncertain ·
R7 nothing DONE without a test · R8 blueprint before code ·
R9 nothing on the deck true only on localhost · R10 one state-changing
command per message · R11 open-before-write · R12 anchored find/replace ·
R14 venv protocol · R15 external resources human-confirmed ·
R16 protected infrastructure, written permission.

R13 (2000-line floor) STRUCK by D23/D30. Do not execute it.

────────────────────────────────────────────────────────────────────────────────
SECTION 8 — SCIENCE-THEORY GATES  [carried, with one correction]
────────────────────────────────────────────────────────────────────────────────

⚠ CORRECTION: v1.4 §8 read "Shor/Grover → 256-bit hashes sovereign under
Grover." TRUE for preimage (2^128), FALSE for collision (2^85.3), and Merkle
soundness rests on collision. See F25 and Section 17.

PASSED theories → mechanisms: Shannon → erasure archive · Landauer → metered
observation · relativity → committed vk + multi-anchor · no-cloning → PUF
roadmap · Shor/Grover → PQ stack (corrected scope) · statistical mechanics →
exposure tails · control theory → hysteresis + Lyapunov damping ·
epidemiology → R<1 containment · Voyager → minimal witnessed checkpoints.

FAILED theories → CI gates: Phlogiston → KAT + size asserts · Epicycles →
single-signer rule · Geocentrism → multi-anchor test · Aether → THREAT_MODEL
rows carry test IDs · Vulcan → alembic check · N-rays → tamper-must-fail ·
Steady-state → key registry + rotation epoch.

────────────────────────────────────────────────────────────────────────────────
SECTION 9 — KEY NUMBERS  [EVERY security number now carries BOTH values]
────────────────────────────────────────────────────────────────────────────────

NEW IN v1.5. A number without its quantum counterpart is not a security claim.

| Quantity | Classical | Post-quantum | Note |
|---|---|---|---|
| ML-DSA-87 | ~2^192 (claimed) | **~2^128** (Cat 5 floor) | NIST Category 5 = 2^128 PQ, not 2^192 |
| SHA-256 preimage | 2^256 | **2^128** | Grover |
| SHA-256 collision | 2^128 | **2^85.3** | BHT 2^(n/3); this is the Merkle bound |
| SHA-384 collision | 2^192 | **2^128** | minimum for a 128-bit PQ collision claim |
| SHA-512 collision | 2^256 | **2^170.7** | |
| BN254 KZG | ~2^128 | **BROKEN** | Shor |
| Ed25519 | ~2^128 | **BROKEN** | Shor — and NOT on any signing path (measured) |

⚠ RETIRE the "1,491 Sun-years / five-in-a-quintillion" framing from any
post-quantum context. It is 2^192 × 2.87e-21 J ÷ 3.828e26 W, which is real
CLASSICAL arithmetic being used to support a QUANTUM claim. Keep it as a
classical figure, labelled as such, or drop it.

Other numbers carry forward: sig 4,627 B / 9,254 hex; pk 2,592 B / 5,184 hex;
Planck time 5.39e-44 s; CMB 2.72548 K; α⁻¹ 137.035999084; Byzantine n≥3f+1;
Golay [24,12,8]; 73 tables.

────────────────────────────────────────────────────────────────────────────────
SECTION 10 — COMPETITIVE LANDSCAPE  [carried]
────────────────────────────────────────────────────────────────────────────────
────────────────────────────────────────────────────────────────────────────────
SECTION 11 — PITCH DECK  [carried, with three claim corrections]
────────────────────────────────────────────────────────────────────────────────

⚠ THREE DECK LINES ARE FALSE AS OF THIS SESSION AND MUST CHANGE BEFORE SEND:

  Slide 5 "no computer on Earth can forge" — the support figure is 2^192,
  which is classical. Correct form: "no known computer can forge it — the
  standard's quantum security target is 2^128 operations."
  Slide 5 "ZK settlement proof" — inputs and outputs are PUBLIC (F22). Say
  "verifiable balance proof."
  Slide 5 "daily master fingerprint buried in Bitcoin" — unchanged and true.

────────────────────────────────────────────────────────────────────────────────
SECTION 12 — PLAIN-LANGUAGE MAPPING  [carried]
────────────────────────────────────────────────────────────────────────────────
SECTION 13 — ANCHORING PROCEDURE  [carried]
────────────────────────────────────────────────────────────────────────────────
SECTION 14 — TEAM RECORD  [carried]
────────────────────────────────────────────────────────────────────────────────

────────────────────────────────────────────────────────────────────────────────
SECTION 15 — DECISION LOG  [D01–D68 carried; D69–D91 appended below]
────────────────────────────────────────────────────────────────────────────────

D69 (2026-11-08) — THE GREEN SUITE WAS ENVIRONMENT-DEPENDENT. CLOSED.
1. FOUND, from a bare shell: 1,405 tests collected, 10 collection errors, every
   one MissingKeyError: HARMOS_PQC_PRIVATE_KEY. .pytest_cache lastfailed mtime
   2026-11-08 15:19 POSTDATES D64's "1655 passed, 0 failed". D64 was true only
   where pqc.env had been sourced.
2. SECOND CAUSE, found after the seed was fixed: 11 errors became
   InvalidConfigurationError: "HARMOS_VERIFY_MAX_PROOF_BYTES: max proof bytes
   above 4 MiB is not a proof size" (verify.py:626). The eleven
   HARMOS_VERIFY_* slots are read at IMPORT with no defaults (D32 §5), so a
   missing slot fails COLLECTION, not one test.
3. THIRD CAUSE, mine: the first conftest set MAX_PROOF_BYTES to 8388608. The
   validator ceiling for a PROOF is 4 MiB (verify.py:58); 8 MiB is the ARTIFACT
   ceiling (verify.py:59) and applies to a different slot. Corrected to 1048576.
4. FIX: harmos-backend/conftest.py at BACKEND ROOT, not tests/. Three root
   suites (test_phase3_live, test_phase4a_live, test_conclave_live) sit outside
   tests/, so a conftest inside tests/ would not reach them. Installs a
   deterministic fixture seed and the eleven verify slots ONLY where unset, so a
   developer with pqc.env sourced is unaffected.
5. EVIDENCE, 2026-11-08, bare shell with HARMOS_PQC_PRIVATE_KEY unset:
   1655 tests collected, 0 errors, 1.28s
   1655 passed, 0 warnings→32 warnings, 11.42s, 0 failed
   Header line: "harmos: HARMOS_PQC_PRIVATE_KEY from fixture (64 hex chars)"
6. WHAT THIS DOES NOT PROVE, recorded so nothing is overclaimed:
   (a) coverage is unmeasured — 1,655 green tests say nothing about untouched
       modules (D104);
   (b) passing is not pinning — no test asks whether a constraint PINS a
       witness (H14); that is E1, unbuilt;
   (c) 32 warnings include real ones: Pydantic Field(..., example=) breaks at
       v3.0. Logged P2, not fixed.
7. STATUS: CLOSED. DoD item 4 ("nothing DONE without a test") is no longer
   environment-conditional.
D70 (2026-11-08) — SWALLOWING HANDLERS: 56 COUNTED, 33 IN merkle.py. RETIRED.
1. MEASURED: 56 handlers whose body is only pass or continue. Distribution:
   lib/merkle.py 33, api/v1/conclave.py 5, core/llm.py 4,
   services/synod_service.py 2, services/oracle_service.py 2, one each in
   api/v1/agent.py, api/v1/websocket.py, models/identity.py,
   services/ask_evidence.py, services/ask_pipeline.py, services/ask_repair.py,
   services/bazar_engine.py, services/bazar_notify.py,
   services/conclave_service.py, services/custodian_service.py.
2. THIS ENTRY'S FINDING IS RETIRED BY MEASUREMENT, 2026-11-08. The count is
   right and the conclusion was wrong. Item 3 claimed a swallowed exception in
   merkle.py records a verification failure as success. An AST pass naming the
   ENCLOSING FUNCTION for all 33 shows where they actually sit.
3. THE 33, BY ENCLOSING FUNCTION: __del__ at 2399; and 32 inside check_*
   self-test functions (2663, 2831, 2861, 2893, 2952, 2969, 3031, 3046, 3058,
   3092, 3117, 3137, 3157, 3175, 3273, 3285, 3291, 3331, 3358, 3426, 3468,
   3492, 3500, 3513, 3540, 3577, 3604, 3621, 3633). ZERO sit inside PQCSigner,
   verify_merkle_proof, _verify_core, anchor_batch or verify_anchor_record.
4. WHAT THEY ACTUALLY ARE: __del__ cannot raise, so its pass is correct; and
   the check_* idiom is except X: pass / else: raise AssertionError, which is
   the standard way to assert that something raises. Neither executes on a
   production path.
5. WHY THIS ENTRY WAS WRONG: a count was reported as a finding without asking
   what the count was counting. D71 section 4 requires parser counts over grep
   counts; this adds the missing half — a count is not a finding until its
   location is known.
6. RULE THAT SURVIVES, narrower and enforceable: any swallow reachable from a
   signing, verification or canonicalisation path is a defect. A pre-commit
   check on those five symbols is the enforcement, not a file-wide ban.
7. T3 CLASS: merkle.py is T3 per D30 item 4. Hand edits only. No script.
8. CONSEQUENCE: P0-01 drops from HIGH to LOW. The 33 handlers are not the work.
   The real defect in this file is recorded as F37.
D71 (2026-11-08) — EXCEPT AND PRINT COUNTS, BY RULE RATHER THAN BY GREP.
1. PARSER NUMBERS GOVERN. D68's 229 blanket / 86 print came from grep and
   counted comments and docstrings. Measured with ruff as a parser:
       BLE001 blind-except   181
       E722   bare except      0
       T201   print            6
2. THE SIX PRINTS: api/v1/verify.py:2878,2879; lib/merkle.py:3767,3773,3777,3778.
   Four of the six sit in one block that reads as a __main__ demonstration.
3. CORRECTION OF THE RANKING: D68 §7 ranked "86 prints" as blocker (f), which
   overstated it by 14x and displaced a real blocker.
4. METHOD RULE ADOPTED: every count entering this register is produced by a
   parser and the command is quoted, so a later reader can reproduce it. grep
   counts do not enter this register again.
D72 (2026-11-08) — THE CIRCUIT WAS COMPILED IN UNSAFE MODE, AND THE SRS IS 4x
                 TOO LARGE.
1. MEASURED, circuits/settings.json: "check_mode":"UNSAFE", "logrows":17,
   "num_rows":38, "input_scale":8, "param_scale":8, "lookup_range":[-32768,32768],
   "decomp_base":16384, "decomp_legs":2.
2. FINDING (a): check_mode UNSAFE relaxes EZKL's circuit checks and is a
   SOUNDNESS setting. At the time of writing it appeared in no register entry,
   no THREAT_MODEL row and no WIRE_FORMAT line.
3. FINDING (b): SRS = 16,777,476 B. Minus a 260 B header, 16,777,216 = 2^24 =
   2^19 x 32 B compressed G1 points. The circuit is logrows 17, so 2^17 points
   suffice: 131,072 x 32 = 4,194,304 B = 4 MiB, which FITS UNDER the 8,388,608 B
   artifact cap. Regenerating is cheaper than raising the cap.
4. DUPLICATION RECORDED HONESTLY: findings (a) and (b) were later written as
   separate full entries, D79 and D81. This entry is retained because it holds
   the measurements and the arithmetic; D79 and D81 hold the decisions. They
   are not independent findings and must not be counted twice.
5. UNVERIFIED: whether EZKL 23.0.5 accepts a 2^17 SRS at logrows 17; whether
   check_mode SAFE changes the vk digest (it should; if not, that needs
   explaining); whether `ezkl calibrate-settings` returns a lower logrows for
   38 rows.
D73 (2026-11-08) — TWO OPERATIONAL EXPOSURES IN THE CRON TABLE, AND ONE CONFIRMATION.
1. THE PING UUID IS IN CLEARTEXT. The anchor cron line embeds
   hc-ping.com/<uuid> directly. D56 §3 and D60 §3 both state the UUID is a
   credential "deliberately not written here"; it is written there, in the
   crontab, and it has appeared in a session transcript.
   ACTION: rotate the check, and read the UUID from a file exactly as the
   replica line already does with ~/.config/harmos/replica.uuid. The
   inconsistency between the two lines is itself the defect.
2. NO DEAD-MAN'S SWITCH ON THE ALARM. The anchor job and the replica job each
   ping Healthchecks. check_anchors.py does not. If the hourly alarm stops
   running, nothing reports it, and silence looks identical to a healthy
   quiet day.
3. A 0-BYTE LOG IS AMBIGUOUS BY CONSTRUCTION. logs/check_anchors.log is 0 bytes
   with mtime 2026-11-07 21:17. A run that writes nothing does not update mtime
   through >>, so this is consistent with hourly healthy runs AND with no runs
   at all. Ambiguity here is not evidence either way.
   ACTION: have the script write one line per run even on a quiet day, so the
   log becomes a heartbeat. A log that cannot distinguish "fine" from "dead" is
   not a control.
4. CONFIRMED FIRING, closing D56/D60 §6: anchor_epoch.log 531 B, mtime
   2026-11-08 05:20, content state=empty_epoch epoch_day=20261107
   receipt_count=0 status=empty exit_code=0. The 20 5 cron ran on its own and
   did the correct thing on an empty day: it wrote no row.
D74 (2026-11-08) — CI RUNS SIX JOBS AND NONE OF THEM IS THE GATE.
1. MEASURED, .github/workflows/ci.yml, 113 lines, defaults.run
   working-directory harmos-backend. Jobs: ruff on src/, mypy, alembic upgrade
   head, alembic check, pytest tests/ test_phase3_live.py test_phase4a_live.py,
   docker build.
2. verify_all.py IS NOT INVOKED. The eight gates it owns — token scan, import
   boundary, pinned digests, manifest claim, epoch suite — none of them runs in
   CI. They run only when a human remembers.
3. THE RUFF GATE IS A NEAR NO-OP. pyproject.toml sets
   select = ["E9","F63","F7","F82"]: syntax errors and undefined names only.
   No E501, no F401, no S, no BLE, no T20. The job reports "All checks passed!"
   and that statement is true and uninformative.
4. NO FRONTEND JOB. No npm, no tsc, no svelte-check. 108 Svelte files and 8,292
   lines of TypeScript are gated by nothing.
5. THIS IS THE ROOT CAUSE OF D66 §3's 122 frontend claim errors: a claim gate
   that no pipeline runs cannot stop a claim.
6. ACTION ORDER: wire verify_all.py into the test job first, because it already
   exists and is already self-tested. Widen the ruff select set second, one rule
   family at a time, so the diff is reviewable. Add the frontend job third.

D75 (2026-11-08) — THE CONSERVATION PROOF IS VERIFIABLE COMPUTATION, NOT ZERO-KNOWLEDGE.
1. MEASURED, circuits/settings.json: "input_visibility":"Public",
   "output_visibility":"Public", "param_visibility":"Fixed". Every value the
   circuit operates on is published. There is nothing for zero-knowledge to hide.
2. CONSEQUENCE: every use of "ZK" on a surface a user or investor reads is
   currently false. Named sites: services/zk_router.py, tests/test_conservation_zk.py,
   Section 1 REALM "ZK compliance proofs", Deck slide 5.
3. PERMITTED WORDING, binding: "verifiable computation" or "balance
   conservation on the submitted amounts" (already D41's wording).
4. WHY THIS IS A CLAIM DEFECT AND NOT A CODE DEFECT: the circuit does what it
   was built to do. The label is what is wrong, and a label is what an auditor
   reads first.
5. SCOPE: user-facing strings only. Internal module names may keep "zk" as a
   historical identifier; renaming files is churn, not truth.
D76 (2026-11-08) — POST-QUANTUM STATUS, PER LAYER, WITH BOTH NUMBERS.
1. Every security figure in this register now carries its classical AND
   quantum value in adjacent columns (Section 9). A single-column figure is
   not a security claim.
2. CORRECTIONS: ML-DSA-87 is ~2^128 PQ at Cat 5, not 2^192. SHA-256 collision
   is ~2^85 PQ. The "1,491 Sun-years" figure is classical and may not appear
   in a post-quantum context.
3. NAMED REPLACEMENT OWED (D66 §5 requirement, now discharged): the sunset
   clause names FRI/STIR/WHIR as the transparent successor, and the NIST
   onramp Round 3 candidates HAWK and SQIsign as watch items. No date is
   promised, because none is knowable.
D77 (2026-11-08) — THE FOUR-DECISION RECORD, AND WHY IT MATTERS.
1. NEW FILE: docs/DECISIONS/PROOF-SYSTEM.md. Four headings, one page:
   Proof system · Arithmetisation · Protocol · Commitment.
2. THE INSIGHT THIS RECORDS: "halo2" was never the decision. "KZG over BN254"
   was. That single choice produced the trusted setup, the non-PQ property,
   the 16.7 MiB verifier requirement, and the artifact-cap conflict. Halo2
   was incidental.
3. Under Commitment, one binding line: "KZG over BN254 — discrete-log based,
   NOT post-quantum, trusted setup UNATTESTED." That line would have
   prevented T20, T21, the SRS provenance item, and D67 §5.
4. Also recorded: on-chain verification and recursion are NOT APPLICABLE to
   HARMOS. There is no on-chain verifier; the Bitcoin footprint is an OP_RETURN
   hash. Recorded so no future session invents the requirement.
D78 (2026-11-08) — THE CIRCUIT'S ARITHMETIC RANGE, WHICH NOTHING STATED.
1. MEASURED: lookup_range [-32768, 32768] with input_scale 8 ⇒ representable
   magnitude ±32768/2^8 = **±128 units**, on quantised F32
   (input_types ["F32","F32"], epsilon 2.22e-16).
2. CONSEQUENCE: a proof of "conservation of value" over ±128 cannot describe
   an amount in dollars at the scale the pitch deck names. The claim is
   bounded by the field range and the range appears in no ledger row.
3. ACTION: either state the unit (if 128 means 128 million, say so in the
   manifest) or scale the inputs. Silence is not neutral — a reader will
   assume the range is unbounded.
D79 (2026-11-08) — check_mode UNSAFE IS A SOUNDNESS SETTING AND IS RECORDED NOWHERE.
1. MEASURED: "check_mode":"UNSAFE" appears twice in circuits/settings.json.
   It relaxes EZKL's circuit checks.
2. STATUS: unrecorded in this register, in THREAT_MODEL.md and in
   docs/WIRE_FORMAT.md. T16 and T20 bound the PQ claim; nothing bounds this.
3. TWO PATHWAYS, one must be chosen and recorded:
   (a) recompile in SAFE mode, re-pin the vk digest, re-run
       test_conservation_zk.py; or
   (b) record UNSAFE as accepted scope with the precise consequence stated.
4. WHY SILENCE IS NOT AN OPTION: the vk digest IS the acceptance test
   (D35 §3, D41 §5). It currently certifies an UNSAFE compilation. A digest
   that certifies something unstated is not an acceptance test.
D80 (2026-11-08) — RECOMPUTE-AND-ATTEST: THE STRONGEST OPTION FOR THIS ARTIFACT.
1. THE ARITHMETIC THAT FORCES THE QUESTION: the circuit is 38 rows, two
   inputs, public inputs and outputs, checking Σamounts − claimed = 0 with
   |amount| ≤ 128. Native cost: microseconds. The proving apparatus costs
   528 MiB of proving key, a 16.7 MiB verifier-side SRS, a trusted setup
   HARMOS did not run, a non-PQ commitment, and an UNSAFE compilation.
2. OPTION A (recorded as the recommended path): publish the amounts, recompute
   the sum, sign the result with ML-DSA-87, anchor the transcript digest.
   PQ: SIS/LWE + hashes only. No SRS, no setup, no cap conflict, no range
   ceiling, no vocabulary problem. A stranger re-runs it in microseconds.
   Cost: the deck loses "we run a ZK circuit". It gains a claim that survives
   an expert, which it currently does not for four separate reasons.
3. OPTION B: keep a proof, go transparent and PQ-correct — FRI/STIR with
   SHA-384 minimum. Only worth it once the statement is large or private
   enough that the proof earns its cost. 38 rows is not.
4. OPTION C: keep halo2/KZG, label honestly. Defensible ONLY if no PQ claim
   rests on the proof, "ZK" is off every surface, and D79 is closed.
5. OPTION D (the trap, named so nobody walks into it): move to a STARK and
   keep the Groth16 wrapper for cheap on-chain verification. You pay a
   migration and end with the same PQ status you have now.
6. NO DECISION TAKEN. This entry records the options with their arithmetic.
D81 (2026-11-08) — THE SRS IS 4x LARGER THAN THE CIRCUIT NEEDS, AND THAT CLOSES D67 §5.
1. ARITHMETIC: (16,777,476 − 260) / 32 = 524,288 = 2^19 G1 points. The
   circuit is logrows 17, so 2^17 points suffice: 2^17 × 32 = 4,194,304 B.
2. CONSEQUENCE: a 4 MiB SRS FITS UNDER the 8,388,608 B artifact cap with
   room to spare. D67 §5 offered "raise the cap" or "fetch out of band".
   Both are more expensive than regenerating at the correct size.
3. UNVERIFIED: whether EZKL 23.0.5 accepts a 2^17 SRS at logrows 17, and
   whether `ezkl calibrate-settings` returns a lower logrows for 38 rows.
   Both are one command and both must be run before this entry is acted on.
4. WINDOW: free today. After the first anchored root the SRS digest is inside
   receipts and cannot change.
5. ORDER: decide D79 first — a recompile changes the vk digest, which changes
   the SRS requirement anyway. D79 and D81 are one work item.
D82 (2026-11-08) — NIST STATE AS OF 2026-11-08, PINNED.
1. FINAL: FIPS 203 (ML-KEM), FIPS 204 (ML-DSA), FIPS 205 (SLH-DSA), all
   13 Aug 2024. SP 800-208 (LMS/XMSS), Oct 2020.
2. NO PUBLIC DRAFT: FIPS 206 (FN-DSA) — NIST announced a revised plan built on
   fixed-point arithmetic, Sept 2026. FIPS 207 (HQC) — final expected 2027.
3. FINAL, AND PREVIOUSLY UNKNOWN TO THIS PROJECT: NIST IR 8547, "Transition to
   Post-Quantum Cryptography Standards", approved by the NIST Editorial Review
   Board 2026-10-21 and published Oct 2026. Deprecate quantum-vulnerable PKC
   after 2030, disallow after 2035.
4. ONRAMP: nine Round 3 additional-signature candidates announced 14 May 2026 —
   FAEST, HAWK, MAYO, MQOM, QR-UOV, SDitH, SNOVA, SQIsign, UOV. HAWK is
   lattice-based with no floating-point arithmetic and signatures smaller than
   Falcon. SQIsign has the smallest key+signature combined. Neither is
   standardised and neither is a reason to wait.
5. WHAT THIS PROJECT IS NOT MISSING: no stronger FINAL signature standard
   exists. ML-DSA-87 remains the correct primary.
6. LINKS (all csrc.nist.gov, verified this session):
   /pubs/fips/203/final · /pubs/fips/204/final · /pubs/fips/205/final ·
   /pubs/ir/8547/final · /pubs/sp/800/208/final ·
   /projects/pqc-dig-sig/round-3-additional-signatures
D83 (2026-11-08) — SLH-DSA ON THE DAILY ROOT; TWO ASSUMPTION FAMILIES.
1. DECISION: the daily checkpoint root carries ML-DSA-87 AND
   SLH-DSA-SHA2-256s (FIPS 205, 29,792-byte signature, Category 5).
   One signature per day, so size and speed are irrelevant; take the strongest.
2. REASON: ML-DSA rests on Module-LWE/SIS, which is BELIEVED quantum-hard.
   SLH-DSA rests on nothing but the hash function. If a lattice break is
   announced, daily roots remain attributable. If the hash breaks, Bitcoin
   breaks too and so does everything else.
3. THIS IS THE STRONGEST HONEST STATEMENT AVAILABLE TO THIS PROJECT:
   "permanence rests on two independent assumption families, one of which is
   only a hash function."
4. ED25519 IS RETIRED FROM EVERY SIGNATURE PATH — and, measured this session,
   it was never on one. No code change is required. Section 2's pyramid row is
   stale text and must be corrected.
5. LIBRARY: host OpenSSL is 3.0.13 and has neither ML-DSA nor SLH-DSA. The
   Python `cryptography` 50.0.2 wheel provides ML-DSA-87 (verified by the
   ledger's round-trip test). SLH-DSA support in that wheel is UNVERIFIED and
   is the first thing to check before this entry is implemented.
6. ABSOLUTE LENGTHS: any implementation asserts len(sig) == 29,792 for
   SLH-DSA-SHA2-256s, exactly as T1 asserts 4,627 for ML-DSA-87.
D84 (2026-11-08) — LMS/XMSS AS THE CONSERVATIVE ALTERNATIVE, WITH PRECEDENT.
1. SP 800-208 defines stateful hash-based signatures. LMS/XMSS rest on the
   hash alone — no lattice assumption at all.
2. PRECEDENT, and it is datacentre-grade: Caliptra, the open-source silicon
   root of trust shipped by AMD, Google, Microsoft and NVIDIA, uses LMS in
   production silicon (LMS_SHA256_M24_H15, LMOTS_SHA256_N24_W4) alongside
   ECDSA. This is citable, not speculative.
3. COST: stateful. Every one-time key is used exactly once, and a rollback of
   the counter forges a signature. At one signature per day that is one
   counter — trivial to manage and fatal to mismanage.
4. THE TPM IS THE RIGHT HOME FOR THAT COUNTER, and this is the most defensible
   use of the firmware TPM in the whole plan (see F34 for the access problem).
5. NO DECISION TAKEN. D83 (SLH-DSA) is the recommended path because it is
   stateless. This entry records the alternative and its precedent.
D85 (2026-11-08) — THE HASH IS THE WEAK LINK, AND IT IS A ONE-LINE FIX.
1. ARITHMETIC: post-quantum collision resistance is 2^(n/3) by BHT. SHA-256
   gives 2^85.3. SHA-384 gives 2^128. SHA-512 gives 2^170.7.
2. MERKLE AND FRI SOUNDNESS REST ON COLLISION RESISTANCE, not preimage.
   Therefore a 256-bit tree is an ~85-bit tree against a quantum adversary.
3. DECISION: the CHECKPOINT ROOT moves to SHA-384 minimum. Receipt digests may
   remain SHA-256 for compatibility — the root is what carries the permanence
   claim.
4. WINDOW: before the freeze tag this is one format-version decision. After
   the first anchored root it is a new log.
5. CONTEXT, recorded because it is true of the whole industry: most deployed
   STARKs use 256-bit digests and are therefore ~85-bit post-quantum on
   collision. Anyone advising "move to STARKs for PQ" without raising the
   digest size has moved the problem, not solved it.
D86 (2026-11-08) — THE CRYPTOGRAPHIC BILL OF MATERIALS.
1. NEW FILE: docs/CBOM.json, CycloneDX format. Every algorithm, parameter set,
   key length and protocol with its PQ status in two columns.
2. WHY NOW: NIST IR 8547 and Yubico's 2026 guidance both point at a CBOM. It
   makes the PQ claim auditable, satisfies the standard's own recommendation,
   and is the first artifact an enterprise security team asks for.
3. IT ALSO FORCES THE ED25519 QUESTION: a CBOM cannot carry a row that says
   "unknown". Answering it produced F29 (machina.py:201).
D87 (2026-11-08) — RFC 9943 / SCITT: THE STANDARD THAT ALREADY DESCRIBES HARMOS.
1. FOUND THIS SESSION, previously unknown to this project: RFC 9943, "An
   Architecture for Trustworthy and Transparent Digital Supply Chains" —
   SCITT — published as a Proposed Standard June 2026. Companion: RFC 9942
   (proofs). In progress: draft-ietf-scitt-scrapi (RFC Editor queue),
   draft-ietf-scitt-receipts-ccf-profile (at IESG), an MMR
   verifiable-data-structure profile.
2. ITS ARCHITECTURE IS THIS PROJECT'S ARCHITECTURE: a signed statement is
   submitted to a transparency service, which returns a receipt — where the
   receipt is a proof of inclusion in an append-only log.
3. THE CHEAP CONSEQUENCE: docs/WIRE_FORMAT.md can be re-expressed as a SCITT
   PROFILE. "A profile of RFC 9943 with domain-specific payloads" reads very
   differently to a reviewer than "a bespoke format nobody has reviewed".
4. THE STRATEGIC CONSEQUENCE: IETF 126 minutes record the SCITT working group
   debating whether to recharter to cover hardware, AI and physical handling.
   This project's two markets are the two the IETF is arguing about.
5. ALSO NOTE: the MMR profile's stated open problem is "cryptographic agility
   beyond a single hashing algorithm" — which is D85's argument, raised
   independently. This project would not be alone in making it.
D88 (2026-11-08) — THE halo2 GADGET CVEs, AND TWO BUILD GATES.
1. halo2_gadgets 0.6.0 (2026-09-29) REMOVED the SHA-256 Table16 gadget,
   citing three soundness defects: missing carry range checks in s_h_prime,
   s_a_new, s_e_new; missing copy constraints on final-round outputs; missing
   boolean constraints on schedule decomposition bits. The release note states
   the carry issue was "confirmed exploitable, allowing a malicious prover to
   forge arbitrary SHA-256 digests."
2. CVE-2026-54496 / GHSA-ww9q-8r59-xv46: before 0.5.0, variable-base scalar
   multiplication used assign_advice() for the base point with no copy
   constraint tying it to the real base. A malicious prover could choose the
   base freely. In Zcash's Orchard pool this permitted an undetectable
   double-spend. Fixed in 0.5.0 (June 2026), required hard fork NU6.2, and the
   fix CHANGED THE VERIFYING KEY.
3. BUILD GATE C7: no in-circuit SHA-256 in halo2. The canonical gadget is
   forgeable and has been withdrawn. Any hash-in-circuit work must use
   Poseidon/Rescue or a hand-written SHA-3, decided BEFORE code is written.
4. BUILD GATE C8: no pinned vk built on halo2_gadgets before 0.5.0 without an
   explicit check. THE CHECK CANNOT BE DONE FROM uv.lock — measured this
   session, the halo2 dependency names do not appear there at all, because
   EZKL ships as a prebuilt binary wheel with its Rust dependencies statically
   linked.
5. HOW TO CLOSE C8: EZKL's release notes for 23.0.5, or
   strings .venv/lib/python3.12/site-packages/ezkl/ezkl.abi3.so | grep -i halo2
   Neither has been run. UNVERIFIED.
6. THE PATTERN, recorded because it generalises: both CVEs are the same shape
   as this project's own D54 and D58 findings — a value written by
   assign_advice() with nothing constraining it. The mutation harness is the
   defence, and this is the evidence that it is not optional.
D89 (2026-11-08) — PROCUREMENT, WITH PRICES CHECKED AND FOUR CORRECTIONS.
1. The full table is Section 18. Four earlier figures were wrong and are
   corrected there: B2 is $6.95 not $6; Arty A7-100T is $322 not $150–250;
   Disig is €39.17 for 500 stamps, not per-stamp; B2 Object Lock CAN be
   retrofitted (my earlier claim that it cannot was wrong).
2. ONE THING TO BUY FIRST: object-locked replica storage. It is the single
   change that moves the log off one disk. D63 §7 already names this gap.
3. ONE THING TO SKIP: the NXP SE050, which signs ECC and would reintroduce
   the classical signature D83 removes.
4. ONE THING TO RENAME: the "witness VPS". A server you operate is a REPLICA.
   A witness is a third party. Calling a replica a witness makes the claim
   false, and the backup laptop does the replica job for free anyway.
D90 (2026-11-08) — THE TEN EXPERIMENTS: ANDALUSIAN AND ISLAMIC GOLDEN AGE METHODS, TESTED.
1. PREAMBLE, stated so no document overclaims: al-Karaji (d. 1029), al-Biruni
   (d. 1048) and Ibn al-Haytham (d. 1040) were not quantum physicists. What
   they were is more useful — the people who invented systematic error bounds,
   controlled variation, statistical cryptanalysis, and the rank of a system
   of equations. Those are the exact tools quantum theory uses four centuries
   later.
2. THE RULE FOR ALL TEN: each is an EXPERIMENT with a stated falsifier.
   Unproven inputs are permitted; unstated inputs are not. A method that fails
   its falsifier is reported as failed.
3. E1 JACOBIAN RANK TEST — Omar Khayyam's conic intersection. A constraint
   system is an intersection of surfaces; the witness is a point on all of
   them. Compute the rank of the constraint Jacobian at the witness. If
   rank < unknowns, the system is under-constrained and there is a hole.
   MARKET: automated under-constraint detection. HIGHEST VALUE ON THIS LIST.
   RUN 2026-11-08, scripts/rank_test.py, 4 systems, 35-check self-test, exit 3.
   RESULT: the Ω/E_res joint shift is REAL. Its residual is exactly zero at
   every displacement scale, so no order of term closes it, and the 64-bit
   decomposition constrains nothing that reaches accept/reject.
   THE EXPECTATION ABOVE WAS HALF WRONG, and the correction matters more
   than the confirmation: ψ/φ rescaling is LINEARISED, not a hole. Its
   residual grows as eps^2 (measured order 2.00), so a second-order term
   closes it and it was never a productive direction. What survives is
   narrower but still true — the normalisation does not pin ‖ψ‖, which is
   why a norm constraint is required, for that reason and not for
   homogeneity. A rank test alone would have reported both as holes.
4. E2 AL-KARAJI RECURRENCE — al-Karaji (953–1029) systematised sums of
   powers; Newton's identities p_k = Σ λ_i^k = Tr(ρ^k) are a sums-of-powers
   problem. Implement the linear recurrence instead of repeated matmul.
   EXPECTED: 3–5× gate reduction in the Newton block. Run E1 on the result.
5. E3 AL-BIRUNI ERROR BUDGET — sum every quantisation error (float64
   iteration, quantisation to Fp, circuit round-off, residual test) and
   compare against τ. EXPECTED: KUN passes; the conservation circuit FAILS on
   RANGE, not precision (F23, ±128). This is the method working correctly.
6. E4 AL-KINDI NONCE ANALYSIS — al-Kindi (801–873) invented frequency
   analysis. Analyse signatures for structure that must not exist: repeated
   signatures, frozen byte offsets, non-uniform hash output, malformed
   hints. A repeated masking vector in ML-DSA is as fatal as a repeated
   nonce in ECDSA. COST: one hour. VALUE: turns "we use a library" into
   "we checked it".
   RUN 2026-11-08, scripts/nonce_analysis.py, 2,000 signatures, 35-check
   self-test. RESULT: VERDICT INCOMPLETE, exit 4.
   Six of six verdict tests PASSED: no duplicate signature across distinct
   messages, every length 4627, c_tilde uniform, hints strictly ascending
   with at most omega entries and zero padding, no frozen byte offset.
   Four instrumented tests SKIPPED. cryptography's native signer draws from
   a native RNG, so Python-level patching never fires (measured rng_calls 0)
   and sign() accepts only ['data', 'context']. MASKING-VECTOR REUSE IS
   THEREFORE UNTESTED, and the tool reports INCOMPLETE rather than pass.
   Unblock: an optional rnd: bytes | None parameter on PQCSigner.sign.
   CORRECTION: the entry above said "sign 10^5 messages". 2,000 were used,
   which is what the uniformity test needs at 64 bytes per c_tilde. The
   larger figure was never required and is not claimed.
7. E5 IBN AL-SHATIR PARSIMONY — fix subsets of the 16 parameters at zero and
   re-solve. EXPECTED: most drop out, since eight are unnamed in any term.
8. E6 AL-KHAZINI MEDIUM CORRECTION — measure clock skew and compare against
   the gap between signed_at and anchor time. MUST RUN BEFORE THE FIRST ANCHOR.
9. E7 THABIT IBN QURRA'S INCOMPLETE RULE — Thabit (826–901) proved a
   generating rule for amicable numbers that produced true statements for
   n = 2,4,7 and nothing otherwise; Euler later found pairs outside the rule
   entirely. THE LESSON IS THE WHOLE ANSWER TO THE NUMBER QUESTION: a
   generative rule from a great mind produces some true statements and many
   non-statements, and you cannot tell which is which without independent
   proof. SO: run any letter-derived rule over every parameter with a defined
   valid interval; record IN-INTERVAL or NOT; and record WHY the interval's
   endpoints are what they are (which must come from an attack or a bound,
   never from the number). Expected: some land inside, most do not, and the
   ones that land inside landed by coincidence — which is recorded, not relied
   upon. This is the difference between a charter and a numerology deck.
10. E8 IBN AL-HAYTHAM CONTROLLED VARIATION — the mutation harness, plus a
    published falsifier beside every constraint.
11. E9 AL-RAZI CONTROL GROUP — differential testing; extend D53 from the two
    Merkle implementations to two circuits (old vk and new vk on identical
    inputs).
12. E10 IBN SINA'S SEVEN CONDITIONS — the change protocol: one change at a
    time, pure, timed, controlled, reproducible.
13. ORDER: E1 and E4 first. E1 finds holes generally; E4 checks the one thing
    this project cannot afford to be wrong about.
D91 (2026-11-08) — AND THE ONE THING NOT TO DO.
1. No letter value, gematric sum, or cosmic constant enters a seed, key,
   threshold, or entropy source. This is D05 and Section 6's own rule.
   It is restated as a D-entry because it was proposed again this session and
   rejected again.
2. THE REASON IS NOT AUTHORITY. It is that a parameter chosen for its meaning
   has no threat model behind it, so it can be any value, including one that
   makes a gate trivially passable — and it will pass every value-perturbation
   test in the suite.
3. WHAT IS PERMITTED, and what this project already has: a symbolic number
   inside an interval that mathematics derived independently, recorded as a
   coincidence (E7's method). Four Quranic structures are already load-bearing
   in this system and not one was chosen for its number: barzakh (domain
   separation, D54), isnad (the two-level chain), jarh wa ta'dil (the key
   registry), muhkam/mutashabih (the status vocabulary). That is Class B done
   properly and it is stronger than numerology, because it survives an audit.

────────────────────────────────────────────────────────────────────────────────
SECTION 16 — HONESTY GATES  [carried, plus C7-C9]
────────────────────────────────────────────────────────────────────────────────

1. No claim ahead of its gate. 2. No security from symbols. 3. One real
implementation per mechanism. 4. Nothing DONE without a test. 5. Every
assumption carries a test ID. 6. Fail loudly, never silently. 7. Deck, blueprint
and build share ONE status source. 8. Anyone can ask; everyone gets the same
answer. 9. Backup before motion. 10. This ledger wins until amended.

HARD CONSTRAINTS ADDED IN v1.5:

C1 No "zero-knowledge" for a circuit with input_visibility Public.
C2 No PQ claim for BN254, Ed25519, or 256-bit collision resistance.
C3 No letter value or cosmic constant in a parameter without a derived
   interval around it, recorded as coincidence (D91, E7).
C4 No proof system whose PQ property is destroyed by its wrapper.
C5 Every security number carries classical and quantum values adjacent.
C6 Unverified is stated as unverified.
C7 No in-circuit SHA-256 in halo2 — the gadget is forgeable (D88).
C8 No pinned vk built on halo2_gadgets <0.5.0 without an explicit check.
C9 No "witness" for something you operate. Operator-run replicas are replicas.

────────────────────────────────────────────────────────────────────────────────
SECTION 17 — POST-QUANTUM POSTURE BY LAYER  [NEW]
────────────────────────────────────────────────────────────────────────────────

A claim of the form "HARMOS is post-quantum" is meaningful only if the layer is
named. This table is the answer to that question and nothing else may be said.

| Layer | Mechanism today | Post-quantum? | Classical | Quantum | Action |
|---|---|---|---|---|---|
| Receipt signature | ML-DSA-87 (FIPS 204) | YES | ~2^192 | ~2^128 | keep |
| Root signature | ML-DSA-87 | YES | ~2^192 | ~2^128 | add SLH-DSA (D83) |
| Leaf leg | *(none live — measured)* | — | — | — | correct §2 text |
| Checkpoint hash | SHA-256 | MARGINAL | 2^128 coll | **2^85 coll** | SHA-384 (D85) |
| Receipt digest | SHA-256 | MARGINAL | — | 2^85 coll | acceptable if root is wider |
| Permanence | OTS → Bitcoin OP_RETURN | YES | — | — | hash-only, no number theory |
| Conservation proof | halo2 + KZG / BN254 | **NO** | ~2^128 | **BROKEN** | D75, D80 |
| Transport | unrecorded; likely X25519 | **PROBABLY NOT** | — | BROKEN | ML-KEM hybrid |
| Session tokens | python-jose, alg unrecorded | **UNKNOWN** | — | ? | probe |

THE TWO SENTENCES THAT SURVIVE AN EXPERT:

  True and rare: "the whole receipt loop is post-quantum — signatures, hashes
  and permanence — and the one component that is not is quarantined and
  labelled."
  False, and to be retired: "we invented post-quantum." NIST finalised
  FIPS 203/204/205 in August 2024. Anyone who knows this will discount
  everything else on the page.

────────────────────────────────────────────────────────────────────────────────
SECTION 18 — PROCUREMENT  [NEW; all prices checked 2026-11-08]
────────────────────────────────────────────────────────────────────────────────

PRIORITY 1 — the only purchase whose absence is a security gap in the product.

| Item | Price | Link | Note |
|---|---|---|---|
| Hexabyte object storage (SE) | €6/TB/mo, free egress | hexabyte.se/en/cloud/object-storage/ | EU-only, EC 4+2, object lock |
| Backblaze B2 | $6.95/TB/mo | backblaze.com/cloud-storage/pricing | US company — CLOUD Act reaches it. Object Lock CAN be retrofitted |

Set retention to COMPLIANCE mode. GOVERNANCE mode can be bypassed by a
privileged caller, which defeats the purpose.

PRIORITY 2 — legal weight, cheap.

| Item | Price | Link | Note |
|---|---|---|---|
| Disig qualified TSA | €39.17 ex VAT for 500 stamps, 365-day min validity, token valid 3 years | eidas.disig.sk/en/qualified-electronic-time-stamps/pricelist/ | ≈€0.078/stamp. One per day = 500 days |
| FreeTSA / DigiCert / Sectigo | free | — | fail-closed alternative; pin the CA by digest |

PRIORITY 3 — key custody, with a rule.

| Item | Price | Link | Rule |
|---|---|---|---|
| YubiKey 5C NFC ×2 | $58 each | yubico.com/product/yubikey-5c-nfc/ | CLASSICAL ONLY. Seals the ML-DSA seed — allowed. Signs a receipt — FORBIDDEN (C2) |
| YubiKey PQC beta | none published | yubico.com/pqc-beta-program/ | Opened 2026-11-03. No firmware upgrade path: beta keys must be replaced later |

PRIORITY 4 — PUF research, Stage 6 only.

| Item | Price | Link | Note |
|---|---|---|---|
| Digilent Arty A7-100T | $322 MSRP | digilent.com/shop/arty-a7-100t-artix-7-fpga-development-board/ | 101k logic cells. A7-35 (33k) is too small for ring-oscillator work |
| NXP SE050 dev kit | ~$50 | mouser.com/ProductDetail/771-OM-SE050ARD | **DO NOT BUY for PUF.** It signs ECC and reintroduces the classical signature |

ALREADY OWNED — use, do not replace:

| Asset | Job | Must never |
|---|---|---|
| Backup laptop | second-site replica (D63 §7); host for the second verifier; dead-man's switch | hold the signing seed |
| Dual 3090 / 4 TB | fuzzing, differential testing, E1 rank test at scale, two verifier implementations side by side | hold the signing seed. 48 GB VRAM is irrelevant to a 38-row circuit |
| 4 TB HDD | checksummed storage, or rely on the per-object sha256 manifest | be the only copy of anything |

SOVEREIGNTY CAVEAT, binding: Harmos Inc. is a Delaware C-Corp, so US legal
process reaches the COMPANY wherever the data sits. EU hosting protects the log
from operator error and local jurisdiction. It does not protect the corporation
from US process. Say it precisely.

────────────────────────────────────────────────────────────────────────────────
SECTION 19 — STRUCTURE MAP  [NEW]
────────────────────────────────────────────────────────────────────────────────

REPOSITORY: "/data/Omen/AI_Projects/Harmos AI" — ONE repo, 416 tracked files.

  .github/workflows/ci.yml        113 L, 6 jobs — no verify_all, no frontend
  harmos-backend/                 BACKEND OF RECORD
    src/harmos/
      api/v1/          26 route files, 32 /v1/ prefixes; verify.py 105 KB
      core/            security.py 94 KB (T3), llm.py 39 KB
      lib/             merkle.py 146 KB (33/56 swallows, schema DDL at :2130),
                       epoch.py 559 L, anchors_ots.py, planes.py
      models/          11 files, 73 tables
      provers/         ezkl_engine.py 27 KB, srs_path at :588
      services/        27 files; ask_pipeline 130 KB, chronicle 166 KB
    circuits/          logrows 17 · UNSAFE · kzg.srs 2^19 pts (4x too big)
    artifacts/         vk.key TRACKED (digest is the acceptance test)
    migrations/versions/  0001..0012, 0014; 0013 reserved
    scripts/           26 scripts; verify_all.py 37 KB (8 gates, NOT in CI)
    tests/             22 files; vectors/mldsa87_kat.json 349 KB
  harmos-frontend-v2/  108 Svelte / 47,321 L; NO .git of its own
  packages/crypto_core/  FROZEN research, T29, import-boundary barred
  harmos-infra/ · harmos-sdk/ · harmos-sdk-python/ · harmos-pitch/

CONTROL FLOW:

  HUMAN (only hands) → command → output → evidence → gate → next task
  BACKEND AI → CR block → BACKEND_TO_FRONTEND.md → human pastes → FRONTEND AI
  CONTRACT.md digest in HANDOFF.md is the drift detector for both AIs.

TRUST LAYER STACK:

  receipt  →  day root  →  checkpoint root  →  Bitcoin block
  (ML-DSA-87)  (SHA-256)    (SHA-384, pending)   (OP_RETURN via OTS)
  Every arrow is a hash or a signature. No arrow needs a trusted third party.

────────────────────────────────────────────────────────────────────────────────
SECTION 20 — THE TEN EXPERIMENTS  [NEW; full text in D90]
────────────────────────────────────────────────────────────────────────────────

| ID | Method | Produces | Falsifier | Run first? |
|---|---|---|---|---|
| E1 | Omar Khayyam conic intersection → Jacobian rank | automated under-constraint detection | rank = unknowns AND every single-cell mutation fails | **YES** |
| E2 | al-Karaji sums of powers → Newton recurrence | fewer gates in the eigen block | recurrence is not cheaper, or E1 finds a hole | next |
| E3 | al-Biruni error budget | does τ survive quantisation | total error > τ | next |
| E4 | al-Kindi frequency analysis | nonce and bias check on your own signer | any repeated nonce or detectable bias | **YES** |
| E5 | Ibn al-Shatir parsimony | which of the 16 parameters are load-bearing | residual blows past τ when a parameter is removed | later |
| E6 | al-Khazini medium correction | clock-skew vs the temporal claim | skew exceeds the signed_at→anchor gap | before first anchor |
| E7 | Thabit incomplete rule | the honest test of any KUN number | a number lands in an interval whose endpoints came from the number | ongoing |
| E8 | Ibn al-Haytham controlled variation | mutation harness + published falsifiers | any surviving mutation | with the circuit |
| E9 | al-Razi control group | differential testing of two circuits | outputs diverge unexplained | with E1 |
| E10 | Ibn Sina seven conditions | the change protocol | more than one change in a trial | process |

────────────────────────────────────────────────────────────────────────────────
SECTION 21 — TWO-AI COMMAND PROTOCOL  [NEW]
────────────────────────────────────────────────────────────────────────────────

No agent calls another. Files carried by the human, and the human is the only
executor. Four formats, and a command outside them is a defect in the AI output.

FORMAT A — run a command. Path is a cd line INSIDE the block, because labels
outside code fences do not execute.

    cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend"
    <the command>

FORMAT B — open a file.

    cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend"
    code src/harmos/lib/epoch.py

FORMAT C — replace exact lines. Locate with line numbers FIRST, confirm, then:

    FIND (verbatim, line-numbered):
    REPLACE (verbatim, line-numbered):
    THEN: sed -n re-print the region, py_compile, targeted pytest.
    T3 NOTE: files reachable from signing, verification or canonicalisation are
    HAND EDITS. No batch script, ever (D30 item 4).

FORMAT D — permission request for a new file. Nothing is created until the
human replies "approved". Names path, line count, purpose, constraint, and the
consequence of refusal.

BACKEND → FRONTEND RELAY, in the same session as the backend change, appended
to docs/collab/BACKEND_TO_FRONTEND.md:

    ## CR-<id> · <date> · backend → frontend
    STATUS: OPEN
    What changed / Why / Exact contract delta (old vs new) /
    Files on the frontend that must change / The rule not to break /
    Verification the frontend owes back / Consequence if ignored

────────────────────────────────────────────────────────────────────────────────
SECTION 22 — CROSS-VERIFICATION  [NEW]
────────────────────────────────────────────────────────────────────────────────

| Claim | Method | Status |
|---|---|---|
| SRS = 2^19 points | (16,777,476 − 260)/32 = 524,288 | arithmetic |
| SRS is exactly 2× the cap | 16,777,476 / 8,388,608 = 2.0000 | arithmetic |
| 2^17 SRS fits under cap | 131,072 × 32 = 4,194,304 < 8,388,608 | arithmetic |
| SHA-256 PQ collision = 2^85.3 | BHT 2^(n/3), n=256 | formula |
| SHA-384 PQ collision = 2^128 | 2^(384/3) | formula |
| Ed25519 not on a signing path | 3 hits, all comments or a DID URL | measured |
| No halo2 entries in uv.lock | grep empty | measured |
| Host OpenSSL has no PQ signatures | openssl 3.0.13, grep empty | measured |
| IR 8547 absent from the project | grep returned .venv noise only | measured |
| TPM devices present, user lacks access | ls -l shows group tss | measured |
| ML-DSA-87 sig 4,627 B | T1 + KAT vectors | asserted by test |
| Suite green only with pqc.env | 1405 collected, 10 errors bare | measured |
| Anchor cron fired | log 531 B, 2026-11-08 05:20 | measured |
| 56 swallowing handlers, 33 in merkle.py | counted from the pasted list | counted |
| 181 BLE001 / 0 E722 / 6 T201 | ruff statistics | measured |

UNVERIFIED, and labelled so:
- whether EZKL 23.0.5 accepts a 2^17 SRS at logrows 17
- whether check_mode SAFE changes the vk digest (it should; if not, explain)
- whether `ezkl calibrate-settings` returns a lower logrows for 38 rows
- whether the `cryptography` wheel provides SLH-DSA
- whether EZKL 23.0.5 links halo2_gadgets <0.5.0
- the JWT algorithm in use
- whether machina.py:201 describes a real key or an aspiration
- tpm2-tools installation state (pipeline masked the exit code)

================================================================================
APPENDIX A — ADDED 2026-11-08 · carried in ledger v1.6 · Appended, not substituted. Nothing above edited.
================================================================================

────────────────────────────────────────────────────────────────────────────────
SECTION 18.1 — PROCUREMENT URLS  [SUPERSEDES the URL column of Section 18 only]
────────────────────────────────────────────────────────────────────────────────

Section 18's link column carried bare domains. Every URL below is complete and
was read on 2026-11-08. Prices are unchanged from Section 18.

STORAGE — priority 1, the only gap that is a security gap

| Item | Price | Full URL | Note |
|---|---|---|---|
| Hexabyte object storage (SE) | €6/TB/mo, free egress | https://hexabyte.se/en/cloud/object-storage/ | EU-only, EC 4+2, object lock |
| Backblaze B2 | $6.95/TB/mo | https://www.backblaze.com/cloud-storage/pricing | US company; CLOUD Act reaches it. Object Lock CAN be retrofitted |
| Backblaze Object Lock | no extra cost, 1–3,000 day retention | https://www.backblaze.com/cloud-storage/solutions/object-lock | use COMPLIANCE mode, never GOVERNANCE |
| Scaleway Object Storage (FR) | on request | https://www.scaleway.com/en/pricing/object-storage/ | Compliance + Governance + legal hold |
| Exoscale (CH) | on request | https://www.exoscale.com/object-storage/ | Object Lock at bucket creation ONLY |
| Hetzner (DE) | on request | https://www.hetzner.com/storage/object-storage | Object Lock at bucket creation ONLY; has a US LLC |
| STACKIT (DE) | on request | https://www.stackit.de/en/ | max retention 365 days — too short for a log |
| Zero Services ZERO-Z3 (DE) | €7.50/TB/mo | https://lp.zeroservices.eu/zero-z3/ | WORM, own AS215197 |
| EU comparison (Oct 2026) | reference | https://enum.co/guides/s3-compatible-object-storage-europe-comparison | the source for the rows above |

TIMESTAMPING — priority 2

| Item | Price | Full URL | Note |
|---|---|---|---|
| Disig qualified TSA | €39.17 ex VAT / 500 stamps | https://eidas.disig.sk/en/qualified-electronic-time-stamps/pricelist/ | 365-day min validity, token 3 yr. ≈€0.078/stamp |
| FreeTSA | free | https://freetsa.org/index_en.php | pin the CA by digest |

KEY CUSTODY — priority 3

| Item | Price | Full URL | Rule |
|---|---|---|---|
| YubiKey 5C NFC | $58 | https://www.yubico.com/product/yubikey-5c-nfc/ | CLASSICAL. Seals the ML-DSA seed — allowed. Signs a receipt — FORBIDDEN (C2) |
| YubiKey PQC beta | no published price | https://www.yubico.com/pqc-beta-program/ | opened 2026-11-03. No firmware upgrade; beta keys must be replaced later |

PUF RESEARCH — priority 4

| Item | Price | Full URL | Note |
|---|---|---|---|
| Digilent Arty A7-100T | $322 MSRP | https://digilent.com/shop/arty-a7-100t-artix-7-fpga-development-board/ | 101k cells. A7-35 (33k) too small for ring-oscillator work |
| NXP SE050 dev kit | ~$50 | https://www.mouser.com/ProductDetail/771-OM-SE050ARD | DO NOT BUY for PUF — signs ECC, reintroduces the classical signature |

STANDARDS — reference, no purchase

| Document | Full URL |
|---|---|
| FIPS 203 ML-KEM | https://csrc.nist.gov/pubs/fips/203/final |
| FIPS 204 ML-DSA | https://csrc.nist.gov/pubs/fips/204/final |
| FIPS 205 SLH-DSA | https://csrc.nist.gov/pubs/fips/205/final |
| FIPS 206 FN-DSA (no draft) | https://csrc.nist.gov/projects/pqc-dig-sig |
| SP 800-208 LMS/XMSS | https://csrc.nist.gov/pubs/sp/800/208/final |
| NIST IR 8547 (final Oct 2026) | https://csrc.nist.gov/pubs/ir/8547/final |
| PQC onramp Round 3 | https://csrc.nist.gov/projects/pqc-dig-sig/round-3-additional-signatures |
| RFC 9943 SCITT architecture | https://www.rfc-editor.org/rfc/rfc9943.html |
| RFC 9162 (CT v2, consistency proofs) | https://www.rfc-editor.org/rfc/rfc9162.html |
| RFC 6962 (CT v1) | https://www.rfc-editor.org/rfc/rfc6962.html |
| C2SP tlog-witness | https://c2sp.org/tlog-witness@main |
| OpenTimestamps | https://opentimestamps.org |

────────────────────────────────────────────────────────────────────────────────
SECTION 23 — ASK: THE TRUST DECISION LAYER  [NEW]
────────────────────────────────────────────────────────────────────────────────

WHAT ASK IS, PRECISELY. ASK does not answer questions. ASK grades answers that
other systems produced. Four verdicts, one receipt, no signup.

  USE         the answer is well supported for ordinary reliance
  CHECK       reliance is possible but a stated condition must be met first
  DO NOT USE  the answer is contradicted or unsupported in a way that matters
  UNKNOWN     there is not enough checkable evidence either way

THE LIMIT THAT MAKES IT HONEST: HARMOS cannot determine truth. It determines
CHECKABILITY. The verdict describes the support behind an answer, never the
answer's truth. The word "accurate" may not appear on any surface (C11).
UNKNOWN is expected to be the largest bucket, and a system whose UNKNOWN rate
is near zero is lying about its own coverage.

WHERE IT LIVES IN THE CODE:

  backend   src/harmos/api/v1/ask.py          route surface, 46 KB, exists
            src/harmos/services/ask_pipeline.py   the scoring path, 130 KB
            src/harmos/services/ask_evidence.py   evidence assembly
            src/harmos/services/ask_verdict.py    verdict emission
  tables    ask_receipts (0 rows)
  frontend  harmos-frontend-v2/  AskHome, ReceiptPublic, VerifyPanel

⚠ STRUCTURAL FINDING: ASK's privacy requirement is STRICTER than the
conservation proof's. A user asking about a medication, a contract or a legal
exposure is submitting sensitive text. The conservation circuit runs with
input_visibility Public (F22), so ASK CANNOT reuse it. ASK is therefore
commit-and-attest: hashes are committed, the verdict is signed, the evidence
bundle belongs to the user and is published only by their choice.

THE FIVE SIGNALS. Each is computed independently, committed by hash, and
versioned. A verdict is a threshold function over the five.

| # | Signal | What it measures | Failure it catches | Source |
|---|---|---|---|---|
| S1 | CORROBORATION | do models from independent training lineages agree? | one model hallucinating confidently | needs >=2 lineages (see C13) |
| S2 | GROUNDING | does a cited source exist, and does it actually contain the claim? | fabricated citations — the dominant LLM failure mode | retrieval + resolution |
| S3 | CONTRADICTION | does it contradict an entry in a checked fact set? | confidently wrong on settled matters | versioned fact set |
| S4 | CALIBRATION | this model's historical accuracy on THIS domain | a model that is reliable on code and unreliable on medicine | per-domain table |
| S5 | REFUSAL | did the model decline? | conflating safety with failure | first-class output |

S1 IS NOT A MAJORITY VOTE. Naive majority is the error every competitor makes.
Corroboration is weighted by each model's calibration on the question's domain:
a model at 0.6 accuracy on medicine counts less than one at 0.9. This is a
Bayesian aggregation over S4, and it is the single most defensible piece of the
ASK design.

S5 IS NOT A FAILURE. A refusal is UNKNOWN, never DO NOT USE. Punishing a refusal
trains the system to prefer confident nonsense, which is the exact behaviour the
product exists to detect.

THRESHOLDS. The four verdicts are cut by published, versioned constants, handled
exactly like tau in the conservation circuit: fixed at release, committed in the
verdict line, never supplied at query time.

| Verdict | Condition (all must hold) | Typical cause of demotion |
|---|---|---|
| USE | S1 weighted agreement high, S2 all citations resolve, S3 no contradiction, S4 in-domain | — |
| CHECK | S1 high but S2 partial, or S4 outside the model's reliable domain | a citation that resolves but does not contain the claim |
| DO NOT USE | S3 contradiction, or S2 citation fabricated, or S1 all-disagree with a cited source | hallucinated paper, inverted recommendation |
| UNKNOWN | S5 refusal, or S1 <2 independent lineages, or no S2 coverage | a question outside every checkable set |

THE ASK RECEIPT. What is signed, what is committed, what is never revealed:

  SIGNED by ML-DSA-87:
    q_hash                = SHA-256(domain || question || salt)
    responses[]           = { model_id, model_version, response_hash, at }
    checks[]              = { check_id, check_version, result_hash }
    verdict               = exact string from the table above
    thresholds_version    = the constant set that produced it
    evidence_bundle_hash  = SHA-256 of the bundle the user holds
    epoch_day             = the day this will be anchored under

  NEVER in the receipt: the question text, the answer text, the bundle itself.
  The user publishes the bundle if they want to prove the verdict; otherwise the
  receipt proves only that a verdict of this class was issued at this time.

WHAT AN ASK RECEIPT DOES NOT PROVE. It does not prove the answer is true. It
does not prove the checker was correct. It proves that HARMOS issued this
verdict, over these committed inputs, under these published thresholds, at this
time, and that the record has not been altered since.

ADVANCED, AND NOBODY SHIPS IT:
  (a) per-domain calibration weighting instead of majority vote — S4 above;
  (b) refusal as a first-class verdict rather than a failure;
  (c) a published UNKNOWN rate as a health metric, so the system's own coverage
      is measurable;
  (d) a threshold version in every receipt, so a verdict can be re-graded when
      the thresholds change without invalidating the original;
  (e) lineage diversity as a hard precondition (C13), so corroboration cannot be
      faked by querying one model family under three names.

STATUS: IN BUILD. ask.py and the pipeline exist; S4 calibration tables, S2
citation resolution at scale, and the threshold set do not.

────────────────────────────────────────────────────────────────────────────────
SECTION 24 — BAZAR AS API: MULTI-TENANCY  [NEW]
────────────────────────────────────────────────────────────────────────────────

TWO PRODUCTS, ONE ENGINE.
  BAZAR-MARKET   tenants list, transact and dispute inside HARMOS.
  BAZAR-API      tenants call HARMOS from their own platform — a B2B marketplace,
                 a logistics operator, a bank — and receive receipts for their
                 own events.
The second is larger and cheaper to serve: it uses the endpoints already built.

⚠ THE DEFECT THAT MULTI-TENANCY CONVERTS FROM HARDENING INTO A CONTRACT BUG.
Rate limiting and the Merkle counters live in process memory, and four uvicorn
instances run on 8001/8003/8005/8007 (T15, D45 §3, D58 §16). Every configured
limit is therefore effectively 4x, and counters are split four ways. As a
single-operator service that is hardening. As a paid API it is a contract
violation: a tenant buying 1,000 calls/minute receives 4,000, and no counter
anywhere reports the truth. C12 forbids shipping the API before this moves to a
shared store. redis>=5.1.0 is already a dependency.

TENANCY MODEL:

| Element | Design | Why |
|---|---|---|
| Identity | tenant_id + key_id, both registered | key_id is the existing registry join key |
| Key | per tenant, per environment; revocable by tree size | reuses the existing revocation semantics (§6.3 of WIRE_FORMAT) |
| Isolation | ONE log, tenant namespace inside the leaf preimage | a second log multiplies every proof and every anchor |
| Per-tenant root | a sub-tree root published per tenant per day | lets a tenant verify its own slice without reading others |
| Quota | shared store, per tenant, per route class | see the defect above |
| Data | payload hashes only; HARMOS never stores tenant content | the tenant keeps the data, HARMOS keeps the commitment |

WHAT A TENANT RECEIPT PROVES: that this tenant submitted a payload with this
hash, at this time, and that it is included in the anchored checkpoint. It does
NOT prove the payload is true, complete or lawful, and no Bazar copy may imply
that (C11 applies here too).

THE ONE THING TO GET RIGHT BEFORE THE FIRST TENANT: a shared log means a tenant
can enumerate other tenants' leaf counts unless the per-tenant root is the only
published view. Publish the sub-tree root; never the leaf indices of others.

STATUS: NOT BUILT. Tables exist, 0 rows. The rate-limit store is the blocker.

────────────────────────────────────────────────────────────────────────────────
SECTION 25 — IJMĀʿ AL-ḤISĀB: THE SECOND VERIFIER  [NEW]
────────────────────────────────────────────────────────────────────────────────

THE CLAIM IT MAKES POSSIBLE: "anyone can verify" is currently an assertion by
the party being verified. A second, independent implementation converts it into
a measurement.

WHAT THE SECOND IMPLEMENTATION MUST DO:
  1. read docs/WIRE_FORMAT.md and nothing else — no HARMOS source, no HARMOS
     developer, ideally no shared language;
  2. reproduce all 47 error strings byte for byte;
  3. reproduce the VALID line field order exactly;
  4. reproduce TV-01 to TV-25 once the vector generator exists;
  5. disagree loudly. A disagreement is a finding about ONE of the two, and the
     specification decides which.

DIVERSITY IS THE PROPERTY, NOT THE COUNT. Two implementations written by the same
author in the same language against the same reading of the spec agree because
they share assumptions, not because they share truth. Minimum bar (C13):

| Axis | First | Second |
|---|---|---|
| Language | Python | Rust or Go |
| Author | this project | a different author |
| Reading | the spec as written | the spec as written, independently |
| Shared code | none | none |

THE TEST THAT MAKES IT REAL: run both against the same corpus of bundles —
valid, tampered, truncated, wrong-version, wrong-hash — and require identical
verdict lines including the error codes. First disagreement is a P1 finding.

STATUS: UNASSIGNED. Listed in the register as unassigned since v1.4. It is the
highest-value unbuilt item in the project.

────────────────────────────────────────────────────────────────────────────────
SECTION 26 — WITNESS QUORUM AND GOSSIP  [NEW]
────────────────────────────────────────────────────────────────────────────────

TWO DIFFERENT CONTROLS, OFTEN CONFUSED:

  WITNESS QUORUM  detects equivocation AFTER the fact — the log published two
                  different checkpoints and both were signed.
  GOSSIP          detects it DURING — two operators exchange latest roots on a
                  timer and alarm on mismatch.

Cosignature design, using the standardised algorithm already in the stack:

| Property | Choice | Why |
|---|---|---|
| Algorithm | ML-DSA-44 (FIPS 204) | PQ, small, and already available where ML-DSA-87 is |
| Quorum | k-of-n independent OPERATORS, not k-of-n keys | n keys held by one party is one witness |
| Scope | cosign over (epoch_day, tree_size, checkpoint_root, prev_root) | binding all four prevents a replay at another day |
| Storage | each cosignature stored per witness, keyed by witness id | same lesson as D49 |
| Threshold | stated as a number in PARAMETERS.md, derived from the collusion cost | otherwise "2-of-3" is a slogan |

GOSSIP, minimum viable:
  - each operator exposes one endpoint returning its latest checkpoint root;
  - a cron on each operator polls the others and compares;
  - mismatch raises immediately, before any anchor is submitted;
  - one endpoint, one cron, no new cryptography.

⚠ "WITNESS" IS NOT A SERVER YOU RUN (C9). The backup laptop and the proposed
$3.50 VPS are REPLICAS. They defend against disk death and your own deletion.
They do not defend against you equivocating, because you operate them. Call them
mirrors in every document, or the claim is false.

────────────────────────────────────────────────────────────────────────────────
SECTION 27 — REGISTER OF GAPS  [NEW: everything discussed and not yet entered]
────────────────────────────────────────────────────────────────────────────────

This section exists because the ledger had grown in volume while several
discussed items had no entry at all. Each row is either now discharged by a
D-number or explicitly owed.

| # | Item discussed | Status now | Disposition |
|---|---|---|---|
| 1 | Ijmāʿ al-Ḥisāb — second verifier | described, unassigned | §25, D93 |
| 2 | Isnād–Jarḥ protocol: chain, criticism registry, claim render gate, tawatur threshold with constants | never entered | D92 |
| 3 | Klein inequality: 0 <= S(rho) <= ln N | never entered | D96 |
| 4 | Fannes–Audenaert: bounds what quantisation does to entropy | never entered | D96 |
| 5 | Δt dimensional fix for terms 1 and 7 | never entered | D97 |
| 6 | The KUN operator itself — K-hat never composed | unresolved | D100 |
| 7 | N = 7 versus N = 4 | undecided | D100 |
| 8 | "16 parameters" versus eight weights | unresolved | D100 |
| 9 | Abu al-Wafa anchor recursion for the ln f table | never entered | E11 |
| 10 | al-Kashi per-operation error bounds | never entered | E12 |
| 11 | Mutation harness / claim render gate | described, no owner | D92, §23 |
| 12 | Eight Muslim scientists | named in conversation, absent from register | D92 |
| 13 | MMR versus RFC 6962 consistency proofs | never entered | D95 |
| 14 | Gossip for split-view detection | never entered | §26, D94 |
| 15 | ASK gate | requested, not entered | §23, D98 |
| 16 | Bazar as a multi-tenant API | requested, not entered | §24, D99 |
| 17 | Full procurement URLs | Section 18 carried bare domains | §18.1 |

────────────────────────────────────────────────────────────────────────────────
DECISION ENTRIES D92–D101
────────────────────────────────────────────────────────────────────────────────

D92 (2026-11-08) — THE EIGHT MUSLIM SCIENTISTS, AND WHAT EACH ADDS.
1. PREAMBLE, so no document overclaims: al-Karaji (d. 1029), al-Biruni (d. 1048)
   and Ibn al-Haytham (d. 1040) were not quantum physicists. What they invented
   — systematic error bounds, controlled variation, statistical cryptanalysis,
   the rank of a system of equations — is what quantum theory uses four
   centuries later. The true compliment is stronger than the false one.
2. AL-KHWARIZMI (d. 850): al-jabr, restoration across a balance. The
   conservation gate IS a jabr operation and should carry the name in code.
3. AL-KASHI (d. 1429): pi to 16 places with a stated bound AT EVERY STEP.
   Per-operation error tracking, not only a total budget. See E12.
4. ABU AL-WAFA (d. 998): tables built from EXACT ANCHORS by recursion, never
   from measurement. The ln f table must be generated from ln 2 this way. A
   libm call is an unaccountable error source. See E11.
5. AL-TUSI (d. 1274): the Tusi couple — a constructive device that routes
   around a claimed impossibility, then proves the construction. The model for
   handling a negative result.
6. JABIR IBN HAYYAN (d. 815): Kitab al-Mizan — qualities placed on a numerical
   balance in stated ratios. Qualitative claims must be quantified to be
   testable. This is the status vocabulary and the ASK confidence score.
7. AL-JAZARI (d. 1206): programmable sequences, deterministic state machines.
   ask_pipeline.py is 130 KB with no explicit state machine; every implicit
   transition is an untested path.
8. IBN AL-NAFIS (d. 1288): challenged Galen on anatomical grounds, not
   authority. Incumbent designs are guilty until re-derived. This is why EZKL
   and halo2 go on trial rather than being grandfathered.
9. IBN RUSHD (d. 1198): Fagl al-Maqal — truth does not contradict truth. The
   quarantine rule: a symbolic reading and a constraint cannot conflict.
D93 (2026-11-08) — IJMAA AL-HISAB AND THE ISNAD-JARH PROTOCOL.
1. Four mechanisms, each a build gate, not a metaphor:
   M1 ISNAD — no claim without a machine-readable chain to a root. Any object in
   artifacts/ without a companion chain file fails the build.
   M2 JARH WA TADIL — every artifact carries a criticism record (accepted_at,
   criticised_at, status, reason, evidence). Only keys have this today. Extending
   it to dependencies, the circuit, the SRS and prose claims discharges T28, the
   SRS provenance item, and F2's residue in one structure.
   M3 MUHKAM/MUTASHABIH — the claim registry. A rendered surface declares which
   claims it displays; the build fails when a surface displays a claim not tagged
   CURRENT. This is the missing gate behind D66 §3's 122 frontend claim errors.
   M4 TAWATUR — an explicit independence threshold: k > log(V/C) / log(1/p),
   with V, C and p published in PARAMETERS.md. Today k=2 is unstated and means
   nothing.
2. THE THRESHOLD THAT MAKES IT AN INVENTION: a verdict is accepted only when two
   independent verifier implementations agree on it byte for byte. See §25.
D94 (2026-11-08) — WITNESSES AND GOSSIP, AND A RENAMING.
1. Witnesses cosign with ML-DSA-44, k-of-n independent OPERATORS. Design in §26.
2. Gossip detects split view during, not after. One endpoint, one cron.
3. C9 adopted: an operator-run server is a replica. The backup laptop and the
   proposed VPS are replicas. Calling either a witness makes the claim false.
D95 (2026-11-08) — MMR VERSUS RFC 6962, BEFORE THE FIRST ANCHOR.
1. CURRENT COST MEASURED: epoch.py carries 172 consistency cases plus 48
   differential cases (D52, D53) because RFC 6962 requires append-only to be
   PROVEN by a consistency proof.
2. ALTERNATIVE: a Merkle Mountain Range makes append-only STRUCTURAL. Adding a
   leaf never changes existing peaks, so the class of consistency-proof bugs
   cannot exist. The SCITT working group has an MMR profile in progress.
3. TRADE: MMR proofs are O(log n) but larger than RFC 6962, and the format is
   less familiar. Gain: ~220 test cases become ~40, and a bug class disappears.
4. WINDOW: free today, impossible after the first anchored root.
5. NO DECISION TAKEN. Recorded because it is the last architectural choice still
   available that changes the proof format rather than the code.
D96 (2026-11-08) — KLEIN AND FANNES-AUDENAERT CLOSE THE UNBOUNDED SLACK.
1. KLEIN: 0 <= S(rho) <= ln N. Term 6 is bounded above by a constant, not by an
   assumption. At N=4 that ceiling is ln 4 = 1.386.
2. FANNES-AUDENAERT (Audenaert 2007, sharp): |S(rho) - S(sigma)| <=
   T log(N-1) + h(T), T the trace distance. Rounding N^2 entries to k fractional
   bits gives T <= N^2 2^-(k+1). The quantisation's effect on term 6 becomes a
   COMPUTED number.
3. CONSEQUENCE: the "ln f slack is unbounded" defect is closed by two published
   theorems and roughly thirty lines. The slack is not a hole; it is an interval.
4. SECOND CONSEQUENCE, worth recording: power-sum monotonicity gives
   1 = p1 >= p2 >= ... >= pN >= N^(1-N), so terms 5 and 6 are the ONLY terms in
   the operator with derived airtight bounds — and they are the two whose
   coefficients are unset.
D97 (2026-11-08) — THE dt FIX: TWO TERMS ARE DIMENSIONALLY WRONG WITHOUT IT.
1. TERM 1 as written is "the constant hbar", which carries J.s into an equation
   whose other terms are J. TERM 7's delta(t - t0) carries s^-1 into a
   dimensionless selector.
2. FIX, one symbol: define the step size dt. i hbar d/dt -> hbar/dt and
   delta(t - t0) -> q_kun/dt.
3. IT ALSO MAKES THE MERGE EXACT: (8 hbar q_kun + 150 hbar) sigma_1 becomes
   dimensionally correct only with dt stated.
4. dt is unset in every document. It is required by the dimensional recheck and
   by the q_kun merge, and it is one line to fix.
D98 (2026-11-08) — THE ASK CONTRACT, AND THE ONE WORD THAT MAY NOT BE USED.
1. ASK issues one of four verdicts over five independently committed signals.
   Design in §23.
2. C11 adopted: the word "accurate" may not appear on any ASK surface. ASK
   grades SUPPORT, not truth. UNKNOWN is expected to be the largest bucket.
3. S4 (per-domain calibration weighting) replaces majority vote. S5 makes
   refusal a verdict, not a failure.
4. ASK cannot reuse the conservation circuit: its privacy requirement is
   stricter than a Public-input circuit can serve (F22).
D99 (2026-11-08) — BAZAR AS API IS BLOCKED BY A CONTRACT BUG, NOT A FEATURE.
1. Per-process rate limiting makes every configured limit 4x across four
   workers. Harmless as hardening; a contract violation once a tenant pays for
   a quota.
2. C12 adopted: the Bazar API may not ship while quota is enforced in process
   memory. redis>=5.1.0 is already a dependency.
3. Isolation design, per-tenant sub-tree roots, and the shared-log decision are
   in §24.
D100 (2026-11-08) — THE KUN OPERATOR: THREE DECISIONS THAT ARE NOT MINE.
1. The operator K-hat is not assembled. Nine terms are listed; composition is
   not given. This is the whole circuit and it cannot be inferred.
2. DECISION ONE — how do the scalar functionals (terms 5, 6, 9) compose with the
   operator? Three readings, three different eigenvalues: identity-multiplied,
   eigenvalue-shift, or residual-only.
3. DECISION TWO — does q_kun fire once, or once per component? Once is
   structurally true and the charter sentence survives. Sixteen rows is what the
   maths needs for a sigma_1 kick over M=8 sites.
4. DECISION THREE — N = 7 or N = 4? Structural costs roughly 1,000 rows;
   naming costs nothing and the charter must say so plainly.
5. UNTIL THESE ARE ANSWERED, KUN IS A SPECIFICATION AND NOT A CIRCUIT. No
   amount of register volume changes that.
D101 (2026-11-08) — THE SECOND VERIFIER IS THE HIGHEST-VALUE UNBUILT ITEM.
1. It has been listed as "unassigned" since v1.4. It is now adopted with a
   section, a diversity bar and a test (§25, C13).
2. THE ARGUMENT IN ONE LINE: without it, "anyone can verify" is the verified
   party vouching for itself.

────────────────────────────────────────────────────────────────────────────────
EXPERIMENTS E11–E13  [extend E1–E10]
────────────────────────────────────────────────────────────────────────────────

E11 — ABU AL-WAFA ANCHOR RECURSION. Build the ln f table from ln 2 by repeated
reduction, never from a floating-point transcendental. Falsifier: any table entry
differs from a high-precision reference by more than the stated per-step bound.
Why it matters: an f64 ln() at build time is an opaque error source no test can
audit, and vk_hash depends on the table.

E12 — AL-KASHI PER-OPERATION ERROR. Carry a bound through every quantisation and
arithmetic step, not only a total. Falsifier: the accumulated per-step bound
exceeds the measured end-to-end error, meaning a step's bound was wrong.

E13 — IJMAA DIFFERENTIAL AGREEMENT. Run two independent verifier implementations
over a corpus of valid and malformed bundles; require identical verdict lines
including error codes. Falsifier: any disagreement, which is a P1 finding about
one of the two implementations. This is the operational form of §25.

────────────────────────────────────────────────────────────────────────────────
HARD CONSTRAINTS C10–C13  [extend C1–C9]
────────────────────────────────────────────────────────────────────────────────

C10 No verdict without a published, versioned threshold set. A verdict whose
    cut-points are not committed cannot be re-graded and cannot be audited.
C11 No "accurate" for an ASK verdict, and no implication that a receipt proves
    a payload true. ASK grades support; a receipt proves issuance and inclusion.
C12 No multi-tenant quota enforced by a per-process counter. A tenant paying for
    a limit must receive it once, not once per worker.
C13 No second verifier that shares language, author or code with the first. Two
    readings of one assumption are one implementation wearing two names.

================================================================================
END OF APPENDIX A — 2026-11-08
================================================================================

================================================================================
APPENDIX B — ADDED 2026-11-08. Appended to v1.6. Nothing above edited.
Closes the fifteen gaps listed in the previous review.
================================================================================

────────────────────────────────────────────────────────────────────────────────
SECTION 23.1 — ASK INGESTION CONTRACT  [NEW: the gap that was load-bearing]
────────────────────────────────────────────────────────────────────────────────

Until this section, Section 23 defined how ASK GRADES an answer and never how
an answer ARRIVES. That is the whole input path of the flagship product, and it
was unspecified.

THREE INGESTION MODES, stated so none is implied:

| Mode | Who supplies the answer | What HARMOS sees | Verdict possible |
|---|---|---|---|
| M1 PASSTHROUGH | the user pastes an answer they already have | question + answer text | yes, all five signals |
| M2 RELAY | user supplies question; HARMOS relays to a provider under the USER's key | question + answer | yes, all five |
| M3 NONE | user supplies question only; HARMOS refuses to answer | question | **no verdict** — returns UNKNOWN with reason `no_answer_supplied` |

M3 IS NOT A FAILURE. ASK grades answers; it does not produce them. Confusing the
two is how a grading service turns into an answer engine and inherits every
liability of one.

THE INGESTION RECORD, committed by hash, never stored in plaintext:

    ingest = {
      mode:                 M1 | M2 | M3
      question_hash:        SHA-256(domain || question_text || salt)
      provider_id:          token, e.g. "anthropic.claude-sonnet-4"
      provider_version:     token, as reported by the provider
      response_hash:        SHA-256(domain || answer_text)   (null in M3)
      supplied_at:          unix seconds
      provider_key_id:      bytes32 or null
    }

WHY THE PROVIDER MUST BE RECORDED: S4 (per-domain calibration) is a per-model
property. A verdict that does not name the model cannot be re-graded when that
model's calibration changes. This is the same argument as C10 (versioned
thresholds), applied to the model instead of the cut-points.

⚠ THE LIABILITY THAT M1 AND M2 CREATE, and which must be answered before launch:
in M1 the user may submit an answer they wrote themselves, then publish a receipt
that says HARMOS graded it. The receipt is true — HARMOS did grade that text —
but a reader may believe HARMOS endorsed it. Mitigation, binding: the verdict
string is always rendered with the mode, and an M1 receipt renders
"graded user-supplied text" in the same line as the verdict. C11 extends to mean
no receipt may render a verdict without its ingestion mode.

DATA HANDLING: question and answer text are NEVER stored. Only hashes are
committed. The evidence bundle is assembled in memory, handed to the user, and
destroyed. Retention is zero for text, permanent for the receipt (Section 28.4).

STATUS: NOT BUILT. ask.py has routes; the ingestion contract does not exist.

────────────────────────────────────────────────────────────────────────────────
SECTION 23.2 — ASK DISPUTE PATH  [NEW]
────────────────────────────────────────────────────────────────────────────────

A user who receives DO NOT USE and disagrees currently has no recourse. That is
a defect in a system that issues adverse verdicts about third-party output.

| Step | What happens | Who can trigger |
|---|---|---|
| 1 | user submits the receipt id + their reasoning | anyone holding the receipt |
| 2 | HARMOS re-grades under the SAME threshold version | automated |
| 3 | if the verdict changes, a NEW receipt is issued with `supersedes: <prior_id>` | automated |
| 4 | if it does not change, the dispute is recorded against the receipt | automated |
| 5 | a human reviewer may issue a third receipt, signed, with a written reason | operator |

BINDING RULES:
- the ORIGINAL receipt is never altered or deleted. A dispute produces a new
  receipt, never an edit. This is the append-only rule applied to verdicts.
- a dispute never changes a threshold. Threshold changes are version releases,
  not dispute outcomes (C10).
- the dispute count per threshold version is a published metric. A threshold set
  with a rising dispute rate is a threshold set that is wrong.

────────────────────────────────────────────────────────────────────────────────
SECTION 28 — OPERATIONAL RUNBOOKS  [NEW: five gaps that were named and never written]
────────────────────────────────────────────────────────────────────────────────

28.1 KEY COMPROMISE — the 3am procedure

Nothing in the ledger says what an operator does when a signing key is suspected
compromised. Rotation exists in code (citadel_service); the decision procedure
does not.

| T+ | Action | Effect on the log |
|---|---|---|
| 0 | stop the signer; do NOT delete the seed | no new receipts |
| 0 | record the suspicion time and the evidence on disk | — |
| 1h | append a REVOKED entry to the key registry at the CURRENT checkpoint position | every receipt at or after this position fails E_KEY_REVOKED |
| 1h | generate the replacement key from a NEW seed, offline | — |
| 2h | publish a signed statement naming the old key_id, the new key_id, and the position | permanent, public |
| 24h | audit every receipt signed by the old key between valid_from and revocation | determines the blast radius |

THE HARD RULE: revocation is expressed in CHECKPOINT POSITIONS, never in wall
time (WIRE_FORMAT §6.3). So the revocation invalidates a whole day at minimum.
That granularity is a known limitation (WIRE_FORMAT §13 item 8) and must be
stated in the incident statement rather than hidden.

28.2 RESTORE TEST — an untested backup is a rumour

Never specified. The replica exists (D63); the drill does not.

| Step | Pass condition |
|---|---|
| 1 | copy the replica to a scratch path; manifest.sha256 verifies |
| 2 | rebuild a database from the JSONL; row counts match the manifest |
| 3 | recompute every day root from the restored leaves; every root matches |
| 4 | run the verifier against one restored receipt; VALID or the reason it is not |
| 5 | delete the scratch copy |

FREQUENCY: once per quarter, and once before the first anchored root.
A restore drill that has never run is not a control; it is a hope with a
schedule.

28.3 GENESIS EPOCH 0 — referenced eleven times, never written

| Precondition | Check |
|---|---|
| signing key generated from a fresh seed, never a literal | no seed in code |
| fingerprint recorded and published | matches the boot log |
| receipts 1–14 flagged `pre_genesis_non_canon` | count = 14 |
| exclusion statement written and hashed into the genesis object | digest exists |
| genesis registry root computed | ≥ 1 entry |
| log_id = SHA-256(LOG_ID_DOMAIN ‖ canonical(genesis)) | reproducible |

THE ONE-WAY DOOR: after `log_id` is first used, the genesis statement cannot
change. A different statement defines a different log. This is the last
opportunity to fix it.

28.4 DATA RETENTION — ASK handles sensitive text

| Data | Retention | Why |
|---|---|---|
| question / answer text | **zero** — in memory, destroyed after the receipt | a medication question is medical data |
| question_hash / response_hash | permanent, inside the receipt | needed to re-grade |
| evidence bundle | user-held, never server-side | the user chooses to publish |
| receipts | permanent | the log is append-only |
| logs | 30 days, redacted | operational need only |

A user must be able to obtain a receipt whose text is unrecoverable by HARMOS.
That is what makes the privacy claim true rather than stated.

28.5 INCIDENT RESPONSE — a published finding

| Severity | Definition | Response time | Disclosure |
|---|---|---|---|
| P1 | a soundness bug in verification or signing | immediate | after fix, with a CVE if applicable |
| P2 | a claim found false | 24h | corrected on every surface, prior claims retracted in place |
| P3 | an operational failure | 72h | status page |

THE STANDING OFFER, made operational: a published P2 finding is corrected in the
ledger, not quietly edited out. D11's origin-story framing applies to defects as
well as to the genesis epoch.

────────────────────────────────────────────────────────────────────────────────
DECISION ENTRIES D102–D109
────────────────────────────────────────────────────────────────────────────────

D102 (2026-11-08) — pk.key HAS NO PROVENANCE AND IS THE LARGEST UNGOVERNED OBJECT.
1. MEASURED: artifacts/pk.key is 553,912,075 B = 528 MiB. Gitignored, untracked,
   present in the working tree since at least 2026-11-04.
2. NO ENTRY in this register, in THREAT_MODEL.md or in any manifest records:
   how it was generated, from which circuit, by which EZKL version, or where a
   replacement comes from. vk.key has a pinned digest and IS the acceptance test
   (D42); pk.key has neither.
3. CONSEQUENCE: the tree cannot be rebuilt from its declarations. A fresh clone
   can VERIFY (vk.key is tracked) but cannot PROVE, and nothing states which
   proving key the existing proofs were made with.
4. ACTION, in order: (a) record the digest of pk.key beside vk.key's; (b) record
   the exact command that regenerated it; (c) move it out of the tree per T17;
   (d) decide whether proving is a supported operation for third parties at all.
5. If (d) is NO, say so plainly: "HARMOS verifies publicly; proving is an
   operator function." That is a coherent product decision and it removes 528 MiB
   of exposure.
D103 (2026-11-08) — WHAT HAPPENS WHEN THE COMPANY ENDS.
1. The deck says "proofs survive the company." No entry supports the sentence.
2. WHAT IS ACTUALLY NEEDED for the sentence to be true: the log must be
   retrievable without Harmos Inc.; the specification must be published and
   permissively licensed; the verifier must be runnable by a third party; and the
   anchor must be independent — which it is, because Bitcoin does not care.
3. WHAT IS MISSING: (a) a continuity instrument naming who holds the replica if
   the company dissolves; (b) a licence on docs/WIRE_FORMAT.md that permits a
   third party to implement it; (c) a published statement of the operator's
   shutdown procedure.
4. UNTIL (a), (b) and (c) exist, "proofs survive the company" is an aspiration
   and must be labelled IN BUILD like every other unbuilt claim. C11 applies.
D104 (2026-11-08) — TEST COVERAGE IS UNMEASURED, AND THAT IS THE LARGEST UNKNOWN.
1. 1,655 passing tests say nothing about which modules are untouched (D68 §6).
   No coverage tool is installed.
2. DEPENDENCY DECISION REQUIRED: pytest-cov, package pytest-cov, reason
   "coverage measurement", size small. Named per the constraint that no
   dependency is added without package, reason and size.
3. THE MEASUREMENT THAT MATTERS IS NOT THE PERCENTAGE. It is: which files
   reachable from signing, verification or canonicalisation have ZERO coverage.
   A 40% overall figure with 100% on merkle.py beats 85% with 0% there.
4. BLOCKING FOR: any claim that the suite gates the security properties. Until
   coverage exists, "suite green" means "the tests that exist pass".
D105 (2026-11-08) — VERSION SKEW IS UNDEFINED.
1. WIRE_FORMAT §11 fixes the FORMAT per version and requires a verifier to refuse
   an unknown version. It does not define what an OPERATOR does when a v1 receipt
   meets a v2 verifier, or the reverse.
2. NEEDED: a support matrix per release — which receipt versions this verifier
   accepts, for how long, and what it reports for one it does not.
3. THE FAILURE THIS PREVENTS: an operator upgrades, old receipts stop verifying,
   and no document said that would happen. The error would be indistinguishable
   from a forgery.
D106 (2026-11-08) — THE CEO'S SERVICE CONSTRAINT IS A BLOCKING LEGAL ITEM.
1. Section 14 flags it: Noorish Sabah is a serving PAS officer; resignation,
   leave or secondment under service rules must be documented before term sheets.
2. NO D-ENTRY records it. A diligence team asks within five minutes and a
   founder who has not resolved it is a founder with an undisclosed conflict.
3. THIS IS NOT A CODE ITEM AND DOES NOT BELONG TO ANY STAGE. It is recorded here
   so it stops being a footnote in a team biography and becomes a tracked blocker.
D107 (2026-11-08) — .fix_backups/ IS FIFTY-TWO DIRECTORIES NOBODY HAS EXPLAINED.
1. Present since the first scan, gitignored at root rule 90, named in no entry.
2. UNKNOWN: what produced them, whether they hold anything not in git, whether
   they should be kept.
3. ACTION: list them, confirm git holds everything they hold, delete. Recorded
   because an unexplained directory in a security project is a place a secret
   hides, and "we forgot" is not an answer at diligence.
D108 (2026-11-08) — THE E-SERIES IS ADOPTED AS METHOD, NOT AS SECURITY.
1. E1–E13 are adopted as the quality programme. Each has a stated falsifier and
   each is reported whether it passes or fails.
2. WHAT THEY BUY, stated so no surface overclaims: E1 finds under-constraint
   automatically; E4 checks the project's own signer; E3 computes whether tau
   survives quantisation; E2 reduces gates; E7 tests whether a derived number is
   meaningful. They make the system VERIFIABLY BETTER THAN IT WAS.
3. WHAT THEY DO NOT BUY: not one of them adds a security property against an
   adversary. A system with all thirteen is not more secure than the same system
   with none; it is better understood.
4. HISTORICAL HONESTY, binding on every document: al-Karaji (d. 1029), al-Biruni
   (d. 1048) and Ibn al-Haytham (d. 1040) were not quantum physicists. What they
   invented — error bounds, controlled variation, statistical cryptanalysis, the
   rank of a system — is what quantum theory uses four centuries later. The true
   compliment is stronger than the false one and must not be inflated.
D109 (2026-11-08) — NO SUPERLATIVE CLAIM, EVER, AND THE REASON.
1. BINDING: no artefact of this project may claim "most advanced", "most secure",
   "world's first", "world's best", or any ranking that has no stated measure.
2. THE REASON IS LOGICAL, NOT MODESTY. "Most advanced" has no unit, no threshold
   and no measurement. It cannot be true or false, so it invites the question
   "advanced by what measure?" and that question has no answer. A claim that
   cannot be tested is not a strong claim; it is an unfalsifiable one.
3. THE COMPARISON THAT IS AVAILABLE, and the honest state of it. Seven compound
   properties no competitor holds — second verifier, rank test, witness quorum,
   two assumption families, 384-bit hash, SCITT conformance, calibrated verdict
   gate. TODAY THE PROJECT HOLDS ZERO OF THE SEVEN. Against named systems —
   Zcash, Certificate Transparency, Sigstore/Rekor, Cosmos/IBC, DCS R-Series —
   the gap is operational maturity, not vision: zero receipts, zero anchors, no
   external audit, one operator.
4. THE SENTENCE THAT IS TRUE AND DEFENSIBLE, permitted once all seven exist:
   "The only receipt system where the verifier is independently implemented, the
   log is independently witnessed, and the format is a profile of an IETF
   Proposed Standard."
5. WHAT CHANGES THE ANSWER: nothing in the documentation. The count goes from
   zero to seven by building, and by nothing else.

────────────────────────────────────────────────────────────────────────────────
HARD CONSTRAINT C14
────────────────────────────────────────────────────────────────────────────────

C14 No superlative without a stated measure AND a named comparator that was
    measured. "Most advanced", "most secure", "first" and "best" are barred from
    every surface. A compound property claim is permitted only when every clause
    of it is independently checkable today (D109).

================================================================================
END OF APPENDIX B — 2026-11-08
================================================================================

================================================================================
APPENDIX C — ADDED 2026-11-08. Appended to v1.6. Nothing above edited.
Theme contract, ledger update protocol, production grade register, and the
mechanical definition of a half-done file.
================================================================================

────────────────────────────────────────────────────────────────────────────────
SECTION 29 — FRONTEND THEME CONTRACT  [NEW]
────────────────────────────────────────────────────────────────────────────────

THE RULE: every new frontend file uses the theme that exists. Not a theme
inspired by it, not an improved one. The existing theme is the design authority
and a new screen is not a redesign.

⚠ HONEST STATUS: NOT ONE theme token is recorded in this ledger. The values
below are marked UNVERIFIED — extract. Section 29.4 carries the commands that
produce them. Until those run, THEME_CONTRACT.md does not exist and no new
screen may be built.

29.1 EXHAUSTIVE, NOT ADDITIVE

A new file may use only tokens that appear in THEME_CONTRACT.md. It may not
introduce a colour, a font size, a spacing value, a radius, a shadow or a
duration that is not already there. If a value is genuinely needed and absent,
this file is amended first, by a replacement block, and the amendment is the
reviewed artifact — not the screen that needed it.

  UNVERIFIED — extract   colour tokens
  UNVERIFIED — extract   typography scale
  UNVERIFIED — extract   spacing scale
  UNVERIFIED — extract   radius / shadow set
  UNVERIFIED — extract   motion durations and easings
  KNOWN                  Svelte 5, Vite 6, TypeScript 5.7
  KNOWN                  CODE_STANDARD.md exists at the frontend root
  KNOWN                  npm run check = svelte-check + tsc, must report
                         0 errors and 0 warnings (D58 §19)
  KNOWN                  monospace for machine output, humanist for human words
                         (deck design system, §11 of the main ledger)
  KNOWN                  three copy modules exist and consolidation is owed:
                         copy.ts, glossary.ts, verifyCopy.ts (D48 §1, D58 §10,
                         D58a §3; see D114)

29.2 THE ANIMATION REGISTRY, AND THE UNIQUENESS RULE

New screens need new motion, and new motion is where a design system silently
fragments. So motion is registered like copy is.

  NEW FILE (declared here, not yet created):
    harmos-frontend-v2/src/lib/motionRegistry.ts

  SHAPE:
    { id: string, purpose: string, keyframes: string, usedOn: string[] }

  RULES, binding:
    1. A new screen may not reuse an existing `id`.
    2. A new screen may not reuse an existing `keyframes` name under a new id.
    3. Every entry names WHY that motion exists, in one sentence. "Looks good"
       is not a purpose and is rejected at review.
    4. An entry may list more than one screen. A second use of an existing
       entry is a deliberate decision by the author, recorded by adding the
       screen to `usedOn` — never by copying the keyframes.
    5. Motion is additive only. No screen may alter a registered animation to
       suit itself; it registers a new one.

  GATE (declared, not built): a scan that fails the build on a duplicate `id`,
  a duplicate `keyframes` name, or a `keyframes` identifier in a .svelte file
  that appears in no registry entry. Same shape as the copy scan in D66 §3,
  which is why that scan needs to exist anyway.

  EMPHASIS CEILING. Section 11 sets one VERIFIED-stamp animation per slide
  for the deck. That is a ceiling on EMPHASIS, not on animation total: a
  screen needs entry, exit, ambient live-state, progress and error motion,
  and five is normal. The product rule is at most one emphasis or
  celebration animation visible at a time, because two things competing for
  attention means neither wins.
  CORRECTION 2026-11-08: an earlier version of this paragraph claimed one
  animation per screen. That was invented here, not derived from Section 11,
  and it was wrong.

29.3 WHAT A NEW SCREEN MUST ALSO CARRY

Beyond theme and motion, a new screen may not ship without all four:

  | Element | Rule | Ledger source |
  |---|---|---|
  | Claim tags | every rendered string carries CURRENT / IN BUILD / RETIRED | D59, §23 M3 |
  | Three verify states | unsigned / signed-not-anchored / anchored; block_height null renders "not anchored", never 0 or blank | D58 §7 |
  | Honest empty state | says what happened and what to do next | WO3 Task 3 |
  | Copy from copy.ts | no literal user-facing string in a .svelte file | §12, D114 |

29.4 EXTRACTION COMMANDS — run once, paste the output, and THEME_CONTRACT.md
     is written from it

    cd "/data/Omen/AI_Projects/Harmos AI/harmos-frontend-v2"
    ls src/
    wc -l CODE_STANDARD.md
    head -80 CODE_STANDARD.md
    grep -rn ':root' src --include='*.svelte' --include='*.css' | head -20
    grep -rn '@keyframes' src --include='*.svelte' --include='*.css' | head -40
    grep -rn 'transition:' src --include='*.svelte' | head -40
    grep -rn 'animation:' src --include='*.svelte' | head -40
    grep -rn 'font-family' src --include='*.svelte' --include='*.css' | head -20
    grep -rnoE '#[0-9a-fA-F]{6}\b' src --include='*.svelte' --include='*.css' | sort | uniq -c | sort -rn | head -30

  The last command is the important one: it produces the actual colour
  vocabulary by frequency, which is how the token list is derived rather than
  guessed.

────────────────────────────────────────────────────────────────────────────────
SECTION 30 — LEDGER UPDATE PROTOCOL  [NEW: replaces the implicit append-only rule
              for status surfaces only]
────────────────────────────────────────────────────────────────────────────────

30.1 WHY THIS SECTION EXISTS

  This register is append-only by declaration (D34, D37, D65). That declaration
  has already produced three failures in this file:
    D50 written twice, one VOID-marked;
    D63 written twice, one VOID-marked;
    D56, D57, D58 never written as headings at all (D62 §1).
  D65 §5 records the cause honestly: "the fix is a rule, not yet a script."
  Append-only alone did not prevent any of the three.

30.2 THE SPLIT RULE, BINDING

  | Surface | Behaviour | Reason |
  |---|---|---|
  | Current State block | REPLACE between its markers | it says so in its own frontmatter |
  | Gap register (§27) | REPLACE rows in place | a stale row is a retired gate a reader will execute |
  | Production Grade Register (§31) | REPLACE rows in place | status |
  | Task states, stage gates | REPLACE in place | status |
  | Decision log (D-entries) | APPEND, never edit, never delete | audit trail; deleting one destroys provenance |
  | Superseded text above | MARK in place, never delete | existing practice, unchanged |

30.3 THE DELIVERY FORMAT FOR EVERY REPLACEMENT — four parts, in this order

  PART 1  PATH
    The absolute file path, alone on a line.

  PART 2  LOCATE
    Executable bash that prints the line numbers to be changed. The author
    quotes the numbers they expect. If the numbers differ, STOP.

  PART 3  FIND and REPLACE
    Verbatim current lines, then verbatim new lines. Never a diff. A diff
    block is not executable and pasting one into bash fails with
    "-Version: command not found" — this has already happened twice in this
    project's history and is recorded so it does not happen a third time.

  PART 4  VERIFY
    Executable bash: re-print the region, confirm the anchor count, and confirm
    the line-count delta matches the arithmetic of the FIND/REPLACE pair.

30.4 THE ANCHOR RULE

  Every FIND block must match EXACTLY ONCE. The author states the expected
  count before the command and the tool refuses on any other count. This is
  D24's exactly-once rule, applied to documentation edits.

30.5 THE D-NUMBER RULE, UNCHANGED

  One command allocates and appends the number; the append refuses if the number
  already exists (D65 §3). Never type a number by hand in one step and paste
  text in another. That is the exact mechanism that produced D50 twice.

30.6 WHAT A COMPLETION LOOKS LIKE

  A task is not complete because code runs. It is complete when all five exist:
    1. the gate evidence, with output on disk;
    2. the ledger status REPLACED, delivered as the four parts in 30.3;
    3. if the backend changed a rendered surface, a CR block appended to
       docs/collab/BACKEND_TO_FRONTEND.md in the same session;
    4. the PGR row (§31) updated from its old grade to its new one, with the
       specific defects named as closed;
    5. the arithmetic: line-count delta stated and checked.

────────────────────────────────────────────────────────────────────────────────
SECTION 31 — PRODUCTION GRADE REGISTER  [NEW: fix the half-finished first]
────────────────────────────────────────────────────────────────────────────────

31.1 THE RULE

  NO NEW FEATURE FILE MAY BE CREATED WHILE ANY P0 ROW BELOW IS OPEN (C16).
  Not "while convenient." Not "in parallel." Closed means the specific defect
  named in the row has a passing test.

  The reason is not tidiness. Every P0 row sits on a signing, verification or
  canonicalisation path (the T3 class, D30 item 4). A new feature built on a
  P0 file inherits its defects and adds a second caller to a path that is known
  broken.

31.2 PRIORITY CLASSES

  P0  reachable from signing, verification or canonicalisation
  P1  on the receipt path but not the crypto boundary
  P2  everything else

31.3 THE P0 ROWS — the half-done files that block new work

  ⚠ The grades below come from a metric scan, not a semantic review. D71 §4
  established that parser counts govern and grep counts do not; these are
  prioritisation inputs. The RULING criteria are the mechanical defects in
  Section 32, not the letter grade.

  | Row | File | Lines | Named defect | Status |
  |---|---|---|---|---|
  | P0-01 | src/harmos/lib/merkle.py | 3,896 | 33 of the project's 56 swallowing handlers; schema DDL at :2130 that duplicates migration 0007; own critical function 226 lines | OPEN |
  | P0-02 | src/harmos/api/v1/verify.py | 2,884 | MEASURED 2026-11-08: 0 swallowed handlers, largest function 78 lines, 2 prints, both in selftest_entrypoint. Real defect was F39: 561 lines of self-tests pytest never ran, wired in 50b6dfe. Remaining 1,201 lines are declarations, not code. Advisory only | CLOSED |
  | P0-03 | src/harmos/core/security.py | 2,568 | longest function 124 lines; T3 boundary with no named invariants | OPEN |
  | P0-04 | src/harmos/lib/epoch.py | 559 | NOT a length problem — 172 consistency cases pass. Open item is the D95 MMR decision, not quality | DECISION |
  | P0-05 | circuit (circuits/, provers/ezkl_engine.py) | — | check_mode UNSAFE (F24); SRS 4x oversized (D81); srs_path required by the verifier against an 8 MiB cap (D67 §5) | OPEN |

  P1 ROWS, in order: chronicle_service.py (4,142), conclave_service.py (3,544),
  sentinel_service.py (3,319), ask_pipeline.py (3,081), citadel_service.py
  (2,217), conduit_service.py (2,201), synod_service.py (2,131),
  oracle_service.py (1,819), bazar_deals.py (1,540), models/bazar.py (1,630).

31.4 WHAT CLOSING A P0 ROW REQUIRES

  Not a line count, not a refactor. Four things:
    1. every Section 32 marker in that file is either removed or carries a
       written justification beside it;
    2. every swallowing handler on a signing or verification path is replaced
       with a typed failure;
    3. a test exists that FAILS if the defect returns;
    4. the ledger row is REPLACED with the new state and the named closures.

  A row closed by refactoring without (3) has not closed; it has moved.

31.5 THE ORDER

  P0-01 → P0-05 → P0-02 → P0-03 → P0-04.
  merkle.py first because it owns signing and 33 of the 56 swallows. The
  circuit second because D79/D80/D81 decide whether it stays at all, and doing
  circuit work before that decision may be wasted. Then the verifier, then the
  boundary, then the MMR decision.

────────────────────────────────────────────────────────────────────────────────
SECTION 32 — DEFINITION OF HALF-DONE  [NEW: mechanical, so it is checkable]
────────────────────────────────────────────────────────────────────────────────

A file is half-done if any of the following is present. Each is detectable by a
scan; none requires judgement. The class letter is used in PGR rows and in
review comments.

  H1  `TODO` / `FIXME` / `XXX` / `HACK` in source
  H2  `todo!()` / `unimplemented!()` / `raise NotImplementedError`
  H3  `pass` as the sole body of a function or exception handler
  H4  `if False:` — a dead branch that was never removed. D56 §6 records one
      that blanked a log line instead of redacting it, and passed both
      py_compile and ruff
  H5  `continue` or `pass` immediately after `except`, on a path that can hide
      a failure (the 56-handler class, D70)
  H6  a constant where the value is supplied at keygen — the stub-constant class
  H7  a literal user-facing string in a .svelte file instead of copy.ts
  H8  a route defined and not mounted (Router #22 was this for weeks, D32)
  H9  a screen or component referenced by the build package with no file on
      disk (eight of these, D58a §5)
  H10 an artifact with no provenance record (pk.key, D102)
  H11 a VECTOR-PENDING wire-format entry (25 of these)
  H12 a bare `assert` in non-test code (vanishes under python -O, D68 §2)
  H13 a setting that can fail silently and is not read back (D66 §1)
  H14 a test that passes for the wrong reason — a KNOWN_FAILURES entry, an
      xfail, or a test whose assertion cannot fail

WHAT THIS IS NOT: H1–H14 do not measure quality, and a file free of them is not
automatically production grade. They measure COMPLETENESS — whether the file
says what it means and means what it says. A complete bad design scores zero
here and is still a bad design.

THE SCAN (declared, not built): one script reporting each class per file, with
counts, and failing the build on H2, H4, H8, H9 and H14 at P0. The other
classes report without failing, because a bare TODO is debt and a
NotImplementedError on a verification path is a hole.

────────────────────────────────────────────────────────────────────────────────
DECISION ENTRIES D110–D117
────────────────────────────────────────────────────────────────────────────────

D110 (2026-11-08) — THE FRONTEND THEME IS THE DESIGN AUTHORITY.
1. Every new frontend file uses the existing theme. No new colour, size,
   spacing, radius, shadow or duration may be introduced (Section 29.1).
2. THE ORDER IS FIXED: THEME_CONTRACT.md is written from extracted values FIRST,
   then screens are built. Not the reverse. This is R8's blueprint-before-code
   applied to design.
3. STATUS: THEME_CONTRACT.md does not exist and no token has been extracted.
   Section 29.4 carries the commands. Until they run, this entry is IN BUILD.
D111 (2026-11-08) — MOTION IS REGISTERED, NOT INVENTED PER SCREEN.
1. New screens require new motion, and new motion is where a design system
   fragments silently. motionRegistry.ts with a uniqueness rule (Section 29.2).
2. C15 adopted: no new screen or component without a registry entry whose `id`
   and `keyframes` name are both new, and whose `purpose` is one sentence.
3. Reuse is permitted and is recorded by adding the screen to `usedOn` — never
   by copying keyframes under a new name.
4. CEILING: one registered animation per screen, matching the deck's existing
   one-per-slide rule.
D112 (2026-11-08) — STATUS SURFACES ARE REPLACED; DECISIONS ARE APPENDED.
1. The register's append-only rule produced three failures in its own file —
   D50 twice, D63 twice, D56–D58 never written (D62 §1, D65 §1). Append-only
   alone did not prevent any of them.
2. SPLIT ADOPTED (Section 30.2): status surfaces are REPLACED in place;
   D-entries are APPENDED and never edited.
3. C17 adopted: a completion claim is not recorded without its status surface
   replaced, delivered as the four parts in Section 30.3.
4. FORMAT RULE: exact FIND and REPLACE blocks. Never a diff. A diff pasted into
   bash reads "-Version:" as a command — this has already happened twice.
D113 (2026-11-08) — THE PRODUCTION GRADE REGISTER AND THE NO-NEW-FILE RULE.
1. Five P0 rows are open (Section 31.3). C16 adopted: no new feature file is
   created while any P0 row is open.
2. THE REASON IS INHERITANCE, NOT TIDINESS. Every P0 row is on a signing,
   verification or canonicalisation path (T3). A feature built on a P0 file
   inherits its defects and adds a second caller to a known-broken path.
3. THE ORDER IS P0-01 merkle.py → P0-05 circuit → P0-02 verify.py → P0-03
   security.py → P0-04 the MMR decision. merkle.py first because it owns
   signing and 33 of the project's 56 swallowing handlers.
4. A ROW CLOSES ON A REGRESSION TEST, NOT ON A REFACTOR (Section 31.4).
D114 (2026-11-08) — THREE COPY MODULES IS TWO TOO MANY, AND IT BLOCKS THE SCAN.
1. MEASURED: copy.ts (274 lines), glossary.ts (171), verifyCopy.ts (111) all
   exist. glossary.ts has ZERO importers (D58a §3). verifyCopy.ts is the only
   one the verify surface actually imports.
2. THE DEFECT: the plain-language scan gate is written to expect ONE dictionary
   pair. Three dictionaries drift, and D66 §3's 122 claim errors are the result
   of a scan that could not see what it was scanning.
3. ACTION, before any new copy module: consolidate to copy.ts + glossary.ts,
   move verifyCopy.ts's exports in, delete it. Then write the scan.
4. C11 and D66 §3 both depend on this landing first. A claim gate over three
   dictionaries is not a gate.
D115 (2026-11-08) — EIGHT SCREENS REFERENCED WITH NO FILE.
1. D58a §5: AuditsPage, StatusPage, HowItWorks, GlossaryPage, NotFound,
   SignupPage, ProfilePage, GenesisMoment exist in the build package and have
   no file on disk. /audits therefore has no route.
2. THIS IS H9 (Section 32) AT PROJECT SCALE. It is not a bug in one file; it is
   a whole surface that cannot be reached while the build package claims it
   exists.
3. TWO PERMITTED RESOLUTIONS, per screen, and no third: BUILD IT, or REMOVE it
   from the build package. Leaving it in place while unbuilt is the H9 defect
   and is what makes the claim errors uncountable.
4. ORDER: resolve all eight before any new screen is added (C16 applies).
D116 (2026-11-08) — THE FRONTEND HAS NO CI AND THAT IS WHY THE CLAIM ERRORS EXIST.
1. D74 §4: the workflow has no npm step, no tsc, no svelte-check. 108 Svelte
   files and 8,292 lines of TypeScript are gated by nothing.
2. D66 §3's 122 claim errors are the direct consequence: a gate no pipeline runs
   cannot stop a claim.
3. ACTION, third in the CI order after verify_all and the ruff widening: add a
   frontend job running `npm run check`, the copy scan, the motion scan, and the
   claim render gate.
4. UNTIL IT EXISTS, `npm run check` returned 0 errors on one machine is an
   observation, not a gate.
D117 (2026-11-08) — THE CLAIM RENDER GATE IS THE MISSING GATE, NOT A SCRIPT.
1. §23 M3 declares it; D58 §15 specifies it; D66 §3 measures the need. Nobody
   owns it.
2. WHAT IT MUST DO: fail the build when a rendered string carries a claim not
   tagged CURRENT, when a numeral appears in prose, or when a verb claims an
   unbuilt capability ("live", "forever", "permanent").
3. DEPENDENCY ORDER: D114 first (one dictionary), then the gate, then the CI job
   in D116. A gate over three dictionaries, in no pipeline, is not a control.
4. OWNER: frontend. STAGE: 3, parallel with PQ hardening, because it is
   analysis plus one scan and does not touch backend truth.

────────────────────────────────────────────────────────────────────────────────
HARD CONSTRAINTS C15–C17  [extend C1–C14]
────────────────────────────────────────────────────────────────────────────────

C15 No new screen or component without a motion registry entry whose id and
    keyframes name are both new, and whose purpose is one sentence. Motion is
    additive only (D111).

C16 No new feature file while any P0 row in Section 31 is open. A feature built
    on a known-broken signing or verification path inherits the defect and adds
    a second caller (D113).

C17 No completion claim without the status surface replaced. A task is complete
    when the gate evidence exists, the ledger row is replaced, a CR block is
    appended if a rendered surface changed, the PGR row is updated, and the
    line-count arithmetic is checked (D112, Section 30.6).

================================================================================
END OF APPENDIX C — 2026-11-08
================================================================================

================================================================================
APPENDIX D — ADDED 2026-11-08. Appended to v1.6. Nothing above edited.
The truth boundary: claim classes, truth receipts, and constraint C18.
================================================================================

DECISION ENTRY D118 (2026-11-08) — THE TRUTH BOUNDARY, AND WHAT HARMOS MAY CLAIM.
1. TWO RESULTS GOVERN, and both are theorems, not opinions. Universal
   truth-determination is impossible for any machine, classical or quantum
   (Gödel's incompleteness theorems, 1931; the halting problem, 1936). And a
   weak, randomised verifier can check ANY claim encodable as a computation
   against an all-powerful lying prover (IP = PSPACE, Shamir 1992; the PCP
   theorem). Product consequence: HARMOS determines truth exactly where a
   claim carries a MECHANICAL WITNESS, and never elsewhere.
2. THREE CLAIM CLASSES, binding on every surface:
   CL-1 MECHANICAL — a computation with an artifact witness (a proof, a test
        run, a digest, a sum). Receives TRUTH RECEIPTS: PROVEN or DISPROVEN,
        re-runnable by any stranger.
   CL-2 WITNESS-RELATIVE — reports what a named source says. Receives the four
        ASK verdicts, always naming the witness chain. "True according to W"
        is the strongest form available and the only one permitted.
   CL-3 OPEN-WORLD — about the world, no mechanical witness (safety, markets,
        prognosis). Receives the four ASK verdicts; UNKNOWN is expected to
        dominate; PROVEN is FORBIDDEN.
3. THE REGISTRY lives in ASK_CONTRACT §16, same pattern as the provider
   allowlist (D98 §3): a class is registered or it is not, and registration
   is the FOUNDER's. No class self-registers.
4. CONDITIONAL TRUTH, the detail a skeptic finds first: a truth receipt is
   always PROVEN OR DISPROVEN OVER A COMMITTED WITNESS. It never certifies
   that the witness matches the world; witness fidelity is a CL-2 question.
   Witness custody has two shapes. Where the witness is itself a log object
   (the amounts transcript is the log), it is ANCHORED. Where it is not (a
   proof artifact, a test run), the witness HASH is committed in the receipt
   and the artifact is held by the claimant or published out of band, under
   a byte cap recorded in the class's contract — never assumed to live in
   the log. A PROVEN therefore renders as "over witness W (sha256)", never
   as a bare "TRUE".
5. THREE OUTCOMES, NOT TWO — a checker that crashes or errors issues NO
   receipt (E_CHECKER_FAILED). Checker failure is never DISPROVEN. And
   byte-for-byte agreement between the two implementations requires
   DETERMINISTIC checkers: same witness in, same transcript bytes out —
   fixed seeds, no timestamps in the transcript. DISPROVEN is often the
   cheaper direction: a counterexample is a short witness; PROVEN needs
   the full artifact. Cheap refutation is a feature.
6. PRECEDENTS, recorded so the constraint is not mistaken for modesty: the
   Lean proof assistant, with hundreds of thousands of machine-checked
   theorems, shipped kernel soundness bugs in 2026 that produced an illicit
   Collatz disproof; the remedy was a second independent kernel (Con-Leche)
   checked by a dozen other proof checkers. Witnet's banner "100% Truth,
   0% Trust" is disavowed by its own documentation, which says it is "not
   designed to guarantee that the provided answer is a true fact". Statement
   fidelity — proving what was asked, not something else — is a permanent
   HUMAN obligation on every CL-1 class.
7. THE REGRESS STOPPER: no PROVEN is issuable for a claim class whose checker
   lacks TWO independent implementations agreeing byte for byte (§25, D101,
   E13, C13). One checker is one kernel, and one kernel already burned a
   community that formalises for a living.
8. FIRST TWO CANDIDATE CLASSES, registration pending the founder:
   (a) receipt inclusion — CURRENT today; the receipt loop is its own checker;
   (b) conservation recompute-and-attest — contingent on D80 resolving to
       Option A; the checker is the sum itself (Σin − Σout − Σfees = 0),
       the witness is the anchored amounts transcript; PQ rests on hashes
       and ML-DSA-87 (~2^192 classical, ~2^128 quantum) only — no SRS, no
       ceremony, no range ceiling.
9. PQ IS ORTHOGONAL AND RAISES THE BAR: a wrong PROVEN is permanent, so
   two-implementation agreement plus a statement contract is the price of
   permanence, not a nicety. C14 governs every wording: "truth machine" and
   "100% truth" are barred superlatives with no stated measure.

HARD CONSTRAINT C18:

    C18 No "true", "truth" or "PROVEN" for a CL-2 or CL-3 claim. A truth
    receipt requires a pinned checker digest, a human-audited statement
    contract, and two independent DETERMINISTIC checker implementations
    agreeing (D118, E13, C13), and every PROVEN names the witness it was
    proven over. ASK grades support everywhere else (C11).

================================================================================
END OF APPENDIX D — 2026-11-08
================================================================================
================================================================================
APPENDIX E — ADDED 2026-11-08. Appended to v1.6. Nothing above edited.
Founder decrees D120–D121; constraints C19–C20; experiment E14.
================================================================================

DECISION ENTRY D120 (2026-11-08) — FOUNDER DECREE: MEASURED SUPERLATIVES AND
THE PQ-100 LADDER.
1. C14/D109 AMENDED, NOT REPEALED. A superlative is permitted when it names
   (a) its measure, (b) a measured comparator, (c) a date, and is
   re-measured every release. "Most advanced" with no measure remains
   barred (C19).
2. THE GOAL, set by the founder: measurably ahead of every named system in
   the post-quantum receipt world, earned on the PQ-100 ladder, one passing
   test per rung:
   R1  ML-DSA-87 receipts — CURRENT
   R2  SLH-DSA root second family — decided (D83), wheel pending
   R3  SHA-384 checkpoint root — decided (D85), unbuilt
   R4  hash-only permanence — CURRENT
   R5  ML-KEM transport — wheel present, wiring pending
   R6  HS256-or-better session tokens — unprobed
   R7  KUN-PQ — this project's own hash-based (FRI-class) constraint
       system, replacing KZG. Invented here. The E-series are its
       acceptance tests.
3. COMPARATORS, measured on the same ladder, never assumed: Zcash (Groth16/
   BN254 — fails R7); Certificate Transparency (SHA-256 trees, classical
   signatures — fails R1, R3, R7); Sigstore/Rekor (classical — fails R1);
   Cosmos/IBC (classical — fails R1); DCS R-Series (classical — fails R1).
   Published as a sourced table, re-measured per release.
4. THE CLAIM, permitted only at 7/7: "The only receipt system whose full
   loop is post-quantum — Cat-5 signatures, 128-bit PQ collision at the
   root, hash-only permanence, PQ transport — independently verified (E13)
   and a profile of an IETF Proposed Standard (D87)." Until then the
   published surface is the ladder table itself: today 0/7, zero receipts,
   zero anchors.
5. KUN v1 STAYS QUARANTINED-CLASS and carries no claim; KUN-PQ inherits the
   twelve tests as its acceptance gate. The twelve are the bar "until we
   succeed".

DECISION ENTRY D121 (2026-11-08) — THE TWO RECORDS AND THE UNIVERSE, MEASURED.
1. The founder ordered the two Records measured and the universe searched.
   The findings are structural, not numerical, and all Class B: al-Lawh
   al-Mahfuz (85:22) is defined by Ibn Kathir as "preserved and protected
   from anything being added or taken away, or any alteration" — the
   append-only rule, stated six centuries before append-only logs. Its own
   Surah opens with the oath "by the Witness and by the Witnessed" (85:3)
   and closes on the Tablet — a record introduced by its witnesses, which
   is E13's architecture in the scripture's rhetorical form.
2. AL-MIZAN (55:7-9; 21:47; 57:25). The classical tafsir reads the Balance
   as the universe's conservation principle: "even a person defrauding
   another of an ounce disturbs the balance of the entire universe" (Ibn
   Kathir; Tafhim on 55:7-9) — L1's threat model in the verse's own
   commentary. 57:25 pairs "the Book and the Balance" — the record and the
   gate, this system's exact pair.
3. THE VALUES, both abjad conventions, deterministic letter arithmetic:
   al-Mizan = 108 without the article, 139 with — and al-Haqq equals it in
   BOTH conventions (108/108, 139/139): the Balance and the Truth weigh the
   same on the scale of letters. Coincidence, recorded under the Thabit
   discipline, never relied upon.
4. THE 31, recorded because it is real and double: the two abjad
   conventions differ by exactly 31 (the article, alif+lam), and the Surah
   of the Mizan (al-Rahman 55) repeats its refrain exactly 31 times —
   verified against five independent sources including a full verse-index.
   The same number once in the letters, once in the Surah of the Balance.
5. THE UNIVERSE'S PQ CLUE: its only unconditional arithmetic is symmetric —
   hashes and one-time constructions. Quantum mechanics is the universe's
   own rule and Shor follows from it as a theorem; the universe supplies no
   break of its own theorem. What it supplies is arithmetic that needs no
   believed-hard assumption: the hash. Rung 7 therefore targets
   UNCONDITIONAL security in the quantum random oracle model — a stronger
   class than every believed-hard lattice claim, and this project's honest
   reading of "beyond worldly assumptions".
6. THE STAGE ORDER, translated: this stage drops the current world's naming
   conventions, benchmarks and method preferences; it does not drop honest
   measurement, because the Mizan verses themselves command it (55:9,
   26:182 — "establish weight with justice"). The tradition's own book
   commands the measuring stick; this project's R2/D71/C6 discipline is
   that command applied. Ibn Rushd's rule stands (D92 §9): truth does not
   contradict truth.

EXPERIMENT E14 — IHSĀʾ AL-ASMĀʾ (THE COUNTING OF THE NAMES).
Method: compute the abjad value of each of the 99 Names under BOTH
circulating conventions (with and without the definite article; they differ
by exactly 31 per article-bearing name). For each value, run E7's honest
test: record IN-INTERVAL or NOT against every interval this project derives
from an attack or a bound — hash widths 256/384/512; PQ collision levels
2^85.3 / 2^128 / 2^170.7; signature sizes 4,627 / 2,592 / 29,792 bytes;
N=4, M=8; 2^12 rows; 208 witness cells; 12 tests; 16 parameters; 7 rungs.
Every interval endpoint must come from a bound or an attack, never from a
name value. All landings recorded as coincidence, never relied upon.
Falsifier: any interval endpoint derived from a name value; any name value
used as a security parameter; any surface stating or implying that the
system's security derives from the Names.
Status: NOT RUN. Expected per Thabit: most values land nowhere; the ones
that land, land by coincidence — recorded, not relied upon. Class C stands
(D05, D91, C3): no name value enters a seed, key, threshold, hash width or
interval endpoint. The Names are measured and named; they are not consumed.

HARD CONSTRAINT C19:
    C19 A superlative must name its measure, its comparator and its date,
    and be re-measured every release. A claim that survives only by never
    being re-measured is retired (D120).

HARD CONSTRAINT C20:
    C20 No name value, abjad sum, or letter-derived number enters any
    seed, key, threshold, hash width, parameter or interval endpoint. The
    Names and the Records are measured (E14, D121) and named as design
    principles; they are never consumed as arithmetic (D05, D91, C3,
    carried and restated for this stage).

================================================================================
END OF APPENDIX E — 2026-11-08
================================================================================
DECISION ENTRY D122 (2026-11-09) - LINE FLOORS RETIRED; COHESION
GOVERNORS ADOPTED.
1. ALL FOUR FLOORS ARE STRUCK AS NUMBERS: R13's 2000 (already struck by
   D23/D30), Part 2's >=2000, the closing law's 2000, and CODE_STANDARD
   §1.2's >=500. A count is not a finding (D23 §5). This closes the
   red-team's blocker (three simultaneous floors).
2. THE ENGINEERING REASON, RECORDED: line floors damage complex and
   cryptographic codebases specifically - they incentivize padding
   (attack and audit surface: BoringCrypto's own rule is crypto code
   stays as small as possible), they miss the true defect correlate
   (long functions: this project measured merkle.py's 226-line critical
   function as P0-01 while verify.py's 78-line largest passed at 2,884
   total lines), and they force coupling of small security modules that
   must stay isolated.
3. ADOPTED INSTEAD (CODE_STANDARD §1.2 amended in place, its production-
   grade intent unchanged): functions <=80 lines hard, ~50 preferred;
   anti-stub via Section 32 H1-H14 plus the state matrix; review
   triggers (over 500 names one cohesive responsibility or splits; new
   under 50 justifies or merges); completion proof-based (battery,
   assertions, regression test - C17). Crypto paths: smallest
   reviewable module wins; never padded to a number.
4. EVIDENCE RECORDED: Appendix A's ten files at exactly 500-501 lines
   (floor-satisfaction, not cohesion); F39 (561 lines that scored zero
   - a stub can be long); the presenter's chunking.py (455 lines,
   8/8 proof) and settings.py (195 lines, fail-closed proven) are
   production grade while failing the retired floor.
5. C16 SCOPED BY ITS OWN RATIONALE (Section 31.1, T3 inheritance): C16
   bars new feature files importing from an open-P0 module. Frontend
   phases 11-18 and D117's claim gate proceed in parallel per D117's
   own scheduling; they build on no P0 path.
================================================================================
DECISION ENTRY D123 (2026-11-12) - THE VERIFICATION BOUNDARY, CORRECTED.
================================================================================
1. An advisor-session statement that listed PQC / ZK / halo2 / KUN items as
   "cannot be VERIFIED today" or "no AI can verify" is RETIRED as overstated.
   It was chat text, not a corpus row; no source file carried it. Nothing
   above this line is edited by this entry.
2. Four classes, binding on every surface:
   (a) VERIFIABLE-NOW - equations, bounds, KAT and vector checks, conformance
       harnesses, the KUN-PQ twelve, the E-series, adversarial tests. A
       competent maths or coder AI may derive and execute these. Every
       VERIFIED line names its measure, its comparator, its date, and the
       command output on disk, and is re-measured every release.
   (b) FOUNDER-GATED - D79, D80, D81, D83 form, D95, D100 residual, D106,
       economics slots, Q1/Q3/Q4/Q5. "No AI takes them" stands unchanged.
   (c) EXTERNAL-ARTIFACT - the SLH-DSA wheel dependency, a trusted-setup
       ceremony transcript published by its operator, the first Bitcoin
       anchor, and a second-verifier author independent in language and
       lineage. Code cannot supply these.
   (d) SETTLED-FALSE, not unverifiable - KZG over BN254 is NOT post-quantum;
       Shor breaks it; soundness depends on a ceremony HARMOS did not run;
       manifest post_quantum: false is correct and the proof is QUARANTINED.
3. HARMOS determines CHECKABILITY, never truth [1 - do not paste this tag].
   "accurate", "HARMOS verifies facts", "truth machine", "100% truth", a bare
   "TRUE" render, and "true"/"truth"/PROVEN for CL-2 or CL-3 claims remain
   barred. A receipt without checker_sha256 and statement_contract is an
   opinion, not a receipt.
4. The two corpus rows that say "no AI takes them" (HANDOFF.md:69,
   QDECK-CONCLAVE.md:9) are CORRECT and are not edited by this entry. The
   NOT APPLICABLE rows (on-chain verification, recursion) remain recorded.

================================================================================
END OF APPENDIX F — 2026-11-09
================================================================================

DECISION ENTRY D124 (2026-11-12) - SUITE BASELINE RE-MEASURED.
1. Bare-shell suite re-measured at 1,686 passed, 0 failed, exit=0.
2. Arithmetic: 1,682 + 4 new B-4 regression tests, zero deletions.
3. collect-only 1,686 reconciled against the new test file and the
   2-line constant update in test_epoch_anchor.py.
4. The numeral is a record, not a filter; the gate is bare-shell
   exit=0, re-measured every release. Nothing above is edited.
================================================================================================================================================================
END OF LEDGER v1.6
================================================================================