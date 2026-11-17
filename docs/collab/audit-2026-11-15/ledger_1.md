> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.
> **Appendix to docs/collab/PROJECT_STATUS_AUDIT.md (2026-11-15).** Produced by a read-only audit subagent; copied verbatim from /tmp/harmos-audit/ledger_1.md. Rows are agent-measured. Items re-measured by the main session are listed in PROJECT_STATUS_AUDIT.md §0.3; where they disagree, the main document wins.

# Ledger audit, slice 1: lines 1-1150 of HARMOS_MASTER_LEDGER_v1.6.md

Audited 2026-11-15 against HEAD 8df0c1c plus the dirty working tree (23 changed/untracked paths at start, 23 at end).
Repo root R = "/data/Omen/AI_Projects/Harmos AI"; B = R/harmos-backend.
All commands read-only. Side effect to disclose: `ruff check` wrote files under B/.ruff_cache (gitignored); python imports wrote __pycache__ (gitignored). Nothing tracked changed. Separately, R/.fix_backups/*/_crlf_probe.txt and harmos.db-wal changed during the audit: not by me (another process).
Suite run: `cd B; .venv/bin/python -m pytest tests/ test_phase3_live.py test_phase4a_live.py -q -p no:cacheprovider` (shell had no HARMOS_PQC_* variable; only HARMOS_PRESENTER_* set).
Live DB read with `sqlite3 file:harmos.db?mode=ro` (counts and pragma only).
Not run, by rule or cost: .env contents (barred), real E4 signing run (needs HARMOS_PQC_PRIVATE_KEY, which is unset), ezkl SRS/calibrate/SAFE-mode experiments, any network call (embedding endpoint, URLs, prices).

Verdict key: match / gap / stale / no-evidence / untestable.

## Table (ledger order)

### Header and Current State block (lines 1-94)

| ID / line | CLAIMED | MEASURED | VERDICT |
|---|---|---|---|
| L3 | "Version 1.7 · Revised 2026-11-13" | file is HARMOS_MASTER_LEDGER_v1.6.md; `git log -1 -- HARMOS_MASTER_LEDGER_v1.6.md` = 343af00 2026-11-15; filename says 1.6, header 1.7, END marker at 3338 with entries after | gap (naming/version drift) |
| L19 | "Branch `stage1-real-pqc`" | `git branch --show-current` → stage1-real-pqc | match |
| L19-20 | "v0.4.0-anchored NOT CUT. v0.5.0 NOT CUT." | `git tag -l` → v0.0-baseline-pre-audit, v0.1.0-foundation, v0.2.0-real-pqc, v0.2.1, v0.3.0-zk | match |
| L21 | "Zero ASK receipts; zero anchored checkpoints" | live DB harmos.db: ask_receipts 0, epoch_anchors 0, anchor_proofs 0 | match |
| L21-22 | "Main log 16 receipts (14 pre-genesis non-canon, 2 canon)" | execution_receipts count 16; `group by canon_status` → canon 2, pre_genesis_non_canon 14; genesis_epoch.receipts_at_genesis 14 | match |
| L23 | "PQ-100 ladder 0 of 7 (D120)" | D120 is outside slice | untestable (outside slice) |
| L26 | "Suite: 1,686 passed, 32 warnings, exit=0 from a bare shell" | pytest → `1 failed, 1685 passed, 32 warnings in 11.33s`; `--collect-only` → 1686 collected. Failure: tests/test_epoch_anchor.py::test_threat_model_rows_cite_tests_that_exist, `T33: unknown status 'DECIDED, UNBUILT'`. T33 row came in with 2f9f7c6 (2026-11-13) | stale (not green since 2f9f7c6; ledger L26 and L196 both say exit=0) |
| L26-27 | "Coverage still unmeasured (D104)" | no .coverage, no htmlcov, `import pytest_cov` → ModuleNotFoundError | match |
| L28 | "HANDOFF final sync a0e83f1: 777 lines, 15 sections" | `git show a0e83f1:docs/collab/HANDOFF.md | wc -l` → 777; HEAD copy 815 lines, `grep -c '^## '` = 19 (15 numbered + 4 dated addenda) | match (at a0e83f1); HEAD has moved |
| L30-31 | "CONTRACT digest must be re-derived; previous digest stale" | `sha256sum docs/collab/CONTRACT.md` = b1d7750d...914d; HANDOFF.md L25 carries the identical digest | stale (digest now consistent) |
| L32 | "Migrations head 0015_retire_revenue_split (450bdb6)" | `alembic heads` → `0015_retire_revenue_split (head)`; 450bdb6 exists. BUT live harmos.db `alembic_version` = 0014_anchors_proofs and bazar_realms still has split_owner_pct/split_treasury_pct/split_network_pct | match for code; gap for live DB (0015 not applied) |
| L32 | "Tracked files 523" | `git ls-files | wc -l` → 540 (523 at a0e83f1; 538 at 82c1084) | stale |
| L33 | "Test files 21 (18 + 3)" | tracked `test_*.py` = 24: 18 in tests/, 3 at backend root, +3 in tests/ask and tests/redteam (present since baseline 9559eb6) | gap (never 21 by recursive count) |
| L35 | "cryptography 50.0.2: ML-KEM PRESENT, SLH-DSA ABSENT" | .venv: version 50.0.2; `import mlkem` ok; `import slh_dsa` → ImportError; `mldsa` ok | match |
| L35-36 | "OpenSSL 3.0.13: no ML-DSA, no SLH-DSA" | `openssl version` → 3.0.13; `openssl list -signature-algorithms | grep -ci 'ml-dsa\|slh'` → 0 | match |
| L36-37 | "Ollama: gpt-oss present; code-fallback and harmos-32b-coder retired" | `ollama list`: gpt-oss:120b present; no code-fallback, no harmos-32b-coder (17 models listed, incl. noorix-coder) | match |
| L38-40 | "RAG: 13 files staged, manifest OK, all MATCH repo" | ~/harmos-rag-upload has 13 files; `sha256sum -c ../harmos-rag-upload-manifest.sha256` → 12 OK, 1 FAILED (VOICE_PRESENTER.md). Staged vs working tree: 3 DIFF (VOICE_PRESENTER.md changed by 8df0c1c on 2026-11-15; THEME_CONTRACT.md and src/lib/motionRegistry.ts have uncommitted edits) | stale (10 of 13 match today) |
| L39 | "gitleaks clean" / "NOT UPLOADED" | gitleaks not run on corpus; upload state not observable offline | untestable |
| L41-42 | "Embedding VERIFIED ... endpoint http://172.28.0.1:11435" | model noorix-embed:latest present in `ollama list`; endpoint needs network | untestable (endpoint); match (model present) |
| L43 | "Claude Code 2.1.323 installed and wired through OpenRouter" | `claude --version` → 2.1.325; ANTHROPIC_BASE_URL set and contains "openrouter" (boolean test, value not printed) | stale (version moved); match (wiring) |
| L43 | "gitleaks 8.16.0 installed" | `dpkg -l gitleaks` → 8.16.0-1ubuntu0.24.04.3 | match |
| L44 | "Old worktree script quarantined" | no file matching *quarantine*/*worktree* within 4 levels of / | no-evidence |
| L45-46 | "Builder snapshot script passed scratch tests; real sanitized repo not created; bundle guard does not exist" | no snapshot or bundle-guard script found in repo or ~ (ls ~ for snap/builder/sanit/guard → only prove_guards.py, snap/); absence consistent, scratch-test pass unobservable | no-evidence (pass); match (absence) |
| L49-50 | Blocker 1 "Stripe env-slot and rotation, DEBUG check, pre-rotation backups, JWT rotation" | ~/harmos.db.bak-*.enc x2 exist at repo root (2026-11-12); rotation state not observable | untestable |
| L51-52 | Blocker 2 "P0-03 security.py OPEN; P0-05 circuit OPEN" | circuit still check_mode UNSAFE (open); security.py is 94,311 B, P0-03 content outside slice | match (circuit); untestable (P0-03) |
| L53 | Blocker 3 "F38 KeyFingerprint accepts 16 hex while ML-DSA-87 keys hash to 64" | merkle.py:614-624 enforces exactly 16 lowercase hex ("First 16 hex characters of SHA-256"); `check_signed_manifest_roundtrip` and `..._tamper` both raise `ValueError fingerprint must be 16 lowercase hex characters`; `python -m harmos.lib.merkle` → 47/49 passed | match (open as stated). Note: wording "accepts 16" is inverted, code REJECTS anything but 16 |
| L55-56 | Blocker 4 "F22 conservation proof is public-input, not ZK. Vocabulary sweep open" | settings.json input_visibility Public; sweep not done (see F22 row) | match |
| L57-58 | Blocker 5 "D140 SHA-512 binding; implementation unbuilt" | epoch.py lines 198, 202, 584 use hashlib.sha256; no sha512 in lib/epoch.py or lib/merkle.py; T33 "DECIDED, UNBUILT" | match |
| L59-60 | Blocker 6 "sanitized builder repo and bundle guard" | not present (see L45) | match |
| L61 | Blocker 7 "D95/D83 before WIRE_FORMAT v2 freeze" | only drafts in docs/collab/laptop-drafts/WIRE_FORMAT_V2_*.md | untestable (founder gate) |
| L63-68 | "CLOSED: Appendices G/H/I, nine workflow docs banner-retired, RUNBOOK/REVIEW cancelled" | `git show --stat bc334b2` → 9 files; each of the 9 contains "retired" in its banner; no RUNBOOK/REVIEW file tracked | match |
| L74 | "Run scripts/verify_all.py --self-test before believing any claim" | `.venv/bin/python -I scripts/verify_all.py --self-test` → "self-test PASSED: every detector fired", exit 0 | match |
| L77-78 | "Never a module count in prose — read plane_count()" | frontend hard-codes "SIXTEEN MODULES" (HarmosAgent.svelte:166, tutorial.svelte.ts:61, Codex.svelte:277); pitch-deck.md:225 types "18 PLANES" | gap |
| L77 | "Never 'post-quantum' for BN254" | copy.ts:250, glossary.ts:61 comply. ModuleGrid.svelte:9 labels CONDUIT "Post-quantum tunnel pipeline" while Section 17 says transport "PROBABLY NOT" PQ | gap (transport) |
| L88-89 | "builder Claude Haiku 5.5 via Claude Code, INSTALLED AND WIRED" | CLAUDE binary and OpenRouter base URL present; model identity not observable | untestable |

### Sections 0-2 (lines 97-177)

| ID / line | CLAIMED | MEASURED | VERDICT |
|---|---|---|---|
| S0 L100-108 | Name, slogan, patent #63/915,788, entity, raise, founders | identity/legal facts | untestable (external fact) |
| S1 L119-121 | "18 planes, 14 surfaces" in planes.py; "has_route is False for all 18" | `planes.PLANES` len 18, `SURFACES` len 14, `plane_count()` 18, all has_route False | match |
| S1 L124-143 | 18-row module table | registry keys: agora ask bazar chronicle citadel conclave conduit custodian genesis herald machina oracle proxy sentinel stamp studio synod verdict. Ledger table lists CORE, REALM, FLEET (not planes; fleet is a surface) and omits CONCLAVE, PROXY, STUDIO. Ledger says GENESIS and STAMP "IN BUILD"; registry says CURRENT for all 18 | gap (count right, membership and 2 statuses wrong) |
| S1 L145-146 | "fleet may be REALM's implementation; billing may be a plane" | both are in SURFACES, not PLANES | match (as recorded contested) |
| S2 L157-162 | Four Laws each "name the test that proves the symmetry" (L1 permutation sum test; L2 two implementations agree byte-for-byte; L3 p·S>G; L4 metered bits × Landauer floor) | `git grep -i -E "permutation|landauer|least.action|byte-for-byte"` in tests/ and src/ → only chronicle_service.py:1313 (an unrelated Poseidon permutation docstring). No test for any of L1-L4. Landauer figure: kT ln2 at 300 K = 2.871e-21 J (arithmetic correct) | no-evidence (all four tests) |
| S2 L168-172 | "Ed25519 appears in exactly three places, none a signing path" | `grep -rniE "ed25519" src --include=*.py` → chronicle_service.py:839, :2935 (comments), machina.py:201 (DID context URL) = 3 | match |
| S2 L173-175 | Pyramid "receipt → ML-DSA-87 every seal" | security.py:286-287 PQC_SIGNATURE_BYTES 4627, PQC_PUBLIC_KEY_BYTES 2592; live sign() → 4627 B / pk 2592 B; tests/test_pq_kats.py + test_no_simulated_pq.py → 59 passed | match |
| S2 L173-175 | "daily epoch root → ML-DSA-87 + SLH-DSA-SHA2-256s" | no slh/SLH-DSA in src/*.py; wheel lacks it | gap (design stated as target in D83; unbuilt) |

### Section 3 (lines 180-210)

| ID / line | CLAIMED | MEASURED | VERDICT |
|---|---|---|---|
| S3 L185 | Repo root "one repo" | `git rev-parse --show-toplevel` = R; harmos-frontend-v2 has no .git | match |
| S3 L186 | "Tracked files 523" | 540 | stale |
| S3 L187 | "Python 172 files, 118,109 lines" | backend tracked .py 173 files / 119,589 lines (at a0e83f1: 173 / 119,538); all tracked .py 227 / 127,917 | gap |
| S3 L188 | "Svelte 108 files / 47,321 lines; TS 26 files / 8,292 lines" | tracked .svelte 96 (95 at baseline 9559eb6, 96 since 52d7e6d; 108 never in history) / 40,991 lines (41,365 at a0e83f1); frontend .ts 26 files / 8,345 lines (8,262 at a0e83f1) | gap (Svelte), stale (TS lines) |
| S3 L189 | "26 route files, 32 /v1/ prefixes" | `ls src/harmos/api/v1/*.py` = 28 minus __init__ and router.py = 26; static decorator parse of first path segment (with router prefixes) → 32 distinct | match |
| S3 L190 | "verify.py MOUNTED at fbe36a0, rate-limited at 064683f" | both commits exist with those subjects; main.py:119 `include_router(verify_router, prefix="/v1")`; verify.py has 6 RATE_LIMIT references | match |
| S3 L191 | "SQLite, WAL, FK enforced on every connection" | database.py:134 `PRAGMA foreign_keys = ON` with read-back at :140; :93-111 sets WAL; live DB journal_mode wal | match |
| S3 L192 | "head 0015; 0013 reserved" | versions dir: 0001-0012, 0014, 0015; no 0013 | match |
| S3 L193 | "uv.lock 499,334 B; used by CI and Dockerfile" | `wc -c uv.lock` = 499334; ci.yml `uv sync --frozen`; Dockerfile:19-20 COPY uv.lock, `uv sync --frozen` | match |
| S3 L194 | "ci.yml 113 lines, 6 jobs, NO verify_all, NO frontend" | 113 lines; jobs = lint, typecheck, audit, migrations, test, docker (6); no verify_all, no npm/tsc/svelte-check | match (count). D74's enumeration of the 6 differs (see D74) |
| S3 L195 | "21 test files: 18 in tests/, 3 at backend root" | see L33 row: 24 tracked | gap |
| S3 L196 | "green: 1,686 passed, 32 warnings, exit=0" | 1685 passed, 1 failed, 32 warnings | stale |
| S3 L197 | "mldsa87_kat.json 348,766 B" | `wc -c` = 348766 | match |
| S3 L198 | "logrows 17, num_rows 38, scale 2^8, check_mode UNSAFE" | settings.json: logrows 17, num_rows 38, input_scale 8, param_scale 8, check_mode "UNSAFE" | match |
| S3 L199 | "vk.key 263,431 B, sha256 6756b823…96fd1dc0, TRACKED" | 263431 B; sha256 6756b82378ca0608...6fd1dc0 (`6756b82378ca0608d1051281c1f7f22c0fed8670459774a5f4fd461896fd1dc0`); `git ls-files` lists artifacts/vk.key | match |
| S3 L200 | "kzg.srs 16,777,476 B, sha256 41509f38…7655db7, untracked" | 16777476 B; sha256 41509f380362a8d1...607655db7; not in `git ls-files`; B/.gitignore:12 | match |
| S3 L201 | "pk.key 553,912,075 B = 528 MiB, untracked, still in tree" | 553912075 B; ignored via .gitignore:11; present in artifacts/ | match |
| S3 L202 | "HARMOS_VERIFY_MAX_ARTIFACT_BYTES=8388608 (.env:38)" | .env read barred. verify.py:59 docstring and conftest.py:63 use 8388608 | untestable (.env not read) |
| S3 L203 | "16,777,476 / 8,388,608 = exactly 2.0× OVER" | quotient 2.0000119 (not exactly 2) | match (rounding) |
| S3 L204 | "ML-DSA-87 sig 4,627 B/9,254 hex; pk 2,592 B/5,184 hex" | live sign() len 4627, pk 2592 | match |
| S3 L205 | "Host OpenSSL 3.0.13" | see Current State | match |
| S3 L206 | "TPM /dev/tpm0, /dev/tpmrm0; MSFT0101; harmos not in group tss" | `ls -l` → crw-rw---- tss root /dev/tpm0, tss tss /dev/tpmrm0; /sys/.../firmware_node/hid = MSFT0101; `id -nG` = harmos adm sudo lpadmin docker ollama | match |
| S3 L207 | "ask_receipts 0, epoch_anchors 0, anchor_proofs 0" | all 0 | match |
| S3 L208 | "Crons anchor 20 5, alarm 17 *, replica 25 5 PKT" | `crontab -l` has exactly those three lines; log timestamps +0500 | match |
| S3 L209 | "anchor_epoch.log 531 B at 2026-11-08 05:20, state=empty_epoch" | now 4,248 B, mtime 2026-11-15 05:20; every daily run since logs state=empty_epoch receipt_count=0 exit_code=0 | stale (true when written; cron has fired daily since) |
| S3 L210 | "check_anchors.log 0 bytes" | 0 B, mtime 2026-11-07 21:17 | match |

### Section 4 findings (lines 213-239)

| ID / line | CLAIMED | MEASURED | VERDICT |
|---|---|---|---|
| F1-F21 L216 | "carry forward unchanged; F2 closed by D42 §7" | text not in slice | untestable (not present) |
| F22 L222 | "not zero-knowledge — inputs and outputs Public" | settings.json input_visibility "Public", output_visibility "Public", param_visibility "Fixed" | match |
| F23 L223 | "range ±128 at scale 8" | lookup_range [-32768, 32768] / 2^8 = 128 | match |
| F24 L224 | "UNSAFE recorded nowhere" | UNSAFE appears twice in settings.json; now recorded in THREAT_MODEL.md T32, docs/AUDIT.md:46 ("recorded as accepted scope nowhere but T32"), PROOF-SYSTEM.md; absent from WIRE_FORMAT.md | stale (now recorded; decision D79 still not taken) |
| F25 L225 | "SHA-256 collision ~2^85 PQ" | 256/3 = 85.33; 384/3 = 128; 512/3 = 170.67 | match (arithmetic) |
| F26 L226 | "halo2 versions invisible; uv.lock grep empty" | `grep -ci halo2 uv.lock` → 0; `strings ezkl.abi3.so` exposes halo2_proofs and halo2_gadgets paths from git checkout `halo2-…/01c8884` (a git commit, not a crates.io release) | match (and partly answerable now) |
| F27 L227 | halo2_gadgets 0.6.0 removed SHA256 gadget; carry range "exploitable" | external release note | untestable (external) |
| F28 L228 | "NIST IR 8547 cited nowhere in the project" | `grep -rn 8547` finds docs/DECISIONS/PQ-VERIFICATION.md, docs/DOSSIERS/{wali-ahmad,qa-bank-wali}.md, market/pqc-market-2027.md, live-feed-sources.md, the ledger | stale |
| F29 L229 | "machina.py:201 publishes an ed25519-2020 DID verification method" | line 201 is a `@context` URL; the verificationMethod entry type is "JsonWebKey2020" with publicKeyHex; CBOM.json:208-210 records it as non-signing | match (and resolved by CBOM row) |
| F30 L230 | "check_anchors.log 0 bytes cannot distinguish healthy from dead" | still 0 B, no heartbeat line (script logs at WARNING only) | match (open) |
| F31 L231 | "Healthchecks ping UUID in cleartext in the anchor cron" | `crontab -l` line `20 5 * * *` still embeds `hc-ping.com/<uuid>` literally; replica line reads `$(cat ~/.config/harmos/replica.uuid)` | match (open) |
| F32 L232 | "CI six jobs, none verify_all; ruff select E9,F63,F7,F82" | ci.yml: no verify_all; pyproject.toml:53 `select = ["E9", "F63", "F7", "F82"]` | match |
| F33 L233 | "CLOSED: conftest.py at backend root; suite runs with pqc.env absent" | B/conftest.py exists; suite ran without HARMOS_PQC_* | match |
| F34 L234 | "TPM present, harmos not in tss; tpm2-tools ambiguous" | membership confirmed; `which tpm2_getcap tpm2_pcrread` → nothing (not installed) | match |
| F35 L235 | "33 of 56 swallowing handlers in lib/merkle.py" | AST (body only pass/continue) → 48 total, 25 in merkle.py, all 25 inside check_* functions | stale (counts moved; D70 already retired this finding) |
| F36 L236 | "181 BLE001, 0 E722, 6 T201" | `ruff check src --select BLE001,E722,T201 --statistics --isolated` → 180 BLE001, 0 E722, 6 T201 (verify.py:2878,2879; merkle.py:3386,3392,3396,3397) | stale (180, not 181; print lines shifted) |
| F37 L237 | "CLOSED: KeyRegistry deleted e8af43b; check_schema_matches_migrations (new)" | `grep KeyRegistry src/harmos/lib/merkle.py` → none (only .merkle.py.p0_01.bak, gitignored backup in the tree); `git show --stat e8af43b` → only merkle.py changed; check_schema_matches_migrations at merkle.py:3169 returns "0007 declares exactly the seven citadel_keys columns". Commit message says "add 0007 column-drift test" but no test file was added; the check is a merkle self-test that pytest does not collect and CI does not run | match (deletion, check passes); gap (not enforced by suite or CI) |
| F38 L238 | "KeyFingerprint rejects non-16-hex, ML-DSA-87 hashes to 64; two manifest checks fail; 51/53 baseline" | both checks fail today with the stated cause; module self-test is 47/49 (4 KeyRegistry checks gone, so 51/53 → 47/49 is consistent) | match (OPEN) |
| F39 L239 | "verify.py: 561 lines in 24 SELF_TESTS entries; tests/test_verify_selftests.py (50b6dfe); 27 tests, suite 1655 → 1682" | SELF_TESTS tuple at verify.py:2813 has 24 entries; test file collects 27 tests; 50b6dfe exists. 561-line count not re-derived | match |

### Section 5 (lines 242-252)

| ID / line | CLAIMED | MEASURED | VERDICT |
|---|---|---|---|
| S5 L245 | "Stages 0-9 carry forward unchanged" | no stage 0-9 definitions anywhere in the ledger file (only L401 "DoD item 4"); STATE.yaml:23-24 still says `stage: 2`, "ZK Conservation — tagged v0.3.0-zk" | no-evidence (definitions absent); STATE.yaml contradicts "Stage 4" |
| S5 item 1 | "Tag v0.5.0, annotated" | no such tag | match (open) |
| S5 item 2 | "Vault purge: pk.key 528 MiB still in tree" | pk.key present, 553,912,075 B, gitignored; `git log --all -- artifacts/pk.key` empty | match (open) |
| S5 item 3 | "harmos-backend/README.md still claims to be the frontend at v3.0.0" | README.md head: "The verification gateway for HARMOS"; no "v3.0.0"; fixed in 12113f9 (2026-11-08) | stale (closed) |
| S5 item 4 | "Vocabulary sweep: 'ZK' off every rendered surface" | `git grep -i -E "zero.knowledge|\bZK\b"` → glossary.ts:56, Codex.svelte:436-437, Landing.svelte:115, VerdictModule.svelte:762-763 ("ZK-PROVE", "ZK-VERIFY"), pitch-deck.md:335 ("EZKL zero-knowledge audits prove systemic solvency") | match (open; sweep not done) |
| S5 item 5 | "Decide D79: recompile safe, or record UNSAFE as accepted scope" | settings.json still UNSAFE; T32 row says either state is acceptable if recorded | match (open) |
| S5 item 6 | "Regenerate the SRS at the correct size" | kzg.srs still 16,777,476 B; scripts/gen_srs.py exists | match (open) |

### Sections 6-8 (lines 255-342)

| ID / line | CLAIMED | MEASURED | VERDICT |
|---|---|---|---|
| S6 L258-259 | "~32 files because four are pairs" | touch-list count | untestable (planning label) |
| S6 L263-273 | New files declared: docs/CBOM.json, docs/DECISIONS/PROOF-SYSTEM.md, docs/collab/{CONTRACT,BACKEND_TO_FRONTEND,FRONTEND_TO_BACKEND,COMMAND_PROTOCOL,SESSION_START}.md, harmos-backend/conftest.py, scripts/rank_test.py, scripts/nonce_analysis.py | all 10 exist (scripts under harmos-backend/scripts/) | match |
| S6 L275-279 | COSMOS package: cosmos/abjad.py, constants.py, ceremony.py, tests/cosmos/test_abjad_quarantine.py, scripts/cosmos_audit.py, docs/cosmos/ABJAD_CHARTER.md "v1.4 declares" | `git ls-files | grep -i 'cosmos\|abjad'` empty; `git log --all --name-only` empty; `find` on tree empty | no-evidence (none of the six files ever existed in this repo) |
| S6 L281-285 | "seed proposal rejected; D05 governs" | design rule | untestable |
| S7 L291-298 | R1-R16 work rules | process rules; R13 "struck" | untestable (process) |
| S8 L304-306 | "Grover: 2^128 preimage TRUE, collision 2^85.3 FALSE" | arithmetic 256/3 = 85.33 | match (arithmetic) |
| S8 L309-317 | PASSED/FAILED theory → mechanism / CI gate map (e.g. "Vulcan → alembic check", "N-rays → tamper-must-fail", "Geocentrism → multi-anchor test", "Phlogiston → KAT + size asserts") | CI has `alembic check` (ci.yml:89) and test_pq_kats; `grep -rni multi.anchor tests src` → nothing, so the "Geocentrism → multi-anchor test" gate has no test; mapping is rationale | untestable (rationale); gap (multi-anchor test absent); alembic and KAT legs match |

### Section 9 (lines 320-342)

| ID / line | CLAIMED | MEASURED | VERDICT |
|---|---|---|---|
| S9 L327-333 | PQ table: SHA-256 coll 2^85.3, SHA-384 2^128, SHA-512 2^170.7, ML-DSA-87 2^128 PQ, BN254 broken, Ed25519 broken | arithmetic correct (n/3); NIST Cat 5 and Shor statements external | match (arithmetic); untestable (security categories) |
| S9 L335-338 | "1,491 Sun-years = 2^192 × 2.87e-21 J ÷ 3.828e26 W" | python: 2^192 × 2.871e-21 = 1.802e37 J; /3.828e26 W / 3.15576e7 s = 1,491.8 years | match |
| S9 L340-342 | sig/pk sizes; Planck 5.39e-44 s; CMB 2.72548 K; α⁻¹ 137.035999084; n≥3f+1; Golay [24,12,8]; "73 tables" | sizes match; `grep -rhoE "__tablename__ *= *..." src | sort -u | wc -l` → 73; live DB has 77 tables total (incl. alembic_version, sqlite_sequence, bazar_*, ask_* etc.); physical constants external | match (73, sizes); untestable (constants; α⁻¹ is the CODATA 2018 value, not 2022) |

### Sections 10-14 (lines 345-366)

| ID / line | CLAIMED | MEASURED | VERDICT |
|---|---|---|---|
| S10, S12-S14 | headings only ("carried") | no content in slice | untestable (no content) |
| S11 L351-358 | "Slide 5 'no computer on Earth can forge' must change" | pitch-deck.md (31f08fe, 2026-11-09) slide 5 L265: "~2^192 classical / ~2^128 quantum to forge"; phrase absent | match (fixed) |
| S11 | "Slide 5 'ZK settlement proof' must change to 'verifiable balance proof'" | pitch-deck.md:269 "Verifiable Balance Proof: EZKL halo2/KZG ... quarantined by design, no security claim" | match (fixed on slide 5); gap at pitch-deck.md:335 ("EZKL zero-knowledge audits") |
| S11 | "Slide 5 daily master fingerprint buried in Bitcoin — true" | zero anchored roots exist (epoch_anchors 0, anchor_proofs 0); pitch-deck.md:311 "remain independently verifiable forever", :267 "SHA-384 at the root" (D140 says SHA-512; root is SHA-256 today) | gap (claim true as design, no anchor exists; hash wording inconsistent with D140) |

### Section 15, D69-D91 (lines 369-832)

| ID / line | CLAIMED | MEASURED | VERDICT |
|---|---|---|---|
| D69 L372-402 | suite was env-dependent; conftest.py at backend root; eleven HARMOS_VERIFY_* slots; MAX_PROOF_BYTES 1048576; 8 MiB is the artifact ceiling | conftest.py L60-70 sets exactly 11 HARMOS_VERIFY_* slots, MAX_PROOF_BYTES "1048576", MAX_ARTIFACT_BYTES "8388608", fixture seed L46; installs only where unset. Cited verify.py:626/:58/:59 lines have moved (message now at verify.py:502; 4 MiB check there; docstring slots at :58-59). Historical counts (1405 collected/10 errors; 1655 passed) not reproducible | match (mechanism); stale (line numbers) |
| D69 L390-393 | "1655 passed, 11.42s" | today 1686 collected, 11.33s run | stale (historical) |
| D70 L403-433 | 56 swallowing handlers, 33 in merkle.py; 32 inside check_* + __del__; zero in signing paths | AST today: 48 total / 25 in merkle.py, all 25 inside check_* functions; none in PQCSigner/verify/anchor | stale (counts); match (conclusion holds) |
| D70 L433 | "merkle.py is T3, hand edits only" | rule | untestable |
| D71 L434-446 | "181 BLE001 / 0 E722 / 6 T201; prints at verify.py:2878,2879; merkle.py:3767,3773,3777,3778" | 180 / 0 / 6; verify.py 2878,2879 match; merkle prints now at 3386,3392,3396,3397 | stale (1 count, 4 line numbers) |
| D72 L447-466 | settings.json fields: UNSAFE, logrows 17, num_rows 38, input_scale 8, param_scale 8, lookup_range, decomp_base 16384, decomp_legs 2; SRS = 2^19 pts; 2^17 = 4,194,304 B fits under cap | all settings fields match; (16,777,476−260)/32 = 524,288 = 2^19; 131,072×32 = 4,194,304 < 8,388,608 | match |
| D72 L463-466 | UNVERIFIED items (EZKL accepts 2^17 SRS; SAFE changes vk digest; calibrate-settings) | not run (would write artifacts) | untestable (not run by me) |
| D73 §1 L467-474 | "ping UUID in cleartext in the anchor cron" | still true (see F31) | match (open) |
| D73 §2 | "check_anchors.py does not ping" | cron line `17 * * * *` has no curl ping | match |
| D73 §3 | "check_anchors.log 0 bytes, mtime 2026-11-07 21:17" | 0 B; mtime 2026-11-07 21:17:01 | match |
| D73 §4 | "anchor_epoch.log 531 B, mtime 2026-11-08 05:20" | 4,248 B now; mtime 2026-11-15 05:20 | stale |
| D74 L490-509 | "ci.yml 113 lines. Jobs: ruff, mypy, alembic upgrade head, alembic check, pytest tests/ test_phase3_live.py test_phase4a_live.py, docker build" | 113 lines. Actual 6 jobs: lint(ruff), typecheck(mypy, continue-on-error:true at ci.yml:36), audit(pip-audit, continue-on-error), migrations(upgrade + check as one job), test(pytest same args), docker. Ledger's list of six omits the audit job and splits migrations in two | gap (enumeration; total 6 coincides) |
| D74 §2 | "verify_all.py not invoked; eight gates" | `--list-gates` → compile ruff tokens boundary artifacts manifest epoch suite = 8; not in ci.yml | match |
| D74 §3 | "ruff select E9,F63,F7,F82" | pyproject.toml:53 | match |
| D74 §4 | "No frontend job; 108 Svelte, 8,292 lines TS" | no frontend job; counts 96 / 8,345 | match (no job); gap (counts) |
| D75 L510-523 | settings visibilities; named sites services/zk_router.py, tests/test_conservation_zk.py | files exist; visibilities match | match |
| D75 §3 L519 | binding wording "verifiable computation" | frontend still uses "Zero-knowledge proofs of inference" (Landing, Codex, glossary) and "ZK-PROVE" on VerdictModule | gap |
| D76 L524-534 | per-layer PQ numbers; sunset clause names FRI/STIR/WHIR, HAWK, SQIsign | arithmetic fine; sunset clause not located in slice | untestable (design) |
| D77 L535-546 | "NEW FILE docs/DECISIONS/PROOF-SYSTEM.md. Four headings, one page"; binding line under Commitment | file exists, 111 lines; headings: 1 Proof system, 2 Arithmetisation, 3 Protocol, 4 Commitment plus Consequences/Options/Not applicable/What would change/Revisit deadline; L59 reads "KZG over BN254 — discrete-log based, not post-quantum, trusted setup unattested." | match (four decisions present); gap ("one page" is 111 lines) |
| D78 L548-556 | "lookup_range [-32768,32768], input_scale 8 → ±128; F32 inputs; epsilon 2.22e-16" | settings.json: matches, input_types ["F32","F32"], epsilon 2.220446049250313e-16 | match |
| D79 L558-569 | "UNSAFE appears twice; unrecorded in register, THREAT_MODEL, WIRE_FORMAT" | twice (check_mode at run_args and top level); THREAT_MODEL T32 now records it; WIRE_FORMAT.md does not | stale (THREAT_MODEL); match (WIRE_FORMAT) |
| D80 L570-589 | options A-D, "NO DECISION TAKEN" | circuit unchanged; options table | untestable (design); match (no decision) |
| D81 L591-602 | (16,777,476−260)/32 = 524,288 = 2^19; 4 MiB fits under cap | arithmetic holds | match |
| D82 L604-623 | NIST state 2026-11-08, FIPS 203/204/205 dates, IR 8547, onramp list | external world facts | untestable (external) |
| D83 L624-643 | "SLH-DSA-SHA2-256s 29,792-byte sig; `cryptography` 50.0.2 provides ML-DSA-87; SLH-DSA UNVERIFIED" | wheel: ML-DSA present, SLH-DSA ImportError (resolved ABSENT as L1073 says); decision unbuilt (no src hit) | match |
| D83 §4 | "ED25519 retired from every signature path, never on one" | 3 grep hits, none signing | match |
| D84 L644-657 | LMS/XMSS alternative; Caliptra precedent | external | untestable (external) |
| D85 L658-671 | "CHECKPOINT ROOT moves to SHA-384 minimum" (superseded by D140 SHA-512) | epoch.py uses sha256 at 198, 202, 584 | match (decided, unbuilt); stale wording per L57 |
| D86 L672-679 | "NEW FILE docs/CBOM.json, CycloneDX ... a CBOM cannot carry a row that says unknown" | file exists; bomFormat CycloneDX 1.6, 14 components (ML-DSA-87, SHA-256, SHA-512, SLH-DSA-SHA2-256s, Ed25519, ML-KEM-768, KZG over BN254, Argon2id, bcrypt, HMAC-SHA256, X25519, JWT, RFC 3161, LMS/XMSS). CBOM.json:453 carries `"UNKNOWN - algorithm not probed"` for the JWT row and :411 `"implementationPlatform": "unknown"`. config.py:53 now shows JWT_ALGORITHM = "HS256", security.py:1932 pins `algorithms=[settings.JWT_ALGORITHM]` | match (file); gap (CBOM does carry UNKNOWN; JWT alg now measurable) |
| D87 L680-697 | RFC 9943 SCITT facts | external | untestable (external) |
| D88 L699-726 | C7/C8 gates; "CANNOT be done from uv.lock"; "HOW TO CLOSE C8 ... strings ... Neither has been run. UNVERIFIED" | I ran `strings -a .venv/lib/python3.12/site-packages/ezkl/ezkl.abi3.so | grep -i halo2`: halo2_proofs and halo2_gadgets sources come from a git checkout at commit 01c8884; the only halo2_gadgets source files linked are poseidon/pow5.rs and poseidon/primitives.rs (no sha256 table16 gadget linked). Crate version number not recoverable from the binary | stale (C7 question answerable: no in-circuit SHA-256 gadget linked); C8 version question still unanswered |
| D89 L727-737 | prices, B2 $6.95, Arty $322, Disig €39.17; "witness VPS renamed to replica" | external prices; replica dir /data/Omen/backups/harmos-log-record exists and updates daily (manifest.json 2026-11-15 05:25) on the same NVMe as the repo | untestable (prices); match (replica job) |
| D90 L739-816 | E1: "scripts/rank_test.py, 4 systems, 35-check self-test, exit 3; Ω/E_res shift REAL; ψ/φ LINEARISED order 2.00" | `rank_test.py --all` → 4 systems (pinned-demo, normalisation-only, omega-e-shift, residual-homogeneous), exit 3, "1 REAL under-constraint(s) across 4 system(s)", omega-e-shift REAL, residual-homogeneous LINEARISED order 2.00. `--self-test` prints 3 checks (all three detectors fire), not 35 | match (result); gap ("35-check" belongs to nonce_analysis, not rank_test) |
| D90 E4 | "nonce_analysis.py, 2,000 signatures, 35-check self-test, VERDICT INCOMPLETE exit 4; six of six verdict tests pass; four instrumented SKIPPED; unblock via rnd param" | `--self-test` → "35 checks, 0 failed". `--list-tests`: V1-V5 verdict + S1 structural = 6; I1-I3 + D5 instrumented = 4. Real run refused: `SignerError: HARMOS_PQC_PRIVATE_KEY is not set` (cannot reproduce). PQCSigner.sign(self, data, context=None) at merkle.py:1942, no rnd parameter | match (structure, self-test, unblock still open); untestable (2,000-signature result needs the key) |
| D90 E2,E3,E5-E10 | experiments proposed with EXPECTED outcomes | no scripts for E2/E3/E5/E6/E8/E9/E10 in scripts/ | untestable (proposals) |
| D91 L817-832 | "Four Quranic structures load-bearing: barzakh domain separation (D54), isnad, jarh wa ta'dil key registry, muhkam/mutashabih status vocabulary" | domain-separation constants exist (merkle.py DOMAIN_FINGERPRINT; epoch.py _LEAF_PREFIX/_NODE_PREFIX); the "key registry" referenced is the KeyRegistry that e8af43b deleted (F37); status vocabulary exists (README "three values") | gap (key registry leg deleted); untestable (rest) |

### Section 16 honesty gates (lines 835-855)

| ID / line | CLAIMED | MEASURED | VERDICT |
|---|---|---|---|
| S16 L838-842 | Gates 1-10 | process rules; "4. Nothing DONE without a test" vs Section 3 "KeyFingerprint"/F37 (check not collected by pytest) | untestable (rules) |
| C1 L846 | No "zero-knowledge" for a circuit with Public input | violations at Landing.svelte:115, Codex.svelte:436, glossary.ts:56, VerdictModule.svelte:762-763, pitch-deck.md:335 (some concern zkML inference rather than the conservation circuit) | gap |
| C2 L847 | No PQ claim for BN254, Ed25519, 256-bit collision | artifacts/manifest.json `"post_quantum": false`; copy.ts:250 complies; pitch-deck.md:267 "SHA-384 at the root holds 2^128 quantum collision" while root is SHA-256 | gap (pitch-deck.md:267) |
| C3 L848 | No letter value/cosmic constant in a parameter | `git ls-files | grep -i abjad` empty | match |
| C4 L849 | No proof system whose PQ is destroyed by its wrapper | design | untestable |
| C5 L850 | Security numbers carry classical and quantum values | pitch-deck.md:265 and :309 do | match (sampled) |
| C6 L851 | Unverified is stated as unverified | process | untestable |
| C7 L852 | No in-circuit SHA-256 in halo2 | `strings` on ezkl.so: no sha256 gadget source linked; circuit is a 38-row sum | match |
| C8 L853 | No pinned vk on halo2_gadgets <0.5.0 without explicit check | check not done: only a git commit hash (01c8884) recoverable | no-evidence (check not performed) |
| C9 L854 | No "witness" for something you operate | HarmosAgent.svelte:166 "SIXTEEN MODULES · ONE WITNESS" (frontend); ledger's own "witness VPS" retired | gap (one frontend string, meaning of "witness" there unverified) |

### Section 17 (lines 858-891)

| ID / line | CLAIMED | MEASURED | VERDICT |
|---|---|---|---|
| S17 L866 | Receipt signature ML-DSA-87 YES | live 4627-byte signature, KAT tests pass | match |
| S17 L867 | Root signature ML-DSA-87, "add SLH-DSA (D83)" | no SLH-DSA code | match (action open) |
| S17 L868-870 | Receipt digest and checkpoint hash SHA-256 → SHA-512 (D140) | epoch.py sha256 | match (open) |
| S17 L871 | Permanence "OTS → Bitcoin OP_RETURN YES" | lib/anchors_ots.py 623 lines submits to OpenTimestamps calendars; zero anchors executed (epoch_anchors 0, anchor_proofs 0); `ots` CLI not installed | match (code); gap (never exercised end to end) |
| S17 L872 | Conservation proof halo2 + KZG / BN254 NO | manifest.json post_quantum false | match |
| S17 L873 | "Transport: unrecorded" | not measured | untestable (not probed) |
| S17 L874 | "Session tokens: python-jose, alg unrecorded, UNKNOWN" | python-jose 3.5.0 in .venv; config.py:53 JWT_ALGORITHM "HS256"; decode pins algorithms list (security.py:1932-1934) | stale (algorithm is recorded in code) |
| S17 L885-891 | "True and rare" sentence is conditional until R3 lands | root still SHA-256 | match |

### Section 18 / 18.1 procurement (lines 894-939, 1085-1141)

| ID / line | CLAIMED | MEASURED | VERDICT |
|---|---|---|---|
| S18 L899-926 | prices and URLs for Hexabyte, B2, Disig, FreeTSA, YubiKey, Arty, SE050 | external, no network | untestable (external prices/URLs) |
| S18 L928-934 | "ALREADY OWNED: dual 3090 / 4 TB HDD / backup laptop" | `nvidia-smi -L` → 2 x RTX 3090, 24,576 MiB each (48 GB); `lsblk -d -e7` → only 2 NVMe (1.8T each) + 15 GB USB; no 4 TB HDD attached | match (GPUs); no-evidence (4 TB HDD, laptop) |
| S18 L933 | "48 GB VRAM irrelevant to 38-row circuit" | 2 x 24 GiB confirmed | match |
| S18 L936-939 | Delaware C-Corp sovereignty caveat | legal fact | untestable |
| S18.1 L1085-1141 | URLs read 2026-11-08, prices unchanged | external | untestable (external) |

### Sections 19-22 (lines 942-1078)

| ID / line | CLAIMED | MEASURED | VERDICT |
|---|---|---|---|
| S19 L945-946 | "523 tracked files" | 540 | stale |
| S19 L948 | ci.yml 113 L, 6 jobs | match (see S3) | match |
| S19 L951 | "api/v1: 26 route files, 32 prefixes; verify.py 105 KB" | 26 / 32 / 105,122 B | match |
| S19 L952 | "core/: security.py 94 KB, llm.py 39 KB" | 94,311 B; 38,823 B | match |
| S19 L953-954 | "lib/: merkle.py 146 KB (P0-01 CLOSED e8af43b; F38 OPEN); epoch.py 559 L; anchors_ots.py; planes.py" | merkle.py 130,805 B (146 KB was the pre-e8af43b size: 145,874 B); epoch.py 585 lines; other files exist | stale (merkle size, epoch lines) |
| S19 L955 | "models/: 11 files, 73 tables" | 10 .py (9 plus __init__); 73 distinct __tablename__ | gap (files), match (tables) |
| S19 L956 | "provers/: ezkl_engine.py 27 KB, srs_path at :588" | 27,417 B; `srs_path=str(SRS)` at line 588 | match |
| S19 L957 | "services/: 27 files; ask_pipeline 130 KB, chronicle 166 KB" | 31 modules plus __init__ (32 .py); 130,144 B; 166,313 B | gap (27 vs 31) |
| S19 L958 | "circuits: logrows 17 · UNSAFE · kzg.srs 2^19 pts (4x too big)" | matches | match |
| S19 L959 | "artifacts/vk.key TRACKED" | tracked | match |
| S19 L960 | "migrations 0001..0012, 0014, 0015; 0013 reserved" | matches | match |
| S19 L961 | "scripts/: 26 scripts; verify_all.py 37 KB (8 gates, NOT in CI)" | 33 files (`ls scripts/*.py scripts/*.sh`); verify_all.py 36,834 B | gap (26 vs 33) |
| S19 L962 | "tests/: 18 test_*.py; mldsa87_kat.json 349 KB" | 18 top-level; KAT 348,766 B | match |
| S19 L963 | "frontend 108 Svelte / 47,321 L; NO .git of its own" | 96 / 40,991; no .git | gap (counts), match (.git) |
| S19 L964 | "packages/crypto_core FROZEN, T29, import-boundary barred" | THREAT_MODEL T29 states it; `scripts/check_import_boundary.py` → "import boundary clean (107 files scanned)" exit 0 | match |
| S19 L965 | "harmos-infra, -sdk, -sdk-python, -pitch" | all four directories exist | match |
| S19 L967-975 | Control flow, builder/advisor seats, relay RETIRED (D125) | process | untestable |
| S19 L972 | "CONTRACT.md digest in HANDOFF.md is the drift detector" | HANDOFF.md:25 digest = sha256sum of CONTRACT.md | match |
| S19 L977-986 | Trust stack "day root (SHA-512), checkpoint root (SHA-512, pending)" | code uses sha256 (epoch.py); "pending" is stated | match (as pending) |
| S20 L989-1003 | Ten experiments table; E1 and E4 "Run first? YES" | E1 and E4 scripts exist and ran 2026-11-08 (b9fd792, 2f00743); E2, E3, E5-E10 have no scripts | match (E1, E4); untestable (rest) |
| S21 L1006-1045 | Four command formats; CR block appended to docs/collab/BACKEND_TO_FRONTEND.md | files exist (COMMAND_PROTOCOL.md banner-retired, CHANGE_REQUESTS dir); process | untestable (process) |
| S22 L1053-1055 | SRS arithmetic rows | verified above | match |
| S22 L1056-1057 | PQ collision formulas | verified above | match |
| S22 L1058 | "Ed25519 not on a signing path: 3 hits" | 3 hits | match |
| S22 L1059 | "No halo2 entries in uv.lock: grep empty" | 0 | match |
| S22 L1060 | "openssl 3.0.13, grep empty" | confirmed | match |
| S22 L1061 | "IR 8547 absent from the project" | present in 6 files now | stale |
| S22 L1062 | "TPM devices present, user lacks access" | confirmed | match |
| S22 L1063 | "ML-DSA-87 sig 4,627 B: T1 + KAT vectors, asserted by test" | PQC_SIGNATURE_BYTES 4627; test_pq_kats passes | match |
| S22 L1064 | "Suite green only with pqc.env: 1405 collected, 10 errors bare" | historical; fixed by D69 | stale (historical) |
| S22 L1065 | "Anchor cron fired: log 531 B, 2026-11-08 05:20" | now 4,248 B | stale |
| S22 L1066 | "56 swallowing handlers, 33 in merkle.py" | 48 / 25 | stale |
| S22 L1067 | "181 BLE001 / 0 E722 / 6 T201" | 180 / 0 / 6 | stale |
| S22 L1070-1078 | UNVERIFIED list | SLH-DSA: ABSENT (resolved, matches L1073). JWT alg: HS256 in config (resolvable now). machina.py:201: JsonWebKey2020 type, URL only (resolvable now). tpm2-tools: not installed (resolvable now). halo2_gadgets<0.5.0: partly (git commit only). EZKL 2^17 SRS / SAFE vk digest / calibrate: not run | stale (4 of 8 items now answerable) |

### Appendix A, Section 18.1 (lines 1081-1141)
Covered in the S18.1 row above (external URLs and prices; none fetched, no network).

Lines 1144-1150 (start of Section 23 ASK) are beyond the Section 22/18.1 scope given and were read but not audited: ASK USE / CHECK / DO NOT USE / UNKNOWN verdict names untested.

## (a) gap and no-evidence rows, ranked by impact

1. Suite status claim false: L26 and L196 say "1,686 passed, exit=0"; measured 1685 passed, 1 failed (T33 status vocabulary "DECIDED, UNBUILT" rejected by test_threat_model_rows_cite_tests_that_exist, since 2f9f7c6). Every "green suite" gate downstream is stale. (stale, listed first because it gates DoD item 4)
2. Section 2 Four Laws: no test exists for any of the four named "tests that prove the symmetry" (L1 permutation sum, L2 two-implementation agreement, L3 p·S>G, L4 Landauer metering). no-evidence.
3. Live DB harmos.db is at alembic 0014; migration 0015 (retire revenue split) not applied; bazar_realms still has split_* columns. Ledger L32/S3 "head 0015" is true only for the code.
4. Claimed C21/C27 builder items ("old worktree script quarantined", "builder snapshot script passed scratch tests"): no artifact found. no-evidence.
5. F37 "CLOSED": the schema-drift check lives in merkle.py's self-test (check_schema_matches_migrations, passes when called) but pytest does not collect it and CI does not run it; commit e8af43b contains no test file despite its message. gap (closed on paper, unenforced).
6. Section 1 module table does not match planes.py: lists CORE, REALM, FLEET; registry has CONCLAVE, PROXY, STUDIO; GENESIS and STAMP "IN BUILD" in ledger, CURRENT in registry. Count 18 is right.
7. COSMOS package (6 files, S6 L275-279) never existed in git or on disk. no-evidence.
8. C1/D75 vocabulary: "ZK" still on rendered surfaces (Landing, Codex, glossary, VerdictModule, pitch-deck.md:335); Stage 4 item 4 open.
9. pitch-deck.md:267 "SHA-384 at the root holds 2^128 quantum collision" contradicts D140 and the code (SHA-256 root); pitch-deck.md:311 "forever" for an unanchored receipt; zero anchors exist.
10. C8 (halo2_gadgets version) not checked: only git commit 01c8884 recoverable from the binary. no-evidence. (C7 is answerable: only Poseidon gadget sources linked.)
11. Hard-coded module counts in frontend ("SIXTEEN" x3) and pitch deck ("18 PLANES") against the L77 rule; CONDUIT labelled "Post-quantum" against Section 17 "PROBABLY NOT".
12. Section 5 Stages 0-9: no stage definitions or acceptance criteria exist in the ledger file; STATE.yaml:23 still says stage 2. no-evidence.
13. Counts stale or wrong: Svelte 108 (never existed; 96), Svelte lines 47,321 (40,991), tracked files 523 (540), Python 172/118,109 (173/119,589), test files 21 (24), services 27 (31), models 11 (10), scripts 26 (33), merkle.py 146 KB (131 KB), epoch.py 559 L (585), "35-check" self-test attributed to rank_test.py (3 checks; 35 is nonce_analysis).
14. D86 CBOM claim "cannot carry unknown" while CBOM.json:453 reads "UNKNOWN - algorithm not probed" (and config shows HS256).
15. D91 cites a "key registry" (jarh wa ta'dil) as load-bearing; the KeyRegistry was deleted in e8af43b.
16. S18 "4 TB HDD" owned: not attached to this machine (lsblk). no-evidence.
17. D77 "one page": PROOF-SYSTEM.md is 111 lines.
18. RAG staging "all MATCH repo": 3 of 13 now differ (VOICE_PRESENTER.md, THEME_CONTRACT.md, motionRegistry.ts); staged manifest check shows 1 FAILED.
19. D74 job list for ci.yml misses the audit job (total 6 still right); typecheck and audit are continue-on-error, so effective gating jobs are 4.
20. F38 in L53 reads "accepts 16 hex"; code rejects everything except 16 hex.

## (b) Acceptance checklists / phases / stages in the slice, verbatim, with measured status

Section 5 header, line 242: "SECTION 5 — REMEDIATION STAGES  [carried; Stage 4 open items updated]"
Line 245: "Stages 0–9 carry forward unchanged. Stage 4 open items are now:"
Stage definitions 0-9 are NOT in the file (no-evidence; STATE.yaml:23-24 reads `stage: 2`, "ZK Conservation — tagged v0.3.0-zk, evidence INCOMPLETE").

Stage 4 open items (lines 247-252), status measured today:
- L247 "1. Tag v0.5.0, annotated, naming CURRENT and IN BUILD separately." → OPEN. `git tag -l` has no v0.4.0-anchored or v0.5.0.
- L248 "2. Vault purge: pk.key 528 MiB still in tree." → OPEN. artifacts/pk.key 553,912,075 B present (gitignored, never in git history).
- L249 "3. harmos-backend/README.md still claims to be the frontend at v3.0.0." → CLOSED (12113f9, 2026-11-08; README now describes the verification gateway). Ledger text stale.
- L250 "4. [NEW] Vocabulary sweep for F22 — the word "ZK" off every rendered surface." → OPEN (5 surfaces listed above).
- L251 "5. [NEW] Decide D79: recompile safe, or record UNSAFE as accepted scope." → OPEN. settings.json still UNSAFE; T32 accepts either path if recorded.
- L252 "6. [NEW] Regenerate the SRS at the correct size (D72 §4)." → OPEN. kzg.srs 16,777,476 B.

Current-State blocker list (lines 48-61), statuses measured: 1 incident residue (not observable), 2 P0-03/P0-05 open (circuit open confirmed), 3 F38 OPEN (confirmed, two checks fail), 4 F22 open (confirmed), 5 D140 unbuilt (confirmed), 6 C21/C27 builder repo and bundle guard (absent), 7 D95/D83 form (drafts only).

Section 16 gates C1-C9 (lines 846-854): C1 gap, C2 gap, C3 match, C4 untestable, C5 match, C6 untestable, C7 match, C8 no-evidence, C9 gap (see table).

Section 21 command formats A-D (lines 1012-1045): process definitions, untestable.

Definition-of-done reference at line 401: "DoD item 4 ("nothing DONE without a test") is no longer environment-conditional." → today's suite has 1 failing test, so the item is satisfied by environment but the suite is red.

## Coverage
Read every line 1-1153 (I read through the first four lines of Section 23). Audited lines 1-1143. Not audited: lines 1144-1150 (Section 23 ASK, outside the stated slice boundary). Rows I did not measure and why: all external prices/URLs/NIST/RFC facts (no network); .env value at S3 L202 (barred); D90 E4 2,000-signature result (needs HARMOS_PQC_PRIVATE_KEY); D72/D81 EZKL SRS-at-2^17, SAFE-mode digest and calibrate-settings experiments (would write artifacts); transport TLS posture (S17 L873); D83 provider KAT; incident-residue items (Stripe, JWT rotation).


Verdict tally (primary verdict = first word of last cell; compound rows counted once): match 115, stale 28, gap 20, no-evidence 6, untestable 33; total 202 rows.


---
> **2026-11-17 update:** `packages/crypto_core` was deleted by founder ruling. References above are historical. See `docs/adr/ADR-2026-11-17-crypto-core-deletion.md` (archive tag `archive/crypto_core-final`). Production crypto doctrine: `harmos.lib` single tree.
