> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.
> **Appendix to docs/collab/PROJECT_STATUS_AUDIT.md (2026-11-15).** Produced by a read-only audit subagent; copied verbatim from /tmp/harmos-audit/ledger_2.md. Rows are agent-measured. Items re-measured by the main session are listed in PROJECT_STATUS_AUDIT.md §0.3; where they disagree, the main document wins.

# Ledger audit, slice 2: HARMOS_MASTER_LEDGER_v1.6.md lines 1151-2300

Audit date 2026-11-15. Repo HEAD 8df0c1c. Read-only. Slice read in full (1151-2300).
Measurements taken on disk today: the working tree includes uncommitted changes (git status at start).

Paths: BE = harmos-backend, FE = harmos-frontend-v2, root = "/data/Omen/AI_Projects/Harmos AI".

Measurement notes used throughout:
- `scan.py` = my AST script at /tmp/harmos-audit/scan.py (function length = end_lineno-lineno+1; "swallow" = `except` handler whose only statement is `pass`/`continue`).
- Full pytest (`pytest -q -p no:cacheprovider` from BE, fixture env from conftest.py): `1 failed, 1685 passed` in 11.30 s (log /tmp/harmos-audit/pytest_full.txt). Failing test: tests/test_epoch_anchor.py::test_threat_model_rows_cite_tests_that_exist, "T33: unknown status 'DECIDED, UNBUILT'" (THREAT_MODEL.md row T33 added by commit 2f9f7c6, 2026-11-13).
- `npm run check` in FE: `COMPLETED 204 FILES 0 ERRORS 0 WARNINGS`, exit 0.
- DB: `/data/Omen/AI_Projects/Harmos AI/harmos.db` opened immutable=1 (read-only).

## 1. Claim table

| ID / ledger line | CLAIMED | MEASURED | VERDICT |
|---|---|---|---|
| L1163 | ask.py "46 KB, exists" | `wc -c BE/src/harmos/api/v1/ask.py` -> 46146 | match |
| L1164 | ask_pipeline.py "130 KB" | `wc -c` -> 130144 (3081 lines) | match |
| L1165-1166 | ask_evidence.py, ask_verdict.py exist | both present (40509 B, 44205 B) | match |
| L1167 | table `ask_receipts (0 rows)` | `select count(*) from ask_receipts` -> 0 (all 8 ask_* tables 0 except ask_metrics_events 22) | match |
| L1168 | frontend "AskHome, ReceiptPublic, VerifyPanel" | `find FE/src`: AskHome.svelte, VerifyPanel.svelte exist; no ReceiptPublic anywhere (`grep -rl ReceiptPublic src` empty); `src/routes/ask/PublicReceipt.svelte` exists instead | gap (name; file is PublicReceipt) |
| L1172-1173 | conservation circuit input_visibility Public (F22) | `python3 json: circuits/settings.json run_args.input_visibility` -> "Public" | match |
| L1157, L1527, D98 s2 | word "accurate" must not appear on any ASK surface | `grep -rniw "accurate\|accuracy"` over api/v1/ask.py, services/ask_*.py, models/ask.py, FE/src/routes/ask -> only models/ask.py:174 docstring `never a fake "92% accurate"`; FE hits are `blueprint-accurate` in a comment (OnboardingTour.svelte:2, cockpit.svelte.ts:12), not ASK surfaces | match |
| L1239 STATUS | ask.py and pipeline exist; "S4 calibration tables, S2 citation resolution at scale, and the threshold set do not" | Code: `grep -ci "corroborat\|lineage"` in ask.py, ask_pipeline.py, ask_verdict.py, ask_evidence.py, models/ask.py -> 0 each; no `ask-v1`/`thresholds_version` in src (`grep -rn "ask-v1" src` empty). Docs: BE/docs/ASK_CONTRACT.md exists (`## 5 · Threshold set ask-v1`, 13 acceptance tests at s10) and PARAMETERS.md s4 lists USE floor S1>=0.75 | match for code; stale for docs (threshold set now written down, not in code) |
| L1210-1222 | ASK receipt fields: q_hash=SHA-256(domain+question+salt), thresholds_version, ML-DSA-87 signed | models/ask.py:600-640 AskReceiptModel: `question_hash = sha256(normalized question)`, no salt, no thresholds_version column, signature via PQCSigner; ask_verdicts has `policy_snapshot` JSON | untestable (design; note: built model differs from the stated field set) |
| L1180-1207 | five signals S1-S5, four verdicts via thresholds | four verdict states exist (models/ask.py:158-161 USE/CHECK/DO_NOT_USE/UNKNOWN); S1-S5 as defined not in code (0 hits for lineage/corroboration) | untestable (design; signals not built, consistent with IN BUILD) |
| L1253-1260 | "four uvicorn instances run on 8001/8003/8005/8007" | `ps aux`: one uvicorn, `--port 8002`. Ports 8001/8003/8005/8007 appear only in THREAT_MODEL.md:27 (T15), HANDOFF.md:777, ledger, uv.lock, tests/test_conduit_live.py | stale (runtime snapshot; 1 worker today) |
| L1258-1260 | rate limit + Merkle counters in process memory | `BE/src/harmos/middleware/__init__.py:6 limiter = Limiter(key_func=get_remote_address)` with no storage_uri; verify.py:656 same; `grep -rn redis src` -> only config.py REDIS_URL/REDIS_PREFIX, never imported; THREAT_MODEL T15 status OPEN | match |
| L1260, D99 s2 | "redis>=5.1.0 is already a dependency" | pyproject.toml:24 `"redis>=5.1.0,<6.0.0"` | match |
| L1282 | "NOT BUILT. Tables exist, 0 rows." | harmos.db: 77 tables, none with tenant/tenancy/quota semantics (`identity_api_keys` has tenant_id, 187 rows); no BAZAR-API tenancy table | gap (no tenancy tables exist; NOT BUILT part is right) |
| L1295 | "reproduce all 47 error strings" | `sed -n 635,706p BE/docs/WIRE_FORMAT.md \| grep -cE '^\| \`E_'` -> 45 rows; 46 distinct `E_*` tokens in the file | gap (45 table rows, not 47) |
| L1297-1298 | TV-01..TV-25 "once the vector generator exists" | `grep -c "^| TV-" WIRE_FORMAT.md` -> 25; `ls BE/scripts \| grep emit` empty; WIRE_FORMAT s13 item 11 "scripts/emit_vectors.py does not exist" | match |
| L1316 | second verifier "UNASSIGNED" | `git ls-files \| grep -E '\.(rs\|go)$\|Cargo.toml\|go.mod'` -> empty; only Python verifiers (verify.py, scripts/verify_*.py) | match |
| L1330-1344 s26 | ML-DSA-44 witness cosign, gossip endpoint+cron | `grep -rniE "cosign\|gossip"` in BE/src, BE/scripts -> no code (only ZK "witness" hits and `"ML-DSA-44"` as a tamper string in merkle.py:3049,3217). PARAMETERS.md s6 records the choice | match (design, unbuilt) |
| L1361-1377 s27 | 17 gap rows each point to D92-D101, s18.1, E11, E12 | D92-D101 each present once (`grep -c "^D9x ("`); s18.1 at L1085; E11/E12 at L1506/L1512 | match (cross-references resolve) |
| L1371 s27 row 11 | "Mutation harness / claim render gate: described, no owner" | no mutation harness in BE/scripts, tests, FE/scripts. `FE/scripts/plain-language-scan.mjs` + test exist, untracked (`git status`: `?? harmos-frontend-v2/scripts/`), not in CI; running `node scripts/plain-language-scan.mjs src` -> `scanned 123 file(s): 205 error(s), 1018 warning(s)`, exit 1 | stale (a partial claim scan now exists, untracked) |
| L1389-1395 D92 s2-s4 | conservation gate "should carry the name" jabr; ln f table from ln 2 by recursion (E11) | `grep -rniE "jabr\|abu.al.wafa\|ln_table"` over BE/src, BE/scripts -> empty | untestable (design intent; none built) |
| L1402-1404 D92 s7 | "ask_pipeline.py is 130 KB with no explicit state machine" | 130144 B; `grep -niE "state.?machine\|TRANSITIONS"` in ask_pipeline.py -> empty | match |
| L1410-1423 D93 M1-M4 | "four mechanisms, each a build gate" | `grep -rliE "isnad\|jarh\|muhkam\|tawatur"` over BE/src, BE/scripts, FE/scripts, .github -> empty. ci.yml has 6 jobs (lint, typecheck, audit, migrations, test, docker), none of these | untestable (design; no gate built) |
| L1421-1423 D93 M4 | "V, C and p published in PARAMETERS.md. Today k=2 is unstated" | PARAMETERS.md:56-64: V, C, p each `**UNVERIFIED — founder decision**`; k "derived once set" | gap (symbols published, values not) |
| L1432-1433 D95 s1 | "epoch.py carries 172 consistency cases plus 48 differential cases" | `pytest --collect-only` on tests/test_epoch_anchor.py: 153 `test_consistency_proof_round_trips_for_every_size_pair` + 10 other consistency tests = 163; "both_implementations_build_the_same_tree_shape" 16, `*_matches_reference` 14; no test labelled differential. 395 cases in file. 172/48 not reproduced | gap (counts do not reproduce: 163 consistency, no 48) |
| L1443-1455 D96 s3 | "ln f slack unbounded defect is closed by two published theorems and roughly thirty lines" | `grep -rniE "audenaert\|fannes\|klein"` in *.py -> none; only docs (PARAMETERS.md:92 `Klein ceiling at N=4 = ln 4 = 1.386`, math correct: ln 4 = 1.3863). PARAMETERS.md:91 still reads `ln f lookup slack: UNVERIFIED — not bounded analytically` | gap (no code; PARAMETERS contradicts "closed") |
| L1456-1465 D97 | "dt is unset in every document" | PARAMETERS.md:87 `dt (step size) \| **UNVERIFIED — founder decision**` | match |
| L1483-1495 D100 | "Until answered, KUN is a specification and not a circuit" | no KUN circuit code (`grep -rniE "kun.?pq\|\bfri\b"` BE/src, BE/scripts, packages -> empty). Untracked BE/scripts/build_conservation_circuit_3flow.py is a conservation-circuit builder (imports torch), not K-hat | match |
| L1506-1519 E11-E13 | experiments defined with falsifiers | E1 and E4 scripts exist (scripts/rank_test.py "E1 — the Jacobian rank test", scripts/nonce_analysis.py "E4"). No E11/E12/E13 code. `ls BE/reports` has only wire_audit_*.txt and backend_routes.txt: no E-series result reports | untestable (design); D108 "each reported pass or fail": no-evidence on disk for E1/E4 result files |
| L1525-1532 C10 | "No verdict without a published, versioned threshold set" | ask_verdicts.policy_snapshot JSON exists (models/ask.py:550) but no named/versioned threshold set `ask-v1` in code | gap (policy_snapshot only; no version id) |
| L1529 C12 | no multi-tenant quota in a per-process counter | no Bazar API tenancy shipped (see L1282); in-process Limiter | match (constraint not violated) |
| L1592 s23.1 STATUS | "NOT BUILT. ask.py has routes; the ingestion contract does not exist." | `grep -rniE "no_answer_supplied\|PASSTHROUGH\|RELAY\|M1\|M2\|M3" ask.py ask_*.py models/ask.py` -> none | match |
| L1588-1590 s23.1, L1676-1682 s28.4 | question/answer text NEVER stored; retention zero; "a user must be able to obtain a receipt whose text is unrecoverable" | `pragma table_info`: ask_queries has `question_text`, `answer_text`; ask_query_cache has `question_exemplar`, `answer_text`. Default `privacy_mode: str = PrivacyMode.RETAIN` (ask_pipeline.py:2088, 2732); ZERO mode scrubs (models/ask.py:359 `self.question_text = ""`, ask_pipeline.py:962) | gap (default path retains text; zero-retention is opt-in) |
| L1595-1616 s23.2 | "user who receives DO NOT USE has no recourse"; dispute -> new receipt with `supersedes` | `ask_appeals` table (0 rows) + AskAppealModel exist (models/ask.py:764); `grep -rn supersedes src` -> none | stale (an appeal path exists in schema; `supersedes` not implemented) |
| L1623-1625 s28.1 | "Rotation exists in code (citadel_service)" | citadel_service.py:2023 `rotate_keys` docstring: "The ML-DSA-87 identity key is long-lived by design — it comes from the environment seed — so what rotates in-process is the session keypair". No REVOKED registry append / E_KEY_REVOKED in src (`grep -rn "E_KEY_REVOKED" src` empty; only in WIRE_FORMAT.md) | gap (signing-key rotation/revocation not in code; session KEM key rotates) |
| L1636-1639 s28.1 | revocation in checkpoint positions, WIRE_FORMAT s6.3 and s13 item 8 | WIRE_FORMAT.md:363 `### 6.3 Revocation semantics`, s13 item 8 "Revocation granularity" | match |
| L1641-1653 s28.2 | "The replica exists (D63); the drill does not" | replica: /data/Omen/backups/harmos-log-record (manifest.json, manifest.sha256). `python3 scripts/replicate_log.py --verify /data/Omen/backups/harmos-log-record` -> `verify: 6 objects, 0 mismatches`. receipts.jsonl/anchors.jsonl/proofs.jsonl/registry.jsonl are 0 bytes while harmos.db has 16 execution_receipts. manifest "immutability": "unverified". No restore script (`ls BE/scripts \| grep -i restore` empty) | match (drill absent); note replica holds 0 receipt bytes |
| L1657-1666 s28.3 row 1 | key from fresh seed, never literal; "no seed in code" | tests/test_no_simulated_pq.py (17 tests) + tests/test_pq_kats.py (42) pass in full run; conftest uses fixture seed only | match |
| L1662 s28.3 row 2 | fingerprint recorded and published | harmos.db genesis_epoch row: epoch 0, fingerprint `1e4f07b9c5944dcf`, ML-DSA-87, recorded 2026-11-02T16:05:25Z; 16 hex chars (F38 class). Publication not found in docs | match for "recorded"; no-evidence for "published" |
| L1663 s28.3 row 3 | receipts 1-14 flagged pre_genesis_non_canon, count = 14 | `select canon_status,count(*) from execution_receipts group by 1` -> `canon 2`, `pre_genesis_non_canon 14` | match |
| L1664 s28.3 row 4 | exclusion statement written and hashed into genesis object; digest exists | genesis_epoch columns: epoch, fingerprint, algorithm, public_key_hex, recorded_at, receipts_at_genesis, note; `note` is a one-line string, no digest column. WIRE_FORMAT s13 item 9: "genesis statement, the prose explanation of the fourteen excluded receipts, and log_id have not been produced" | gap |
| L1665 s28.3 row 5 | genesis registry root, >= 1 entry | `select count(*) from citadel_keys` -> 0 | gap |
| L1666 s28.3 row 6 | log_id = SHA-256(LOG_ID_DOMAIN || canonical(genesis)), reproducible | WIRE_FORMAT.md:127 `LOG_ID_DOMAIN ... IN BUILD`; no genesis statement or log_id produced | gap |
| L1657 s28.3 heading | "referenced eleven times, never written" | not counted (low value); s28.3 now exists | untestable |
| L1689-1695 s28.5 | incident severities and response times | policy, no mechanism | untestable (policy text) |
| L1701-1716 D102 s1 | pk.key 553,912,075 B = 528 MiB, gitignored, untracked, present since >= 2026-11-04 | `ls -l BE/artifacts/pk.key` -> 553912075, mtime Nov 3 14:23; 553912075/2^20 = 528.25; `git check-ignore -v` -> BE/.gitignore:11 `artifacts/pk.key`; `git ls-files BE/artifacts` -> manifest.json, proof.json, proof_bad.json, vk.key only | match |
| L1704-1708 D102 s2-3 | no record of generation/digest for pk.key; vk.key digest pinned | manifest.json has vk_sha256 `6756b823...` (matches `sha256sum vk.key` prefix 6756b82378ca0608) and srs_sha256, no pk digest; `grep -rn pk_sha256` empty; ezkl_engine.py:58 B4 note and THREAT_MODEL T17 record it as open; scripts/build_conservation_circuit.py:468 writes pk.key (a regeneration path exists) | match (pk digest and move still open) |
| L1756-1762 D107 | ".fix_backups/ IS FIFTY-TWO DIRECTORIES nobody has explained"; gitignored at root rule 90 | `ls .fix_backups \| wc -l` -> 11 (20261111-184149 ... 20261112-213256, 116 KB total); `git check-ignore -v` -> .gitignore:90 `.fix_backups/`; created by BE/scripts/apply_fixes.py:182; earliest dir dated 2026-11-11, i.e. after the 2026-11-08 entry | stale (11 dirs, created by apply_fixes.py after D107 was written; the 52 are not on disk) |
| L1729-1739 D104 s1 | "1,655 passing tests"; "No coverage tool is installed" | full run: 1685 passed, 1 failed (1686 collected). `ls .venv/.../site-packages \| grep -i cov` empty; pyproject has no pytest-cov/coverage | stale for 1,655 (now 1,686 collected); match for no coverage tool |
| L1740-1748 D105 | version-skew support matrix missing | `grep -rniE "support matrix"` in BE/docs, docs -> none; WIRE_FORMAT s11.1 only says refuse unknown version with E_VERSION_UNKNOWN | match |
| L1717-1727 D103 | missing: continuity instrument, licence on WIRE_FORMAT.md, shutdown procedure | `git ls-files \| grep -iE "licen\|copying"` -> empty; `grep -niE "licen[sc]e" WIRE_FORMAT.md` empty; no shutdown doc found | match |
| L1749-1755 D106 | CEO PAS-officer constraint is an untracked blocker | external fact | untestable (external fact) |
| L1763-1777 D108 | E1-E13 adopted as method | see E-series row | untestable (policy) |
| L1778-1797 D109 s3 | "TODAY THE PROJECT HOLDS ZERO OF THE SEVEN" properties; "zero receipts, zero anchors" | seven: second verifier (none), rank test (script exists, no recorded result), witness quorum (none), two assumption families (no SLH-DSA: cryptography 50.0.2 has no slhdsa module), 384-bit hash (epoch.py/merkle.py: 0 sha384/sha512 uses), SCITT (none), calibrated gate (none) -> 0 of 7 holds. harmos.db: `epoch_anchors` 0, `anchor_proofs` 0. `execution_receipts` 16 rows (2 canon, 14 pre_genesis_non_canon) | match for 0/7 and zero anchors; gap for "zero receipts" (2 canon rows signed under epoch 0) |
| L1803-1806 C14 | no superlatives on any surface | `grep -rniE "most advanced\|most secure\|world's first\|world's best\|the only receipt\|truth machine\|100% truth"` over FE/src, BE/src, SDKs, pitch, READMEs -> only BE/README.md:74 (the rule itself) | match |
| L1826, L2100 D110 s3 | "THEME_CONTRACT.md does not exist and no token has been extracted" | `/data/Omen/AI_Projects/Harmos AI/THEME_CONTRACT.md` exists, 350 lines, first committed c72b102 on 2026-11-08 22:32 (same day as ledger entry); s2 colour table: #22c55e 250, #f59e0b 201, #00e5ff 157, #ef4444 125 vs measured today 251, 202, 158, 125 (the +1 = untracked src/lib/polish.css) | stale |
| L1844-1845 s29.1 KNOWN | Svelte 5, Vite 6, TS 5.7; CODE_STANDARD.md exists | node_modules: svelte 5.57.1, vite 6.4.3, typescript 5.9.3 (package.json ^5.7.3); FE/CODE_STANDARD.md 536 lines | match |
| L1846-1848 s29.1 | `npm run check` = svelte-check + tsc, 0 errors 0 warnings | package.json scripts.check as stated; run today -> `204 FILES 0 ERRORS 0 WARNINGS`, exit 0 | match |
| L1850-1852 s29.1, D114 s1 | copy.ts 274, glossary.ts 171, verifyCopy.ts 111 lines; glossary has zero importers; verifyCopy is the only one the verify surface imports | `wc -l` -> 274, 171, 111. Importers: `grep -rn "lib/copy\|/copy'\|verifyCopy\|/glossary" src` -> one hit: VerifyPanel.svelte:16 imports verifyCopy. copy.ts also has zero importers | match (and copy.ts is equally unimported) |
| L1859-1861 s29.2 | motionRegistry.ts "declared, not yet created" | exists, 514 lines, tracked (c72b102), currently modified (+89 lines uncommitted) | stale |
| L1863-1879 s29.2 rules 1-2 | unique `id`, unique `keyframes` | parse of motionRegistry.ts: 22 ids, 0 duplicate ids; 34 keyframes strings, 0 duplicates | match (inside the registry) |
| L1876-1879 s29.2 GATE | "declared, not built": scan failing build on duplicate id/keyframes/unregistered keyframes | FE/package.json scripts: only `scan:copy`, `scan:copy:test`; no motion scan in scripts/ or CI. Measured: 248 distinct `@keyframes` names defined in FE/src (regex incl. a few comment false positives), ~218 absent from the registry, 15 names defined in more than one file (title-in x10, panel-in x10, metric-in x9, live-blink x6, line-in x6, veil-in x3, ...) | match (gate not built; defect it would catch present) |
| L2178-2180 C15, D111 s2 | no new screen/component without registry entry | registry `usedOn` names 4 files (VerifyPanel, ask/AskHome, ask/EvidenceDrawer, ask/VerdictStrip); FE has 95 route/component .svelte files; 92 contain motion constructs, 88 of those are not in any `usedOn` | gap (C15 satisfied only for the 4 registered screens; the constraint is for new screens, so this measures the backlog) |
| L1881-1889 vs L2109-2110 | s29.2: "CORRECTION: one animation per screen was wrong"; D111 s4: "CEILING: one registered animation per screen" | both texts still in the slice; contradict each other | gap (internal contradiction; D111 s4 was not corrected) |
| L1897-1898 s29.3 | three verify states; block_height null renders "not anchored", never 0 or blank | `grep -rniE "not anchored" FE/src` empty; `grep -rn block_height FE/src` empty; verifyProof.ts:28 `AnchorState` = valid{blockHeight}/pending/invalid/unavailable (four states, different names) | gap |
| L1899-1900 s29.3, H7 | "no literal user-facing string in a .svelte file" | plain-language-scan: 1018 `inline-english` warnings across 123 files | gap |
| L1929-1931 s30.1 | "D50 written twice, one VOID-marked; D63 written twice; D56, D57, D58 never written ... in this file" | The ledger contains no D1-D68 entries at all: first decision heading is D69 at L372. `grep -nE "^D(50\|63\|56\|57\|58)\b"` -> no heading; "VOID" occurs only in L1929-1930 prose. Also absent from the first tracked version (04421be). Duplicate D-headings in the current file: none | no-evidence (the failures cannot be reproduced in this file or its tracked history) |
| L1939-1944 s30.2 | Current State block between markers | L16 `===== BEGIN CURRENT STATE`, L93 `===== END CURRENT STATE` | match |
| L1971-1975 s30.5 | "One command allocates and appends the number; the append refuses if the number already exists" | `git ls-files \| grep -iE "ledger\|allocate"` -> only one-off BE/scripts/ledger_fix_2026_11_04*.py, ledger_amend_2026_11_04.py; no allocator | gap (no such command on disk; D65 s5 "rule, not yet a script" still holds) |
| L1977-1986 s30.6 | completion needs gate evidence, ledger row replaced, CR block, PGR row, arithmetic | process; not machine-checkable | untestable |
| L1992-2001 s31.1 / C16 | "NO NEW FEATURE FILE MAY BE CREATED WHILE ANY P0 ROW IS OPEN" | `git log --since=2026-11-08 --diff-filter=A` adds: BE/scripts/nonce_analysis.py, rank_test.py, tests (3), migrations/0015, conftest.py, FE/src/lib/motionRegistry.ts, 47 files under harmos-presenter/; untracked today: BE/scripts/build_conservation_circuit_3flow.py (on the P0-05 circuit path), FE/src/lib/bitcoinTip.svelte.ts, polish.css, viewTransitions.ts, harmos-presenter/__init__.py, __main__.py. P0-03 and P0-05 are open. Ledger L2412 (D122 s5, outside slice) scopes C16 to files importing an open-P0 module; presenter imports nothing from harmos (`grep "from harmos" harmos-presenter` empty) | stale (literal rule violated; later D122 s5 narrows it; build_conservation_circuit_3flow.py touches the open P0-05 path) |
| L2018 P0-01 "Lines 3,896" | merkle.py 3,896 lines | `wc -l` -> 3505; `git show e8af43b^:...merkle.py \| wc -l` -> 3896 | stale (3,896 was the pre-e8af43b size) |
| L2018 P0-01 | "33 swallows RETIRED ... they sit in check_* self-tests and __del__" | scan.py today: 25 swallows, all 25 inside `check_*` functions (0 in `__del__`); pre-e8af43b file had 33 | stale (25 today; the other 8 left with the deleted KeyRegistry, which is not "retired as a finding") |
| L2018 P0-01 | "duplicate schema DDL DELETED by e8af43b with check_schema_matches_migrations() added" | e8af43b exists (2026-11-08 22:19, merkle.py -458/+34 lines); `grep -c "CREATE TABLE" merkle.py` -> 0 (was 1 before); `class KeyRegistry` absent; `check_schema_matches_migrations` at merkle.py:3169 | match |
| L2018 P0-01 | "226-line critical function NONEXISTENT" | max function length: 65 (`_replay_multi_levels`); pre-e8af43b max 82 (`verify_multi_inclusion`); no 226-line function in either | match |
| L2018 P0-01 | "verify_multi_inclusion cut 82 to 49 in 1e8a49c ... cross-check PASSED" | 1e8a49c exists (2026-11-11); scan.py: `verify_multi_inclusion` 49 lines; before: 82. Cross-check: not reproducible from disk | match for 82->49; cross-check untestable |
| L2018, L2038-2039 P0-01 closure test | s31.4 item 3: "a test exists that FAILS if the defect returns" | `check_schema_matches_migrations` is registered in merkle.py's own `_SELF_TEST_REGISTRY` (54 `@_self_test` mentions). `grep -rn "run_self_test\|_SELF_TEST_REGISTRY" tests scripts` -> no caller outside merkle.py; no pytest module executes it. I ran `run_self_test()` by hand: 49 checks, 47 pass, 2 fail (`signed_manifest_roundtrip`, `signed_manifest_tamper`: "ValueError: fingerprint must be 16 lowercase hex characters"; may be environment-dependent, not investigated). The only pytest coverage of 0007 is none (`grep -rn 0007 tests` -> test_pq_kats docstring only) | no-evidence (closure test exists but is not run by the suite; same class as F39) |
| L2019 P0-02 | verify.py 2,884 lines; 0 swallowed handlers; largest function 78; 2 prints in selftest_entrypoint | `wc -l` 2883; scan.py: 0 swallows, largest `verify` 78 lines, prints at verify.py:2878 and :2879 (inside `selftest_entrypoint` at :2869) | match |
| L2019 P0-02 | F39: 561 self-test lines never ran by pytest, wired in 50b6dfe | 50b6dfe exists (tests/test_verify_selftests.py +84); `EXPECTED_COUNT = 24`, `SELF_TESTS` tuple at verify.py:2813; 27 tests collected and pass | match |
| L2019 P0-02 | "Remaining 1,201 lines are declarations, not code" | not computed | untestable (not measured) |
| L2020 P0-03 | security.py 2,568 lines; "longest function 124 lines"; "T3 boundary with no named invariants"; OPEN | `wc -l` 2568; scan.py longest function: `decrypt_envelope` 79 lines (73 `evaluate`); same 79 at every commit since 771bfdb; 0 swallows, 0 H1-H5/H12 markers; no test module imports `harmos.core.security` (`grep -rln "harmos.core" tests` empty); word "invariant" appears once (:575 a string key) | gap for "124 lines" (never true by AST; 79); OPEN status still correct (no direct tests, no named invariants) |
| L2021 P0-04 | epoch.py 559 lines; "172 consistency cases pass"; open item is D95 MMR decision; row = DECISION | `wc -l` -> 585 (also 585 at 04421be, the first tracked ledger); 163 consistency tests (not 172); all pass except unrelated T33 doc test. D95 resolved 2026-11-13 by D149 (ledger L3284, RFC 6962 for all three trees) | stale (decision made; row not replaced) and gap on 559/172 |
| L2022 P0-05 | "check_mode UNSAFE (F24); SRS 4x oversized (D81); srs_path required by verifier against an 8 MiB cap (D67 s5)" | circuits/settings.json `"check_mode":"UNSAFE"`; run_args.logrows 17, num_rows 38, total_assignments 77; kzg.srs 16,777,476 B (manifest srs_bytes same) = 2x the 8,388,608 example cap in verify.py:59; verify.py:928-934 serves the SRS only when under HARMOS_VERIFY_MAX_ARTIFACT_BYTES; ezkl_engine.py:588 passes srs_path to ezkl.verify; ezkl_engine.py:46 B1 note. 4x factor not reproduced (needs ezkl calibration) | match (open); 4x untestable here |
| L2024-2027 P1 rows | line counts: chronicle 4,142; conclave 3,544; sentinel 3,319; ask_pipeline 3,081; citadel 2,217; conduit 2,201; synod 2,131; oracle 1,819; bazar_deals 1,540; models/bazar 1,630 | `wc -l` -> 4141, 3543, 3318, 3081, 2216, 2201, 2131, 1819, 1540, 1618 (ledger counts = wc+1 except models/bazar.py 1,618, 12 lines less after B-4, 450bdb6) | match (all within 1 line) except models/bazar.py stale |
| L2029-2037 s31.4 | four requirements to close a P0 | see section (b) | see (b) |
| L2041-2050 s31.5 | order P0-03 -> P0-05 -> P0-04; old order retired in place | text consistent with Appendix G; D113 s3 (L2127) still lists the retired order | stale (D113 s3 not marked) |
| L2121-2122 D113 s1 | "Five P0 rows are open" | table today: P0-01 CLOSED, P0-02 CLOSED, P0-03 OPEN, P0-04 DECISION (decided by D149), P0-05 OPEN | stale (2 open, 1 decided) |
| L2060-2078 s32 H1,H2,H3,H4 | TODO/FIXME/XXX/HACK, NotImplementedError, sole `pass`, `if False:` | AST/regex over all BE/src/harmos/**/*.py: TODO etc. 0; NotImplementedError 0; sole-`pass` functions 0; `if False:` 0 | match (none present) |
| L2064-2066 s32 H5 | "the 56-handler class, D70" | all of BE/src: 48 swallow handlers (merkle.py 25, api/v1/conclave.py 5, core/llm.py 4, synod_service 2, oracle_service 2, 9 files x 1) | stale (48 by my count vs 56) |
| L2073 s32 H11 | "VECTOR-PENDING wire-format entry (25 of these)" | `grep -c "VECTOR-PENDING" WIRE_FORMAT.md` -> 25 lines; `grep -c "^| TV-.*VECTOR-PENDING"` -> 23 table rows (TV-02, TV-05..TV-25 + TV-?); 25 TV rows total | match on line count 25, 23 rows |
| L2072 s32 H10 | "an artifact with no provenance record (pk.key, D102)" | see D102 row | match |
| L2074 s32 H12 | bare `assert` in non-test code | 1: BE/src/harmos/services/bazar_integrations.py:770 `assert r is not None` | present (1 instance) -> gap vs a clean file |
| L2070-2071 s32 H8 | route defined and not mounted | all 25 api/v1 modules imported and `include_router`ed in api/v1/router.py (24) + verify_router in main.py:119 | match (0 unmounted) |
| L2071-2072 s32 H9 | referenced screen with no file | see D115 row | see D115 |
| L2077-2078 s32 H14 | KNOWN_FAILURES / xfail / assertion-cannot-fail | `grep -rn "xfail\|KNOWN_FAILURES" tests` empty; one conditional skip: tests/test_conservation_zk.py:8 `skipif(not all artifacts exist)` (3 tests; artifacts present locally so they ran; test_verify_router.py:64 states "No skips") | match locally; skips in CI |
| L2085-2088 s32 THE SCAN | "declared, not built" one script reporting H1-H14 | no such script in BE/scripts (list: wire_audit.py is route-wiring audit only) | match |
| L2142-2152 D115 | AuditsPage, StatusPage, HowItWorks, GlossaryPage, NotFound, SignupPage, ProfilePage, GenesisMoment referenced with no file; /audits has no route | `find FE -name "<name>*"` (excl. node_modules, dist) -> none for all 8; references in src/package.json/vite.config.ts/index.html: none (NotFound hit is `receiptNotFound` in copy.ts); router.svelte.ts has no "audits". The "build package" itself is not in the repo (founder_guide.md:266 `F-2 ... queued`) | match for file absence; build-package reference untestable; resolution (build or remove) not recorded on disk |
| L2153-2161 D116 s1 | "workflow has no npm step... 108 Svelte files and 8,292 lines of TypeScript are gated by nothing" | .github/workflows/ci.yml: jobs lint, typecheck, audit, migrations, test, docker; `working-directory: harmos-backend`; no npm/svelte-check/tsc. FE today: 96 .svelte (111 incl. .bak), 8,470 lines of non-.d.ts .ts (27 files) | match for no CI; stale for 108 / 8,292 |
| L2157-2158 D116 s3 | "third in the CI order after verify_all and the ruff widening" | ci.yml has no verify_all step; ruff step is `ruff check src/` | gap (neither predecessor in CI) |
| L2163-2172 D117 | claim render gate "Nobody owns it"; D114 first | gate partially exists: FE/scripts/plain-language-scan.mjs rules retired-claim, unsupported, missing-status, numeral-in-prose, pq-on-zk, zk-covers-fees, gated-slogan, inline-english; untracked, not in CI; breakdown of 205 errors: 114 missing-status, 47 numeral-in-prose, 24 retired-claim, 19 unsupported (D66 s3 said 122). D114 consolidation not done (verifyCopy.ts still exists) | stale (gate exists untracked; 205 errors; D114 undone) |
| L2131-2141 D114 s3 | "consolidate to copy.ts + glossary.ts, move verifyCopy.ts exports in, delete it" | verifyCopy.ts still present and imported by VerifyPanel.svelte:16 | gap (action not done) |
| L2288 D120 R1 | ML-DSA-87 receipts CURRENT | `cryptography.hazmat.primitives.asymmetric.mldsa` imported (merkle.py:127); tests/test_pq_kats.py 42 pass; harmos.db execution_receipts: 2 canon rows with key_fingerprint 1e4f07b9c5944dcf | match |
| L2289 D120 R2 | SLH-DSA root second family: decided (D83), wheel pending | cryptography 50.0.2 asymmetric dir: dh dsa ec ed25519 ed448 mldsa mlkem rsa x25519 x448; no slhdsa; `grep -rniE "slh.?dsa\|sphincs" BE/src BE/scripts` -> citadel_service.py/oracle/conduit text hits only | match |
| L2290 D120 R3 | SHA-384 checkpoint root decided (D85), unbuilt | epoch.py/merkle.py: 0 uses of sha384/sha512; D140 (ledger Appendix H, L~3000) later makes SHA-512 binding | match (unbuilt) / stale (SHA-384 superseded by SHA-512) |
| L2292 D120 R5 | ML-KEM transport: wheel present, wiring pending | `asymmetric/mlkem.py` present; `grep -rn mlkem BE/src` empty; conduit_service.py:168 "Noise_IK_ML-KEM-1024 simulation" using hashlib sha3 (conduit_service.py:642) | match |
| L2293 D120 R6 | HS256-or-better session tokens "unprobed" | config.py:53 `JWT_ALGORITHM: str = "HS256"`; security.py:136 `from jose import JWTError, jwt`; python-jose 3.5.0 still installed (pyproject.toml:25), ci.yml comment says it is "replaced at Stage 1" | match (still unprobed; python-jose not replaced) |
| L2294-2296 D120 R7 | KUN-PQ (FRI-class) | no code | untestable (invention in progress; none on disk) |
| L2304-2307 D120 s4 | "today 0/7, zero receipts, zero anchors" | R1, R4 shown CURRENT in same list, so 0/7 is not computed from the ladder as listed; epoch_anchors 0; execution_receipts 16 | gap (0/7 vs R1 and R4 CURRENT in L2288-2291, not reconciled; "zero receipts" contradicted by 2 canon rows) |

## 2. (a) Gap and no-evidence rows, ranked by impact

No-evidence:
1. P0-01 closure (L2018, s31.4 item 3): the only regression test for the closed defect (`check_schema_matches_migrations`) lives in merkle.py's self-test registry and no pytest module calls `run_self_test()` (no caller in tests/ or scripts/). The same registry has 2 failing checks when run by hand (`signed_manifest_roundtrip`, `signed_manifest_tamper`). The row is marked CLOSED without a test the suite executes.
2. s30.1 (L1929-1931): "D50 twice, D63 twice, D56-58 never written" cannot be reproduced; the ledger file holds no D1-D68 entries and never did in tracked history.
3. s28.3 row 2 "published" fingerprint: recorded in genesis_epoch, no publication found.
4. D108 "each E reported pass or fail": no E-series result files on disk (BE/reports holds only wire_audit_* and backend_routes.txt).

Gap (claim false or incomplete today):
1. L1588-1590 s23.1 and s28.4: "question and answer text NEVER stored". Schema stores them (ask_queries.question_text/answer_text, ask_query_cache.question_exemplar/answer_text); default privacy_mode is RETAIN.
2. L1623-1625 s28.1: "Rotation exists in code": only the session KEM keypair rotates; no signing-key revocation (REVOKED entry / E_KEY_REVOKED) in code.
3. s28.3 rows 4, 5, 6 not met: no exclusion-statement digest, citadel_keys = 0 rows, no log_id.
4. L1897-1898 s29.3: no "not anchored" string, no block_height in FE; AnchorState taxonomy differs.
5. L2020 P0-03: "longest function 124 lines" never true (79 at every commit since 771bfdb). security.py has no direct tests.
6. L2021 P0-04: 559 lines (585 at first tracked ledger and today), "172 consistency cases" (163 measured), "48 differential" (not found).
7. L1295: "47 error strings" vs 45 table rows (46 distinct tokens).
8. L1421-1423 D93 M4: V, C, p are named in PARAMETERS.md but all UNVERIFIED; k unset.
9. L1450 D96 s3 "closed by two theorems and thirty lines": no such code; PARAMETERS.md:91 says slack not bounded analytically.
10. L1282: "Tables exist, 0 rows" for Bazar API tenancy: no tenancy tables.
11. L2157-2158 D116: verify_all and widened ruff are not in CI, so the stated CI order predecessor steps are absent.
12. L2131-2141 D114: verifyCopy.ts not consolidated.
13. L1881 vs L2109: ceiling statements contradict (D111 s4 uncorrected).
14. C15 backlog: 88 motion-using files unregistered; 15 keyframe names defined in multiple files.
15. L1971-1975 s30.5: no D-number allocation command exists.
16. L1168: frontend file named PublicReceipt.svelte, not ReceiptPublic.
17. L2074 H12: 1 bare assert (bazar_integrations.py:770).
18. D109/D120: "zero receipts" while harmos.db has 2 canon signed receipts.
19. L1525 C10: no versioned threshold-set identifier in code (policy_snapshot JSON only).
20. L2304 D120: "0/7" not reconciled with R1 and R4 shown CURRENT.

Stale (was true or intended, superseded):
THEME_CONTRACT.md "does not exist" (exists since 2026-11-08); motionRegistry.ts "not yet created"; 4 uvicorn workers (1 today on 8002); .fix_backups 52 dirs (11, created later by apply_fixes.py); 1,655 tests (1,686); 108 .svelte / 8,292 TS lines (96 / 8,470); P0-01 3,896 lines and 33 swallows (3,505 and 25, all in check_*); P0-04 "DECISION" (D149 decided 2026-11-13); D113 "five P0 open" (two); D113 s3 order; ASK threshold set "does not exist" (documented in ASK_CONTRACT.md s5); s23.2 "no recourse" (ask_appeals exists); Section 27 row 11 (plain-language-scan.mjs exists untracked); C16 literal text vs D122 s5; 56 swallows (48); models/bazar.py 1,630 lines (1,618); D120 R3 SHA-384 (superseded by D140 SHA-512).

Not in the ledger claim but found in the measured area: the full suite is not green today (1 failed: THREAT_MODEL T33 status vocabulary); ledger elsewhere cites exit=0 gate. BE/src/harmos/lib/.merkle.py.p0_01.bak (145,874 B, gitignored via *.bak) sits in the P0-01 source directory.

## 3. (b) Acceptance checklists, phases, stages, definitions of done in slice

Verbatim quotes with line numbers and measured status.

1. L1298-1299 s25 "WHAT THE SECOND IMPLEMENTATION MUST DO": items 1-5 (read WIRE_FORMAT.md only; reproduce all 47 error strings; reproduce VALID line field order; reproduce TV-01 to TV-25 once the vector generator exists; disagree loudly). Status: NOT STARTED (no second implementation; emit_vectors.py absent).
2. L1306-1310 "Minimum bar (C13)": Language Python vs Rust or Go; author different; reading independent; shared code none. Status: NOT MET (no non-Python verifier).
3. L1312-1314 "THE TEST THAT MAKES IT REAL": both implementations over valid/tampered/truncated/wrong-version/wrong-hash corpus, identical verdict lines. Status: NOT RUN (one implementation).
4. L1411-1423 D93 M1 ISNAD, M2 JARH WA TADIL, M3 MUHKAM/MUTASHABIH, M4 TAWATUR "each a build gate". Status: 0 of 4 built; M4 constants UNVERIFIED in PARAMETERS.md.
5. L1601-1607 s23.2 dispute steps 1-5. Status: NOT BUILT (appeals table exists, 0 rows; no `supersedes`).
6. L1627-1634 s28.1 T+0h/1h/2h/24h key-compromise table. Status: NOT AUTOMATED; no revocation code; procedure only.
7. L1645-1652 s28.2 restore-test steps 1-5 with pass conditions; "FREQUENCY: once per quarter, and once before the first anchored root". Status: step 1 partly checkable (`replicate_log.py --verify` -> 6 objects, 0 mismatches), steps 2-5 have no tool; drill never run; replica receipts.jsonl is 0 bytes.
8. L1659-1666 s28.3 genesis preconditions (6 rows). Status: row 1 met (tests), row 2 recorded not published, row 3 met (14), rows 4-6 NOT met.
9. L1687-1691 s28.5 incident severities P1/P2/P3. Status: policy; no mechanism.
10. L1846-1850 s29.1 KNOWN items. Status: Svelte/Vite/TS met, CODE_STANDARD.md met, `npm run check` 0/0 met, three copy modules still three.
11. L1893-1900 s29.3 "a new screen may not ship without all four" (claim tags, three verify states, honest empty state, copy from copy.ts). Status: NOT MET in existing code (no "not anchored", 1018 inline-english warnings, copy.ts unimported).
12. L1876-1879 s29.2 GATE (motion scan). Status: NOT BUILT.
13. L1948-1963 s30.3 four-part delivery format; L1967-1969 s30.4 anchor rule. Status: process; untestable.
14. L1979-1986 s30.6 "A task is not complete because code runs. It is complete when all five exist". Status: process; untestable.
15. L1994 s31.1 "NO NEW FEATURE FILE MAY BE CREATED WHILE ANY P0 ROW BELOW IS OPEN (C16). ... Closed means the specific defect named in the row has a passing test." Status: P0-03, P0-05 open; new files created since (see C16 row).
16. L2003-2007 s31.2 priority classes P0/P1/P2. Status: definitional.
17. L2031-2037 s31.4 "WHAT CLOSING A P0 ROW REQUIRES": 1 every s32 marker removed or justified; 2 swallowing handlers on signing/verification path replaced with typed failure; 3 a test FAILS if defect returns; 4 ledger row REPLACED. Measured per row in section (c).
18. L2060-2078 s32 H1-H14. Measured counts: H1 0, H2 0, H3 0, H4 0, H5 48 handlers (25 in merkle.py check_*), H6 not measured, H7 1018 warnings, H8 0, H9 8 absent files / references gone, H10 pk.key present, H11 23 TV rows (25 lines), H12 1, H13 not measured, H14 0 xfail, 1 conditional skipif.
19. L2085-2088 s32 THE SCAN "declared, not built": NOT BUILT.
20. L2149-2152 D115 "TWO PERMITTED RESOLUTIONS, per screen... BUILD IT, or REMOVE it". Status: files not built; build-package references not in repo; removal not recorded on disk.
21. L2158-2160 D116 frontend CI job "npm run check, the copy scan, the motion scan, and the claim render gate". Status: NOT BUILT (no npm step in ci.yml; motion scan absent).
22. L2169-2172 D117 order "D114 first, then the gate, then the CI job in D116. ... STAGE: 3". Status: D114 not done; gate script exists untracked; CI job absent. Stage 3 is not defined inside the slice.
23. L2288-2296 D120 PQ-100 ladder R1-R7 "one passing test per rung". Status: R1 CURRENT (42 KAT tests + signer), R2 wheel absent, R3 unbuilt, R4 not measurable here, R5 wheel present/wiring pending, R6 HS256 via python-jose, R7 no code.
24. L2182-2189 C17 completion claim rule. Status: process; untestable.

## 4. (c) Section 31 P0/P1 register, measured today

| Row | File | Ledger status | Measured today | Open / closed today |
|---|---|---|---|---|
| P0-01 | BE/src/harmos/lib/merkle.py | CLOSED 2026-11-10 | 3505 lines. 0 H1-H4/H12 markers. 25 swallows, all in `check_*` self-tests, none on a production path. Longest function 65 lines; `verify_multi_inclusion` 49 (was 82). Duplicate DDL gone (`CREATE TABLE` count 0), `KeyRegistry` gone, `check_schema_matches_migrations` present at :3169. Closure item 3 (a test that FAILS if defect returns): present in self-test registry only; not executed by pytest; hand-run 47/49 pass, 2 fail (signed_manifest_*) | Defects removed: closed. s31.4 item 3: not satisfied by anything the suite runs -> closed with a no-evidence caveat |
| P0-02 | BE/src/harmos/api/v1/verify.py | CLOSED | 2883 lines; 0 swallows; largest function 78; 2 prints inside selftest_entrypoint; 24 self-tests wired in test_verify_selftests.py (27 tests, pass); no H markers | closed, measured |
| P0-03 | BE/src/harmos/core/security.py | OPEN | 2568 lines; longest function 79 (ledger 124); 0 swallows; 0 H markers; no test module imports it; no named invariants; unchanged since 87e6d22 (2026-11-02) | OPEN |
| P0-04 | BE/src/harmos/lib/epoch.py | DECISION (D95 MMR) | 585 lines; 0 swallows; 0 markers; 163 consistency tests, 480 of 481 tests in epoch/selftest/pq/no-simulated-pq files pass (the 1 failure is the T33 doc test); D95 decided by D149 (RFC 6962) on 2026-11-13 | decision closed, row not replaced; code has nothing open from H list |
| P0-05 | circuits/, provers/ezkl_engine.py | OPEN | check_mode "UNSAFE" in circuits/settings.json; logrows 17 (num_rows 38); kzg.srs 16,777,476 B vs 8,388,608 example cap; ezkl_engine.py B1-B4 REBUILD-BLOCKED comments still present; manifest.json `post_quantum: false`; untracked 3-flow builder draft (BE/scripts/build_conservation_circuit_3flow.py) not committed; pk.key 553,912,075 B in tree, no digest recorded | OPEN |
| P1 chronicle_service.py | 4141 lines; swallows 0; longest functions 113, 110, 83 | no H marker; open by size |
| P1 conclave_service.py | 3543; swallows 1; longest 224 (`resolve`), 194 (`run`), 111 | 1 swallow, two functions over 190 lines |
| P1 sentinel_service.py | 3318; swallows 0; longest 85 | no H marker |
| P1 ask_pipeline.py | 3081; swallows 1; longest 169 (`run_verification`), 133, 93 | 1 swallow |
| P1 citadel_service.py | 2216; swallows 0; longest 70 | no H marker |
| P1 conduit_service.py | 2201; swallows 0; longest 59 | no H marker; ML-KEM handshake is a hashlib simulation (conduit_service.py:168, 642) |
| P1 synod_service.py | 2131; swallows 2; longest 168, 144, 141 (three `evaluate`) | 2 swallows |
| P1 oracle_service.py | 1819; swallows 2; longest 96 | 2 swallows |
| P1 bazar_deals.py | 1540; swallows 0; longest 72 | no H marker |
| P1 models/bazar.py | 1618; swallows 0; longest 26 | no H marker |

P0 rows open today: 2 (P0-03, P0-05). P0-04 is a decided row awaiting replacement. P0-01 and P0-02 closed on the defects named (P0-01 with the s31.4 item 3 caveat above). P1 rows carry no row-level status in the ledger; none has a closure record; all ten files still exist at the stated sizes.

## 5. Uncovered line ranges

None within 1151-2300 were left unread. Not measured in depth: L1180-1207 (S1-S5 and thresholds beyond the code greps), L1383-1409 and L1443-1465 (historical and mathematical content, marked untestable), L1717-1727 (D103 external continuity/licence items only checked for licence/shutdown files), L1749-1755 (D106 external), L2019 "1,201 lines are declarations" (not computed), s32 H6 and H13 (no scan run), D93-D94 claims of independence/threshold values that are founder decisions.
