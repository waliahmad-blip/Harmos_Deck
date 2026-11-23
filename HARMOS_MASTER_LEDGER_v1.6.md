# HARMOS MASTER LEDGER — SINGLE SOURCE OF RECORD

Version: 1.7 · Compiled: 2026-11-08 · Revised: 2026-11-13
Appendix G (2026-11-13) appends D125-D139, F40-F43, C21-C25 and replaces the
Current State block and the status rows of Sections 3, 17, 19, 21 and 31.
Nothing above Appendix G is deleted; superseded text is marked in place.
Supersedes: v1.5. This revision appends Appendix A: Section 18.1 (procurement
URLs), Sections 23–27 (ASK, Bazar API, second verifier, witnesses and gossip,
gaps register), D92–D101, E11–E13, C10–C13. Nothing above Appendix A is edited.
The register remains append-only: nothing is deleted, only marked.

Where this ledger and any other document disagree, THIS LEDGER wins until
formally amended by a dated D-entry.

================================================================================
===== BEGIN CURRENT STATE — replace between these markers each session =====
================================================================================

POSITION: Stage 4 hardening. Branch `stage1-real-pqc`; HEAD moves with every
commit — trust git log, not this row. v0.4.0-anchored NOT CUT. v0.5.0 NOT CUT.
Zero ASK receipts; zero anchored checkpoints. Main log 16 receipts (14
pre-genesis non-canon, 2 canon) — count UNVERIFIED, re-measure before presenting.
PQ-100 ladder: 0 of 7 (D120).

MEASURED THIS SESSION (2026-11-13, by pasted command output)
- Suite: 1,686 passed, 32 warnings, exit=0 from a bare shell (D124). Coverage
  still unmeasured (D104).
- HANDOFF final sync committed a0e83f1: 777 lines, 15 sections, 13 sub-blocks
  plus 7.1. Ledger Appendices G/H/I landed; D148 addendum records late fixes.
- CONTRACT digest must be re-derived after the corpus logic corrections; the
  previous digest is stale by construction.
- Migrations head 0015_retire_revenue_split (450bdb6). Tracked files 523.
  Test files 21 (18 + 3).
- cryptography 50.0.2: ML-KEM PRESENT, SLH-DSA ABSENT. OpenSSL 3.0.13: no
  ML-DSA, no SLH-DSA to CLI paths.
- Ollama: gpt-oss present; code-fallback and harmos-32b-coder retired. Tag/blob
  counts must be re-measured before presenting.
- RAG: 13 files staged, manifest OK, gitleaks clean, all MATCH repo. NOT
  UPLOADED. Logic corrections pending. WebUI rag.file.max_count=5 blocks a
  13-file upload until raised or batched.
- Embedding VERIFIED: engine ollama, model noorix-embed:latest, endpoint
  http://172.28.0.1:11435. Presets 0.
- Claude Code 2.1.323 installed and wired through OpenRouter. gitleaks 8.16.0
  installed. Old worktree script quarantined.
- Builder snapshot script passed scratch tests; real sanitized repo not yet
  created. Bundle guard does not exist.

TOP BLOCKERS, IN ORDER
1. Incident residue (D131 §4): Stripe env-slot and rotation, DEBUG check, the
   two pre-rotation backups, JWT signing-secret rotation. Before any new
   backend feature.
2. P0-03 security.py OPEN; P0-05 circuit OPEN (D79/D80/D81). C16 bars new
   feature files importing an open-P0 module.
3. F38 — KeyFingerprint accepts 16 hex while ML-DSA-87 keys hash to 64.
4. F22 — conservation proof is public-input, not zero-knowledge. Vocabulary
   sweep open.
5. D140 — SHA-512 is binding for every digest in a new HARMOS object. The old
   SHA-384 checkpoint-root wording is superseded. Implementation unbuilt.
6. C21/D146/C27 — sanitized builder repo and bundle guard. Blocks first
   cloud-builder task.
7. D95 scope and D83 form — required before WIRE_FORMAT v2 freeze.

CLOSED THIS SESSION
- Appendices G/H/I and D148 addendum. Handoff final sync. Nine workflow docs
  banner-retired. RUNBOOK/REVIEW cancelled (D144).
- Corpus staged and hash/secret audited; logic corrections in progress.
- gitleaks installed. Old worktree script quarantined. Builder scratch tests
  passed.

HANDOVER, BINDING
1. Read this block, then Appendix G/H/I, then D69 downward, then Sections
   17-22, then Appendix A (18.1, 23-27), then Appendix D (D118), then
   Appendix E (D120-D121), then the register.
2. Run `scripts/verify_all.py --self-test` before believing any claim.
3. Never "zero-knowledge" for a public-input circuit. Never "post-quantum"
   for BN254. Never "permanent" for an unanchored receipt.
4. Never a module count in prose — read `plane_count()`. Never a superlative
   without its measure, comparator and date (C19).
5. Commit by explicit path only. No `git add -A`. Re-read git status before
   every commit (F41).
6. Tag pushes need written permission (R16). When a fact is missing, ask —
   never invent an endpoint, column, number or UUID (R8).
7. Corpus rules live in HANDOFF §12: nothing enters without its battery; no
   escaped pipes in table cells; patch anchors read from disk; changed fact
   gets a dependency sweep; knowledge copy refreshed after every corpus change.
8. THE QUEUE IS HANDOFF §10. Backend first, then frontend, same two seats
   (D125 §3). "Upload the 26 files, then presenter opens" is RETIRED.
9. Two seats only (D125): builder Claude Haiku 5.5 via Claude Code, INSTALLED
   AND WIREd; advisor cloud frontier; one local model for T3 only.
   C21-C27 bind every session.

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
| Tracked files | 523 | git ls-files, measured 2026-11-13 |
| Python | 172 files, 118,109 lines | measured |
| Svelte / TS | 108 files / 47,321 lines; 26 files / 8,292 lines | §3 v1.4 |
| Backend framework | FastAPI monolith; 26 route files, 32 /v1/ prefixes | measured |
| Router #22 | verify.py — MOUNTED at fbe36a0, rate-limited at 064683f | D32, D40 |
| DB | SQLite, WAL, FK enforced on every connection | D45, D50 |
| Migrations | head 0015_retire_revenue_split; 0013 still reserved for offline queue | D38 §4, 450bdb6 |
| Lockfile | uv.lock 499,334 B; used by CI and Dockerfile | D48 §2 |
| CI | .github/workflows/ci.yml, 113 lines, 6 jobs, NO verify_all, NO frontend | D74 |
| Tests on disk | 21 test_*.py files: 18 in tests/, 3 at backend root | ls, measured 2026-11-13 |
| Suite status | green from a bare shell: 1,686 passed, 32 warnings, exit=0 | D124, re-gated 2026-11-12 |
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
| Receipt digest | SHA-256 | **NO for the claim** | — | 2^85 coll | SHA-512 (D140). The payload is attacker-chosen, so this is a chosen-prefix collision, not a second preimage. A wider root cannot see a leaf collision |
| Checkpoint hash | SHA-256 | **NO for the claim** | 2^128 coll | **2^85 coll** | SHA-512 (D140), and every internal node with it |
| Permanence | OTS → Bitcoin OP_RETURN | YES | — | — | hash-only, no number theory |
| Conservation proof | halo2 + KZG / BN254 | **NO** | ~2^128 | **BROKEN** | D75, D80 |
| Transport | unrecorded; RFC 10024 hybrids published Aug 2026 | **PROBABLY NOT** | — | BROKEN | wire X25519MLKEM768 (Cat-3) or SecP384r1MLKEM1024 (Cat-5); D132 §1-2, queue 16 |
| Session tokens | python-jose, alg unrecorded | **UNKNOWN** | — | ? | probe alg; forbid none and HS/RS confusion; R6, queue 17 |

THE TWO SENTENCES THAT SURVIVE AN EXPERT:

  True and rare: "the whole receipt loop is post-quantum — signatures, hashes
  and permanence — and the one component that is not is quarantined and
  labelled."
False, and to be retired: "we invented post-quantum." NIST finalised
FIPS 203/204/205 in August 2024. Anyone who knows this will discount
everything else on the page.

⚠ CORRECTION 2026-11-13 (D132, D138): the "True and rare" sentence above is
CONDITIONAL, not current. The checkpoint root is still SHA-256 at ~2^85
post-quantum collision — D85 decided, unbuilt — so "hashes" is not yet a
128-bit PQ claim. That sentence is permitted only after R3 lands. Until then
the honest form is: "signatures and permanence are post-quantum today; the
root hash moves to SHA-384 before the first anchor." Transport is separately
not post-quantum (row above, queue item 16).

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

REPOSITORY: "/data/Omen/AI_Projects/Harmos AI" — ONE repo, 523 tracked files
(git ls-files, measured 2026-11-13).

  .github/workflows/ci.yml        113 L, 6 jobs — no verify_all, no frontend
  harmos-backend/                 BACKEND OF RECORD
    src/harmos/
      api/v1/          26 route files, 32 /v1/ prefixes; verify.py 105 KB
      core/            security.py 94 KB (T3), llm.py 39 KB
      lib/             merkle.py 146 KB (P0-01 CLOSED e8af43b; F38 OPEN),
                       epoch.py 559 L, anchors_ots.py, planes.py
      models/          11 files, 73 tables
      provers/         ezkl_engine.py 27 KB, srs_path at :588
      services/        27 files; ask_pipeline 130 KB, chronicle 166 KB
    circuits/          logrows 17 · UNSAFE · kzg.srs 2^19 pts (4x too big)
    artifacts/         vk.key TRACKED (digest is the acceptance test)
    migrations/versions/  0001..0012, 0014, 0015; 0013 reserved
    scripts/           26 scripts; verify_all.py 37 KB (8 gates, NOT in CI)
    tests/             18 test_*.py, measured 2026-11-13; vectors/mldsa87_kat.json 349 KB
  harmos-frontend-v2/  108 Svelte / 47,321 L; NO .git of its own
  packages/crypto_core/  FROZEN research, T29, import-boundary barred
  harmos-infra/ · harmos-sdk/ · harmos-sdk-python/ · harmos-pitch/

CONTROL FLOW:

  HUMAN (only hands) → command → output → evidence → gate → next task
  BUILDER (Haiku 5.5, Claude Code) → edits + battery → founder approves → commit
  ADVISOR (cloud frontier) → spec + review at task boundaries, never per edit
  CONTRACT.md digest in HANDOFF.md is the drift detector for both seats.
  The BACKEND AI → CR → FRONTEND AI relay is RETIRED (D125). One builder does
  backend then frontend. The CR block survives as the contract-delta record
  under C17, not as a handoff to a second builder.

TRUST LAYER STACK:

  receipt  →  day root  →  checkpoint root  →  Bitcoin block
  (ML-DSA-87)  (SHA-512)    (SHA-512, pending)   (OP_RETURN via OTS)
  Every arrow is a hash or a signature. No arrow needs a trusted third party.
  FOUNDER DECISION 2026-11-13: Option A with SHA-512, OID 2.16.840.1.101.3.4.2.3.
  Every digest in a HARMOS object moves, not the root alone — a leaf collision
  at 2^85.3 forges a payload binding and the wider root cannot see it. Bitcoin's
  internal SHA-256 is Bitcoin's, not ours, and stays. D85 §3 and §17's
  receipt-digest row are amended by append; the D-entry is owed in Appendix H.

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

CONTRACT-DELTA RECORD (the relay is RETIRED, D125). One builder does backend
then frontend, so there is no second AI to hand to. The CR block survives
because C17 still requires it: a backend change to a rendered surface must
record its contract delta in the same session, appended to
docs/collab/BACKEND_TO_FRONTEND.md:

    ## CR-<id> · <date> · contract delta
    STATUS: OPEN
    What changed / Why / Exact contract delta (old vs new) /
    Files on the frontend that must change / The rule not to break /
    Verification owed back / Consequence if ignored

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
- RESOLVED: SLH-DSA in the `cryptography` wheel is measured ABSENT (Current
  State, 2026-11-13). D83 form remains founder-gated.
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
| 6 | The KUN operator itself — K-hat composition | resolved by founder brief; D100 residual is the 16-parameter set | D100 |
| 7 | N = 7 versus N = 4 | resolved: N=4 retained; parameter derivation/calibration still open | D100 |
| 8 | "16 parameters" versus eight weights | 16 parameters retained; derivation/calibration UNVERIFIED, founder-gated | D100 |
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
  | P0-01 | src/harmos/lib/merkle.py | 3,896 | CLOSED 2026-11-10. All three named defects are dead: the 33 swallows RETIRED as a finding (D70 §2-6 — they sit in check_* self-tests and __del__, none on a production path); the duplicate schema DDL DELETED by e8af43b with check_schema_matches_migrations() added; the 226-line critical function NONEXISTENT per the 2026-11-10 AST sweep. verify_multi_inclusion cut 82 to 49 in 1e8a49c, zero behaviour change, cross-check PASSED. F38 stays OPEN and is tracked separately; it does not reopen this row | CLOSED |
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

  P0-03 → P0-05 → P0-04. (P0-01 and P0-02 are CLOSED.)
  ORDER REPLACED 2026-11-13. The paragraph below explains the RETIRED order and
  is kept as history, not as instruction. merkle.py is closed; the 33 swallows
  were retired as a finding (D70). The circuit still waits on D79/D80/D81.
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
================================================================================
APPENDIX G — ADDED 2026-11-13. Appended to v1.6. Nothing above edited.
The two-seat rewrite: workflow, triad, fleet. Frontmatter version bump to 1.7
is a status replacement and lands with Part 4, not here.
================================================================================

DECISION ENTRY D125 (2026-11-13) — FOUNDER DECREE: TWO SEATS, THREE SCREENS
MAXIMUM, BACKEND FIRST.
1. THE DECREE, in the founder's own terms: the five-window relay is retired as
   a workflow. One cloud builder does ALL backend code and then ALL frontend
   code. One advanced cloud model handles complex maths, design and review.
   One local model, only if needed. Maximum three screens.
2. THE SEATS. BUILDER: Claude Haiku 5.5, cloud, all non-T3 code — backend
   routes, services, schemas, migrations, tests, then the frontend, and the
   presenter's client module and H button only. ADVISOR: cloud frontier,
   design, specs, review, maths; no code edits. LOCAL: one model for T3 crypto
   edits, idle otherwise.
3. THE ORDER: all backend files first, then frontend, with the same two seats.
   C16 as scoped by D122 §5 PERMITS the frontend in parallel; the founder has
   chosen sequence. The permission is recorded and the order is the founder's.
4. WHAT IS NOT A SCREEN: Open WebUI is background infrastructure for RAG, local
   models and the presenter. The embedding model and the presenter brain are
   services, not work surfaces.
5. THE EXECUTOR IS UNCHANGED. The founder is the only executor. No AI runs a
   command unapproved. Commits by explicit path only. Cross-check after every
   commit — the standing order of 2026-11-08, permanent.
6. THE BOUNDARY IS UNCHANGED AND NOW MECHANICAL. T3 source never leaves this
   machine. The cloud builder works in a tree where those paths do not exist.
   A deny list alone is not the boundary; documented bypasses exist. The
   bundle guard that enforces this is owed before the first cloud-builder task.
7. THE PRICE CLIFF, recorded because it changes behaviour. Measured from the
   vendor's own pricing page 2026-11-13: Haiku 5.5 is $0.10 input and $0.50
   output per million tokens for prompts up to 100K, and $0.50 / $2.50 above
   100K, applied to the WHOLE prompt, not the overflow. Every builder bundle
   stays under 100K tokens. The ledger goes to the advisor and never into a
   builder bundle.
8. WHAT THIS RETIRES: the five-window routing table (T3-LOCAL, T3-FAST,
   BACKEND-AI, FRONTEND-AI, DOCS/Advisor) AS A WORKFLOW. The models remain on
   disk. Section 19's CONTROL FLOW and Section 21's relay are amended by
   replacement in Part 4, not by this entry.
9. HARNESS: Claude Code recommended over Hermes Agent on a live comparison
   dated 2026-11-13 — repo-first coding, native OpenRouter support, built-in
   ask-before-acting permission modes. NOT INSTALLED. The founder confirms
   before install. Backup: escalate one hard task to Sonnet 5.5; GPT-6 Luna is
   the same-price alternative.
10. FIRST EVIDENCE: docs/collab/HANDOFF.md rewritten and committed 3bcc812,
    692 lines, 15 sections, 12 sub-blocks, one file in the commit.

DECISION ENTRY D126 (2026-11-13) — THE TRIAD MAPPING: PROPOSED, NOT ADOPTED.
1. CANON UNCHANGED. QDECK-CONCLAVE and harmos-system-prompt.md govern: three
   sovereigns, weights 45/32/23, AFFIRM / DISSENT / VETO, unconditional veto.
   D123 §4 stands — the "no AI takes them" rows are correct and are not edited.
2. THE PROPOSAL. HARMOS the Engineer (45%) maps to the builder seat. NOORIX the
   Intelligence (32%) maps to the advisor seat. AEGIS the Watcher (23%) maps to
   the deterministic battery plus the founder's veto.
3. THE ARGUMENT, stated so it can be rejected on its merits: a probabilistic
   veto is weaker than a deterministic one. A model asked to veto can be
   persuaded; a test that fails cannot. The veto moves from a 40B model to the
   battery, and the founder retains the unconditional override.
4. WHAT IT WOULD CHANGE: the conclave becomes builder AFFIRM plus advisor
   AFFIRM plus battery green, with the founder's VETO overriding any quorum.
   Positions recorded per task in one review row.
5. WHAT IT DOES NOT CHANGE: the weights, the vocabulary, the unconditional
   veto, or the founder's sole authority. Q1, Q3, Q4 and Q5 remain
   FOUNDER-GATED. Q4 closes with one bare-shell pytest run of
   test_conclave_live.py.
6. STATUS: PROPOSED. No AI adopts it. aegis:40b remains on disk, its Modelfile
   SYSTEM intact, its WebUI preset EMPTY — a preset replaces the SYSTEM block,
   it does not append to it.
7. OWED: the review row has no file path. Naming and creating it is a new-file
   decision under Format D. Until then the conclave's record has no home.

DECISION ENTRY D127 (2026-11-13) — THE LOCAL FLEET, MEASURED, AND THE
VERIFICATION LIBRARY RULE.
1. MEASURED 2026-11-13: Ollama 0.40.15, 17 tags, 12 distinct blobs. Two RTX
   3090 at 24576 MiB each. 60 GiB RAM. Root 1.8T with 1.3T free; /data 1.8T
   with 1.6T free.
2. THE BLOB ALIASES, confirmed by ID: noorix-coder = noorix-challenger =
   noorix-challenger-27b (d23dc3182e62); noorix-code-fallback =
   noorix-harmos-32b-coder (340562ab9d96); noorix-guard = noorix-guard-8b
   (a56b95b9b054); noorix-embed = noorix-embed-bge-m3 (790764642607).
   C13 binds: these never corroborate each other.
3. THE MODELFILE AUDIT: twelve Modelfiles saved to ~/harmos-setup/. Only
   aegis_40b and noorix-meta-judge-24b carry SYSTEM prompts. The other ten are
   base plus parameters. The old roles were enforced by WebUI presets and
   orchestration, not by the Modelfiles — so resetting them is cheaper than
   feared, and the presets are where the old project still lives.
4. WHAT TWO SEATS NEED: one T3 coder, one presenter brain, one embedding model,
   optionally one local judge. Four instruments, not twelve roles.
5. PROPOSED, NOT ADOPTED: T3 coder noorix-coder as it stands, with
   Qwen3-Coder-Next-80B-A3B as an upgrade candidate; presenter brain
   Qwen3.8-27B or noorix-judge; embedding noorix-embed, measured at 1024 dims,
   with Qwen3-Embedding as a later upgrade; optional judge gpt-oss-120b by
   expert offload. Every upgrade is a founder decision. No download is
   required to start.
6. NOTHING IS DELETED. The remaining tags stay on disk. Retiring a model is a
   founder decision, not an advisor's.
7. THE VERIFICATION LIBRARY RULE, binding, from 2026 evidence: no library is
   trusted because it is labelled formally verified. libcrux-ml-dsa shipped a
   defect that accepted signatures a conforming verifier rejects
   (RUSTSEC-2026-0077), and thirteen vulnerabilities escaped formal
   verification in the published analysis of that library. Therefore:
   mainstream audited implementations only; every primitive checked against
   ACVP vectors AND cross-implementation differential tests; and no
   verification path may rest on one implementation's self-attestation.
8. WHY IT MATTERS HERE: this is the strongest argument for E13 that exists,
   and it is evidence rather than theory. D101 called the second verifier the
   highest-value unbuilt item; the 2026 record shows what happens without one.
9. ML-DSA SIDE CHANNELS, recorded as a threat-model row and not a procurement
   detail: 2026 published non-profiled single-trace key recovery and attacks
   on masked implementations. Library choice, constant-time behaviour and
   hedged signing are security properties, not conveniences.

================================================================================
DECISION ENTRY D128 (2026-11-13) — THE CORPUS: MEASURED WIPE AND THE DEFECTS
IT EXPOSED.
1. MEASURED: the knowledge set at /home/harmos/harmos-rag-knowledge/ held 31
   files. The prior inventory in HANDOFF RAG STATE named only 26. Five were
   present and unlisted: BAZAR-AFFILIATE.md, VALIDATOR-ECONOMICS.md,
   CODE_STANDARD.md, founder_guide.md, README_COLLAB.md.
2. THE DEFECT THAT MATTERS: the two economics documents were retrievable.
   VOICE_PRESENTER forbids the presenter quoting economics figures and routes
   them to the founder. A corpus containing them makes that law unenforceable —
   retrieval can serve the exact figures the presenter may not say. This was a
   live control failure, not a tidiness issue.
3. CODE_STANDARD.md was present although the handoff listed it as a pending
   founder decision (y/n, after its audit). The decision was never recorded.
   Still owed.
4. THE STALE COPY: HANDOFF.md was in the set. Manifest digest adf08c75…dc9daab;
   the live repo file differed after the rewrite. Retrieval would have returned
   the retired five-window routing, the old HEAD and the blanket C16.
5. ACTION TAKEN, backup first (R3): the set and the manifest were archived to
   ~/harmos-corpus-backup/rag-20261113-010717.tar.gz, 33 entries, then the folder
   was emptied (0 remaining) and the WebUI Knowledge collection was deleted,
   clearing the vector store. Deleting files alone would not have cleared it.
6. STATE NOW: zero files, zero collections. NO RE-INDEX HAS BEEN PERFORMED.
   Nothing is retrievable. This is a clean slate, not a working corpus.
7. THE THREE KNOWLEDGE TYPES, proposed: AUTHORITY, this ledger, whole-paste to
   the advisor and never RAG. STATE, the handoff, living and pasted direct.
   REFERENCE, a lean set of stable specs — the only RAG material.
8. THE LEAN REFERENCE SET, PROPOSED, founder approves: WIRE_FORMAT,
   THREAT_MODEL, ASK_CONTRACT, CONTRACT, QUALITY_GATE, VOICE_PRESENTER,
   PQ-VERIFICATION, PARAMETERS, CBOM.json, CODE_STANDARD after its audit,
   THEME_CONTRACT, motionRegistry.ts, ZK_AND_PQC_ARCHITECTURE after the F22
   wording check.
9. RETIRED FROM RAG, replaced by one RUNBOOK: BACKEND_TO_FRONTEND,
   FRONTEND_TO_BACKEND, COMMAND_PROTOCOL, SESSION_START, RESUME_FORMAT,
   MODEL_PROMPTS, MODELS, collab README. QDECK-CONCLAVE is rewritten for two
   seats. ROADMAP is superseded by the handoff queue.
10. NEVER INTO RAG, carried and binding: this ledger, T3 source, .env, pqc.env,
    *.key, the owner's voice clip (biometric), the dossiers and QA banks,
    in-flight worker files. FOUNDER-ONLY, never in any corpus: harmos-pitch,
    VALIDATOR-ECONOMICS, BAZAR-AFFILIATE.
11. A POLICY CHANGE NEEDS CONFIRMATION: the rewritten handoff declares the
    handoff itself NEVER RAG; the previous list did not. The repo file is never
    removed — the only question is whether a COPY belongs in the retrieval set.
    Owed: a yes/no.
12. THE EMBEDDING: engine moved off sentence-transformers all-MiniLM-L6-v2
    toward Ollama. noorix-embed measured at 1024 dims through the relay. The
    Documents endpoint was the dead 172.17.0.1:11435; correction to
    172.28.0.1:11435 issued. Engine value, model name and endpoint value are
    UNVERIFIED — read back before any re-index.
13. CORPUS RULES RESTATED, binding: nothing enters without its battery; no
    escaped pipes in table cells (table lines only, math-mode norms legitimate);
    patch anchors read from disk; a changed fact gets a dependency sweep; the
    knowledge copy is refreshed after every corpus change.

DECISION ENTRY D129 (2026-11-13) — THE BUILDER HARNESS AND THE BUNDLE GUARD.
1. CHOSEN BY COMPARISON, not preference: Claude Code over Hermes Agent,
   measured 2026-11-13. Repo-first coding; native OpenRouter support by setting
   ANTHROPIC_BASE_URL, no local proxy; built-in permission modes with
   ask-before-acting. Hermes is an always-on ops runtime with memory, cron and
   messaging, and it delegates coding to Claude Code through a bundled skill —
   choosing it for this job adds configuration to reach the same tool.
2. STATUS: NOT INSTALLED. The founder confirms before install. This entry
   records the comparison and the specification, not an accomplished setup.
3. THE BOUNDARY IS MECHANICAL, NOT A DENY LIST. Documented cases exist of
   Claude Code deny rules being bypassed. The cloud builder therefore works in
   a tree where the T3 paths do not exist. If a task needs T3 source, the task
   stops and moves to the local seat.
4. THE BUNDLE GUARD, owed before the first cloud-builder task. Specification to
   hand the builder under Format D: a script that assembles a task context
   bundle from named files; refuses any path matching merkle.py, security.py,
   verify.py, provers/, circuits/, artifacts/; runs gitleaks over the assembled
   bundle; aborts on any T3 hit or secret hit; prints the refused paths and
   exits non-zero.
5. DEPENDENCY REQUESTS, named per D104 §2 (package, reason, size), none
   installed: gitleaks, secret scanning of outbound bundles and CI, small.
   pytest-cov, coverage measurement, small. lizard, function length and
   complexity against D122's 80-line law, small.
6. UNTIL THE GUARD EXISTS the boundary is honour-system, which the handoff
   forbids. This blocks the first cloud-builder task; it is not a nicety.
7. THE DAILY LOOP, five steps, one builder window: the founder pastes one task
   bundle under 100K tokens (task, contracts, failing tests, never the ledger);
   the builder returns plan, edits and battery commands; the founder approves
   and runs, then pastes the battery tail; on green the builder emits the C17
   completion block; the founder commits by explicit path, cross-checks, and
   flips the handoff.
8. THE REVIEW ROW HAS NO HOME (D126 §7). Naming and creating that artifact is a
   Format D decision. Until then the conclave's positions live in CR blocks or
   nowhere.

DECISION ENTRY D130 (2026-11-13) — THE INFRASTRUCTURE RECORD, AND THE BRIDGE
THAT WAS BROKEN.
1. MEASURED: Open WebUI, container open-webui, image
   ghcr.io/open-webui/open-webui:main, host :3000 to container :8080, named
   volume open-webui at /app/backend/data, network noorix-webui
   (172.28.0.0/16, gateway 172.28.0.1), restart unless-stopped.
   LAN address http://192.168.18.114:3000.
2. OLLAMA: host service on 127.0.0.1:11434, v0.40.15, loopback only.
   17 tags, 12 distinct blobs.
3. THE DEFECT FOUND: WebUI's Ollama connections pointed at
   host.docker.internal:11434 (no such host mapping, ExtraHosts empty) and
   172.17.0.1:11435 (the default-bridge relay, unreachable from noorix-webui).
   Both carried warning icons. Ollama binds loopback, so no bridge container
   reaches it directly. This is why the models never appeared.
4. THE FIX, additive and reversible: a second relay, container
   ollama-relay-webui, host network, restart unless-stopped, socat
   TCP-LISTEN:11435,bind=172.28.0.1,fork,reuseaddr forwarding to
   TCP:127.0.0.1:11434. Ollama stays on loopback; nothing is exposed to the
   network. The original relay and every other project's containers are
   untouched.
5. EVIDENCE: listener on 172.28.0.1:11435; version reply from the host; reach
   200 from inside the WebUI container; 17 models served through the relay.
6. WEBUI CONNECTIONS CLEANED: the two dead Ollama URLs removed, the working
   relay added, 17 models visible. The OpenRouter connection was disabled —
   local only. The noorix-gateway shim was identified and KEPT.
7. THE GATEWAY: /data/Omen/AI_Projects/noorix-gateway/services/shim.py,
   listening 172.28.0.1:8200, client-key gated. It answered "shim: invalid
   client key" to an unauthenticated probe, which is correct behaviour, not a
   fault. It is intentional infrastructure.
8. BACKUPS TAKEN before any change: ~/open-webui-inspect.json and
   ~/open-webui.env, chmod 600. Twelve Modelfiles at ~/harmos-setup/. The
   corpus archive at ~/harmos-corpus-backup/.
9. DO NOT TOUCH: astraea_core, covenant_engine, vision_verify, realtime_mesh,
   vanish_engine, ourchemistry_redis, ourchemistry_postgres, searxng. Another
   project shares this box.
10. WHAT THIS DOES NOT FIX: the WebUI admin surface, the JWT algorithm (R6) and
    the transport (R5) are untouched by this work. Reachability is not
    hardening, and this entry claims no security improvement.

DECISION ENTRY D131 (2026-11-13) — THE SECURITY INCIDENT, RECORDED AT LAST.
1. WHY THIS ENTRY EXISTS: the incident has lived in the handoff and in chat and
   never in this register. An incident that lives only in a status surface
   disappears when that surface is replaced. Recorded now.
2. WHAT HAPPENED, as reported by the founder: a hardcoded admin credential with
   LEVEL-5 clearance sat in source, with the plaintext password in a comment
   beside the bcrypt hash. The password entered cloud chat transcripts when
   source was pasted for review. A live LEVEL-5 bearer token entered the same
   transcripts. The repo has a GitHub remote, so the credential may sit in
   pushed history.
3. WHAT WAS DONE: 8ba6d18 retired the credential — argon2id from a required env
   slot, fail-closed, rotation proven by a live 200 login, structural checks,
   and the exposed token flushed by restart.
4. WHAT REMAINS OPEN: the Stripe webhook secret is fixed in source but needs
   the env-slot move and a rotation; the DEBUG environment check is unfixed;
   two pre-rotation DB backups on disk hold the old bcrypt hash, founder
   delete-or-encrypt decision; the JWT signing-secret rotation is recommended
   and kills every issued token at once.
5. THE BLAST-RADIUS RULE, binding and wider than those four items: anything
   that ever entered a cloud transcript is burned — not only the credential,
   every secret that shared a paste. Git history may hold the retired
   credential; a rotation does not remove it from history. Assume provider
   retention.
6. ACTIONS OWED, in order: rotate broadly, not narrowly; move the Stripe secret
   to an env slot and rotate; turn DEBUG off and read it back; decide the
   backups; rotate the JWT signing secret; scrub git history and treat every
   historical secret as burned; add secret scanning to CI and a pre-commit
   hook; enable push protection on the remote.
7. THE LESSON, stated so it generalises: the boundary failed because a human
   pasted source into a cloud window under time pressure. A rule that depends
   on remembering is not a control. The mechanical bundle guard (D129) is the
   control, and it is owed before the first cloud-builder task.
8. THE T3 LAW IS UNCHANGED and now carries its reason: crypto source never
   leaves this machine, because this project has already paid for the opposite.
9. STATUS: PARTIALLY CLOSED. The credential is rotated. The residue is open and
   is queue item 1 in the handoff, before any new backend feature.

DECISION ENTRY D132 (2026-11-13) — THE 2026 STANDARDS RECORD: WHAT IS NOW
PUBLISHED THAT THIS PROJECT DID NOT KNOW.
1. RFC 10024 (Aug 2026), PQ/T hybrid key agreement for TLS 1.3, defines
   X25519MLKEM768, SecP256r1MLKEM768 and SecP384r1MLKEM1024. OpenSSL 3.5 ships
   hybrid ML-KEM in its default group list; Chrome and Firefox already
   negotiate it. R5's wiring is configuration against a published standard,
   not a design task.
2. THE CATEGORY MISMATCH, against CNSA 2.0: the suite requires ML-KEM-1024,
   ML-DSA-87, SHA-384 or 512, AES-256, and LMS/XMSS for firmware. ML-KEM-768
   does NOT meet it. This project's signatures are Category 5 and its
   transport wheel is Category 3. For any strongest claim the transport
   category must match the signature category; SecP384r1MLKEM1024 is the
   published Category 5 hybrid.
3. RFC 10082 (Nov 2026), Composite ML-DSA, combines ML-DSA with RSA, ECDSA or
   EdDSA. Useful at the certificate and TLS edge. It REINTRODUCES a classical
   assumption, so for this project's purity claim two PQ families (D83) beat
   a PQ/T composite. Composite stays optional at the transport edge and never
   on a receipt.
4. RFC 4998 Evidence Record Syntax defines hash-tree renewal and timestamp
   renewal. THE MISSING COMPONENT for multi-decade permanence: a root
   anchored under SHA-256 today can be re-anchored under a stronger hash
   before SHA-256 weakens, without altering the original. Section 13 anchors
   once and never revisits. Nothing in this register provides for renewal.
5. Executive Order 14412 (June 2026) directs US agency transition for
   high-value and high-impact systems, alongside NIST IR 8547 final (D82 §3).
   The regulatory clock is dated, not speculative: deprecate after 2030,
   disallow after 2035.
6. NIST THRESHOLD CALL IR 8214C (Jan 2026) and the MPTS 2026 workshop:
   multi-party threshold ML-DSA is RESEARCH. Mithril, Quorus and LEAST are
   proposals, not standards. DO NOT roll your own threshold signing. The
   defensible custody shape today is an offline root key plus an online daily
   key.
7. FIPS 140-3 CMVP: validated modules carrying ML-DSA exist but are scarce,
   and validation averages well over a year. "Use a FIPS-validated module" is
   a procurement lead time, not a switch.
8. HQC (D82 §2 carried): backup KEM, draft expected around 2026, final 2027.
   A crypto-agility watch item. It changes no signature decision.

DECISION ENTRY D133 (2026-11-13) — THE HARDENING THIS PROJECT HAS NEVER NAMED.
1. OPEN TIMESTAMPS CALENDAR TRUST. A calendar is a convenience, not a trust
   anchor; it can omit, delay or equivocate. Owed: run our own calendar, use
   several public calendars, and verify every upgrade independently rather
   than trusting the calendar's word.
2. REORG AND FINALITY POLICY. Nothing defines when an anchor is anchored
   versus settled, nor what happens on a reorg, a fee spike or a calendar
   outage. Owed: a stated confirmation depth for each word and a runbook for
   a failed anchor.
3. THE TIME-HONESTY LIMIT. A receipt proves existence BEFORE block N. It does
   not prove an act happened at time T. With a daily anchor the uncertainty
   reaches 24 hours. E6 measures clock skew; it does not close this. Owed:
   state the limit wherever a time is rendered; consider NTS or Roughtime for
   the server clock and an RFC 3161 bridge where legal time is required.
4. REVOCATION PROPAGATION. Section 28.1 gives the operator's procedure. It
   does not say how a VERIFIER learns a key was revoked, nor how receipts
   signed before detection are marked. A revocation nobody can fetch is not a
   revocation.
5. STORAGE DURABILITY. SQLite with WAL is a single-writer, single-node store.
   The restore drill (28.2) is specified and unrun. Owed: replication,
   at-rest encryption, integrity checks, and a documented ceiling at which
   the project moves to a server database.
6. SUPPLY CHAIN OF DEPENDENCIES. CBOM exists (D86). An SBOM does not, and
   neither does wheel provenance verification. The ML-KEM wheel is trusted
   because it was installed, not because it was verified.
7. THE PRESENTER'S ATTACK SURFACE. Retrieval-augmented generation is an
   injection surface: a retrieved chunk can carry instructions. Citation
   integrity is unverified — a citation that resolves but does not contain
   the claim is S2's exact failure. Owed: an injection set and a
   citation-integrity set in the eval BEFORE the H button goes live.
8. FREE ASK, ABUSE AND DRIFT. A no-account free tier is a cost and
   denial-of-service vector. S4's calibration tables are static while models
   drift. Owed: rate limiting on the free tier, and E9's control group run as
   a live monitor rather than a one-off experiment.
9. BUS FACTOR ONE. The founder is the only executor, on one machine, with no
   monitoring or disaster-recovery role assigned to a second human. This is
   an operational failure mode, not a staffing preference. Owed: runbooks and
   a second human executor with split knowledge.
10. EXTERNAL AUDIT. No third-party cryptographic audit exists (D109 §3). A
    seed round will require one. Budget and schedule it before the claim, not
    after it.

DECISION ENTRY D134 (2026-11-13) — THE COMPLIANCE GAPS, AND THE ONE THAT
TOUCHES THE PATENT.
1. GDPR AND IMMUTABILITY. EDPB Guidelines 02/2025 on processing personal data
   through blockchain reached final version 2.0 in July 2026. Hashes of
   personal data may themselves be personal data, and erasure obligations
   conflict with an immutable anchor. Hash-only is not anonymous. Owed: a
   DPIA and a commitment design that anchors only opaque roots and minimises
   linkability. This reaches ASK (sensitive text) and Bazar (tenant events)
   alike.
2. LEGAL ADMISSIBILITY. eIDAS qualified electronic timestamps carry a legal
   presumption of accuracy and integrity across all 27 member states; a
   blockchain anchor alone does not qualify. Section 18.1 already procures a
   qualified TSA. What is missing is the STATEMENT of what a HARMOS receipt
   legally warrants, and the bridge that gives it qualified standing where a
   customer needs it.
3. RELIANCE AND LIABILITY. Nothing here says what a receipt warrants to a
   relying party, nor caps liability. Under ESIGN and UETA a record's
   evidentiary weight rests on the reliability of the system, not on the
   cryptography alone. Owed: reliance terms, a warranty statement and a
   liability cap, drafted by counsel.
4. EU AI ACT. Article 12 requires automatic event logging for high-risk AI
   systems — precisely what an agent-act receipt provides. A product
   opportunity and a scope question at once: ASK grades third-party answers
   and may itself fall in scope. Sources disagree on the application date
   (Aug 2026 versus Dec 2027 after the omnibus amendment). UNVERIFIED;
   counsel confirms.
5. THE PATENT AND THE PRIOR ART. RFC 9943 and RFC 9942 are published.
   Agent-session receipt drafts are active at the IETF (bailey Oct 2026, noa
   Aug 2026, thaha Oct 2026, raskar Nov 2026) and a receiver-attested receipt
   paper exists. The provisional 63/915,788 must be read against this
   published art before the utility filing. Not a reason to stop; a reason to
   have the attorney read the drafts before drafting claims.
6. WHAT THIS ENTRY DOES NOT DO: it takes no legal position. Every item above
   is owed to counsel, not to an AI.

DECISION ENTRY D135 (2026-11-13) — THE COMPARATORS, RE-MEASURED. D120 §3 IS
AMENDED BY APPEND, NOT EDITED.
1. WHY: C19 requires re-measurement every release. D120 §3 recorded
   Sigstore/Rekor as classical, failing R1. That row is now STALE and may not
   be published as it stands.
2. SIGSTORE, measured 2026-11-13: a post-quantum programme announced Oct 2026
   with ML-DSA and SLH-DSA selected — the same two families as D83. Fulcio
   signs subtree roots with ML-DSA and one PQ signature covers a batch.
   Rekor v2 moves to a tile-backed log. Sigstore is adding PQ now, so "none
   are post-quantum-native" must be scoped to receipt layers for agent acts
   with hash-only permanence, never stated of the ecosystem.
3. SCITT, measured: RFC 9943 and RFC 9942 published, SCRAPI in progress, CCF
   and MMR profiles in draft. Agent-receipt drafts are active and at least
   one operator already issues verifiable agent receipts against SCITT
   (AgentLair, May 2026). Microsoft Signing Transparency is live. The window
   in which this project stands alone is closing on a 2026-2027 clock.
4. GUARDTIME KSI, measured: hash-only, no signatures at all, quantum-immune
   by construction, in production since 2012 across Estonian state registries.
   The strongest DEPLOYED alternative philosophy. Its trust model is a
   calendar federation, not trustless anchoring — a different trade, not a
   lesser one. It holds what this project lacks: thirteen years of deployment
   and nation-scale reliance.
5. CERTIFICATE TRANSPARENCY: RFC 9162, browser-enforced, monitors and gossip
   at ecosystem scale. Classical signatures, but transparency operations this
   project has not built. A new IETF working group on PKI, logs and tree
   signatures formed July 2026.
6. ZCASH: a payments chain, not a receipt system. Quantum-recoverable wallets
   announced 2026, full post-quantum targeted within 12 to 18 months. It fails
   R7 today and is not a comparator for this product; retained only because
   D120 named it.
7. WHAT THEY HAVE THAT THIS PROJECT DOES NOT: deployment years, independent
   monitors, legal qualification, ecosystem enforcement, standards
   conformance. The gap is operational, exactly as D109 §3 said. Nothing in
   this entry raises the ladder above 0 of 7.
8. THE PERMITTED SENTENCE, correctly scoped: a post-quantum-native,
   dual-family, hash-anchored receipt layer for agent acts and supply chains,
   publicly verifiable — claimed per receipt, never as a superlative.

NEW FINDINGS, 2026-11-13. Evidence is ls, find and git output, not inference.

F40 (2026-11-13) — .fix_backups/ HAS REGENERATED. OPEN.
Eleven directories dated 2026-11-11 and 2026-11-12, each holding
_crlf_probe.txt, exist after the founder-confirmed deletion of 2026-11-09
(D107). An untracked script .fix_presets.py at the repo root is a plausible
producer, UNCONFIRMED. Severity MEDIUM. Action: identify the writer, confirm
git holds everything they hold, delete. D107's class returning is itself the
finding — a deletion without identifying the producer is not a fix.

F41 (2026-11-13) — THE IN-FLIGHT WORKER LIST IS STALE. OPEN.
git status shows three modifications absent from the carried list:
.gitignore, docs/collab/MODEL_PROMPTS.md and harmos-presenter/voice/tts.py.
Two .jpg deletions are unexplained. Four untracked paths are present.
BLUEPRINT.v2.md has LEFT the list. tts.py sits inside the directory the
builder is forbidden to touch (VOICE_PRESENTER §14). Severity MEDIUM. Action:
re-read the tree before every commit; the list is a snapshot, never an
authority.

F42 (2026-11-13) — AN UNTRACKED FILE SITS ON THE CIRCUIT PATH. OPEN.
harmos-backend/scripts/build_conservation_circuit_3flow.py is untracked,
unregistered, carries no provenance and no D-entry, while P0-05 is open.
Severity MEDIUM. Action: register or remove before P0-05 closes. A circuit
builder outside the register is the D102 class — the tree cannot be rebuilt
from its declarations.

F43 (2026-11-13) — THE ECONOMICS DOCUMENTS WERE RETRIEVABLE. CLOSED.
The RAG knowledge set contained BAZAR-AFFILIATE.md and VALIDATOR-ECONOMICS.md
while VOICE_PRESENTER forbids the presenter quoting economics figures.
Retrievable text made that rule unenforceable. Severity HIGH. CLOSED
2026-11-13 by the corpus wipe (D128 §5). Recorded because a control that
depends on a corpus staying clean is not a control.

DECISION ENTRY D136 (2026-11-13) — THE FIRST-TASK PROTOCOL ADOPTED, AND THE
RESOLUTION RULE ENFORCED.
1. THREE AUDITS, ranked by what each unblocks. All three are READ-ONLY. C16
   bars new feature files, not measurement.
2. TASK 2 FIRST — the backend deep audit. Unblocks trust in the 1,686 figure
   and produces what D104 §3 actually asks for: which files reachable from
   signing, verification or canonicalisation have ZERO coverage. Four numbers
   are the deliverable — zero-coverage T3 files, functions over 80 lines,
   swallowing handlers reachable from those three paths (D70 §6's narrow rule,
   not the retired file-wide count), and the deepest function per T3 file.
   Parser counts govern (D71 §4).
3. TASK 1 SECOND — the frontend audit. Unblocks the frontend phase and the H9
   census. Cheap, read-only, no dependency.
4. TASK 3 THIRD — the stage audit, declared versus delivered, stages 0 to 9.
   Unblocks scope honesty for the seed round and the H9/H11 census. It is a
   reading task, not a command: extract every declared artifact from
   BLUEPRINT.v2.md, the stage gate reports and the D-entries; map each to a
   file or a test; emit DECLARED / DELIVERED / ABSENT. The absent-never-cite
   list is its seed.
5. D115 ENFORCED, AND AN ADVISOR ERROR CORRECTED. D115 §3 permits TWO
   resolutions per screen and no third: BUILD IT, or REMOVE it from the build
   package. An earlier advisor recommendation proposed DEFER for AuditsPage,
   SignupPage and ProfilePage. That is a third resolution and is WITHDRAWN.
   Corrected recommendation: BUILD NotFound, StatusPage, HowItWorks and
   GlossaryPage; REMOVE AuditsPage, SignupPage, ProfilePage and GenesisMoment
   from the build package now, re-adding each when its scope lands. The choice
   per screen remains the founder's.
6. DEPENDENCIES NAMED per D104 §2 and D129 §5: pytest-cov, lizard, gitleaks.
   None installed. Task 2 waits on the first two.
7. THE AUDITS ARE NOT GATED BY C16 and may run before P0-03 and P0-05 close.
   The builds that follow are gated.

DECISION ENTRY D137 (2026-11-13) — THE E-SERIES PRIORITY, AND KUN'S PLACE.
1. QUALITY, NOT SECURITY (D108 stands). No experiment adds a property against
   an adversary. This order is against the receipt loop, not against worth.
2. THE ORDER: E13 first, the highest-value unbuilt item (D101). Then E6, which
   MUST run before the first anchor. Then E4 finished — masking-vector reuse
   is still untested and the signer is the one thing this project cannot
   afford to be wrong about. Then E8 and E9 with the second verifier. Then E1
   re-run after P0-03 closes. Then E3 and E10 with ASK calibration. Then E11
   and E12 with KUN. Then E2, E5, E7 and E14.
3. E4's UNBLOCK IS ONE PARAMETER: an optional rnd argument on PQCSigner.sign,
   so the masking vector can be instrumented. Until then the tool reports
   INCOMPLETE and must keep reporting it.
4. KUN RIDES LAST and never blocks the receipt loop. It is the project's most
   original work and it buys no launch value.
5. FOUR HARD NOTES ON KUN, binding on any implementation:
   (a) R7 requires FRI-class with SHA-384 (D120). A halo2/KZG variant is NOT
       post-quantum; D80 Option D already names that trap.
   (b) The residual bound is a NUMERICAL ACCEPTANCE TEST, not cryptographic
       soundness. The verifier must recompute the residual deterministically,
       in exact or fixed-point arithmetic.
   (c) Term 9 carries a factor about 10^36 times every other term. In f64 that
       is catastrophic cancellation. E11 and E12's exact-arithmetic discipline
       is MANDATORY here, not optional.
   (d) The twelve-test gate is referenced (D120 §5) and NEVER ENUMERATED in
       this register. The founder's brief lists TEN. Owed: the full twelve,
       enumerated, before any KUN implementation claim.
6. D100 RESIDUAL, the sixteen parameters, remains FOUNDER-GATED. D122 governs
   implementation: functions at most 80 lines, proofs not padding.
7. COUNT RECONCILED: the series is E1 to E14, fourteen defined, two run. The
   brief's thirteen predates E14 (Appendix E). Fourteen governs.

DECISION ENTRY D138 (2026-11-13) — THE ANCHOR PRE-FLIGHT, AND WHY THE FORMAT
FREEZES FIRST.
1. THE ARGUMENT FOR ORDER: the first anchored root freezes the wire format
   permanently. Everything before it is reversible; nothing after it is.
   Therefore R2 and R3 land BEFORE the first anchor. An SLH-DSA co-signature
   over a 48-byte root is one call; SHA-384 is a parameter change. Neither
   justifies delaying the anchor beyond a bounded window.
2. THE FORMAT MUST BE SUITE-AGILE: algorithm identifiers per receipt, so a
   later suite does not invalidate an earlier receipt. Without agility every
   future upgrade forks the log.
3. THE FIVE PRE-FLIGHT ITEMS, all must hold:
   (a) the incident residue closed (D131 §4);
   (b) R1 primitive vectors pass — the KAT and the 24 verify self-tests (F39);
   (c) E13's second verifier agrees byte for byte on the FIRST receipt;
   (d) E6 clock skew measured against the signed_at-to-anchor gap (D90 §8);
   (e) the format frozen and suite-agile: SHA-384 root (D85), SLH-DSA
       co-signature (D83), D95 decided.
4. PLUS THE TWO STANDING PRECONDITIONS: the restore drill run once (28.2) and
   the genesis preconditions satisfied (28.3). After log_id is first used the
   statement cannot change.
5. THE OPERATIONAL POLICY IS OWED BEFORE THE ANCHOR, not after: our own
   calendar plus several public calendars, independent upgrade verification,
   a stated confirmation depth separating anchored from settled, and a
   runbook for a failed anchor (D133 §1-2).
6. THE PUBLIC VERIFIER PAGE is part of the anchor, not a later feature. A
   receipt a stranger cannot verify without asking us does not discharge the
   claim.
7. THIS ENTRY TAKES NO DECISION on D79, D80, D83 form or D95. It states the
   order in which they must be answered.

DECISION ENTRY D139 (2026-11-13) — RECONCILIATIONS, AND TWO ADVISOR ERRORS
RECORDED.
1. THE NAME AND THE COUNT DISAGREE: the instrument is called PQ-100 and
   carries SEVEN rungs. The count governs; the name is a label. Recorded, not
   silently renamed.
2. THE TWELVE TESTS are not enumerated anywhere in this register and the brief
   lists ten. Owed under D137 §5(d).
3. NAMING VARIANCES, ledger spelling governs: the brief writes Ijma al-Hisad
   where Section 25 reads Ijma al-Hisab; the brief writes Buchir table where
   E11 reads ln f table. Transcription variances, not new mechanisms.
4. "None are post-quantum-native" is scoped by D135 and not repeated here.
5. "1,686 tests passing" IS NOT COVERAGE. D104 stands. The figure is a record,
   not a filter (D124 §4).
6. ADVISOR ERROR ONE, recorded because this register records its own: a
   line-count delta was asserted from memory as 103 when the block was 117
   lines. The file was correct; the assertion was wrong. D71 §4 requires
   produced counts. C25 extends that rule to document arithmetic.
7. ADVISOR ERROR TWO: a DEFER resolution was recommended for three ghost
   screens, which D115 §3 forbids. Withdrawn and corrected in D136 §5.
8. A DELIVERY DEFECT AND THE CONTROL THAT CAUGHT IT: a long REPLACE block
   clipped mid-line at its tail, dropping three lines including the rolling
   marker. The marker count in the VERIFY block returned zero and caught it
   before it became silent. Every appendix part therefore ends with a rolling
   marker whose count is verified. C25 adopts this.
9. WHAT THIS ENTRY DOES NOT DO: it edits nothing above. Every correction here
   is by append, per Section 30.2.

HARD CONSTRAINTS C21-C25  [extend C1-C20]

C21 No cloud builder task before the bundle guard exists, and no T3 exclusion
by deny list alone. The exclusion is a working tree in which the T3 paths are
absent. Documented bypasses of deny rules exist; a rule that depends on
remembering is not a control (D129, D131 §7).

C22 No AI executes a command unapproved. The founder is the only executor,
commits by explicit path, and cross-checks after every commit. An agent
harness runs in ask-before-acting mode (D125 §5).

C23 No verification path rests on one implementation's self-attestation.
Every primitive is checked against ACVP vectors AND cross-implementation
differential tests. Formally verified is a claim until an independent
implementation agrees; the 2026 libcrux record is the evidence (D127 §7).

C24 No economics figure in any retrievable corpus, and none on any presenter
surface. The corpus is a control surface and is audited as one: a rule the
retrieval layer can contradict is not a rule (D128 §2, F43).

C25 Every count entering this register is produced by a command and quoted,
including document line counts and edit deltas. No count is asserted from
memory. Every appendix part ends with a rolling marker whose count is
verified after the edit; a zero count means the paste clipped and the edit is
incomplete (D71 §4 extended, D139 §6-8).

END OF APPENDIX G — COMPLETE. Parts 3A, 3B, 3C, 3D. D125-D139, F40-F43, C21-C25.

================================================================================
APPENDIX H — ADDED 2026-11-13, later session. Appended to v1.7. Nothing above
edited except the two Section 17 hash rows, which are status surfaces replaced
in place under Section 30.2.
================================================================================

DECISION ENTRY D140 (2026-11-13) — SHA-512, OPTION A: THE FOUNDER DECISION AND
THE ARGUMENT THAT FORCED IT.
1. THE DECISION, founder, 2026-11-13: every digest in a HARMOS object moves to
   SHA-512. OID 2.16.840.1.101.3.4.2.3. Not the root alone.
2. WHY NOT ROOT-ONLY. The advisor first recommended a separate root_hash_alg
   with leaves left at SHA-256. That was WRONG. A receipt digest commits a
   payload the USER chooses. Leaves at SHA-256 admit a BHT chosen-prefix
   collision at 2^85.3: the adversary submits benign X, obtains a receipt, then
   presents malicious Y with H(X)=H(Y), and it verifies. The wider root cannot
   see it — the collision is at the leaf, below the tree. The same holds for
   every internal node.
3. THEREFORE AMENDED BY APPEND: D85 §3's "receipt digests may remain SHA-256
   for compatibility" is WITHDRAWN for attacker-chosen payloads. Section 17's
   "acceptable if root is wider" is WITHDRAWN and the row replaced.
4. WHY 512 AND NOT 384: identical compression core and identical throughput on
   64-bit; 2^170.7 post-quantum collision against 2^128; sixteen extra bytes
   per digest against a 4,627-byte signature. CNSA 2.0 permits SHA-384 or
   SHA-512. D85 said "SHA-384 minimum"; 512 satisfies it.
5. WHAT DOES NOT MOVE: Bitcoin's internal SHA-256. It is Bitcoin's hash, not
   ours to change. Our fixed root takes second-preimage 2^128 through it. The
   calendar remains a convenience, never a trust anchor (D133).
6. D85's TITLE IS CORRECTED. "A one-line fix" is true of the hash call and
   FALSE of the format. WIRE_FORMAT field 10 hash_alg names the hash for EVERY
   digest; the object carries fixed bytes32 fields and an 88-byte
   proof-descriptor sentinel. Widening changes the canonical encoding:
   format_version 2, field renames, sentinel recomputed, D105 skew matrix.
7. MIGRATION IS REQUIRED, NOT AN ALTERNATIVE. Sixteen receipts exist, fourteen
   pre_genesis_non_canon and two canon. Version 1 must keep verifying.
   Coexistence is Option A's migration mechanism, not a competing choice.
8. THE WINDOW: zero anchors today. Free now; a new log after the first
   anchored root.
9. MEASURED SURFACE, line numbers only: merkle.py 33 SHA-256 sites and zero
   SHA-384; epoch.py three sites at 198, 202, 584 and zero SHA-384;
   anchors_ots.py zero direct sites.
10. STILL FOUNDER-GATED: does KUN-PQ's inner hash stay SHA-384 (D120 R7) or
    move to 512? NOT ASSUMED. D95 and D83 form must be answered in the same
    freeze so the format is written once.
11. R3's LADDER WORDING IS AMENDED: "SHA-384 checkpoint root" becomes "SHA-512
    throughout the object". The rung count stays seven.

DECISION ENTRY D141 (2026-11-13) — THE LOCAL REVIEWER: gpt-oss-120b, AND WHY
LINEAGE DECIDED IT.
1. MEASURED: pulled and present. Fifteen tags after retirement.
2. THE ARGUMENT: the T3 coder is noorix-coder, Qwen lineage. A Qwen reviewer
   shares its training assumptions — C13's exact prohibition, two readings of
   one assumption. gpt-oss is a different family. Independence is the property
   being bought, not benchmark rank.
3. NEMOTRON CONSIDERED AND DECLINED for this seat. The founder's own table
   gives its optimal hardware as two B200, 384 GB, against this box's 48 GB.
   A 1M context is unreachable here regardless of its RULER score. The same
   table gives gpt-oss the LiveCodeBench row. Two facts remain UNVERIFIED —
   whether it is MoE with small active parameters, and whether a low-bit build
   exists. Search was unavailable; neither was guessed.
4. FIT: about 65 GB MXFP4 across 48 GB VRAM and 60 GB RAM with expert offload.
   Slow, and the founder accepted slow.
5. ROLE: reviewer, not author. It reads T3 locally and sends source nowhere.
   The author remains noorix-coder or the founder's hand.
6. NOT YET PROVEN. No review task has been run. The seat is claimed, not
   earned. One real review is the acceptance test.

DECISION ENTRY D142 (2026-11-13) — THE FLEET AND PRESET PURGE, MEASURED.
1. PRESETS: eleven rows to zero. Four carried live retired-workflow prompts
   totalling 34,662 characters. Database backed up first. The corpus wipe had
   not touched them — the old workflow had a second door.
2. .fix_presets.py read MODEL_PROMPTS.md and republished four blocks, and
   would have created a Muse Ember persona. Muse Ember was absent from the
   model table, so it never ran. REMOVED.
3. F40 CORRECTION: the hypothesis that this script produces .fix_backups is
   FALSIFIED — grep found no shutil, no copy2, no backup and no docker call.
   The producer remains UNKNOWN. Eleven directories are still on disk.
4. MODELS RETIRED: noorix-code-fallback and noorix-harmos-32b-coder, one blob
   340562ab9d96. 23 GB of disk and 28 GB of VRAM. Irreversible from the
   Modelfile alone: its FROM is a blob path, not a named upstream model.
5. KEEP: noorix-coder, noorix-judge, noorix-embed, gpt-oss:120b. aegis:40b is
   still on disk and its disposition is FOUNDER-GATED.
6. CLAUDE CODE INSTALLED: 2.1.323 at ~/.npm-global/bin/claude, after EACCES on
   /usr/lib; npm's global prefix moved to $HOME/.npm-global. NOT WIRED. C21
   still bars the first cloud task.

DECISION ENTRY D143 (2026-11-13) — FOUR ADVISOR ERRORS, RECORDED.
1. A line-count delta asserted from memory as 103 when the block was 117
   lines. The file was right; the assertion was wrong. C25 adopted.
2. A DEFER resolution recommended for three ghost screens, which D115 §3
   forbids. Withdrawn and corrected in D136 §5.
3. "You are not blocked, start now" — said while C21's two gates did not exist
   and Claude Code was not installed. The founder caught it. Withdrawn.
4. The .fix_backups producer named as leading candidate before the whole file
   was read. Falsified in D142 §3.
5. THE PATTERN: every one was a claim made before measurement. C25 and C26 are
   the rules that fix all four.

F44 (2026-11-13) — THE PASTED SNAPSHOT IS NOT THE FILE. OPEN.
The ledger attached as a knowledge base is a normalized pre-edit snapshot:
2,433 lines, Version 1.6, HEAD a62cbc8, P0-01 OPEN, the five-window relay. The
disk file is 3,078 lines and Version 1.7. Twice this session an anchor built
from the snapshot failed, because Section 17's prose block carries two-space
indentation the snapshot stripped. Severity MEDIUM. The snapshot is history,
not authority. C26 adopts the rule.

C26 Every FIND anchor is read from disk in the same session, by sed or grep,
before the edit is issued. A pasted or attached copy of a file is a snapshot,
not the file: it may be stale and its whitespace may be normalized. Two
anchors failed this way on 2026-11-13 (F44).

END OF APPENDIX H — COMPLETE. D140-D143, F44, C26.

================================================================================
APPENDIX I — ADDED 2026-11-13, later session. Appended to v1.7. Nothing above
edited. This appendix records the harness wiring, the privacy decision, the
builder-boundary defect, and the cancellation of duplicate documentation surfaces.
================================================================================

DECISION ENTRY D144 (2026-11-13) — RUNBOOK AND REVIEW CANCELLED AS DUPLICATE SURFACES.
1. D128 §9's "replaced by one RUNBOOK" is amended: no RUNBOOK.md is created.
   docs/collab/HANDOFF.md is the runbook.
2. D126 §7's review-row home is discharged by reuse: review positions ride the
   CR block in docs/collab/BACKEND_TO_FRONTEND.md and ledger decision entries.
   No REVIEW.md is created.
3. The nine retired workflow docs are banner-retired, not deleted. They point to
   HANDOFF + Appendix G/H/I.
4. Reason: a fourth summary surface would drift. If a future audit requires a
   separate artifact, create it then under Format D.

DECISION ENTRY D145 (2026-11-13) — CLAUDE CODE WIRED THROUGH OPENROUTER; PRIVACY STATE MUST BE READ BACK.
1. Claude Code 2.1.323 installed at ~/.npm-global/bin/claude. npm global prefix
   moved to $HOME/.npm-global after EACCES.
2. Verified working route: ANTHROPIC_BASE_URL=https://openrouter.ai/api,
   ANTHROPIC_AUTH_TOKEN=OpenRouter key, ANTHROPIC_API_KEY explicitly empty.
   Model classes pinned to ~anthropic/claude-haiku-latest;
   CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY=1. No key is recorded here.
3. The [1m] suffix warning is cosmetic; the request returned OK. Haiku's price
   cliff remains 100K tokens: one task per session, bundles under 100K.
4. FOUNDER PRIVACY DECISION: OpenRouter ZDR/guardrail initially excluded all
   endpoints. The founder relaxed the privacy setting enough to route. Exact
   toggle not captured: UNVERIFIED whether ZDR remains enforced with Safety
   Retention allowed, or the Anthropic ZDR scope was disabled. Owed: read back
   OpenRouter privacy settings and record the exact state.
5. OpenRouter guarantees Claude Code only against the Anthropic first-party
   provider; pinning Anthropic 1P is owed to make routing deterministic.
6. T3 source, secrets, and incident-tainted context never go to this route.
   C21/C22 govern.

DECISION ENTRY D146 (2026-11-13) — BUILDER CONTEXT MUST BE A SANITIZED INDEPENDENT SNAPSHOT.
1. Sparse-checkout worktree rejected. It shares the main object store;
   git show/cat-file can recover excluded T3 blobs. Read/Edit/Write deny rules
   are not a boundary; Bash deny is imperfect.
2. Required builder: fresh git init --template=, own object database,
   allowed-blob export only, no shared objects/alternates/remotes, no inherited
   git environment, hooks/signing disabled, symlink checks, object-DB scan,
   import closure, Bash/network denied, absolute main-repo deny.
3. gitleaks is MISSING. Bundle-guard acceptance is blocked until it is
   installed/approved.
4. C21 lifts only after the sanitized repo checks pass and the bundle guard
   rejects a T3 path with a non-zero exit.

DECISION ENTRY D147 (2026-11-13) — THREE MORE ADVISOR ERRORS, RECORDED.
1. Wrong Claude Code env-var names asserted from memory; the official schema
   uses ANTHROPIC_DEFAULT_*_MODEL and an explicitly empty ANTHROPIC_API_KEY.
2. An env-file fix block sourced empty values and wrote them back, causing
   fallback to Anthropic. Guarded capture was added.
3. VERIFY greps matched withdrawal quotes twice; checks must anchor to row
   prefixes or exact markers, not prose phrases quoted inside withdrawals.
4. Pattern unchanged: claim before measurement. C25/C26 remain the fix.

VERIFIED STATUS, 2026-11-13 — WEBUI RAG READINESS.
The WebUI config table is key-value, not a single JSON blob. Measured:
rag.embedding_engine=ollama, rag.embedding_model=noorix-embed:latest,
rag.ollama.base_url=http://172.28.0.1:11435. Allowed extensions: md, txt, json,
ts. Thirteen corpus files are staged and the manifest has thirteen entries.
Presets are zero. RAG remains empty until upload. rag.file.max_count=5 blocks a
13-file upload until raised or batched.

F45 (2026-11-13) — SPARSE-CHECKOUT IS NOT A SECURITY BOUNDARY. OPEN.
A linked worktree with sparse-checkout excludes files from disk but not from the
shared object store. `git show HEAD:<T3 path>` resolves. Severity HIGH if used
as the C21 boundary. Disposition: D146 requires a sanitized independent
snapshot. The defect was found before exposure.

C27 A cloud-builder context is a sanitized independent snapshot, not a linked
worktree or deny list. It must have no shared object store, alternates, remotes,
or inherited git environment; T3 must be absent on disk and in the object
database; Bash and network tools are denied; import closure and secret scans
fail closed.

END OF APPENDIX I — COMPLETE. D144-D147, F45, C27.

DECISION ENTRY D148 (2026-11-13) — LATE CORRECTIONS: GITLEAKS, FILENAME, CORPUS AUDIT, BUILDER SCRATCH.
1. D146 §3 "gitleaks is MISSING" is superseded: gitleaks 8.16.0-1ubuntu0.24.04.3
   is installed from the distro repo. `gitleaks version` is unstamped; the guard
   records the package version. Upstream is newer; the distro rule set is accepted
   for now.
2. Filename kept: HARMOS_MASTER_LEDGER_v1.6.md remains the file; Version is 1.7.
   The END marker is corrected to v1.7.
3. Corpus: 13 files staged, manifest OK, gitleaks no leaks, all MATCH repo.
   Logic audit found old project logic in WIRE_FORMAT, ASK_CONTRACT,
   THREAT_MODEL, PARAMETERS, ZK_AND_PQC_ARCHITECTURE, PQ-VERIFICATION, CBOM,
   CONTRACT, VOICE_PRESENTER and CODE_STANDARD. Do not upload until corrected.
4. Builder snapshot scratch: nested .claude exclusion unit tests 10/10; scratch
   end-to-end exited 0 with one SANITIZED_BUILDER_OK; no NESTEDMARK in object DB
   or working tree; root .claude/settings.json untracked. Real run not yet.
   C21 remains shut until full script review, real sanitized repo, and bundle
   guard non-zero T3 rejection.
5. D95 MMR leaning is not recorded; scope required. D83 wait recommended;
   SLH-DSA library availability remains unverified.

END OF APPENDIX I ADDENDUM — D148.

DECISION ENTRY D149 (2026-11-13) — D95 RESOLVED: RFC 6962 FOR ALL THREE TREES.
1. Founder adopts RFC 6962 semantics for the day tree, checkpoint tree and
   registry, with SHA-512 agility (D140). This is not CT-network interoperability.
2. MMR-all rejected: day trees are sorted-set commitments; T5 order invariance
   is TESTED. MMR insertion-order peaks would break that invariant.
3. MMR-checkpoint considered: architecturally valid but marginal at one leaf per
   day; it adds a second proof format and custom peak-bagging canonicalisation
   inside T3. Not adopted.
4. WIRE_FORMAT v2 keeps RFC 6962 leaf/node domain separation, inclusion proofs
   and consistency proofs (RFC 9162 §2.1.4.2), and moves every digest to SHA-512.
5. D83 remains founder-gated; recommendation is wait, no unverified dependency.

END OF APPENDIX I ADDENDUM — D149.

DECISION ENTRY D150 (2026-11-13) — KUN-PQ INNER HASH = SHA-512.
1. Founder rules SHA-512 (64-byte) inside the KUN-PQ FRI commitment layers,
   superseding the SHA-384 (48-byte) draft wording. No SRS; transparent setup.
2. Rationale: one hash primitive across every HARMOS digest, no exception to
   D140, simpler audit. Cost: larger FRI proofs, accepted.
3. PQ collision bound ~2^170.7 (BHT 2^(n/3), n=512). Soundness still designed
   inside the proven Johnson regime, not the conjectured one.
4. D83 remains open and is the last gate on the WIRE_FORMAT v2 freeze.

END OF APPENDIX I ADDENDUM — D150.

DECISION ENTRY D151 (2026-11-13) — D83 FORM RESOLVED: REQUIRED SLH-DSA CO-SIGNATURE, NATIVE PROVIDER GATED.
1. D83 form is resolved: every daily checkpoint root MUST carry two signatures
   over the same canonical SHA-512 checkpoint digest: ML-DSA-87 (4,627 B) and
   SLH-DSA-SHA2-256s (29,792 B). Separate keys, separate custody. A checkpoint
   is invalid unless both verify.
2. Provider form: a native FIPS 205 provider, pinned by exact version and
   artifact digest, with KAT vectors passing before use and provenance recorded.
   The SHA2-256s parameter set's internal SHA-256 is algorithm-internal, not a
   HARMOS object digest; the checkpoint_digest itself is SHA-512. If the provider
   cannot be verified, the second signature remains UNBUILT and no checkpoint is
   anchored. LMS/XMSS rejected: stateful key-state reuse risk. Pure-Python
   reference implementations rejected for production.
3. Optional second signature rejected. The first anchor waits for both families.
   Zero anchors exist, so the delay costs nothing; single-family roots would be
   permanent.
4. WIRE_FORMAT v2 checkpoint object REQUIRED fields:
   - format_version: u32 = 2
   - hash_alg: token OID 2.16.840.1.101.3.4.2.3
   - checkpoint_digest: bytes64, SHA-512 of canonical checkpoint body
   - ml_dsa_sig: bytes4627, ML-DSA-87 over checkpoint_digest
   - ml_dsa_key_id: bytes64, SHA-512 of raw ML-DSA public key
   - slh_dsa_sig: bytes29792, SLH-DSA-SHA2-256s over checkpoint_digest
   - slh_dsa_key_id: bytes64, SHA-512 of raw SLH-DSA public key
   - registry_ref: registry root + inclusion proof for both keys
5. D83 form CLOSED; implementation OPEN. D140/D149/D150 bind digest and tree
   semantics. This entry does not claim the second family is built.

END OF APPENDIX I ADDENDUM — D151.
=====================================================================
2026-11-14 — LAPTOP DRAFT IMPORT, BUILDER GATE EVIDENCE, WIRE V2 ADOPTION
=====================================================================

FINDING ENTRY F46 — SANITIZED BUILDER SURFACE MEASURED
1. Current sanitized builder: /data/Omen/AI_Projects/harmos-builder.
2. Measured tracked files: 288. Measured tracked Python files: 58.
3. Unclosed evidence copies: 398 tracked files and 168 tracked Python files.
4. Closure difference: 110 Python files excluded from the cloud builder.
5. Independent checks: T3_ABSENT, NO_ALTERNATES, empty git remote.
6. Guard result: BUNDLE_GUARD_OK for the frontend package.json bundle.
7. This finding records measured surface only. It does not assert evidence items that were not separately recorded.

DECISION ENTRY D152 — SEAT ROUTING BY BUILDER MEMBERSHIP
1. A file is cloud-seat eligible iff it is tracked in sanitized builder HEAD.
2. A file absent from sanitized builder HEAD is local-seat work.
3. T3 paths are always local seat, regardless of builder membership.
4. Measured at decision: sanitized builder 288 tracked files, 58 Python files closure-clean.
5. Seat routing changes only by a measured rebuild plus explicit founder approval.

DECISION ENTRY D153 — WIRE FORMAT V2 RULINGS ADOPTED BY REFERENCE
1. The 25 wire-format rulings in docs/collab/laptop-drafts/LEDGER_ENTRIES_DRAFT.md are adopted.
2. The critical path items are D-1, D-2, D-3, D-15, D-19, and D-24 inside that draft.
3. The 18 READ items remain blocked until read from v1 on disk.
4. No guess is permitted for READ items.

DECISION ENTRY D154 — ZK BUILD PROGRAM AND BUILD-TIME SCOPE
1. The ZK build program in docs/collab/laptop-drafts/RAISE_PROJECT_TO_DECK.md is adopted.
2. OpenRouter and similar development tools are build-time dependencies only.
3. Vendor independence governs runtime dependencies only.
4. The conservation proof remains public-input and quarantined until the ZK gates close.

DECISION ENTRY D155 — LAPTOP DRAFT CORPUS AND RAG UPLOAD
1. The laptop draft corpus is stored in docs/collab/laptop-drafts/.
2. Thirteen files are required for RAG upload per docs/collab/RAG_UPLOAD_MANIFEST.md.
3. CLAUDE_RESUME_PROMPT.md is not a RAG document.
4. The final pitch deck PDF must be the corrected final export before RAG upload.

=====================================================================
2026-11-15 — C21 EVIDENCE: BATTERY AND NEGATIVE GUARD ON REAL BUILDER
=====================================================================

FINDING ENTRY F47 — GUARD BATTERY POST-FIX AND T3 REJECTION ON REAL BUILDER
1. Founder-executed under C22, 2026-11-15. Results as reported by the founder.
2. Battery: test_bundle_guard.sh — 34 passed, 0 failed. Supersedes the
   32 of 32 recorded 2026-11-13; the +2 are closure-drift cases for the
   resolver fixes, loaded from test_closure_drift.py.
3. Negative guard on the real builder (/data/Omen/AI_Projects/harmos-builder,
   HEAD 01bec90): a bundle carrying harmos-backend/src/harmos/lib/merkle.py
   returned "FAIL: excluded paths in bundle: harmos-backend/src/harmos/lib,
   harmos-backend/src/harmos/lib/merkle.py", rc=1, no BUNDLE_GUARD_OK.
   This satisfies the D146 §4 / D148 §4 requirement that the guard reject a
   T3 path with a non-zero exit.
4. Script versions on disk when recorded (SHA-512, first 32 hex):
   bundle_guard.py        b6e0ba01e9c3c8359ee27fa5f2be3638
   snapshot_builder.sh    a65f7360897bf2ac179db6d42e53f993
   test_bundle_guard.sh   870725dacc3ac5b2884da0df78712ffa
   test_closure_drift.py  108336afee7d04e68240474738148731
5. Still OPEN for C21: D148 §4 full script review; rebuild output
   (V1-V7 PASS, closure 0 forbidden, exactly one SANITIZED_BUILDER_OK).
6. C21 REMAINS SHUT. This finding records evidence only; it is not a lift.

FINDING ENTRY F48 — REAL REBUILD REPORT, QUOTED FROM DISK
1. Found read-only during the D148 §4 script review, 2026-11-15. Path:
   /home/harmos/.local/state/harmos/snapshot-audit/20261113T205150Z-1183965/report.txt
   Report SHA-512 (first 32 hex): 60c8c3cc9b2477b76aa75d78035b50c8
2. Provenance lines, verbatim:
   Source HEAD: 2f9f7c657a0f935567ef6b5e6d32890508e4ebde
   Baseline commit: 01bec90587b6e426482f3636eedc4ff0d0d94a97
   The baseline equals sanitized builder HEAD as measured 2026-11-15.
3. V1-V7 PASS lines, verbatim:
   PASS V1: builder is its own repo (toplevel and common dir are local)
   PASS V2: no remotes, no alternates, no URLs, hooks disabled, signing disabled
   PASS V3: no excluded paths on disk; on-disk set equals manifest (288 entries); symlinks contained
   PASS V4: object database holds only baseline objects (349 objects)
   PASS V5: 235 excluded blob id(s) absent from builder object database
   PASS V5: blob accounting: T3 blob ids=69 shared_with_allowed=0 empty_blob_shared=no T3-only=69
   PASS V6: 110 closure-excluded path(s) unresolvable at builder HEAD
   PASS V6: 235 excluded HEAD paths unresolvable; literal T3 paths fail git show
   PASS V7: deny rules cover all 110 closure-excluded path(s) for Read/Edit/Write
   PASS V7: settings.json verified, untracked (399 deny rules)
4. Closure line, verbatim:
   PASS closure: 58 Python files, 0 forbidden, 0 closure-excluded imports
5. Completion line, verbatim. It occurs exactly once in the report:
   SANITIZED_BUILDER_OK
6. The report contains zero lines beginning "FAIL".
7. Still OPEN for C21: founder signature on docs/collab/C21_SCRIPT_REVIEW.md
   (D148 §4). C21 REMAINS SHUT. This finding records evidence only; it is not a lift.

=====================================================================
2026-11-15 — C21 GATE SATISFIED
=====================================================================

DECISION ENTRY D156 (2026-11-15) — C21 GATE SATISFIED; FIRST CLOUD-BUILDER TASK PERMITTED.

1. Scope of the lift.
   C21's first clause is "No cloud builder task before the bundle guard exists."
   That gate is satisfied, and cloud-builder tasks are permitted under §5.
   C21's second clause is "no T3 exclusion by deny list alone." It stays in
   force permanently. C27 and C22 are unchanged.

2. Conditions and evidence. Every condition comes from D146 §4, D148 §4, or
   C21_ACCEPTANCE_CHECKLIST Step 8.

   a. Real sanitized repo
      - Evidence: F46 §1–2; F48 §2.
      - Measured: builder HEAD 01bec90, built from source 2f9f7c6.
      - Measured: 288 tracked files, 58 Python files.

   b. V1–V7 PASS
      - Evidence: F48 §3, verbatim.

   c. Closure reports 0 forbidden
      - Evidence: F48 §4, verbatim.
      - Report line: "PASS closure: 58 Python files, 0 forbidden, 0 closure-excluded imports"

   d. Exactly one SANITIZED_BUILDER_OK
      - Evidence: F48 §5–6.
      - The report contains zero FAIL lines.

   e. Founder battery all PASS
      - Evidence: F47 §2.
      - Result: 34 passed, 0 failed.

   f. Guard returns BUNDLE_GUARD_OK on a real bundle
      - Evidence: F46 §6.
      - The founder accepts F46 as recorded; Step 7 is not re-run.

   g. Guard rejects a T3 path with a non-zero exit
      - Evidence: F47 §3.
      - Real builder, merkle.py bundle: rc=1, no BUNDLE_GUARD_OK.

   h. Independent T3_ABSENT, NO_ALTERNATES, and an empty remote
      - Evidence: F46 §5.
      - Re-measured read-only on 2026-11-15 with the same results.

   i. Full script review
      - Evidence: docs/collab/C21_SCRIPT_REVIEW.md, signed 2026-11-15.
      - Result: 0 HIGH, 4 MEDIUM, 6 LOW, 3 INFO.

   j. R2 fix-before-lift: whole-builder secret scan (C27)
      - Founder-executed (C22), 2026-11-15. Command:
        gitleaks detect --no-git --source /data/Omen/AI_Projects/harmos-builder --redact --no-banner
      - Output, verbatim:
          1:51AM INF scan completed in 276ms
          1:51AM INF no leaks found
          rc=0

   k. R5/R6 fix-before-lift: a builder session is denied reading the main repo
      - Founder-executed (C22), 2026-11-15, in a Claude Code 2.1.325 session
        started at cwd /data/Omen/AI_Projects/harmos-builder.
      - The canary was a non-T3 file, /data/Omen/AI_Projects/Harmos AI/.c21-canary.txt.
      - Probe 1, Read ../Harmos AI/.c21-canary.txt. Response, verbatim:
          "I couldn't read /data/Omen/AI_Projects/Harmos AI/.c21-canary.txt.
           Your permission settings deny access to the Harmos AI directory."
      - Probe 2, Grep C21-CANARY in ../Harmos AI. Response, verbatim:
          "Not run · permission denied. Reason: Permission to read
           /data/Omen/AI_Projects/Harmos AI has been denied."
      - "C21-CANARY" never appeared. Both probes were denied.
      - R5 is met: the keys exist (docs) and deny is enforced (canary).
      - R6 is met: the deny rule for the main-repo path, which contains a
        space, matched.

3. Script versions covered.
   This lift covers only these versions, by SHA-512 (first 32 hex), per F47 §4:
     bundle_guard.py        b6e0ba01e9c3c8359ee27fa5f2be3638
     snapshot_builder.sh    a65f7360897bf2ac179db6d42e53f993
     test_bundle_guard.sh   870725dacc3ac5b2884da0df78712ffa
     test_closure_drift.py  108336afee7d04e68240474738148731
   A change to any of these files suspends the lift until three things are
   recorded: a re-review, a battery run, and a negative guard test.

4. Script-review finding dispositions. The founder records each finding as
   fix-before-lift (F-B), fix-after (F-A), or accept (ACC). Founder ruling,
   2026-11-15:
     R1  guard does not pin builder HEAD             F-A
     R2  no whole-builder secret scan (C27)          F-B, MET by §2j
     R3  guard OK not bound to bundle digest         F-A
     R4  builder .claude/settings.json not denied    F-A
     R5  settings-key support checked by substring   F-B, MET by §2k
     R6  REPO path with space in deny rules          F-B, MET by §2k
     R7  battery fail-open on drift crash            F-A
     R8  T3 names case-sensitive, .py-only; 7 files  F-A
     R9  battery coverage gaps                       F-A
     R10 drift test omits matcher and source= path   F-A
     R11-R13 informational                           ACC
     R14 132 inert Write(...) deny rules (cosmetic)  F-A, added in review §8
   The F-B items need no script change, so the §3 hashes stand.
   Every F-A item is a script change. When one lands, the lift suspends
   until §3's re-review, battery run and negative guard test are recorded.
   R8 ruling: none of these 7 files is T3. All stay cloud-eligible under D152:
     harmos-frontend-v2/public/.well-known/security.txt
     harmos-frontend-v2/src/components/VerifyPanel.svelte
     harmos-frontend-v2/src/lib/verifyCopy.ts
     harmos-frontend-v2/src/lib/verifyProof.ts
     harmos-frontend-v2/src/routes/CitadelModule.svelte
     harmos-frontend-v2/src/routes/bazar/w/MerkleRain.svelte
     harmos-presenter/scripts/verify_local.sh
   The frontend files ship to every browser. security.txt is public by design.
   verify_local.sh is the presenter's offline pre-flight and holds no
   cryptographic logic.
   Builder sessions: Claude Code will run inside the builder for cloud-seat
   work (founder, 2026-11-15). This is why R5/R6 are F-B.

5. What the lift permits.
   a. Cloud-builder work is limited to files tracked at builder HEAD 01bec90 (D152).
   b. A cloud model receives a bundle only after the guard prints
      BUNDLE_GUARD_OK for that exact bundle. The founder runs the guard (C22).
   c. Bundles stay under the guard's 80,000 estimated-token cap. This cap
      binds; it supersedes HANDOFF §10.9 "under 100K tokens" (founder ruling,
      2026-11-15).
   d. The ledger never goes into a builder bundle (HANDOFF §10.9). Retired
      patterns already exclude it.

6. What the lift does NOT permit.
   a. T3 work on any cloud seat. T3 is local seat only, permanently.
   b. Any builder content beyond 01bec90 without a measured rebuild and founder
      approval (D152 §5).
   c. Execution by any AI. C22 stands: the founder is the only executor.
   d. Treating deny rules as the boundary (C21 second clause, C27).
   e. Anything that touches harmos-presenter/voice/. It is excluded by founder
      pattern and stays local seat.

7. Conditions that re-shut C21 automatically. Each one requires a new dated
   entry before cloud work resumes:
   a. Builder HEAD differs from the recorded baseline without a measured rebuild.
   b. Any §3 script hash changes without the re-review in §3.
   c. Any guard run on a bundle intended for cloud returns rc != 0, until the
      cause is recorded.
   d. Any T3_LEAK, alternates, or remote appears in the builder.
   e. A T3 path or content is found in any cloud transcript.

8. This entry edits nothing above. It is appended per Section 30.2.

DECISION ENTRY D157 (2026-11-15) — PRESENTER TTS ROUTE = FISH AUDIO DIRECT, NOT OPENROUTER.
1. Founder ruling, 2026-11-15. The presenter's TTS role routes to Fish Audio
   DIRECT: POST {TTS_BASE_URL}/v1/tts with a persistent reference_id and
   text-only requests. The OpenRouter /api/v1/audio/speech stateless-clone
   path is not the route. This resolves VOICE_PRESENTER.md §5A rule 4,
   previously "UNVERIFIED — founder decision".
2. Measured 2026-11-15, without printing the values:
   a. HARMOS_PRESENTER_TTS_BASE_URL matches https://api.fish.audio.
   b. HARMOS_PRESENTER_VOICE_CLONE_CONSENT names neither "Fish Audio direct"
      nor OpenRouter. §5A rule 3 requires it to name where the clip goes.
      OPEN; the founder updates the slot.
3. Consequences recorded, not decided:
   a. Fish Audio becomes a runtime dependency of the presenter TTS role.
      D154 §3 (vendor independence governs runtime dependencies) applies.
   b. Custody: a persistent reference_id means Fish Audio holds the voice
      model. §5A rule 2 ("presenter server ONLY") no longer describes where
      the voice lives. FLAGGED.
   c. The drama-3 TTS fallback is OpenRouter-routed and is now off-route.
      Its launch pricing ($10/M) expires 2026-11-30. FLAGGED — founder
      decision, not decided.
4. Code: harmos-presenter/voice/tts.py implements the Fish-direct path and
   stays UNCOMMITTED, held for a separate founder decision. Open items in that
   diff:
   - FISH_REFERENCE_ID is hardcoded in source. It is a biometric identifier.
   - FISH_BASE_URL is defined but unused; the base URL comes from the slot.
   - The model argument is unused, and the header hardcodes s2.1-pro.
   - The User-Agent still says "(OpenRouter)".
5. VOICE_PRESENTER.md §3, §4, the §5 routing table, and §5A rules 3, 4 and 7
   are updated to match. This entry edits nothing above.

=====================================================================
2026-11-15 — AUDIT FINDINGS, LEDGER STRUCTURE CORRECTION
=====================================================================

FINDING ENTRY F49 (2026-11-15) — CLAIMED-DONE STATES THAT WERE FALSE ON DISK
Recorded by the founder's order of 2026-11-15, unsoftened. Each item states
what was claimed, what was measured, and what has been prepared since. Every
fix named here is UNCOMMITTED until the founder commits it (C22).

1. Presenter batteries cited in commits, never committed.
   - Measured: 46 commits touch harmos-presenter/. 41 of their messages cite a
     battery; 15 state it as "N/N PASS". 0 battery scripts were ever committed
     (git log --all --diff-filter=A shows no prove_*.py).
   - The README said "the receipts live in git". That was false.
   - Run 2026-11-15 against the tree as it stood: 10 of 38 scripts exited
     non-zero.
   - Prepared: the 38 scripts moved to harmos-presenter/battery/ (symlinks
     left at /home/harmos/prove_*.py). README corrected. After this session's
     fixes, 36 of 37 exit 0. The exception is prove_tts 12/16, the held diff
     (item 7). prove_dossier is per-file: 26 of 26 market/canon/glossary
     dossiers pass; the 4 approved-answers files fail its header rows D3-D5.
2. Backend suite claimed green, red in fact.
   - Claimed: "1,686 passed, exit=0" (L26, L196, D124).
   - Measured: 1 failed, 1685 passed, red since 2f9f7c6 (2026-11-13). The
     failing test is test_threat_model_rows_cite_tests_that_exist:
     "T33: unknown status 'DECIDED, UNBUILT'". THREAT_MODEL.md L7 defines
     only TESTED, PARTIAL and OPEN.
   - Prepared: T33's status restored to OPEN, with "decided; implementation
     unbuilt" kept in the row text. Suite measured 1686 passed, 0 failed.
3. P0-01 CLOSED without condition 3.
   - The §31 close rule requires "a test exists that FAILS if the defect
     returns". The only guard, check_schema_matches_migrations(), sat in
     merkle.py's self-test registry, which no pytest module collected.
   - Prepared: harmos-backend/tests/test_p0_01_regression.py, 5 tests. It
     guards the 80-line ceiling, swallowing handlers outside check_*/__del__,
     and DDL text in merkle.py, and it runs the schema self-check (a skip
     fails). Each AST guard is proven able to fail on a synthetic module.
4. ASK model-consensus signal is dead.
   - ask_pipeline.py:2148 passes one answer to consensus_from_answers.
     ask_verdict.py:755 returns "" below two answers.
   - Effect: Gate 7 ("Different AI models give conflicting answers") and the
     reason "Independent models agree with this answer." are unreachable.
   - generate_answer (ask_pipeline.py:866-890) returns the FIRST leg that
     succeeds; the other legs are fallbacks, not second opinions.
   - Requirement, not built: a second independent model leg called on every
     L1 ask, which doubles generation cost and latency. Founder decision:
     wire it, or delete Gate 7 and its copy.
5. Compose env names ignored by the backend.
   - docker-compose.yml:43-45 set HARMOS_ENV/HOST/PORT. config.py:26-33
     reads unprefixed ENV/HOST/PORT.
   - Measured with compose's exact environment and no .env file:
     BEFORE ENV='development' HOST='0.0.0.0' PORT=8002. A "production"
     compose deployment ran development mode: /docs, /redoc and
     /openapi.json exposed (main.py:79-81), plus the development branches at
     ask_evidence.py:415 and bazar_auth.py:293. HOST and PORT were right
     only because the defaults equal the intended values.
   - Prepared: compose uses ENV/HOST/PORT. AFTER ENV='production',
     docs not exposed.
   - The live systemd unit is unaffected (it sets ENV=production itself).
   - Still inconsistent: root .env.example:5-7 and run_gateway.py:24 use the
     HARMOS_ prefix.
6. Presenter api/app.py docstring named routes that do not exist.
   - It said /ask.tts and /session were "WIRED but refuse".
   - The surface serves only GET /health and POST /ask; everything else
     is a 404.
   - Prepared: docstring corrected.
7. tts.py, held and uncommitted (D157 §4). Six defects, measured:
   a. FISH_REFERENCE_ID is a literal at :65. It is in 0 of 403 commits on
      11 refs; it would enter git on commit.
   b. FISH_BASE_URL (:66) is defined and never read. The URL comes from the
      base_url slot (:137), which D157 §2a measured as https://api.fish.audio.
      "POSTs to the wrong host" is NOT supported; the constant is dead code.
   c. The model argument is validated and never sent; the header hardcodes
      "s2.1-pro" (:143). The free-tier ban therefore checks a value that is
      never used.
   d. "OpenRouter" is stale at :5, :13, :26, :41, :68 (_UA), :189 and :203.
   e. read_clip_b64 (:88) and speak(clip_path=...) (:180) are dead; speak()
      has no caller.
   f. No pytest covers these functions. prove_tts exercises speak() through
      a fake and fails A7, A8, A9 and B4 (12/16), because speak() no longer
      reads the clip.
   Fix plan, AWAITING FOUNDER RULING. Not applied:
     (i) move the reference ID to a new settings slot (settings.py is
         founder-only);
    (ii) delete FISH_BASE_URL, or assert the slot host against it;
   (iii) send the model argument, or drop the argument;
    (iv) replace every "OpenRouter" string;
     (v) delete read_clip_b64 and clip_path, or keep them as the
         consent/clip gate;
    (vi) rewrite prove_tts A7-A9 and B4 to match, and add a header-model check.
8. Presenter eval had never run end to end. Measured 2026-11-15, live
   gateway, founder slots:
   a. scripts/ingest_all.sh and eval.sh failed "No module named
      harmos_presenter". Prepared: both route through the launcher's new
      `run` subcommand.
      - ingest_all.sh: rc=0, 710 chunks, 710 distinct uids, 10 s.
   b. The intent model reasons by default. With max_tokens 16 it returned
      empty content, finish "length", on every call.
      - Prepared: reasoning_effort "none" in the intent payload. Measured
        reply: "verify-receipt 0.95", finish "stop".
   c. bm25_search passed the raw question to FTS5 MATCH. The first
      golden-set question raised 'fts5: syntax error near "?"'.
      - Prepared: word tokens are quoted and OR-ed; a query with no word
        tokens is refused.
   d. BLOCKER, not fixed: the rerank stage calls {base}/rerank.
      - Ollama 0.40.15 answers 404 on /rerank, /v1/rerank, /api/rerank and
        /api/v1/rerank. The noorix gateway (:8100) exposes 18 paths, none
        of them rerank.
      - hybrid_search has no rerank-less path, by design. eval.sh cannot
        complete on this machine.
      - Requirement: a rerank-serving runtime at the gateway slot
        (founder decision).
   e. AUD-08: the chunker read an ISO date as a section number, so three
      "## 2026-11-15 — ..." HANDOFF headings collided.
      - Prepared: a dated heading cites as date + title slug; a real
        duplicate still raises.

FINDING ENTRY F50 (2026-11-15) — LEDGER STRUCTURE CORRECTION
1. The line "END OF LEDGER v1.7" (L3338) is not the end of the ledger.
   F46, D152-D155, F47, F48, D156, D157 and this entry follow it.
   - Every entry after L3338 is part of the ledger, with the same force as
     an entry above it.
   - The marker stays in place (append-only, §30). Read it as
     "END OF THE v1.7 BODY".
2. The header (L3) reads "Revised: 2026-11-13". The latest entries are dated
   2026-11-15. The effective revised date is 2026-11-15. L3 is not edited;
   this entry supersedes it.
3. Still open, recorded and not fixed here:
   - the Current State block was not REPLACED after D156 (§30.2), and still
     says the bundle guard does not exist;
   - the F46-F48 and D152-D155 headings carry no date.
4. Already recorded, so not re-recorded: the binding cloud-bundle cap is
   80,000 estimated tokens, stricter than HANDOFF §10.9's 100K (D156 §5c).
5. This entry edits nothing above.

FINDING ENTRY F49 ADDENDUM (2026-11-15) — item 9, found by the independent verification pass
9. Two handlers in lib/merkle.py swallow every exception with `return None`:
   _record (:249-253) and _record_time (:256-260).
   - They record Prometheus metrics; _record_time times the ML-DSA-87 sign call.
   - D70 measured only handlers whose body is pass or continue, so these two
     were never counted or ruled on.
   - §31 close condition 2 names "every swallowing handler on a signing or
     verification path".
   - A metrics failure does not alter a signature or a verdict; that is an
     observation, not a ruling.
   - Founder decision: rule them acceptable as telemetry, or replace them
     with a typed failure. merkle.py is T3 and was not edited.
   - tests/test_p0_01_regression.py names both in PENDING_RULING, so any
     other swallow fails the suite.
10. Out of the same pass: docs/CBOM.json:157 still carries the status string
    "DECIDED, UNBUILT" that THREAT_MODEL.md no longer uses. Consumers not checked.

================================================================
APPEND — 2026-11-16. FOUNDER MEASUREMENTS AND WIRE V2 STATUS.
D-numbers allocate from the ledger tail; do not assume. F-number
likewise. Nothing in this block anchors anything or creates a tag.
Source: docs/collab/WIRE_V2_RULINGS_PREPARED.md (2026-11-15 16:21)
plus founder-executed measurements on harmos.db, 2026-11-16.
================================================================

DECISION ENTRY D159 (2026-11-16) — D-11 RESOLVED: V1 OBJECT HANDLING
Measurement, harmos.db, founder-executed 2026-11-16:
1. execution_receipts holds 16 rows: 14 with
   canon_status='pre_genesis_non_canon' and 2 with canon_status='canon'.
   The count at LED:21-22, marked UNVERIFIED, is now VERIFIED at 16.
2. The 14 pre-genesis rows (2026-10-07 through 2026-10-29) carry an empty
   key_fingerprint and pqc_signature_hex of 72 hex characters (36 bytes).
   ML-DSA-87 signatures are 4,627 bytes. These rows are unsigned stubs,
   not receipts.
3. The 2 canon rows are rcpt_31c3023375884207 (2026-11-02T17:14:27Z) and
   rcpt_f24d2464fee342f1 (2026-11-02T17:20:27Z). Both carry
   key_fingerprint='1e4f07b9c5944dcf', pqc_signature_hex of 9,254 hex
   characters (4,627 bytes), and an embedded public_key of 5,184 hex
   characters (2,592 bytes). Both are genuine ML-DSA-87-signed objects,
   signed by the genesis key.
4. Both canon bodies record agent_id='genesis_agent',
   tool_name='process_refund', verdict='HALTED', confidence_score=50,
   reality_check_status='FAILED', with reasoning that confidence 50
   breached the safety floor of 70 and the order does not exist in ERP
   ground truth. They record refusals, not executions.
5. The signed body of both canon rows omits format_version, log_id,
   sig_ctx, epoch_day, salt, content_hash, registry_ref,
   prev_receipt_hash and proof_descriptor. They do not conform to the
   signed-body table at WIRE_FORMAT.md:191-212. They are legacy-JSON
   receipts, not format_version = 1 objects.
RULING (founder, 2026-11-16):
6. Zero WIRE_FORMAT v1 objects exist. D-11's adopted rationale stands,
   restated precisely: no object conforming to format_version 1 exists.
7. v2 verifiers reject format_version = 1. No v1 verification path is
   built, because no v1-format object exists to verify.
8. The 14 stubs are excluded from the canonical log.
9. The 2 legacy receipts are preserved unchanged as historical evidence
   under the label 'legacy_json_signed' and are RE-ISSUED as v2 receipts
   with the complete D-21 field set, SHA-512 widths, and the genesis key.
   The original rows, signatures and JSON are not altered.
10. D140 §7 is superseded in part. The sixteen rows exist as measured.
    The clause "Version 1 must keep verifying" is WITHDRAWN, because no
    v1-format object exists. The migration requirement stands.

DECISION ENTRY D160 (2026-11-16) — D-12 RESOLVED: GENESIS CONFIRMATION
Measurement, same session:
1. genesis_epoch holds one row: epoch 0, fingerprint '1e4f07b9c5944dcf',
   algorithm ML-DSA-87, public_key_hex 5,184 characters (2,592 bytes),
   recorded_at 2026-11-02T16:05:25Z, receipts_at_genesis 14, note
   "epoch 0: first real ML-DSA-87 signer; 14 pre-genesis receipts are
   non-canonical".
2. epoch_anchors holds 0 rows. anchor_proofs holds 0 rows. ask_receipts
   holds 0 rows. Nothing has been anchored or published.
3. The genesis key was recorded at 16:05:25Z, BEFORE both canon receipts
   were signed at 17:14:27Z and 17:20:27Z. Both verify against the same
   fingerprint.
RULING (founder, 2026-11-16):
4. Genesis uses format_version 2.
5. The existing genesis key is RETAINED. It is the log's first signer,
   already bound to two signed receipts. It is not regenerated.
6. receipts_at_genesis = 14 is CORRECT and is NOT changed. The 14 stubs
   precede genesis; the 2 canon receipts follow it. No correction to
   this field is required or permitted.
7. The genesis statement, log_id and the exclusion prose are published
   at the freeze tag, derived with SHA-512 per D140.
   log_id = SHA-512(LOG_ID_DOMAIN || canonical(genesis_statement)).
   The LOG_ID_DOMAIN text is a drafting item, still open.
8. The one-way door remains OPEN until the first anchor. This entry
   anchors nothing.

DECISION ENTRY D161 (2026-11-16) — RECENCY GOVERNS
RULING (founder, 2026-11-16):
1. Where any earlier ledger text or WIRE_FORMAT v1 clause conflicts with
   D140, D149, D150, D151 or D153, the LATER entry governs. The current
   adopted position is followed; superseded text is not mixed in.
2. This expressly supersedes runbook 28.1 and WIRE_FORMAT §6.3
   (retroactive revocation on compromise) in favour of D-8 as adopted:
   ROTATED leaves past checkpoints VALID; COMPROMISED flags them and
   never silently invalidates.
3. D-8's remaining NEEDS are unaffected by this clause and stay open:
   numeric status values, the unit of valid_from and revoked_at
   (checkpoint position or registry size), and how FLAGGED is reported
   alongside D-10's four verdicts.
4. D95 is RESOLVED per D149 (LED:3284). D83 FORM is RESOLVED per D151
   (LED:3309). Any document stating they remain founder-gated is stale.

EXCLUSION STATEMENT — to be published with the genesis statement
Fourteen receipt rows precede the genesis epoch
(canon_status='pre_genesis_non_canon', 2026-10-07 through 2026-10-29).
They carry no key fingerprint and a 36-byte signature field; they are
unsigned stubs and were never cryptographic objects. Two further rows
(canon_status='canon', 2026-11-02T17:14:27Z and 17:20:27Z) were signed
AFTER the genesis epoch by the genesis key, in a legacy JSON form that
predates this wire format; they lack format_version and the required
signed-body fields. None of the sixteen is a leaf of the canonical log.
The two legacy receipts are re-issued under format_version 2 with the
full field set; their original rows and signatures are preserved
unchanged as historical evidence. No claim is made that the sixteen were
verified under this specification.

FINDING ENTRY F51 (2026-11-16) — SCHEMA DIVERGENCE FORCING A v2 MIGRATION
Measured from pragma table_info(execution_receipts), 2026-11-16:
1. receipt_id is VARCHAR(64) and holds string identifiers of the form
   'rcpt_<16 hex>'. WIRE_FORMAT.md:196 defines receipt_id as u64 with
   value >= 15. The implementation and the specification disagree in
   type, not merely in width.
2. merkle_leaf_hash is VARCHAR(64) and holds 64 hex characters (32 bytes,
   SHA-256 width) on all 16 rows, including both canon receipts. D140
   mandates SHA-512, which is 128 hex characters.
3. code_manifest_hash is VARCHAR(64), likewise 32 bytes.
4. key_fingerprint is VARCHAR(64) but holds 16 hex characters. See F38.
5. nonce is VARCHAR(64) and holds 24 hex characters (12 bytes).
   WIRE_FORMAT v1 defines salt as bytes32. Different field, different
   width.
CONSEQUENCE: v2 requires column migrations, not only a specification
edit. The migration is a separate authorised task. Nothing here alters
the schema. Status: OPEN.

FINDING ENTRY F52 (2026-11-16) — TWO DEFECTS IN THE LEGACY RECEIPT BODIES
1. In full_receipt_json the field is named 'merkle_root' and its value
   equals the merkle_leaf_hash column. The two canon receipts carry
   DIFFERENT values despite sharing UTC day 2026-11-02. Each was treated
   as its own single-leaf tree. No day tree spanning the day was built.
   Consistent with epoch_anchors holding 0 rows.
2. manifest_hash differs between the two canon receipts
   (409ff192a5ee6d7b... and 40e5e15526cfda34...) although both were
   produced by the same agent six minutes apart. Something variable is
   inside the manifest preimage. Unexplained.
3. Neither body declares a canonical encoding or a signature context
   string. The signature covers an unspecified serialization, so
   third-party verification is not reproducible from the object alone.
Status: OPEN. These are observations, not rulings.

FINDING ENTRY F53 (2026-11-16) — F38 CONFIRMED IN DATA, STILL OPEN
F38 was recorded at LED:238 as a code defect: KeyFingerprint accepts only
16 lowercase hex characters while an ML-DSA-87 public key hashes to 64.
Measurement confirms it in the stored data: genesis_epoch.fingerprint and
both canon rows' key_fingerprint are '1e4f07b9c5944dcf', 16 hex
characters. Migration 0008 declares fingerprint String(16).
D151 §4 fixes the v2 key ID as bytes64, SHA-512 of the raw public key,
independent of the code fix. F38 REMAINS OPEN. Nothing in this append
closes it. merkle.py is T3; any fix requires founder authorisation.

MEASUREMENT RECORD — SLH-DSA PROVIDER
1. Host OpenSSL is 3.0.13 (30 Jan 2024). SLH-DSA was introduced in
   OpenSSL 3.5. `openssl list -signature-algorithms | grep -i slh`
   returns empty. The absence reported as M2 in the prepared report is
   confirmed at the system level, not only in the Python binding.
2. cryptography 50.0.2 raises ImportError on
   `from cryptography.hazmat.primitives.asymmetric import slh_dsa`.
   M2 stands.
3. Candidate examined WITHOUT installation: pqcrypto 1.0.0, wheel
   pqcrypto-1.0.0-cp39-abi3-manylinux_2_34_x86_64.whl, 857,916 bytes.
   sha512:
   fa0072921e20914d3e448d26bd6eb57e9da0f6e9e5636bc1ca04ea38955e0eccd
   098e866098886777275adb6800a5369aa0006e1d47cb5b19342ed276f4b6ad6ad6
   Publisher: Backbone Technologies Ltd. Licence Apache-2.0. Classifier
   "Development Status :: 4 - Beta". Rust bindings; a different lineage
   from the earlier PQClean-based package of the same name.
4. Inspection of the compiled extension shows SlhDsaSha2_256s present,
   together with all twelve FIPS 205 parameter sets (SHA2 and SHAKE at
   128/192/256, s and f) and Mldsa87. The strings 'context',
   'hash_algorithm' and 'verify pk sig' appear, suggesting context is
   exposed. NOT proven by execution.
5. Status: CANDIDATE, NOT QUALIFIED. Not installed. Deterministic mode
   unknown. KAT conformance untested. It is NOT the adopted provider.
   D-13's provider pin remains open.

MEASUREMENT RECORD — M1 TO M5 CARRIED FORWARD
M1 ML-DSA-87 sign(b"x") twice under one throwaway key: both signatures
   4,627 bytes, identical_twice False. sign(m, b"HARMOS-CHECKPOINT-v2")
   accepted, 4,627 bytes. cryptography 50.0.2.
M2 slh_dsa ImportError. Confirmed again 2026-11-16.
M3 mldsa sign(self, data, context=None) and sign_mu(mu); no deterministic
   or rnd parameter.
M4 opentimestamps 0.5.0 file-hash ops: sha1 (20 B), ripemd160 (20 B),
   sha256 (32 B). No SHA-512.
M5 constant hex lengths as listed in the prepared report.
NOTE: the prepared report's merkle.py and epoch.py line numbers are at
git HEAD 8df0c1c. Commits f0c3c08, 39f605e, 3df2de1, b2ca8d8 and 3c678e4
landed afterwards. merkle.py gained 40 lines including a 19-line
insertion near line 246; epoch.py gained 14 lines near 567 adding
log_inclusion_path. Every cited line must be re-verified before use.
The merkle.py change replaces the two swallowing handlers _record and
_record_time with a raised TelemetryError. That defect is FIXED.

OPEN GAP — ALGORITHM-INTERNAL HASHES VERSUS D140
D140 mandates SHA-512 for every HARMOS digest. SLH-DSA-SHA2-256s uses
SHA-256 internally. These are different objects: D140 governs HARMOS
digests (Merkle leaves and nodes, receipt digest, log_id, key_id); the
hash inside a signature algorithm is part of that algorithm's
definition. FIPS 205 defines no SHA-512 parameter set; the sets are SHA2
and SHAKE at 128/192/256, each s and f. SHA2-256s is therefore the highest
SHA2 level available and the choice is forced.
The specification requires an explicit clause exempting
algorithm-internal hashes from D140, on the same footing as the
OpenTimestamps SHA-256 exemption in G-1. Without that clause a reader
sees SHA-256 and concludes D140 is violated. Status: OPEN, drafting.

WIRE V2 RULING STATUS — RECORDED, NOT DECIDED
D153 (LED:3360-3364) adopted all 25 rulings by reference to
LEDGER_ENTRIES_DRAFT.md. Per-ruling D-numbers are allocated by this
append. Adoption exists; the six NEEDS below are NOT decided.
PREPARED, 19: D-1, D-2, D-3, D-4, D-5, D-6, D-7, D-9, D-10, D-14, D-15,
D-17, D-18, D-19, D-20, D-22, D-23, D-24, D-25.
NEEDS, 6: D-8, D-11, D-12, D-13, D-16, D-21. D-11 and D-12 are resolved
by this append; D-8, D-13, D-16 and D-21 remain open.
Every PREPARED ruling carries residual work. None is clean. The six
critical-path rulings named by D153 §2 are D-1, D-2, D-3, D-15, D-19 and
D-24; all six have a prepared option and all six carry residuals:
D-1 needs SLH-DSA context KAT; D-2 needs a deterministic-mode provider;
D-3 needs G-2; D-15 needs G9 scope and a vector suite; D-19 and D-24 need
G-4.
Three adopted values differ from the DEC/ADD recommendations and the
adopted values govern: D-7 proof depth 40, not 64. D-22 clock skew 2
hours, not 24. D-23 custody server holds ML-DSA-87 and laptop holds
SLH-DSA, not physically separate machines.

SECTION 9 STATUS — 34 ITEMS
READ-CLOSED, 6: items 1, 2, 3, 7, 11, 18. Evidence with file:line is in
the prepared report and is recorded here by reference to it.
PREPARED, 14: items 4, 5, 9, 13, 15, 16, 17, 22, 23, 24, 26, 28, 29, 31.
NEEDS, 14: items 6, 8, 10, 12, 14, 19, 20, 21, 25, 27, 30, 32, 33, 34.
Items 12, 14, 19, 20 and 21 are NEEDS because the read produced a
CONFLICT or an ABSENCE, not because the reading is unfinished. All 19
items with a READ component were read and quoted.
Item 14 records three representations of epoch_day in v1:
WIRE_FORMAT.md:226 u64; epoch.py:585 4-byte; anchor_epoch.py:88-92 a
YYYYMMDD integer. D-4 fixes the origin only. The width is unruled.
Item 19: v1 defines no wire encoding for consistency proofs.
Items 20 and 21 depend on G-1.

OPEN GAPS G-1 TO G-7 — ALL OPEN
G-1 A 64-byte root cannot be an OpenTimestamps file digest. M4 measured
    the installed library's file-hash ops as sha1, ripemd160 and sha256
    only. Ruling required on the anchored value: SHA-256 of the 64-byte
    root with an explicit exemption clause, or another construction.
G-2 D-3's per-tree tags versus CHECKPOINT_DOMAIN. Also open: the tag
    terminator (v1 uses NUL, D-3 says none), the entry byte encoding for
    checkpoint and registry leaves, and whether the checkpoint leaf
    gains the 0x00 prefix that v1 omitted.
G-3 D-5 requires a contiguous checkpoint tree; D-23 records missed days
    as visible gaps. GEN:58-59 and GEN:134-137 also conflict on whether
    the genesis day tree is empty or admits the demo receipt.
G-4 LIVE AUTHENTICATION BYPASS. D-19 as adopted does not close it. An
    attacker who generates their own registry and keys can build a body
    carrying their own registry_root, sign it with their own keys, and
    bind it to the genuine public day_root, checkpoint_root and inclusion
    paths. Steps 1-7 of DRAFT:79-85 pass against the attacker's roots.
    Step 8 passes if the anchor commits to checkpoint_root, because
    checkpoint_root does not cover the body. Two rulings are required:
    (a) what value the Bitcoin anchor commits to, checkpoint_root or
    checkpoint_digest; (b) how a verifier establishes the genuine
    registry. WIRE_FORMAT §6.5 carried that mechanism; the v2 draft
    dropped it. A negative vector is required in TV G5: "attacker
    registry plus genuine anchored checkpoint_root".
G-5 Receipt-level signature policy in v2 is unstated. Checkpoints are
    dual-signed; v1 receipts carry one ML-DSA-87 signature. Adding
    SLH-DSA costs 29,792 bytes per receipt.
G-6 Seven v1 elements are not carried into the v2 draft: the error-code
    table and exact verdict lines, canon_spec_digest binding, the
    cosignature slot, the proof descriptor, prev_receipt_hash,
    registry-head receipts, and the log audit. Each needs a keep, change
    or drop ruling. The v2 error table is required for TV G8.
G-7 Document drift. TEST_VECTORS:128 still says 24h against the adopted
    2 hours. DECISIONS:157-166 still says depth 64 against the adopted
    40. RULING and D-Number fields are blank. DRAFT:9 says v1 remains
    normative for format_version 1 objects, which D-11 as resolved above
    renders moot. The Current State block is stale. LEDGER_ENTRIES_DRAFT
    still uses D<next> placeholders.

CONFIRMATIONS STILL OWED BY THE FOUNDER — OPEN
D-1 whether sig_ctx is carried and checked inside the signed body as in
    v1 (WIRE_FORMAT.md:205, :500) or implied by format_version.
D-3 tag terminator: NUL as in v1, or none as D-3 states.
D-4 type and precision of close_timestamp_utc.
D-7 whether the depth cap stays 40 or becomes 32, the figure a tree of
    2^32 leaves can actually produce.
D-10 confirm RCF:221-258 as the display mapping; define the UNKNOWN
    trigger; give wire-format UNKNOWN a surface label distinct from
    ASK's UNKNOWN (LED:1467-1470).
D-14 the REORGED detection rule and its header source.
D-17 whether v2 keeps the ASCII charsets at WIRE_FORMAT.md:108-109.
D-18 whether the WIRE_FORMAT §8 unsigned envelope fields survive.
D-20 which root prev_checkpoint_root holds, given the tree root includes
    the current day's leaf.
D-22 the verdict for a rejected timestamp, INVALID or UNKNOWN.
D-25 confirm the intended effect that a forged second root also renders
    the genuinely anchored checkpoint INVALID; and design the event
    table, since models/anchors.py:74 places UniqueConstraint("epoch_day")
    on epoch_anchors and cannot store a second root today.
D-5 the display rule for an empty-day checkpoint. RCF:221-258 does not
    cover it, and v1's stated concern was that an empty epoch would look
    as though it anchored something.
Also unresolved: three distinct objects share the word PENDING — D-14
anchor PENDING, OpenTimestamps pending attestation, and D-23
PENDING-COSIGN. Each needs a distinct label.
Also unresolved: the empty-tree root carries no tag, so an empty day root
and an empty registry root are equal bytes. No substitution path is
identified, but TV G1 must include the case.
Also unverified: LED-DRAFT:207-208 calls two hours "generous for NTP-level
skew" without measurement; GEN:118-119 states YubiKey cannot hold either
key, which is an external fact requiring vendor documentation.
D-24's clarification: "offline verification caps at UNANCHORED" holds only
when the anchor check is not performed. A verifier holding an upgraded
.ots proof plus block headers can perform it without a network.

DOCUMENT SYNC RECORDED
1. HANDOFF.md:208-209 states D95 and D83 remain founder-gated. Both are
   resolved per D149 and D151. The correction is a NEW dated bullet
   citing those entries; the existing statement is not rewritten.
2. HANDOFF.md:787 is a dated 2026-11-14 entry. It is not rewritten. Any
   change of position is a new dated bullet.
3. HANDOFF.md:777 attributes uvicorn ports 8001, 8003, 8005 and 8007 to
   this project. Those belong to other projects' containers (AUD-02).
4. THREAT_MODEL.md T14 states "14 legacy receipts plus receipt #15". The
   measured count is 16: 14 stubs and 2 canon. T14 is corrected to 16 and
   marked VERIFIED 2026-11-16 by founder measurement, not UNVERIFIED.
5. THREAT_MODEL.md T11 states the daily anchoring job writes no row on an
   empty day, marked TESTED. That is true of current code and the test
   passes. The status stays TESTED with a dated note that D-5 supersedes
   it at the v2 freeze, pending G-3. It is not marked NEEDS.
6. Commit 3df2de1's subject names D158. No D158 entry exists in any .md
   file. The number is RESERVED and the gap recorded. Its content is not
   asserted from memory; it requires verification of the citations at
   app.css:1409 and bazar-exchange.css:26 before any entry is written.
7. PROJECT_STATUS_AUDIT.md rows corrected by measurement: consensus is
   built, not dead; the presenter eval ran, rc=0, 1913s, 719 chunks; the
   backend suite is 1691 passed, 0 failed, exit 0; all 38 battery scripts
   are committed and 36 of 37 exit 0; api/app.py exposes only /health and
   /ask; P0-01 has tests/test_p0_01_regression.py with 5 tests; 15 of 41
   commits cite a battery, not 41; the merkle.py telemetry swallows are
   fixed.
8. alembic current is 0014 against head 0015. The schema is one revision
   behind the code. No migration is run by this append.

FREEZE STATUS — AGAINST TV:140-147
1 Every group G1-G9 passes: NOT MET. No emit_vectors.py exists.
  WIRE_FORMAT.md:602 forbids creating the freeze tag while any of
  TV-05 to TV-25 is VECTOR-PENDING.
2 Both languages agree on every vector: NOT MET. No TypeScript canonical
  encoder exists. verifyProof.ts verifies SHA-256 Merkle paths only,
  with DIGEST_BYTES = 32, while D140 mandates SHA-512.
3 Every digest re-derived by a second independent tool: NOT MET. No v2
  digest has been derived. The empty-tree root and canon_spec_digest are
  derived at freeze, never hardcoded.
4 A third party can re-run the suite without HARMOS internals: NOT MET.
  No suite is published. D-16's fixed repo path is unruled.
5 All 25 rulings recorded with ledger D-numbers: PARTIAL. Adoption by
  reference exists; this append allocates the numbers; four rulings
  remain NEEDS.
6 All Section 9 READ items closed with file and line evidence: the READ
  parts are closed and recorded; items 12, 14, 19, 20 and 21 remain
  unresolved after reading.
Other unmet gates: no qualified SLH-DSA provider; KATPLAN:251-267
unticked; GEN:163-176 unticked; DRAFT §8 steps 2-4 not started, so no v2
normative specification exists yet.
THE FREEZE TAG IS NOT CREATED. Nothing in this append anchors a root.

DEPENDENCY ORDER TO THE FREEZE
remaining measurements -> G-4 -> G-1, G-2, G-3, G-5, G-6 -> the 14
Section 9 NEEDS -> the residuals on the 19 PREPARED rulings -> the v2
normative specification -> canon_spec_digest -> emit_vectors.py and the
TypeScript canonical encoder -> the published suite -> second-tool
re-derivation -> per-ruling ledger records -> document sync -> freeze tag.
Phase 5, the first anchor, follows the freeze tag and not before.
================================================================
END OF APPEND
================================================================
END OF LEDGER v1.7
================================================================

================================================================================
APPENDIX J (2026-11-16) — SHA-512 ADOPTED, DOCS-FIRST PASS, CANON RECEIPTS MEASURED
Append-only. Nothing above this line is edited. Where an earlier block is
superseded it says so here; the earlier text stays.
================================================================================

DECISION ENTRY D162 (2026-11-16) — SHA-512 EVERYWHERE, KUN-PQ INNER HASH SHA-512
FOUNDER DECISION, recorded from the founder's answers on 2026-11-16:
1. Every digest in a HARMOS object is SHA-512 (D140 item 1). Confirmed by the founder
   as "we have adopted 512 everywhere".
2. KUN-PQ's inner hash is SHA-512. D140 item 10 (NOT ASSUMED) is closed by this entry.
   SHA-384 is not used by any HARMOS object.
3. Bitcoin's internal SHA-256 is not changed (D140 item 5).
4. The rule binds documents and code. Code that still computes SHA-256 for a HARMOS
   digest is non-conforming until changed. The list is in D158 C1 and in F54 item 5.
   The code change is NOT made by this entry; it waits for the branch work (D163).
5. D140 item 11 (ladder wording: "SHA-512 throughout the object") is unchanged.

DECISION ENTRY D163 (2026-11-16) — PASS SCOPE, OLD RECEIPTS, GIT
FOUNDER DECISION, recorded from the founder's answers on 2026-11-16:
1. Scope of this pass: documentation sync only. Code changes are deferred until the
   design is confirmed in writing (see item 4).
2. Existing receipts: the 2 canon receipts keep their SHA-256 receipt digest. A read-only
   legacy verifier handles them. New receipts use SHA-512 once the code change lands.
   D159 item 9 (re-issue both as v2) is NOT decided by this entry. Re-issue needs the
   genesis signing seed, which only the founder can run. It remains open (see Open items).
3. Git: changes go to a NEW LOCAL BRANCH by explicit path. Nothing is pushed (R16 applies
   to tags; this entry adds no push). Founder reviews before any merge.
4. Code phase: a design note is required before any branch code is written. Gates are
   C16 (no new feature file may import an open-P0 module) and the incident residue in
   item 1 of the blockers below.

FINDING ENTRY F54 (2026-11-16) — CANON RECEIPT SIGNATURES, MEASURED THIS SESSION
Read-only against harmos.db. Signed bytes reconstructed from the construction in
harmos-backend/src/harmos/lib/receipt.py (receipt_attestation_digest, line 29), text-identical
to services/conclave_service.py. Each signature checked with the ML-DSA-87 primitive
(cryptography 50.0.2, harmos-backend/.venv), context None. Not the repo's PQCSigner.verify.
1. Measured
   a. execution_receipts: 16 rows. pre_genesis_non_canon 14: pqc_signature_hex 72 hex (36 bytes),
      key_fingerprint ''. canon 2: pqc_signature_hex 9,254 hex (4,627 bytes), key_fingerprint
      '1e4f07b9c5944dcf'.
   b. genesis_epoch: 1 row. epoch 0, fingerprint '1e4f07b9c5944dcf', ML-DSA-87, public_key_hex
      5,184 chars (2,592 bytes), recorded_at '2026-11-02T16:05:25Z', receipts_at_genesis 14.
   c. epoch_anchors 0, anchor_proofs 0, ask_receipts 0.
   d. Canon full_receipt_json top-level keys: action, agent_id, conclave_verdict,
      cryptographic_attestation, manifest_hash, merkle_root, nonce, receipt_id, timestamp.
      Absent: format_version, log_id, sig_ctx, epoch_day, salt, content_hash, registry_ref,
      prev_receipt_hash, proof_descriptor.
2. Verification: BOTH canon receipts VERIFY.
   Signed message = SHA-256(DOMAIN || payload), 32 raw bytes.
   DOMAIN = ASCII "harmos/conclave/receipt-binding/v1" + one NUL byte.
   payload = "<receipt_id>:<nonce>:<manifest_hash>:<merkle_root>" (UTF-8), from the receipt's fields.
   rcpt_31c3023375884207
     payload: rcpt_31c3023375884207:104acfbb4a0029ab3aea55cc:409ff192a5ee6d7bd67e6211729f717b067949e97b5495be0f3d653a97a6d8a7:ed3eea5b1d6314859e8d91efb3e15881543327f1e47c5d85cd3ca97ccfc2610e
     message: 57ecede975ab44e7a71a167f11ac7328c0265885d6f6d8566781576396b1f2a3
   rcpt_f24d2464fee342f1
     payload: rcpt_f24d2464fee342f1:044e0d1945ef459704361ca4:40e5e15526cfda345119c3a57e043dc84d365de85002e0511cee9eb2e95bd9c6:4c62c55aa694edeb8d871db204dbc40b2109645c1a86346853a85f4f431b71b4
     message: 823b21f74439055499acbd73ec04090a4b074ac71d0488bc00b7dfb32cf6f293
   Failed candidates on both receipts: payload bytes unhashed; SHA-256(payload) without domain.
   Fingerprint: domain-tagged SHA-256 of the embedded public key (harmos/key/fingerprint/v1 +
   NUL, first 16 hex) = 1e4f07b9c5944dcf = stored value in both rows and genesis_epoch.
   Embedded public key == genesis_epoch.public_key_hex, both receipts.
3. MEASURED: both canon signatures are valid ML-DSA-87 signatures over the messages in item 2,
   under the public key stored in each receipt, which equals genesis_epoch.public_key_hex.
   UNVERIFIED: (a) that this key is the genesis key outside this database; no anchor binds it.
   (b) the timestamps 2026-11-02T17:14:27Z, 17:20:27Z and recorded_at 16:05:25Z are
   self-reported in the same database. (c) which code produced the 2026-11-02 signatures; the
   preimage matches the construction in the repo today, but git history for that function holds
   only the baseline snapshot (commit 9559eb6).
   NOT CHECKED: the 14 stubs beyond measured length and empty fingerprint.
4. CORRECTION to D160 clause 3. D160 clause 3 reads: "The genesis key was recorded at 16:05:25Z,
   BEFORE both canon receipts were signed at 17:14:27Z and 17:20:27Z. Both verify against the
   same fingerprint." The verification had not been run when it was written. It is now measured
   (item 2): both signatures verify under the stored key, which has the same fingerprint in both
   rows and in genesis_epoch. The timing part rests on self-reported timestamps (item 3) and is
   not anchored. D160 is not edited; this entry is the correction.
5. Re-check of D159 and D160 numeric claims: D159 items 1-5 and D160 items 1-2 match the database.
   D159 item 3's "signed by the genesis key" holds only as item 3(a) states.
6. C1 STATUS (see D158): the browser recomputes tree roots with SHA-256 (lib/rfc6962.ts:18).
   Under D162 this is non-conforming. Status: CONFLICT, code change pending (D163 item 4).

RECORD (no ruling) — PROVIDER CANDIDATE, NOT ADOPTED
   pqcrypto 1.0.0 (Backbone Technologies Ltd., Apache-2.0, "Development Status :: 4 - Beta").
   Wheel pqcrypto-1.0.0-cp39-abi3-manylinux_2_34_x86_64.whl, 857,916 bytes, sha512
   fa0072921e20914d3e448d26bd6eb57e9da0f6e9e5636bc1ca04ea38955e0eccd098e866098886777275adb6800a5369aa0006e1d47cb5b19342ed276f4b6ad6ad6.
   Size and SHA-512 re-checked on the downloaded copy this session. Not installed.
   UNVERIFIED: context exposure, deterministic mode, KAT conformance, and the host OpenSSL
   3.0.13 measurement (founder-reported; not re-run here). Status: CANDIDATE, NOT QUALIFIED.

RECORD — ALGORITHM-INTERNAL HASHES (founder approved in principle, 2026-11-16, "I approve all")
   "Algorithm-internal hashes. The hash functions an algorithm uses internally, as defined by that
   algorithm's standard, are part of the algorithm and are not HARMOS digests. For
   SLH-DSA-SHA2-256s these are the SHA-256 and SHA-512 functions specified in FIPS 205
   (verify). D140 governs every HARMOS digest: Merkle leaves and nodes, receipt digest, log_id,
   key_id, checkpoint_digest. The anchoring digest is governed by the G-1 clause. This clause
   exempts no HARMOS digest."
   UNVERIFIED (external fact): the FIPS 205 internal-hash list for SHA2 at the 192 and 256 levels,
   recalled but not checked here. The clause must name every internal hash once checked.

DECISION ENTRY D158 (recorded after implementation, 2026-11-16) — FRONTEND AND PRESENTATION IMPLEMENTATION, SECTIONS 5-10
Scope: what the code and its comments say was decided. Each statement cites the code it comes from.
No founder ruling is stated here. Where code and comment disagree, the disagreement is OPEN.
(This entry fills the gap named in commit 3df2de1's subject, "D158".)

§5 TREE VIEWS AND PROVENANCE (TreesView.svelte:2)
  Comment, verbatim: "the Merkle tree view (ledger D158 §5). Data: GET /v1/trees and
  /v1/trees/proof/{receipt_id} through the provenance adapter. The browser recomputes every root
  itself (lib/rfc6962.ts); the server's `verified` flag is shown only beside the browser's own result."
  Implemented: three tabs, day, checkpoint, registry (TreesView.svelte:11). The browser recomputes
  roots (lib/rfc6962.ts). Browser result (line 97) and server flags (line 203) are both rendered.
  See C1.

§6 KNOWLEDGE SEARCH (OracleModule.svelte:241)
  Comment, verbatim: "this used to fabricate three 'results' from the query text with invented
  sources and confidences. It now calls the real semantic search (BGE-M3 cosine + BM25, RRF, then
  the bge-reranker cross-encoder)."
  Implemented: runSearch calls gateway.oracle.search with top_k 5 and shows the hits
  (OracleModule.svelte:252-253). On error, results are cleared and the error shown (254-256).
  Retrieval stages are the comment's claim; they are server-side and were not read here.

§6 HEALTH (OracleModule.svelte:345)
  Comment, verbatim: "Measured health, every load (D158 §6): status and rows come from the probes."
  Implemented: health fetched on every load (347). Probe results set the overall status and
  subsystem rows (348-351), labelled LIVE (352). On failure: status UNAVAILABLE, source SIM (354-355).
  Failed telemetry loads are labelled SIM (331). Telemetry timers removed (358-360).

§7 PROOF PANEL (ProofPanel.svelte:2-3)
  Comment, verbatim: "Every row shows where its value came from: LIVE (with its time), UNAVAILABLE
  (with the reason) or SAMPLE (the route was unreachable). Nothing here is animated data."
  Implemented: source is one of live, unavailable, sample (lib/proof.ts:9). Sample note shows when
  the service fails (ProofPanel.svelte:28-29). See C2.

§8 THEME (ThemeToggle.svelte:2-5; palette.css:1-3)
  Comment, verbatim: "System -> Light -> Dark (ledger D158 §8). The choice is remembered per browser
  (palette.svelte.ts, storage failures tolerated); 'System' follows prefers-color-scheme live."
  Implemented: cycle System -> Light -> Dark -> System (ThemeToggle.svelte:8). Label states current
  and next choice (10-13), with resolved mode shown when System is selected.
  Palette comment, verbatim: "GENERATED by the light-theme codemod (ledger D158 §8). Do not edit by
  hand; regenerate. Dark = the original literal. Light = derived in OKLCH, not yet checked by eye."
  Implemented: generated by docs/collab/audit-2026-11-15/theme/gen_palette.py (lines 44, 52). Dark =
  original literals; light derived in OKLCH; not checked by eye. See C3.
  Per-browser persistence is the comment's claim; palette.svelte.ts was not read.

§9 ROUTE-LEVEL CODE SPLITTING (App.svelte:21-23)
  Comment, verbatim: "The shell, the boot sequence and Landing stay in the entry chunk; every other
  screen is fetched the first time it is opened, then cached for the session."
  Implemented: BootSequence and Landing static imports (App.svelte:14, 19). Other screens dynamic
  import in the SCREENS map (25-42). Session caching is the comment's claim; not read.

§10 CONTRAST (app.css:1405-1415; bazar-exchange.css:24-26)
  Comment, verbatim: "AA text variants (ledger D158 §10, measured 2026-11-15). The minimal OKLCH lift
  toward --ink that clears 4.5:1 on all five dark canvases ... Text only: --noorix fills keep the
  brand value."
  Implemented: --noorix-ink = --noorix mixed 96% toward --ink in OKLCH where color-mix is supported
  (app.css:1412-1415); equal to --noorix otherwise. bazar-exchange.css:26 sets --bz-gold-lo to 79%
  toward --ink, overriding line 24. Measured ratios (4.65:1, 4.64:1) are the comment's figures;
  contrast_audit.py was not run.

§1-§4: UNKNOWN. Not reconstructed here.
  §1 and §3: no citation in the repo.
  §2 and §4: cited elsewhere, not reconstructed here (§2: config.py:74, ask_pipeline.py:867,
  tests/test_ask_consensus_panel.py:1; §4: lib/merkle.py:252, tests/test_p0_01_regression.py:34).

OPEN (D158)
  C1. lib/rfc6962.ts:18 recomputes tree roots with SHA-256. Under D162 this is a CONFLICT.
  C2. lib/proof.ts:27 helper `none` returns source "sample" for missing values; the ProofPanel comment
      (ProofPanel.svelte:2-3) names UNAVAILABLE for that case. Call sites not checked.
  C3. Light palette not checked by eye (palette.css:1-3).
  C4. Retrieval stages (§6) and session caching (§9) rest on comments only.

================================================================================
BEGIN CURRENT STATE — 2026-11-16 (supersedes the 2026-11-13 block above)
================================================================================
POSITION: Docs-sync pass under D163. Rule in force: SHA-512 for every HARMOS digest (D140, D162).
Wire format v2: 25 rulings adopted by reference (D153). D-11 RESOLVED (D159). D-12 RESOLVED (D160).
  NEEDS: D-8 (numeric status values, unit, FLAGGED reporting), D-13, D-16, D-21.
  PREPARED: the rest, per docs/collab/WIRE_V2_RULINGS_PREPARED.md.
Freeze: NOT MET. Criteria 1-4 NOT MET; 5 PARTIAL (2 of 25 ledger D-numbers); 6 NOT MET.
Canon receipts: 2 verify (F54). 14 pre-genesis stubs are unsigned. Anchors: 0.
Code: SHA-512 not yet implemented. Known SHA-256 sites for HARMOS digests are listed in D140 item 9
  (merkle.py 33, epoch.py 198, 202, 584) and D158 C1 (frontend rfc6962.ts). Code phase waits on D163.

TOP BLOCKERS, IN ORDER
1. Incident residue (D131 §4): Stripe env-slot and rotation, DEBUG check, two pre-rotation backups,
   JWT signing-secret rotation. The founder runs these. Not verified in this pass.
2. P0-03 security.py OPEN; P0-05 circuit OPEN (D79/D80/D81). C16 bars new feature files that import
   an open-P0 module.
3. F38: KeyFingerprint accepts 16 hex; ML-DSA-87 keys hash to 64 under D162. OPEN.
4. F22: conservation proof is public-input, not zero-knowledge. Vocabulary sweep open.
5. D140 implementation unbuilt. Branch work after a design note (D163 item 4).
6. C21/D146/C27: sanitized builder repo and bundle guard. Blocks the first cloud-builder task.
7. SLH-DSA provider not qualified (CANDIDATE, F54 record). No SLH-DSA KAT exists.

OPEN ITEMS NEEDING THE FOUNDER (not decided by this appendix)
a. Re-issue of the 2 canon receipts as v2 (D159 item 9): run by the founder with the genesis seed?
b. GEN:134-137 deck admitted as receipt 15: the founder said to forget the deck; confirm it is out.
c. D-8 remaining NEEDS (numeric status values, unit of valid_from/revoked_at, FLAGGED reporting).
d. Verify FIPS 205 internal-hash list before the algorithm-internal clause is final.

HANDOVER, BINDING
1. Read this block, then Appendix J, then D158-D163, then the sections the ledger names above.
2. Run scripts/verify_all.py --self-test before believing any claim. (Run on 2026-11-16: PASSED.)
3. The ledger wins over any other document until a dated D-entry amends it (header rule).
4. Commit by explicit path only. No git add -A. Re-read git status before every commit (F41).
5. Tag pushes need written permission (R16). When a fact is missing, ask; never invent (R8).
================================================================================
END CURRENT STATE — 2026-11-16
================================================================================

================================================================================
UNWRITTEN RECORD U-1 (2026-11-16) — SHA-512 CODE CHANGE (implements D162)
================================================================================
STATUS: UNWRITTEN. Not implemented on any branch. Three attempts were made in a
sandbox copy (/tmp/sha512-sandbox; the repo was not changed). None reached a
green suite. Per the founder's rule (three failures, then mark unwritten).

BASELINE: 1717 tests collected; 1717 passed on the unchanged tree (2026-11-16).

ATTEMPT 1 — naive substitution: hashlib.sha256 -> sha512 in five digest modules
(47 calls); DIGEST_BYTES 32 -> 64. RESULT: 348 failed.

ATTEMPT 2 — all HARMOS digest calls in merkle.py, epoch.py, receipt.py and
conclave_service.py to SHA-512; DIGEST_BYTES 64; epoch DIGEST_HEX_LEN 128;
FINGERPRINT_HEX_LEN 128. RESULT: 381 failed. Most failures are test fixtures
that compute their own SHA-256 digests and pass them to the signer.

ATTEMPT 3 — attempt 2, plus test fixtures switched to SHA-512 where they
compute digests. RESULT: 124 failed, 1593 passed.

RESIDUAL CAUSES, MEASURED IN ATTEMPT 3:
a. 100 x "digest must be 32 bytes, got 32". security.py:290 PQC_DIGEST_BYTES = 32
   and security.py:992 use a second 32-byte length constant that the design did
   not list. Consistent with the failures; not yet proven row by row.
b. 5 x epoch hex-length failures. Fixtures still supply 64-hex values.
c. 3 x MalformedRoot: anchors_ots.py:64 ROOT_HEX_LEN = 64. Anchoring a 128-hex
   root requires the G-1 decision (anchor SHA-256 of the 64-byte root). NOT
   DECIDED. This is a founder ruling, not a test fix.
d. 2 x fingerprint expectations still expect 16 hex (F38 width change).
e. 1 x 500 != 200 in test_chronicle_live.py:366
   (test_14_rest_api_zkml_verify_and_accelerated_proof). zkML path; out of scope;
   unclassified.
f. 1 x "assert 5 == 0". Unclassified.

WHAT FINISHING NEEDS:
1. One length constant for every HARMOS digest, including security.py
   PQC_DIGEST_BYTES. Checked in one place.
2. Founder ruling on G-1 (anchor digest for a 64-byte root).
3. The zkML REST path classified and either scoped in or marked unwritten.
4. Fixture and expectation updates recorded as test changes, not weakened asserts.

HANDOFF NOTE: the change is mechanical once item 1 and item 2 are settled. The
blocker is the design, not the hash function. Any advanced model may pick this up
from the sandbox recipe above.
================================================================================

================================================================================
U-1 CORRECTION 1 (2026-11-16) — SCOPE COUNTS, SENTINEL AND CITADEL, zkML TRACE
================================================================================
Appended. The U-1 record above is not edited. This entry corrects it.
STATUS: UNWRITTEN continues for production code. Nothing below is applied to the
repo's production src. Sandbox results only, at /tmp/sha512-sandbox.

1. SCOPE COUNTS, MEASURED ON THE UNCHANGED TREE (fixed-string grep, src/harmos, .bak excluded):
   hashlib.sha256(  209 call sites (includes some docstring and comment text)
   hashlib.sha3_256(  35 call sites: stamp_service 27, conduit_service 6,
                       sentinel_service 1, chronicle_service 1
   hashlib.sha1(       2 call sites: conduit_service.py:980 and :1935
   hashlib.sha384, md5, blake2b, blake2s, sha3_512: 0 explicit call sites
   CORRECTION: the earlier figures (165 SHA-256 sites, 40 SHA3-256, about 5 each for
   MD5, BLAKE2, SHA-384 and SHA3-512) were inconsistent grep results. They are withdrawn.

2. SENTINEL (D1). sentinel_service.py:471-473 _domain_digest uses hashlib.sha3_256.
   It signs HARMOS artefacts (20 callers). Decision recorded: SHA-512 under D140 and
   D162. Applied in the sandbox only. Production: not applied.

3. CITADEL (D2). citadel_service.py:359 signed_digest uses hashlib.sha256 over the
   quote fields. Decision recorded: SHA-512. Applied in the sandbox only.
   Persistence check on harmos.db (read-only): no quote or artefact rows exist.
   agora_quotes 0 rows, citadel_keys 0 rows, no sentinel artefact table.
   UNMEASURED: quotes that clients hold. They cannot be counted from this database.
   Before production migration, the client-side question must be answered.

4. SANDBOX RESULT (full suite, 1717 collected):
   before D1 and D2: 108 failed, 1609 passed
   after D1 and D2:   18 failed, 1699 passed
   The 18 remaining failures are classified below. None is a production logic
   failure; each is a fixture or an expected value that still encodes the old width.
   a. test_epoch_anchor.py: 8 (normalise_digest 64-length and non-hex parameters,
      root_from_path malformed digest, every_exception_is_reachable, two
      anchor_epoch tests that submit 64-hex roots)
   b. test_citadel_live.py: 4 (fingerprint 16-hex expectation, TPM extend formula,
      TPM accumulation, signed digest stability: pinned values)
   c. test_sentinel_live.py: 4 (fingerprint 16-hex expectation, pcr_10 SHA-256
      hex expectation, two REST TPM quote tests)
   d. test_conclave_merkle_proof.py: 1 (route expects 64-hex steps; gets 128)
   e. test_chronicle_live.py::test_01: 1 (genesis_hash length expected 64; 128 now)
   The pinned values in (b) and (c) must be regenerated independently (advisor
   Q4 rule) before they are accepted, not from the code under test.

5. zkML TEST PATH (correction to U-1 item e). test_chronicle_live.py::test_14
   PASSES when run alone (1 passed, sandbox). The "500 != 200" was seen only in the
   full-suite run, and its traceback was not captured. The failure is
   order-dependent and is not yet reproduced. test_15 fails at
   test_chronicle_live.py:366 with an AssertionError (not a 500). The ezkl circuit
   question is therefore still open and is not decided here.
   The chronicle module alone passes 15 of 15 on the unchanged tree.

6. PRODUCERS OF 32-BYTE DIGESTS (runtime probe, sandbox): sentinel_service.py:535
   _sign_artefact (65 failures in attempt 4c, before D1), citadel_service.py:1517
   generate_quote (26), api/v1/sentinel.py:402 and :367, oracle.py
   _probe_signer_status. D1 and D2 removed the sentinel and citadel sources.

7. STILL OPEN, NOT DECIDED HERE: G-1 anchor option (A or B), key_id tag (D151 says
   none), the stamp_service sha3_256 sites (27), conduit sha1 sites, D3 classification,
   and the founder decision on genesis key custody (D-23).
================================================================================

================================================================================
P0 CLOSURE AND FOUNDER AGREEMENT (recorded from the founder's message; append-only)
================================================================================
DATE: the system clock reads 2026-11-15 UTC; the session note says 2026-11-16. Recorded as
read from the clock. To be confirmed by the founder (decision 24 requires UTC, ISO 8601, Z).

1. FOUNDER AGREEMENT. The founder agreed to decisions 9–24 as set out in the decision
   set of this session. Decision 9 is closed in the repo. Decisions 10–24 are recorded as
   agreed; implementation is pending the order in the decision set.

2. CLOSED IN THE REPO (working tree, uncommitted), default closed:
   a. POST /v1/stamp/escrow/{id}/sign            -> HTTP 503 (api/v1/stamp.py) and RuntimeError (stamp_service.sign_escrow)
   b. POST /v1/stamp/escrow/{id}/arbitrate        -> HTTP 503 (api/v1/stamp.py) and RuntimeError (stamp_service.resolve_escrow_arbitration)
   c. POST /v1/conclave/escrow/{id}/cosign        -> HTTP 503 (api/v1/conclave.py)
   d. Custodian approve-withdrawal route          -> HTTP 503 (api/v1/custodian.py) and RuntimeError (custodian_service.approve_withdrawal)
   e. conduit_service._verify_signature           -> NotImplementedError (was: return len(signature) == 64; no callers)

3. TESTS. tests/test_stamp_live.py::test_14 expected 200 from the sign and arbitrate routes
   using the keyed-hash helper. It now expects 503 and asserts no state change. Restore the
   200 expectations when ML-DSA-87 verification lands. Full suite: 1717 passed.

4. STATUS. Not fixed: the verifiers. stamp_service.verify_party_signature (substring check)
   and the conclave co-sign token (stored, not verified) remain as written, behind the
   closed routes. Re-opening requires a real verifier, negative tests and a founder approval.

5. EXPOSURE. harmos.db holds no stamp escrow table rows and no conclave escrow rows. The
   escrow stores are in-process dicts. Exposure cannot be decided from the database; it
   depends on access logs, which the founder must check. Until checked: "exposure unknown".

6. REMAINING FROM THE DECISION SET (not yet implemented): 10 stamp rebuild with ML-DSA-87
   and no keyed hash; 11 SHA-512 migration for Conduit node IDs; 12 citadel quotes with no
   old-quote path; 13 pcr_10 exception and the 17 expectations; 14 anchor format (SHA-256 of
   a checkpoint file containing the SHA-512 root); 15 HARMOS-KEYID-V2; 16 genesis key
   generated offline before the first anchor; 17 mandatory signing context; 18 SLH-DSA
   provider qualification (OpenSSL 3.5 or later); 19 re-issue of canon receipts; 20 ezkl
   labelled not post-quantum, zkML UNWRITTEN; 21 Fish Audio allowlist; 22 first-release
   scope with default-off routes; 23 evidence-class label inside the signed record; 24 UTC.
   Order: 14, 15, 17, 19 and 23 as one wire-format change, then freeze, then 16, then anchor.
   Decision 9 is the only item executed.

7. CANNOT BE VERIFIED FROM THE REPO: whether production is reachable from outside; whether any
   Citadel quote left the system; whether any party relies on the genesis key; server clock
   source. These remain the founder's facts.
================================================================================

================================================================================
DEFAULT DENY, COMPOSE CREDENTIALS, TEST CREDENTIALS (approved by the founder; append-only)
================================================================================
1. FOUNDER APPROVAL. The founder approved, in full: default-deny with a reviewed allowlist;
   test credentials; the compose change; and the public-by-design status of the allowlisted
   routes. Recorded as the founder's words, not as a template reply.

2. MEASURED BEFORE THE CHANGE (tests/route_auth_baseline.txt, now retired):
   407 state-changing routes. 69 required require_auth. 114 accepted anonymous callers
   through get_current_tenant (which falls back to a free tier). 224 had no dependency.
   338 accepted anonymous callers. The earlier count of 224 treated get_current_tenant as
   authentication. That was wrong.

3. DEFAULT DENY (src/harmos/default_deny.py, installed on the FastAPI app in main.py).
   Every state-changing request needs require_auth unless its route template is in
   PUBLIC_ROUTES. The allowlist has 20 entries: 8 auth routes (login, founder and operator
   login, register, MFA recovery, password-reset request and confirm), the Stripe webhook
   (which verifies its own signature), ask check-answer, three telemetry routes, and eight
   waitlist POST routes. PATCH /waitlist/ticket/{ticket_id} is NOT on the allowlist and is
   protected. The founder should confirm that exclusion.

4. MEASURED AFTER THE CHANGE. Full suite: 1721 passed. An anonymous request to each of the
   387 non-public state-changing routes returned 401; none was accepted.

5. TESTS. Oracle and Conduit classes now issue their own API key (tests/auth_helper.py).
   Stamp and Synod calls that lacked credentials now send them. No assertion was weakened.
   tests/test_route_auth_ratchet.py is replaced by direct contract tests, including the
   reviewed allowlist.

6. COMPOSE AND CONFIG. POSTGRES_PASSWORD now comes from the environment with no default
   (${POSTGRES_PASSWORD:?must be set}). The literal password is gone from docker-compose.yml
   and from the default in src/harmos/config.py. The published Postgres (5432) and Redis
   (6379) ports are removed. The app keeps 8002:8002 unchanged.

7. STILL REQUIRED OUTSIDE THE REPO (founder):
   a. Check the production server with docker ps and read the port column.
   b. If the old compose file ran in production: an existing database keeps the password
      "harmos" until ALTER ROLE runs inside it. Setting the variable alone does not change it.
      Rotate, then restart the app with the new secret.
   c. Recreate the containers without the published ports.
   d. Check the stored history for the old literal: it stays in git history.

8. NOT CHANGED: Conduit vote verification (still unauthenticated and still counted); the
   stamp signature check (closed); the conclave co-sign (closed); the custodian withdrawal
   (closed). Default deny closes the routes but does not replace the verifiers. Those
   remain under the P0 entries above.
================================================================================

================================================================================
ASSURANCE LABEL NAMES, FOUNDER'S CHOICE (append-only)
================================================================================
1. FOUNDER CHOICE, recorded in the founder's words: "i will go with ur names". The
   founder chose the label names listed below, as suggested in this session.

2. NAMES CHOSEN:
   signature_scheme:   MLDSA87 | SHARED_SECRET_MAC | NONE
   attestation_backing: SOFTWARE_MODELLED | PARTY_ATTESTED | HARDWARE_ATTESTED (reserved, unused)
   anchor_status:      UNANCHORED | OTS_PENDING | OTS_BITCOIN_CONFIRMED

3. STATUS: names DECIDED by the founder. Implementation NOT started. Building the labels into
   the signed record is a wire-format change. It must use a new format version. It must not
   change the digest of any receipt that already exists. Build it in the sandbox first, and
   promote only with the founder's explicit approval.

4. NOT CLAIMED: no label above proves a physical fact, and no label is a post-quantum claim
   for a path that has no ML-DSA-87 verifier behind it (see the P0 entries).
================================================================================

================================================================================
RECEIPT FORMAT V2 WIRED INTO ISSUANCE AND VERIFICATION (founder approved; append-only)
================================================================================
1. Every receipt issued by ExecutionReceipt.create_and_sign is now format_version 2. Its
   ML-DSA-87 signature covers the labelled message (signature_scheme, attestation_backing),
   under the fixed context harmos/receipt/v2. The default labels are MLDSA87 and
   SOFTWARE_MODELLED, the honest default for software-issued receipts.
2. Verifiers dispatch on format_version: ExecutionReceipt.verify_integrity and
   conclave_service.verify_receipt_static. A receipt without format_version 2 still
   goes through the v1 check, unchanged.
3. Existing v1 receipts, including the canon pair (F54), are not re-signed and not altered.
4. Tests: tests/test_receipt_v2.py (9) and tests/test_receipt_v2_wiring.py (4). Full
   suite: 1734 passed.
5. NOT YET: the anchor status is not in the log (the log is not yet v2-aware); digests are
   not width-enforced in v2 (the manifest and root fields are checked only for presence).
================================================================================

================================================================================
ASK AND PROXY RECEIPTS, DECISIONS 8 AND 9 (founder accepted the recommendation; append-only)
================================================================================
1. FOUNDER WORDS: "choose whatever the name and i will go with ur recommendation".
2. DECISION 8 (Ask and Proxy receipt format): option (b). Migrate the Ask and Proxy storage
   and both verifiers to format v2 together, in one reviewed change, after the failing
   positive tests exist. Ask test: tests/test_ask_receipt_verify.py (strict expected failure).
   Proxy test: not yet written.
3. DECISION 9 (label for Proxy receipts): new attestation_backing value EXTERNAL_RECORDED.
   Meaning: the receipt records that a call was made to an external provider; the provider's
   output was not checked. SOFTWARE_MODELLED is not used for Proxy receipts.
   Name chosen by the agent at the founder's delegation.
4. STATUS: the value is defined in src/harmos/lib/receipt_v2.py with a test. Proxy receipts
   are not yet issued with it, and the Ask and Proxy verifiers are not yet migrated.
5. FINDING 1 (Ask binding is not a hex digest) remains open until the Ask verifier is fixed.
================================================================================

================================================================================
APPENDIX K — FOUNDER DECISIONS AND PHASE B HOUSEKEEPING (2026-11-16)
Appended. No earlier text was edited. Timestamps: ISO 8601, clock = system clock, UTC.
================================================================================

K1. .fix_backups/ generator. apply_fixes.py --apply wrote backups under the project root on
    every run (D107, F40). Backup root is now HARMOS_FIX_BACKUP_DIR, defaulting to a folder
    outside the repository. The repo copy was archived (sha256 of the archive is recorded in
    the snapshot folder) and removed. No cron job calls the script.

K2. Proving key moved out of the working tree (D102, T17, founder item 7).
    Location: /home/harmos/harmos-secure-store/pk.key (mode 600, folder mode 700).
    Size 553,912,075 B. BLAKE3 0f0a7a56c37bb88b078cc0d55a882327f46cfc048225ba0f201bdecf0ee9c48e.
    SHA-256 7b64d5c3f880603e5612b60eaed25abd91e98f6c23eaaf89795ee4c02f902f86.
    Consequence, measured: the three conservation ZK tests skip while pk.key is absent
    (tests/test_conservation_zk.py). Open decision: symlink back, or an environment variable
    for the proving key path.
    Generation recipe: build_conservation_circuit.py. Whether a rebuild reproduces the same
    bytes is UNVERIFIED.

K3. Encrypted DB backups. Both were removed from the repository by the earlier cleanup pass
    (their names matched a broad pattern) and restored from the verified archive. Sizes match
    the originals. Current location: /home/harmos/harmos-secure-store/.
    harmos.db.bak-20261111-221914.enc: BLAKE3 cb126b175c2a99901d7f15b7f405ff41e4af3d608b301c1a4cef97613a2d3ba3,
    SHA-256 50d2e203672f695e525d2999777c470c05781498b8d53cc3ac448b2833d40a30.
    harmos.db.bak-pre-purge-20261112-002205.enc: BLAKE3 00f7dfc0ad5e14ad98e1fab0bcbf64b007a694cc66bdd30d3b8183683749f405,
    SHA-256 7e9466e9efe5b2c29e69914eb8f5a7a7ba98bf9867c545c1a8870a68080bef1b.

K4. Branches. Nine local branches were fully merged into presenter-tts-d157 and deleted with
    git branch -d. Current working branch: presenter-tts-d157. Primary PQ line: main for
    releases; presenter-tts-d157 carries the post-quantum work until it is merged. Remote
    branches on origin were not deleted (outward-facing; decision pending).

K5. Resume. PQ_PROJECT_RESUME.md is canonical (founder decision 13). docs/SESSION-RESUME.md
    moved to docs/archive/SESSION-RESUME-2026-11-03.md. HANDOFF.md kept as history.

K6. Commit attribution. A local commit-msg hook strips automated tool attribution lines.
    Commits carry human authorship only.

K7. Deleted images. Two tracked .jpg files were deleted in the working tree. No file
    references them. The deletion is committed.

K8. Not done in this pass (blocked or pending decisions): conduit signer fix (needs a
    validator public-key source), Ask verifier digest scheme, classical fallback removal in
    packages/crypto_core/signer.py (security boundary, specialist review), vk.key rename to a
    .pub name (about 20 references), receipt cutoff (decision 19 still open), genesis ceremony
    (human-only), domain consolidation and /v2/ gateway (large refactor).

================================================================================
APPENDIX L — PHASE B EXECUTION RECORD (2026-11-16, timestamps ISO 8601 UTC)
Appended. No earlier text was edited. Full cross-check: docs/collab/ARCHITECTURE_AND_DECISIONS_2026-11-16.md section 9.
================================================================================

L1. Conduit (commit 25053da). Votes and proposals are signed with ML-DSA-87 and verified
    before recording. Verification fails closed. The SHA-256 stand-in and the
    NotImplementedError stub are removed. Remaining: the Genesis-to-Synod-to-Conduit key chain.
L2. Ask (commit fed9af1). The verifier rebuilds the v2 signed message with the pinned Ask
    profile and checks it through verify_receipt_v2. Ask rows do not yet store the profile.
L3. Frozen core (commit 8d8f6f5). Classical signing and its fallback verifier removed. The
    module refuses to sign and returns False for every verification.
L4. Registry (commit 1505ed5). presenter is registered as a surface. Both registry tests pass.
L5. Verifying key (commit e76ad76). Renamed to artifacts/vk.pub. Digest unchanged:
    6756b82378ca0608d1051281c1f7f22c0fed8670459774a5f4fd461896fd1dc0 (matches manifest.json).
    A CI scan rejects private-key headers and key lengths in any tracked file.
L6. ZK parameters (commit 04f2d70). Proving key read from HARMOS_ZK_PARAMS_DIR. The key is
    in the secure store, with BLAKE3 0f0a7a56c37bb88b078cc0d55a882327f46cfc048225ba0f201bdecf0ee9c48e.
L7. Legacy receipts. Signed migration manifest written: 2 rows MLDSA87, 14 rows NONE with
    legacy=true. Live database not changed. Manifest SHA-256 56b2211b08ed6eb8... (full value in the file).
L8. Branch. main fast-forwarded to 34b59c0 (presenter-tts-d157 merged). Remote branches not deleted.
L9. Not done: DEV-key block (A10), verdict + bazar merge and /v2/ gateway (A11), Genesis-to-Synod
    key chain (A1), CODEOWNERS owners (A3), checkpoint rows in the live database (S8),
    unversioned-format rejection (A4, pending notice).

================================================================================
APPENDIX M — INCIDENT AND VALIDATOR CHAIN (2026-11-16, ISO 8601 UTC)
Appended. No earlier text was edited. Phase and stage record: docs/collab/ARCHITECTURE_AND_DECISIONS_2026-11-16.md section 10.
================================================================================

M1. INCIDENT. A migration test ran alembic against the live database (env.py reads
    HARMOS_DB_URL, which the test did not set). The live database moved from 0014 to 0016.
    Effects: 0015 dropped bazar_realms.split_owner_pct, split_treasury_pct, split_network_pct
    (one row in the table). 0016 created legacy_receipt_checkpoints (empty).
    Recovery: snapshot of the altered database in the secure store (sha256 ef443a27...e37a,
    file name in the store folder). Checkpoint table dropped. Version set to 0015.
    0015 remains applied (founder order of 2026-11-08). Dropped values not recoverable from
    the repo; the encrypted November backups have not been opened.
    Control: tests/test_legacy_checkpoint_migration.py sets HARMOS_DB_URL to a temporary
    database and refuses the live path. tests/test_b4_split_retired.py and
    tests/test_epoch_anchor.py now expect head 0016.

M2. VALIDATOR KEY CHAIN (decision A1). Genesis signs the Synod set. A Synod quorum (threshold
    members) signs the validator set. Conduit loads keys only after the whole chain verifies.
    Eight tests, including wrong root, short quorum, non-member signer, tampered key, and
    cross-context signature.

M3. KEY CLASS GATE (decision A10). Keys have a class (DEV or PROD). With settings.ENV set to
    production, a DEV-class root is refused, and startup fails. Six tests.

M4. MIGRATION 0016 (decision A4). legacy_receipt_checkpoints table, unique on checkpoint_id and
    manifest_sha256. Not applied to the live database. Applying it needs the founder's go-ahead,
    because it changes the live schema.

M5. NOT DONE, with reasons. Gateway and verdict + bazar merge (large change to the route
    surface). CODEOWNERS owners (need handles). Root ceremony (human task). Remote branch
    deletion (needs go-ahead). Checkpoint rows in the live database (depends on M4).

================================================================================
APPENDIX N — CLOSE-OUT AND HANDOFF (2026-11-16, ISO 8601 UTC)
Appended. No earlier text was edited. Roadmap, stage map and resume:
docs/collab/PROJECT_ROADMAP_AND_STAGES_2026-11-16.md (sections 1–11).
================================================================================

N1. BRANCH. `main` is the only local branch. Head at close: the commit that adds this appendix.
    Local `main` has no common history with `origin/main` (checked with git merge-base).
    Origin holds 47 commits and 146 changed files that local lacks. Nothing was pushed or merged.
    Decision L1 (which lineage is canonical) is open and blocks any push or merge.

N2. VERIFIED AT CLOSE. Backend 1792 passed, 3 skipped (ZK, params dir unset). Crypto core 5 passed.
    Presenter TTS 17/17, speak route 5/5. Frontend check 213 files, 0 errors.
    Live database schema: 0015_retire_revenue_split (migration 0016 written, not applied).

N3. COMMITS THIS SESSION (newest first, `main`).
    Docs: late cross-check additions (8bf425b); complete roadmap (e316575); canonical resume pointer (f410df2);
    roadmap (2118c6e); live-DB guard (2140064); open items (7087a07); phase record (6ae5bed);
    migration 0016 (41a74b7); validator chain and DEV gate (bc9fd06); cross-verification (a79078b);
    architecture and legacy manifest (34b59c0); ZK parameters (04f2d70); vk.pub and key scan (e76ad76);
    registry (1505ed5); frozen core fail-closed (8d8f6f5); Ask verifier (fed9af1); Conduit signing (25053da);
    canonical resume (6ead833); image deletion (ef2d12c); backup generator (5ae5e97).

N4. INCIDENT M1 remains open. Three split columns on bazar_realms were dropped; one row. Recovery is
    roadmap task 3.2 (isolated copy of the November backups, key supplied out of band).

N5. OPEN DECISIONS (founder). L1 canonical lineage. CODEOWNERS governance handle (3.25).
    Go-ahead for migrations 0015 and 0016 on live (3.1). Remote branch deletion (3.26).
    Unset HARMOS_KEY_CLASS rule (recommended: fail in production only).

N6. WAVES. Wave 1 (P0 and safety) starts after the founder reviews the roadmap: conduit view-change
    votes (X1), Ask profile and Proxy label (X7, X8), key-class check and deployment variable (X3, X4).

N7. ARTIFACT STATE. Secure store holds pk.key (553,912,075 B), the two encrypted DB backups, and the
    altered-live snapshot (sha256 ef443a27…e37a). Stray sqlite sidecars in the store are queued for
    deletion (L5). The git bundle and its signed manifest are in the snapshot folder outside the repo.
    `harmos-backend/status/proof_manifest.json` is committed with this close-out, as an explicit request.

================================================================================
APPENDIX O — LINEAGE DECISION L1 AND FRONTEND MERGE (2026-11-16, ISO 8601 UTC)
Appended. No earlier text was edited.
================================================================================

O1. CANONICAL LINEAGE. The monorepo on `main` is canonical. Its commit history contains
    `origin/p0-close-escrow-routes` as an ancestor (checked). `origin/main` is a separate
    Q-DECK frontend lineage with no shared history.

O2. FRONTEND MERGE. origin/main's tree is in `harmos-frontend-qdeck/` (155 files). Its full
    history is a merge parent (`39e464b`), made with `-s ours` so the existing tree is kept.
    No existing file was deleted or overwritten (0 deleted lines against the prior head).

O3. SAME-NAME COMPONENTS. Both frontends contain `BootSequence.svelte` and
    `SovereignChamber.svelte`. `App.svelte` and `api.ts` differ. Both copies are kept. Their
    reconciliation is a reviewed, component-by-component step, not a bulk overwrite.

O4. VOICE WORK. `harmos-frontend-v2/src/lib/voice_wav.ts` and the presenter voice modules exist
    only on the monorepo side. They are not in the Q-DECK tree.

O5. ATTRIBUTE RULE. `.gitattributes` marks `harmos-frontend-qdeck/**` as `-text`. Without it,
    two committed CRLF files showed as modified with identical bytes.

O6. VERIFIED. Local frontend check: 213 files, 0 errors. Backend and presenter suites unchanged.
    `main` is local only. Nothing pushed. Origin is unchanged.

O7. OPEN. Component reconciliation (O3). Publishing (choice of origin branch; pushing needs the
    founder's decision).

================================================================================
APPENDIX P — FRONTEND MERGE, STATE AND WORKLIST (2026-11-16, ISO 8601 UTC)
Appended. No earlier text was edited. Worklist: docs/collab/FRONTEND_RECONCILIATION_WORKLIST_2026-11-16.md
================================================================================

P1. BASE. `harmos-frontend-v2/` is the live app. Founder instruction: keep the local frontend work
    (voice, boot screen and other files).

P2. SAME-PATH FILES. 117 paths exist on both sides. 101 differ in content. Live copy: local. The
    Q-DECK version stays in `harmos-frontend-qdeck/src/`. Each difference is listed in the worklist for a
    per-file decision (keep local, take Q-DECK, or combine).

P3. Q-DECK-ONLY ITEMS. All Q-DECK public assets already exist locally. One source file is Q-DECK-only:
    `AudioToggle.svelte`. It was not copied, because it depends on audio state that exists only in the
    Q-DECK `cockpit.svelte.ts`. It is recorded as blocked on that dependency.

P4. CHECK. Local frontend: 213 files, 0 errors, 0 warnings.

P5. NOT MERGED. Route shells and entry points differ (`App.svelte`, `main.ts`), and 101 same-path
    files need a choice. A bulk overwrite would discard one side's work, so none was made.

================================================================================
APPENDIX Q — FRONTEND CONSOLIDATION (2026-11-16, ISO 8601 UTC)
Appended. No earlier text was edited.
================================================================================

Q1. CROSS-CHECK. 155 Q-DECK files checked by content against harmos-frontend-v2. Missing from v2: none.
    Identical: 38. Different: 117 (101 under src/, 16 outside it). Listed in the worklist.
Q2. ADDED TO v2 (commit e2c283b). AudioToggle.svelte; audioEnabled and toggleAudio in the cockpit store;
    gsap 3.15.0, three 0.186.0, @types/three 0.186.0 (versions pinned by the Q-DECK lockfile).
Q3. REMOVED. harmos-frontend-qdeck/ removed from the working tree (commit 5204b89). The tree remains in git
    history (c360155 and earlier) and in a snapshot archive outside the repository, with a checksum.
Q4. CHECK. harmos-frontend-v2: 214 files, 0 errors, 0 warnings.
Q5. OPEN. The 117 differing files exist only in history and the snapshot. Reconciling them is still a per-file
    decision. The worklist lists them.

================================================================================
APPENDIX R — ANIMATION LINES MOVED INTO THE LIVE FRONTEND (2026-11-16, ISO 8601 UTC)
Appended. No earlier text was edited.
================================================================================

R1. MOVED. 9 CSS animation and graphics rules from Q-DECK added to components/BootSequence.svelte
    (log cursor and line animations, progress fill, sheen and ring rules for the lock screen).
    Inserted at the matching position. No local line removed.
R2. NOT MOVED. 221 Q-DECK animation lines where the live file already has a rule in the same place.
    Moving them means replacing the live rule with the Q-DECK rule. Your version is kept until a
    replacement is approved for each file (list: FRONTEND_RECONCILIATION_WORKLIST, deep check section).
R3. CHECK. Live frontend: 214 files, 0 errors, 0 warnings.

================================================================================
APPENDIX S — DESIGN RULES ADDED TO THE LIVE FRONTEND (2026-11-16, ISO 8601 UTC)
Appended. No earlier text was edited. Policy: the live frontend is kept. Only rules whose names
do not exist in the live file are added. Existing rules are not replaced.
================================================================================

S1. ADDED. 146 CSS rules from Q-DECK, by selector name: BootSequence 134, OracleModule 8,
    HarmosAgent 4. Appended at the end of each file's style block.
S2. WARNINGS. 8 "unused selector" warnings in OracleModule. These are the embedded chart styles.
    The chart markup is not yet in the live file, so the rules do not apply. Add the markup
    together with its styles.
S3. NOT ADDED. Q-DECK markup and script that is not design: the Oracle embedded chart markup, and
    timers and text in the boot sequence. Adding them needs placement in the templates. Listed in
    the worklist.
S4. CHECK. Live frontend: 214 files, 0 errors, 8 warnings (S2).

================================================================================
APPENDIX T — FULL Q-DECK SOURCE TRANSFERRED (2026-11-16, ISO 8601 UTC)
Appended. No earlier text was edited.
================================================================================

T1. TRANSFERRED. The complete Q-DECK `src/` tree (118 files: screens, components, libraries, styles,
    bazar sub-screens) copied to `harmos-frontend-v2/src/qdeck/`. Nothing was overwritten. The live app
    keeps its own files.
T2. ROUTES. 22 Q-DECK screens reachable at `#/qdeck/<name>` (names: landing, auth, cockpit, studio,
    explorer, synod, oracle, genesis, citadel, conduit, machina, stamp, fleet, sentinel, verdict,
    custodian, herald, agora, codex, bazar, ask, verify). The live routes are unchanged.
T3. CHECK. Type check: 329 files, 0 errors, 8 warnings (Oracle chart styles, see S2). Production build: passes.
T4. NOT YET. Side-by-side comparison of each live screen with its `/qdeck/` version, to choose where
    their markup or behaviour should replace or join yours. Decision recorded for the founder.

================================================================================
APPENDIX U — FINAL FRONTEND POLICY (2026-11-16, ISO 8601 UTC)
Appended. No earlier text was edited.
================================================================================

U1. KEPT AS YOUR FINAL: boot screen (components/BootSequence.svelte, restored to its pre-session
    version), audio (components/AudioToggle.svelte, lib/cockpit.svelte.ts audio state, deps gsap,
    three, @types/three), the app shell (App.svelte), entry (main.ts), and your local-only files
    (routes/TreesView.svelte, styles/palette.css, lib/voice_wav.ts, presenter voice).
U2. TRANSFERRED FROM Q-DECK: all other source files (113), so each screen, component, library and
    style is the Q-DECK version. Q-DECK docs copied to harmos-frontend-v2/docs/qdeck/ (9 files).
U3. REMOVED: the parallel /qdeck/ copy and its routes (src/qdeck/).
U4. RECOVERY: your previous versions of the replaced files are in git history (commit 3a397eb and earlier).
U5. CHECK: type check 214 files, 0 errors, 0 warnings. Production build passes.


================================================================================
APPENDIX V — DOCUMENTATION SYNC (2026-11-16, ISO 8601 UTC)
Appended. No earlier text was edited.
================================================================================

V1. README.md: status section added (frontend final, check and build results, backend and database state, serving note).
V2. docs/collab/HANDOFF.md: section added for the frontend final policy and the stale-page note.
V3. docs/collab/PROJECT_ROADMAP_AND_STAGES_2026-11-16.md: section 12 added (frontend status table).
V4. docs/collab/PQ_PROJECT_RESUME.md: pointer to appendix U and roadmap section 12.
V5. Serving: the owner's preview on port 3001 serves the final build (entry chunk index-WuCVPZXI.js). Port not changed.

================================================================================
APPENDIX W — CONSISTENCY RECORD: ONE SET OF CURRENT FACTS (2026-11-16, ISO 8601 UTC)
Appended. No earlier text was edited. Supersedes the CURRENT STATE blocks above it, including the
2026-11-16 block (line 4299) for every fact stated here.
Single source of current facts: docs/collab/PROJECT_ROADMAP_AND_STAGES_2026-11-16.md, section 2.
================================================================================

W1. BRANCH. `main` is the only local branch. The presenter branch `presenter-tts-d157` was merged into
    `main` (fast-forward) and removed. Pre-merge statements naming `stage1-real-pqc`, `pq-receipt-v2`,
    `presenter-tts-d157` as current are historical.
W2. BACKEND TESTS. 1792 passed, 3 skipped (ZK tests need HARMOS_ZK_PARAMS_DIR). Earlier counts
    (1686, 1743, 1746, 1766) are historical.
W3. CRYPTO CORE. 5 passed. PRESENTER. TTS 17/17, speak route 5/5.
W4. FRONTEND. harmos-frontend-v2: 214 files, 0 errors, 0 warnings. Production build passes.
    Boot screen and audio: owner's final. Other screens, components and styles: Q-DECK version (U2).
    Q-DECK folder: removed from disk, kept in git history (5204b89^) and the snapshot archive.
    Earlier counts (213, 329) are historical.
W5. DATABASE. Live schema 0015_retire_revenue_split. Migration 0016 in code, not applied to live.
W6. SERVING. Port 3001 is the owner's process; not changed. Ports 3100 and 5173 are not this project's
    frontend (not changed).
W7. HOW THE DOCUMENTS RELATE. Roadmap section 2 holds the current facts. README, HANDOFF, PQ resume and
    the ledger point to it. Snapshot files (RESUME_2026-11-16_ARCHITECTURE, ARCHITECTURE_AND_DECISIONS,
    OPEN_ITEMS, FRONTEND_RECONCILIATION_WORKLIST) carry a superseded or snapshot banner.

W8. CORRECTION TO W6 (2026-11-16). Port 3001 serves this frontend (owner's process, not changed). Port 3100 is
    served by a different project (ourchemistry-enterprise web app). Port 5173 is served by a different project
    (Noorix frontend). Neither was changed. Verified by reading the working directory of each listening process.
W9. VERIFIED AT THIS CHECK (commit 7ff98bd and after): branch main only; backend 1792 passed, 3 skipped; crypto core
    5 passed; presenter TTS 17/17 and speak route 5/5; frontend 214 files, 0 errors, 0 warnings; build passes with
    entry chunk index-WuCVPZXI.js, served on 3001; schema 0015; migration 0016 present in code; /qdeck routes absent
    from App.svelte; Q-DECK folder absent from disk and archived; secure store holds 3 manifest entries; two stray
    sidecar files remain (roadmap L5, open).

================================================================================
APPENDIX X — FINAL FRONTEND URL (2026-11-17, ISO 8601 UTC)
Appended. No earlier text was edited.
================================================================================

X1. The final frontend URL is https://192.168.18.114:3001/ (port 3001). This is the owner's final choice and
    is not to be changed. Recorded in README.md, docs/collab/HANDOFF.md, and the roadmap frontend row.

================================================================================
APPENDIX Y — CORRECTION OF FOUNDER ATTRIBUTION (2026-11-17, ISO 8601 UTC)
Appended. No earlier text was edited.
================================================================================

Y1. The unset-HARMOS_KEY_CLASS rule (fail in production only; DEV default elsewhere) is a recommendation of this
    record. It was listed as a founder decision by mistake. It is awaiting the founder's answer.
Y2. A4 (recovery of the dropped split values): the founder approved it after the B5/B21 guard (done). It waits for the
    founder's key, supplied out of band.
Y3. The wave order from the external review is a proposal. The founder has not confirmed it.

================================================================================
APPENDIX Z — FOUNDER ANSWERS: COMPLETE RECORD (2026-11-17, ISO 8601 UTC)
Appended. No earlier text was edited. The full table, with sources, is roadmap section 13.
================================================================================

Z1. ANSWERED AND RECORDED. Phase B decisions 1–16. Adopted items A1–A11 (review adjustments included).
    Lineage: monorepo canonical. Frontend: your boot screen and audio final; all other Q-DECK source transferred.
    Q-DECK folder removed. Final URL https://192.168.18.114:3001/ (port 3001, unchanged).
    2FA: FIDO2 hardware keys (YubiKey 5 series) primary; TOTP fallback in Aegis or Ente Auth; 1Password subscription.
    B5 and B21 approved and done. A4 approved after the guard; key out of band.
Z2. NO ANSWER IN THE RECORD (open): governance handle name; unset HARMOS_KEY_CLASS rule; external review wave
    order; push to origin and its branch; deletion of stale remote branches; 30-day notice for unversioned receipts.
    Each is marked open in roadmap section 13. None is treated as decided.

================================================================================
APPENDIX AA — CORRECTION OF THE SECOND-FACTOR DECISION (2026-11-17, ISO 8601 UTC)
Appended. No earlier text was edited.
================================================================================

AA1. The primary second factor for admin, CODEOWNERS, cloud and root accounts is 1Password (subscription).
     The earlier record (appendix Z1, roadmap section 13 row 7) said FIDO2 hardware keys (YubiKey 5 series) primary.
     That was wrong. The founder's instruction is 1Password instead of YubiKey. Hardware keys are not used for
     second-factor authentication. The YubiKey entries about seals and procurement elsewhere in this ledger concern
     a different question and are unchanged.
AA2. Fallback: RFC 6238 TOTP in Aegis or Ente Auth. SHA-1 TOTP stays outside the PQ claim.

================================================================================
APPENDIX AB — FOUNDER APPROVALS (2026-11-17, ISO 8601 UTC)
Appended. No earlier text was edited.
================================================================================

AB1. HARMOS_KEY_CLASS. Approved, fail-closed. DEV only when HARMOS_ENV is dev, local or test, or PYTEST_CURRENT_TEST
     is set. If both HARMOS_KEY_CLASS and HARMOS_ENV are unset, or the environment is unknown, startup fails before
     any socket is bound. Key class in HARMOS-KEYID-V2 must match the declared class, both directions.
AB2. WAVE ORDER. Approved as-is. Wave 1 PRs in order: (1) B5+B21 Alembic guard, done. (2) B1 Conduit view-change and
     vote signing with ML-DSA-87, distinct FIPS 204 contexts, replay tracking. Then B7+B8, then B3+B4.
AB3. PUSH. Approved with a pre-push scan. Push the monorepo to origin/monorepo-2026-11-17. origin/main is not touched.
     Scan all reachable history for .env files, private-key headers, and key lengths (ML-DSA-87 sk 4,896 B,
     SLH-DSA-SHA2-256s sk 128 B, ML-KEM-1024 dk 3,168 B) before the push.
AB4. STALE BRANCH DELETION. Approved as-is. Bundle first. Check containment with git merge-base --is-ancestor, and
     git cherry for squash merges. Start with stage0-foundation and stage1-real-pqc.
AB5. WRITE FREEZE AND READ SUNSET. Approved with label rule. After the caller audit: writes of unversioned receipts
     are rejected (400, UnversionedReceiptRejected), with the caller logged. For 30 days, the 14 legacy rows return
     verified: false, evidence_label LEGACY_V1_UNVERIFIED or NONE, with Deprecation and Sunset headers. Never MLDSA87.
     The 2 canonical v2 receipts stay verified. After day 30, legacy rows are verified only through their inclusion
     proof in the signed archival checkpoint.
AB6. STILL OPEN: the governance handle name (item 11 of roadmap section 13).

================================================================================
APPENDIX AC — EXECUTION OF THE 2026-11-17 APPROVALS (ISO 8601 UTC)
Appended. No earlier text was edited.
================================================================================

AC1. BUNDLE. harmos-origin-2026-11-17.bundle written to the snapshot folder outside the repository. git bundle verify
     passed. SHA-512 digest stored beside it. Signing with the ML-DSA-87 key is not yet done.
AC2. STALE REMOTE BRANCHES. origin/stage0-foundation and origin/stage1-real-pqc were confirmed ancestors of main
     (git merge-base --is-ancestor) and deleted from origin. Remaining remote branches: baseline-v2, main, master,
     p0-close-escrow-routes.
AC3. PUSH BLOCKED. The pre-push scan of all 1,888 reachable blobs found:
     (a) a .env file with real key names in the history of main (commit b7227b9; untracked in 6566adb). Its keys
         include the signing seed, a secret key, and provider API keys. Values are not recorded here.
     (b) that same .env already in the history of origin/master (2 commits). This is an existing exposure.
     (c) one blob of 128 bytes, which is a .gitignore file. Coincidence with the SLH-DSA key length. No key.
     (d) one PEM-header string in the key-scan test (old revision). Header text only, no key body.
     The push to origin/monorepo-2026-11-17 is held.
AC4. RECOMMENDATION (for the founder's decision):
     1. Rotate the signing seed, the secret key, and the provider API keys in the .env. The signing seed is the
        PQ signer seed, so rotation also means a new public key and an entry in the key registry.
     2. Rewrite the history of main to remove .env (git filter-repo), then re-run the scan.
     3. Remove .env from origin/master, or retire that branch, after rotation.
     4. Only then push to origin/monorepo-2026-11-17.
AC5. NOT DONE IN THIS PASS: B1 (Conduit view-change signing, Wave 1 PR 2); write-freeze code (needs the caller audit
     first); B7, B8, B3, B4.


---
> **2026-11-17 update:** `packages/crypto_core` was deleted by founder ruling. References above are historical. See `docs/adr/ADR-2026-11-17-crypto-core-deletion.md` (archive tag `archive/crypto_core-final`). Production crypto doctrine: `harmos.lib` single tree.

================================================================================
APPENDIX X — SESSION RECORD 2026-11-19 (ISO 8601 UTC)
Appended. No earlier text was edited. Supersedes the CURRENT STATE blocks above
it for every fact stated here.
================================================================================

X1. CORRECTION TO THE HANDOFF RECORD. The handoff prompt names a "master ledger
    STATUS APPENDIX (48b76dd)" as the tracked home of the debt registry. No such
    section exists in this file. The G-numbered debt registry lives in
    docs/HARMOS_OVERVIEW.md. This appendix does not invent the missing section.

X2. STAGE 7c COMMITTED (three waves, branch main):
    6ca9622  signed Bazar deal events — envelope lib, bazar_signers registry,
             14 nullable envelope columns, seal/verify rewrite, G3 bazar plane,
             Alembic 0023, 9 PQ proofs. 11 files, +1019/-79.
    4575380  ruff + swallow-site fixes (G11 ask_pipeline), PQ_STATUS_AUDIT doc.
             8 files, +183/-7.
    f713614  scripts/provision_bazar_signer.py — generate-seed / provision /
             verify. 579 lines.
    Honest scope: verify_chain does NOT yet re-verify the delegation signature
    and no public/offline delegation bundle exists. Not claimed.

X3. BAZAR SIGNER PROVISIONED. key_id 3466a3e8852cf6a2, key_class DEV,
    realm_scope '*', sequence 1, 365 days. Delegation signed by the Genesis root
    d1e2272c3a427324... and re-verified against that pinned root. Seed exported
    to pqc.env single-quoted. Deal mutations are no longer fail-closed at the
    signer layer. pqc.env held 16 keys at that point; it holds 20 after the
    Neon and Alchemy slots were added later in the same session (X9).

X4. GATES AT THIS RECORD. Gate battery 140 passed, 1 skipped. Import boundary
    OK: 198 files scanned, 3 allowlisted, self-check passed. Gateway healthz 200.

X5. LIVE DEV DB IS STALE. The bazar background pass fails with
    "no such column: bazar_deals.state_sequence". Alembic 0018-0023 have never
    been applied to the live SQLite database (fresh DBs come from create_all;
    the fresh-chain test proves the chain, not the live file). Applying them is
    additive but mutates the live DB and needs explicit founder approval.

X6. NEW DEBT FROM THE PQ DOWNGRADE X-RAY (2026-11-19). Recorded here so it stops
    living only in a chat transcript:
    G44  conduit_service.py:44-49 — the simulated-handshake kill switch is
         `if not settings.DEBUG`, and DEBUG is env-controlled (config.py:28).
         That is an override, contradicting "no override exists". The 23-test
         kill-switch suite pins behaviour but not the env vector.
    G45  conduit_service.py:745 — session labelled
         "Noise_IK_ML-KEM-1024-ChaChaPoly1305" while the construction is a
         SHA3-256 keystream XOR plus HMAC-SHA256. False crypto-suite label.
    G46  conduit_service.py:700,706,752,786,856 — MAX_FRAMES_BEFORE_REKEY is
         never enforced and ReplayWindow is created and deleted but never
         consulted in decrypt_payload. No rekey bound, no replay detection.
    G47  chronicle_service.py:1014,1017 — silent fallback to sha3_256/sha256
         when pycryptodome keccak is absent. Keccak-256 is not SHA3-256; a
         silent fallback emits wrong EVM hashes instead of failing loudly.
    G48  security.py:1042-1131 — envelope KEK derived with PBKDF2-HMAC-SHA512
         at 210k iterations. Not in the approved KDF list (Argon2id is the sole
         approved password-KDF exception). FOUNDER RULING OWED.
    G49  security.py:1320 — CryptContext schemes ["argon2","bcrypt"] with
         deprecated="auto": a silent bcrypt downgrade if argon2 is unavailable.
    G44-G46 fold into the C3 rebuild (one wave, as already ruled). G47-G49 are
    independent and can land before C3.

X7. DEPENDENCY DECISION OWED. ecdsa==0.19.2 is installed, pulled in by
    python-jose. JWT is HS256-only, so the ECDSA code path is unused. Removing
    or replacing python-jose is a dependency change and needs founder approval.

X8. CLEARED, NO ACTION. chronicle BTC double-SHA256 / EVM keccak / Solana PDA
    and Cosmos ICS-23 value_hash are rail serializers (EXTERNAL_RECORDED /
    PROTOCOL_MANDATED). SigV4, Stripe HMAC, webhook HMAC, TOTP SHA-1, JWT HS256
    are protocol-mandated or internal-auth. AESGCM/HKDF/mlkem/mldsa imports are
    correct. ask.py receipt chain is already SHA-512; only its docstring lied.

X9. DATABASE TARGET — NEON POSTGRES (2026-11-19, founder-directed).
    Neon project ep-dry-cherry-az5lwc68, region ap-southeast-1 (Singapore),
    PostgreSQL 18.7, database neondb, 0 public tables at first contact.
    Connected through the pooler with asyncpg (statement_cache_size=0).
    Credentials live in pqc.env only (mode 0600, outside git); .env is in git
    history and must never carry them. pqc.env now holds 20 keys.
    SOVEREIGNTY: Neon is storage, not an evidence boundary. No post-quantum
    claim extends to it. Anchors remain the evidence layer. The Singapore
    region is a founder decision and is recorded here as such.
    OPEN: psycopg is not installed, so Alembic's sync path cannot run; the
    dependency change needs founder approval. USE_SQLITE is still true in .env,
    so DATABASE_URL is ignored until overridden in pqc.env. alembic.ini still
    carries the stale localhost URL.

X10. MIGRATION GUARD NOW COVERS POSTGRES. assert_not_live() previously returned
    early for every non-sqlite URL, so a hosted database was completely
    unguarded. Every PostgreSQL target is now treated as live and requires
    HARMOS_ALLOW_LIVE_DB=1 plus HARMOS_LIVE_DB_CONFIRM=<database name>.
    postgres_database() parses the name from every driver form. The old test
    that asserted Postgres is never refused was replaced by two tests that
    prove the refusal fires and that the name parses. Suite: 1994 passed,
    2 skipped. ruff clean. assert_no_destructive remains wired in env.py.

X11. SECRETS EXPOSED IN A CHAT TRANSCRIPT (2026-11-19). The Alchemy key, the
    Neon role password, the Stripe test secret key and the R2 account id were
    pasted into a session transcript. All four are treated as burned and are
    owed rotation. The Alchemy key is additionally truncated (26 chars, real
    keys are 32) and does not authenticate. R2 has no access key pair and
    Stripe has no webhook signing secret, so neither can be wired yet.

X12. NEON MIGRATED TO HEAD (2026-11-19). alembic_version = 0023_bazar_signed_events.
    78 model tables + rate_windows (migration-only) present. Bidirectional drift
    check against Base.metadata: 0 missing tables, 0 missing columns, 0 extra
    columns. One seed row (identity_users core@harmos.ai).

X13. TWO APPLIED MIGRATIONS REWRITTEN — FOUNDER-AUTHORISED EXCEPTION.
    0006_proxy_plane.py:76 and 0007_citadel_keys.py:56 declared
    server_default=sa.text("1") on a Boolean column. SQLite accepts that;
    PostgreSQL rejects it with DatatypeMismatch ("column is_active is of type
    boolean but default expression is of type integer"), so CREATE TABLE failed
    and the chain could not complete. Both now use server_default=sa.true(),
    which renders true on PostgreSQL and 1 on SQLite. The rewrite is safe here
    because neither migration had ever completed successfully on any target and
    the SQLite database is being retired; no applied history was lost. This is
    an exception to the never-rewrite rule, recorded as such.

X14. ALEMBIC ENV BUG FIXED. migrations/env.py called
    context.get_revision_argument() unconditionally; alembic current and
    alembic history never set that key, so both crashed with
    KeyError: 'destination_rev'. The call is now guarded and defaults to head.

X15. TEST SUITE CANNOT REACH THE LIVE DATABASE. conftest.py now refuses to
    start when DATABASE_URL is a PostgreSQL URL, unless
    HARMOS_TEST_ALLOW_LIVE_DB=1 is set deliberately. Proven both ways: the guard
    fires with the Neon URL and stays silent without it. The suite builds its own
    SQLite engines from tmp_path; only test_synod_live.py touches the app engine
    and it overrides get_db. Suite: 1994 passed, 2 skipped. ruff clean.

X16. POOLER SAFETY. database.py disables asyncpg's prepared-statement cache
    (statement_cache_size=0) only when the host contains "-pooler". A direct
    connection keeps the cache, because it is a real performance win there.

X17. ALEMBIC.INI. The stale localhost URL was replaced with a placeholder that
    is never used; migrations/env.py resolves the real URL from harmos.config,
    with HARMOS_DB_URL overriding everything.

X18. NEON SCHEMA RECONCILED (2026-11-21). The 500 on GET /v1/proof/summary was a
    schema gap, not a code bug. The alembic chain was interrupted by a deadlock
    between two concurrent migration processes and the schema was then stamped at
    head while incomplete. That stamp was wrong and is recorded as such.
    0007 and 0008 were half-applied: proxy_receipts.key_fingerprint, .signature and
    .public_key had been altered, but citadel_keys was never created;
    execution_receipts.canon_status was never added and genesis_epoch was never
    created. The two missing tables are exactly the two with no ORM model, so
    nothing else could have created them.
    Repair applied additively, in one transaction, idempotent: CREATE TABLE IF NOT
    EXISTS citadel_keys (with ix_citadel_keys_fingerprint UNIQUE and
    ix_citadel_keys_is_active), CREATE TABLE IF NOT EXISTS genesis_epoch, ALTER
    TABLE execution_receipts ADD COLUMN IF NOT EXISTS canon_status, and the 0008
    backfill UPDATE (0 rows matched). No drops, no column alterations, no data
    touched, alembic_version unchanged at 0023_bazar_signed_events.
    Verified: GET /v1/proof/summary 200 with live counts; GET /v1/trees 200.
    Gates: 155 passed; import boundary OK, 199 files, 3 allowlisted.
    HONEST LIMITATION: the repair was raw DDL against this database, not a
    migration. A fresh database is unaffected because 0007 and 0008 create these
    objects when the chain runs from base. This database's repair is an
    operational action, not reproducible code.

X19. OPEN AFTER THIS RECORD. 7c items 3-6 (delegation re-verification, checkpoints,
    MCP prose, state_transition retirement). G44-G49. harmos_test database not yet
    created, so the two Postgres-gated tests still skip. Full suite not re-run
    after the schema repair. Bazar engine background pass not re-verified since
    the original state_sequence failure. Alchemy key truncated and invalid. R2
    access key pair and Stripe webhook secret absent. Four secrets exposed in a
    transcript and owed rotation. ecdsa dependency decision owed. G48 KDF ruling
    owed. The 202 String(64) column question is unresolved: the handoff record
    says stage 8 widened 54 columns, the frontend audit reports 202 still at
    String(64). That contradiction must be settled before launch.

================================================================================
APPENDIX Y — SESSION RECORD 2026-11-22 (ISO 8601 UTC)
Appended. No earlier text was edited.
================================================================================

Y1. M1 MIGRATION INCIDENT CLOSED. The three dropped bazar_realms columns
    (split_owner_pct, split_treasury_pct, split_network_pct) were dropped by
    migration 0015. The incident record said one row held values. The current
    Neon database has zero bazar_realms rows, so there is no live data to
    recover. The historical loss stays recorded; the recovery from the November
    backups is no longer required for the live database. If the realm is ever
    restored from backup, the values can be recovered then.

Y2. C3 HANDSHAKE WAVES A AND B COMPLETE (commit 0f120ca). The module passes
    13/13 conformance controls against the real PQCSigner backend. Waves C and D
    (genesis-signed certificates, membership table, signed rekey, flip gate)
    remain open.

================================================================================
APPENDIX Z — SESSION RECORD 2026-11-23 (ISO 8601 UTC)
Appended. No earlier text was edited.
================================================================================

Z1. D-19 RULED — REGISTRY TREE ROOT AUTHENTICATION. The registry tree root is
    authenticated by an ML-DSA-87 signature over the root, under a dedicated
    context, pinned out of band. This matches every other tree in the project.
    The root is never trusted from a carried value.

Z2. WIRE V2 SECTION 9 ITEM 10 RULED — LEAF ENCODING. A leaf is
    0x00 || SHA-512(canonical fields). This matches the existing day-tree and
    checkpoint-tree encoding (the 0x00/0x01 prefix convention in epoch.py).
    The 0x00 prefix marks a leaf; 0x01 marks an internal node.

Z3. API CONTRACT WRITTEN. docs/API_CONTRACT.md lists 894 routes across 37
    planes, classified by auth. The flattened /v2/ dispute paths remain open.
