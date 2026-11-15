> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.
> **Appendix to docs/collab/PROJECT_STATUS_AUDIT.md (2026-11-15).** Produced by a read-only audit subagent; copied verbatim from /tmp/harmos-audit/ledger_3.md. Rows are agent-measured. Items re-measured by the main session are listed in PROJECT_STATUS_AUDIT.md §0.3; where they disagree, the main document wins.
> **CORRECTION:** this report's presenter-battery finding ("does not exist") is WRONG. It searched /data/Omen/AI_Projects only. The battery is 38 scripts at /home/harmos/prove_*.py, outside the repo and never committed; see PROJECT_STATUS_AUDIT.md §6.1.

# Ledger audit, slice 3: HARMOS_MASTER_LEDGER_v1.6.md lines 2301-3602

Audit date 2026-11-15. Repo `/data/Omen/AI_Projects/Harmos AI`, branch stage1-real-pqc, HEAD 8df0c1c. Read-only. No repo file was edited, created, moved or deleted. Scratch output only under /tmp/harmos-audit/ (battery_run.txt, pytest_full.txt, a `git archive HEAD` copy in tree/, helper query scripts).

Coverage: every line 2301-3602 was read. Also read: docs/collab/C21_SCRIPT_REVIEW.md (367 lines), docs/collab/D156_DRAFT.md (158 lines), docs/collab/laptop-drafts/C21_ACCEPTANCE_CHECKLIST.md (145 lines, because D156 cites its Step 8).

"Builder repo" = /data/Omen/AI_Projects/harmos-builder. It is outside the Harmos AI tree but reachable, so it was measured. Scripts live at /home/harmos/harmos-setup/agent/. The audit report is at /home/harmos/.local/state/harmos/snapshot-audit/20261113T205150Z-1183965/report.txt.

Verdicts: match = measured equal to the claim. gap = measured differs from the claim as written. stale = was true when written, differs now. no-evidence = no artefact on disk or in git history. untestable = needs network, a secret, or an external source.

## Task 1: claim-by-claim table

| ID / ledger line | CLAIMED | MEASURED (command -> key output) | VERDICT |
|---|---|---|---|
| R01 D120 L2306-2307 | "today 0/7, zero receipts, zero anchors" (anchors half) | sqlite3 ro immutable on harmos.db: `select count(*) from epoch_anchors` -> 0; anchor_proofs 0 | match |
| R02 D120 L2306-2307 | same sentence, "zero receipts" | `select canon_status,count(*) from execution_receipts group by 1` -> canon 2, pre_genesis_non_canon 14 (16 total). Ledger's own D140 §7 (L3103) and Current State say 16 | stale |
| R03 D121 L2327-2331 | al-Mizan 108/139; al-Haqq 108/139; differ by 31 | python: v('ميزان')=108, v('الميزان')=139, v('حق')=108, v('الحق')=139 | match |
| R04 D121 L2332-2336, §1-2 | Surah 55 refrain exactly 31 times; Ibn Kathir / Tafhim quotes | no offline source | untestable |
| R05 E14 L2366 | "Status: NOT RUN" | `grep -rIl -i abjad harmos-backend/src harmos-presenter harmos-sdk-python` -> no hits; no E14 script on disk | match |
| R06 D122 L2407-2411 | chunking.py 455 lines | `git show d67a003:...chunking.py \| wc -l` -> 454 (HEAD 469 after 090cf2f) | gap |
| R07 D122 L2410 | settings.py 195 lines | `git show ac19601:...settings.py \| wc -l` -> 195; HEAD file 230 (9684909 refactor) | stale |
| R08 D122 L2408-2410 | chunking.py "8/8 proof" | no test or battery file for chunking in tree or any branch (`git log --all --diff-filter=A --name-only \| grep -i battery\|presenter.*test` -> 0). d67a003 message says "8-assertion proof", ran inline | no-evidence |
| R09 D122 L2397-2398 | merkle.py "226-line critical function" (P0-01) | AST scan of lib/merkle.py at every commit touching it (1e8a49c, e8af43b, 766ca42, 771bfdb): largest function 82 lines (verify_multi_inclusion). No 226 at any revision. HEAD max 65 | gap |
| R10 D122 L2398-2399 | verify.py largest function 78 lines | AST at HEAD: `verify` 78 lines (1847) | match |
| R11 D122 L2399 | verify.py "2,884 total lines" | `wc -l api/v1/verify.py` -> 2883 (also 2883 at 450bdb6) | gap |
| R12 D122 L2400-2402 | "functions <=80 lines hard" | AST over tracked .py: presenter 39 files, 0 over 80 (max 75). backend src+presenter 146 files, 35 over 80 (largest conclave_service.resolve 224). Rule is stated for new code | gap |
| R13 D123 L2443-2444 | "no AI takes them" rows at HANDOFF.md:69, QDECK-CONCLAVE.md:9 | `grep -n "no AI takes them"` -> QDECK-CONCLAVE.md:9 yes; HANDOFF.md:232 (heading), not :69. HANDOFF now 815 lines | stale |
| R14 D124 L2452 | "1,686 passed, 0 failed, exit=0" | `.venv/bin/pytest --collect-only -q -p no:cacheprovider` -> "1686 tests collected". Full run on `git archive HEAD` copy (dummy SECRET_KEY): "1 failed, 1682 passed, 3 skipped". Failure: tests/test_epoch_anchor.py::test_threat_model_rows_cite_tests_that_exist, "T33: unknown status 'DECIDED, UNBUILT'". Same test re-run in the real tree: FAILED. Cause: commit 2f9f7c6 changed THREAT_MODEL.md T33 status from OPEN to 'DECIDED, UNBUILT'; `_THREAT_STATUSES` = TESTED/PARTIAL/OPEN. The 3 skips are ZK artefacts absent from the archive copy only. Full suite was not run in the real tree (DB/file-write risk) | stale |
| R15 D124 L2452-2453 | "+4 new B-4 regression tests" | `pytest --collect-only tests/test_b4_split_retired.py` -> 4 tests; file added in 450bdb6 | match |
| R16 D124 L2455-2456 | "2-line constant update in test_epoch_anchor.py" | `git show 450bdb6 -- tests/test_epoch_anchor.py` -> 1 line removed, 1 added (_MIGRATION_HEAD 0014 -> 0015) | match |
| R17 D125 L2504-2505 | HANDOFF rewritten, 3bcc812, 692 lines, 15 sections, 12 sub-blocks, one file | `git show 3bcc812:docs/collab/HANDOFF.md`: 692 lines, 15 `## `, 12 `### `; `--stat` -> 1 file changed | match |
| R18 D125 L2499-2503, D129 L2633 | Claude Code "NOT INSTALLED" | `~/.npm-global/lib/node_modules/@anthropic-ai/claude-code/package.json` version 2.1.325; bin/claude symlink mtime Nov 15 12:52 | stale |
| R19 D142 L3152 / D145 L3201 | Claude Code 2.1.323 at ~/.npm-global/bin/claude | symlink exists; installed version 2.1.325 | stale |
| R20 D126 L2525-2527 | aegis:40b on disk, Modelfile SYSTEM intact, WebUI preset empty | `/usr/share/ollama/.ollama/models/manifests-v2/ollama.com/library/aegis/40b` exists; `grep -c '^SYSTEM' ~/harmos-setup/aegis_40b.modelfile` -> 1 (saved copy). WebUI `model` table has 1 row, id gpt-oss:120b, not aegis | match |
| R21 D127 L2533-2535 | Ollama 0.40.15; 2x RTX 3090 24576 MiB; 60 GiB RAM; root 1.3T free; /data 1.6T free | `ollama --version` -> 0.40.15; nvidia-smi -> 2x RTX 3090 24576 MiB; `free -g` -> 60; `df -h` -> 1.3T / 1.6T avail | match |
| R22 D127 L2533, D141 L3119 | "17 tags, 12 distinct blobs"; D141 "Fifteen tags after retirement" | manifests (v1) 16 + manifests-v2 aegis:40b = 17 tags; distinct model-layer digests 12 in v1, 13 with aegis. gpt-oss:120b added, two tags retired, net not 15 | gap |
| R23 D127 L2536-2539 | blob aliases: coder = challenger = challenger-27b; guard = guard-8b; embed = embed-bge-m3; code-fallback = harmos-32b-coder | manifest model-layer digests: coder/challenger/challenger-27b 4132d28c31a7; guard/guard-8b ff9fc304f5c5; embed/embed-bge-m3 daec91ffb5dd. The 32b pair is gone (R62) | match |
| R24 D127 L2541-2543 | twelve Modelfiles in ~/harmos-setup; only aegis_40b and meta-judge-24b carry SYSTEM | `ls ~/harmos-setup/*.modelfile` -> 12; `grep -c '^SYSTEM'` -> 1 for those two, 0 for the other ten | match |
| R25 D127 L2556-2570, D132-D135 L2737-2888, D134 L2817-2850, D157 L3591 | RUSTSEC-2026-0077, RFC 10024/10082/4998/9943/9942, EO 14412, IR 8214C, EDPB 02/2025, vendor price pages, Sigstore PQ, Zcash, drama-3 pricing, patent 63/915,788 | external 2026 facts; no network | untestable |
| R26 D128 L2575-2578 | knowledge set held 31 files; five unlisted | `tar tzf ~/harmos-corpus-backup/rag-20261113-010717.tar.gz` -> 33 entries = 31 files + dir + manifest; the five named files present | match |
| R27 D128 L2587-2588 | HANDOFF manifest digest adf08c75...dc9daab | manifest inside the tar: HANDOFF.md sha256 starts adf08c75, ends dc9daab | match |
| R28 D128 L2590-2593 | backup 33 entries, then set emptied, collection deleted | tar 33 entries (match). Now: ~/harmos-rag-knowledge has 13 files; WebUI `knowledge` has 1 collection "Harmos" | stale |
| R29 D128 L2608-2611, D155 L3375 | never into RAG: this ledger; CLAUDE_RESUME_PROMPT.md "not a RAG document" | WebUI webui.db (docker exec, ro): `knowledge_file` 27 links to 15 distinct filenames. They include HARMOS_MASTER_LEDGER_v1.0.txt and CLAUDE_RESUME_PROMPT.md. The other 13 are the RAG_UPLOAD_MANIFEST files | gap |
| R30 D128 L2599-2602 | lean reference set of 13 | `ls ~/harmos-rag-knowledge` -> exactly: WIRE_FORMAT, THREAT_MODEL, ASK_CONTRACT, CONTRACT, QUALITY_GATE, VOICE_PRESENTER, PQ-VERIFICATION, PARAMETERS, CBOM.json, CODE_STANDARD, THEME_CONTRACT, motionRegistry.ts, ZK_AND_PQC_ARCHITECTURE. No BAZAR-AFFILIATE or VALIDATOR-ECONOMICS | match |
| R31 D148 L3270-3271 | "13 files staged, manifest OK, gitleaks no leaks, all MATCH repo" | `sha256sum -c ~/harmos-upload-manifest.sha256`: 11 OK, 2 FAILED (PQ-VERIFICATION.md, VOICE_PRESENTER.md). `cmp` vs HEAD: 4 differ (those 2 plus motionRegistry.ts and THEME_CONTRACT.md, which differ from the working tree only). `gitleaks detect --no-git --source ~/harmos-rag-knowledge` -> no leaks | gap |
| R32 D145 L3243-3248 | rag.embedding_engine=ollama; rag.embedding_model=noorix-embed:latest; rag.ollama.base_url=http://172.28.0.1:11435; max_count=5; 13 staged; presets zero; RAG empty | webui.db `config`: engine "ollama" (match); model "noorix-embed:latest" (match); base_url "http://192.168.18.114:11434" (differs); max_count 5 (match). `model` rows 1; `file` rows 77; `knowledge_file` 27 | stale |
| R33 D129 L2639-2644 | bundle guard spec: refuse merkle.py, security.py, verify.py, provers/, circuits/, artifacts/; gitleaks; abort non-zero; print refused paths | bundle_guard.py T3_PATHS lines 11-19 include lib/ (holds merkle.py), core/security.py, api/v1/verify.py, provers/, circuits/, artifacts/. Run on a T3 bundle -> `FAIL: excluded paths in bundle: ...`, rc=1 (R83) | match |
| R34 D129 L2645-2648, D136 L2950 | pytest-cov, lizard "none installed" | `.venv python -c "import pytest_cov"` / `import lizard` -> ModuleNotFoundError both; `which lizard` empty | match |
| R35 D130 L2664-2667 | container open-webui, image, :3000 to :8080, volume open-webui, network noorix-webui 172.28.0.0/16, restart unless-stopped | `docker inspect open-webui`: image ghcr.io/open-webui/open-webui:main, 8080/tcp bound to host 3000, volume open-webui present (match). Network = default `bridge` only (172.17.0.3); restart policy `always`. Network noorix-webui exists, 172.28.0.0/16 gw 172.28.0.1, but the container is not on it | gap |
| R36 D130 L2668-2669, L2679-2680 | Ollama "127.0.0.1:11434, loopback only"; "Ollama stays on loopback; nothing is exposed to the network" | `ss -ltn` -> `*:11434` (all interfaces). `systemctl show ollama -p Environment` -> OLLAMA_HOST=0.0.0.0. Host LAN address 192.168.18.114 (the address WebUI's base_url now uses) | gap |
| R37 D130 L2675-2680 | relay ollama-relay-webui: host network, unless-stopped, socat 172.28.0.1:11435 -> 127.0.0.1:11434 | `docker inspect` -> NetworkMode host, restart unless-stopped, Cmd socat TCP-LISTEN:11435,bind=172.28.0.1,fork,reuseaddr TCP:127.0.0.1:11434; `ss` -> LISTEN 172.28.0.1:11435 | match |
| R38 D130 L2686-2689 | noorix-gateway shim.py at 172.28.0.1:8200 | file present (21,313 B); `ss` -> LISTEN 172.28.0.1:8200. Auth behaviour not probed | match |
| R39 D130 L2690-2692 | ~/open-webui-inspect.json and ~/open-webui.env chmod 600; twelve Modelfiles; corpus archive | `stat -c %a` -> 600, 600; 12 modelfiles; tar present | match |
| R40 D131 L2710-2711 | 8ba6d18 retired credential: argon2id from required env slot, fail-closed | commit exists (2026-11-12), 2 files (auth.py, config.py). auth.py:269 `ADMIN_PASSWORD_HASH = settings.ADMIN_PASSWORD_HASH  # from .env, never source`; `RETIRED_ADMIN_EMAIL` refused at login (L369) | match |
| R41 D131 L2710-2711 | "rotation proven by a live 200 login", "token flushed by restart" | needs live service and secrets | untestable |
| R42 D131 L2713-2714, L2734-2735 | Stripe webhook secret "needs the env-slot move"; DEBUG check unfixed | billing.py:98 `STRIPE_WEBHOOK_SECRETS = [...]` literal in source, still present (open, consistent). config.py:28 `DEBUG: bool = False` default; runtime value not read (env/.env) | untestable |
| R43 D131 L2714-2716 | "two pre-rotation DB backups hold the old bcrypt hash, founder delete-or-encrypt decision" | `harmos.db.bak-20261111-221914.enc` and `harmos.db.bak-pre-purge-20261112-002205.enc` both start with OpenSSL `Salted__` header, mtime Nov 12 00:23-00:24 (already encrypted). Not listed: `/data/Omen/AI_Projects/harmos.db.snapshot_1793365081, _1793559658, _1793635224, _1793639594` (dated 2026-10-30 to 2026-11-02, unencrypted sqlite; each has 1 bcrypt-format hash in identity_users; not compared with the retired hash) and two harmos_full_backup_*.tar.gz | gap |
| R44 D131 L2711-2712, L2720 | repo has a GitHub remote; history may hold the retired credential | `git remote` -> origin. `git show 8ba6d18 -- auth.py` removed 1 line matching `$2[abxy]$`; `git log --all -S'$2b$12$' -- auth.py` -> 2 commits. origin/stage1-real-pqc (c12d798) is behind local HEAD 8df0c1c | match |
| R45 D133 L2798-2799 | CBOM exists (D86), SBOM does not | `git ls-files \| grep -ic sbom` -> 0; docs/CBOM.json present | match |
| R46 F40 L2892-2898 | ".fix_backups/ Eleven directories ... each holding _crlf_probe.txt"; D107 deleted earlier | `ls .fix_backups` -> 14 dirs, newest 20261115-134855; every dir holds only _crlf_probe.txt (`uniq -c` -> 14). Ignored by .gitignore:90. Producer still unknown | stale |
| R47 D142 L3138-3141 | .fix_presets.py REMOVED; producer UNKNOWN | `ls .fix_presets.py` -> not found; F40 count still growing, producer unidentified | match |
| R48 F41 L2900-2907 | modified: .gitignore, MODEL_PROMPTS.md, voice/tts.py; two .jpg deletions; four untracked | `git status --short` today: .gitignore M, tts.py M, MODEL_PROMPTS.md clean, two .jpg ` D`, 7 untracked entries | stale |
| R49 F42 L2909-2914 | build_conservation_circuit_3flow.py untracked, unregistered | `git ls-files --error-unmatch` -> not tracked; only reference in the ledger is F42 itself; mtime Nov 4; still `??` | match |
| R50 F43 L2916-2921 | economics docs removed from RAG | staged corpus has neither file (`ls \| grep -ci BAZAR\|VALIDATOR` -> 0); WebUI filenames containing ECONOM/AFFILIATE -> none. Contents of the 77 WebUI files not scanned | match |
| R51 D136 L2923-2953 | audit deliverables (four numbers) | no output on disk (`grep -rIn "zero-coverage\|swallowing handlers"` -> HANDOFF.md:706 only quotes parser counts). Tools missing (R34) | no-evidence |
| R52 D136 L2943-2949 | BUILD NotFound, StatusPage, HowItWorks, GlossaryPage; REMOVE AuditsPage, SignupPage, ProfilePage, GenesisMoment | `find harmos-frontend-v2/src -iname` for all eight -> none exist. HANDOFF.md:341-346 carries the BUILD/REMOVE table. No founder choice recorded in the ledger | no-evidence |
| R53 D137 L2972-2973 | E4 unblock = optional `rnd` arg on PQCSigner.sign, "Until then the tool reports INCOMPLETE" | `merkle.py:1942 def sign(self, data, context=None)`, no rnd; scripts/nonce_analysis.py:29,1278 return INCOMPLETE on a skipped gating test | match |
| R54 D137 L2978-2980, D139 L3022 | the twelve tests are "NEVER ENUMERATED" | `grep -rn "twelve tests"` -> only references (PARAMETERS.md:110, KUN-CONSTRAINT-SYSTEM.md:23,83,270,309, HANDOFF.md:301,384,709) | match |
| R55 D137 L2983 | "E1 to E14, fourteen defined, two run" | no run-record per experiment on disk beyond nonce_analysis.py | untestable |
| R56 D138 L2996-3002 | pre-flight (a)-(e) must hold | see "Gate definitions" section below: 1 of 5 measurably met (b) | match |
| R57 D140 L3103-3107 | sixteen receipts, 14 pre_genesis_non_canon, 2 canon; zero anchors | sqlite counts 16 (14/2), epoch_anchors 0, genesis_epoch.receipts_at_genesis 14 | match |
| R58 D140 L3108-3110 | merkle.py 33 SHA-256 sites, zero SHA-384; epoch.py three sites at 198, 202, 584; anchors_ots.py zero direct sites | `grep -c sha256 lib/merkle.py` -> 33, sha384 -> 0; epoch.py sha256 at 198, 202, 584; anchors_ots.py has only `OpSHA256` (L41, L430, opentimestamps import) and no hashlib | match |
| R59 D140 L3098-3102 | WIRE_FORMAT field 10 hash_alg; 88-byte proof-descriptor sentinel | WIRE_FORMAT.md:202 field 10 hash_alg SHA-256 OID; :139/:148 sentinel 88 bytes | match |
| R60 D149 L3288-3290 | T5 order invariance is TESTED | THREAT_MODEL.md row T5 status `TESTED` | match |
| R61 D141 L3118 | gpt-oss-120b pulled and present | manifests and manifests-v2 both list library/gpt-oss/120b | match |
| R62 D142 L3137-3147 | presets 11 -> 0; two models retired (code-fallback, harmos-32b-coder); aegis kept | WebUI `model` rows 1 (gpt-oss:120b). No manifest for code-fallback or harmos-32b-coder. aegis:40b present | stale |
| R63 D144 L3189-3193 | no RUNBOOK.md, no REVIEW.md | `ls RUNBOOK.md docs/RUNBOOK.md docs/collab/RUNBOOK.md REVIEW.md docs/collab/REVIEW.md` -> all absent | match |
| R64 D144 L3197-3198 | "The nine retired workflow docs are banner-retired" | `head`/grep for `> RETIRED 2026-11-13 (D125)`: present in COMMAND_PROTOCOL, SESSION_START, RESUME_FORMAT, MODEL_PROMPTS, MODELS, README, ROADMAP (7). Absent in BACKEND_TO_FRONTEND, FRONTEND_TO_BACKEND (D128 §9 retire list) and QDECK-CONCLAVE. Also BACKEND_TO_FRONTEND.md and FRONTEND_TO_BACKEND.md line 1-3 are pasted shell text (`cd "..."`, `cat > ... <<'EOF'`) above the heading | gap |
| R65 D145 L3203-3206 | OpenRouter route env names | values are secrets; names exist in this shell (HARMOS_PRESENTER_*, FISH_AUDIO_API_KEY); not read | untestable |
| R66 D146 L3219-3230, F45 L3249-3253 | builder = fresh git init, own object DB, no alternates/remotes, hooks and signing disabled, T3 absent | builder: `.git/config` hooksPath -> .git/hooks-disabled (0 files), gpgsign=false, no remote, no `.git/objects/info/alternates`, 0 symlinks, `git fsck --strict` silent, 349 loose objects, `git show HEAD:harmos-backend/src/harmos/lib/merkle.py` -> does not exist. `git worktree list` in main -> one worktree only | match |
| R67 D148 L3264-3267 | gitleaks 8.16.0-1ubuntu0.24.04.3; `gitleaks version` unstamped | `dpkg -l gitleaks` -> 8.16.0-1ubuntu0.24.04.3; `gitleaks version` -> "version is set by build process" | match |
| R68 D148 L3268-3269 | filename kept, Version 1.7, END marker corrected to v1.7 | ledger L3 "Version: 1.7"; L3338 "END OF LEDGER v1.7" | match |
| R69 D148 L3274-3277 | "nested .claude exclusion unit tests 10/10; scratch end-to-end exited 0 with one SANITIZED_BUILDER_OK; no NESTEDMARK" | `grep -rl NESTEDMARK ~/harmos-setup ~/.local/state/harmos` -> none; no `.claude` case in test_bundle_guard.sh or test_closure_drift.py; the 10 drift PASS lines are resolver cases, not nested-.claude cases | no-evidence |
| R70 D148 L3279-3280, D151 L3318-3321, L3333-3334 | SLH-DSA library availability unverified; second family unbuilt | backend venv `cryptography` 50.0.2: `...asymmetric.slh_dsa` -> ImportError; mlkem present; no `slh` string in backend src | match |
| R71 D151 L3324-3332 | WIRE_FORMAT v2 required checkpoint fields | docs/collab/laptop-drafts/WIRE_FORMAT_V2_DRAFT.md contains format_version, hash_alg OID 2.16.840.1.101.3.4.2.3, checkpoint_digest, ml_dsa_sig bytes4627, ml_dsa_key_id, slh_dsa_sig bytes29792, slh_dsa_key_id, registry_ref. Not frozen: WIRE_FORMAT.md is still v1 SHA-256 | match |
| R72 F46 L3345-3347 | builder at /data/Omen/AI_Projects/harmos-builder; 288 tracked, 58 Python | `git ls-files \| wc -l` -> 288; `'*.py'` -> 58 | match |
| R73 F46 L3348-3349 | unclosed copies 398 tracked / 168 Python; difference 110 | `git -C harmos-builder-unclosed-evidence ls-files` -> 398 / 168; same for -evidence-2; 168-58 = 110; closure-exclusions.txt 110 lines | match |
| R74 F46 L3350 | T3_ABSENT, NO_ALTERNATES, empty git remote | merkle.py/security.py/verify.py not on disk or at HEAD; no alternates file; `git remote` empty | match |
| R75 F46 L3351 | BUNDLE_GUARD_OK for the frontend package.json bundle | re-created the bundle in /tmp (package.json from `git show HEAD:`), ran `bundle_guard.py --bundle ... --builder ... --main-root ...` -> 7 PASS lines then `BUNDLE_GUARD_OK`, rc=0. Original bundle dir /home/harmos/harmos-bundles/C21-acceptance/bundle exists (Nov 14 01:52) | match |
| R76 D152 L3353-3358 | sanitized builder 288 files, 58 Python, closure-clean; HEAD baseline | HEAD 01bec90587b6e426482f3636eedc4ff0d0d94a97 ("Sanitized baseline snapshot (source HEAD 2f9f7c6...)"); 288/58; guard builder closure `PASS 58 tracked Python files closure-clean`. `git cat-file -t 01bec90` in the main repo fails (object lives in the builder repo only) | match |
| R77 D153 L3360-3364 | 25 rulings in LEDGER_ENTRIES_DRAFT.md; critical D-1, D-2, D-3, D-15, D-19, D-24; 18 READ items | file exists (316 lines), heading "D-1 through D-25"; L297-302 lists exactly those six; L308-310 lists 18 Section-9 item numbers. The draft's own line 3 says "Status: DRAFT" | match |
| R78 D154 L3366-3370 | RAISE_PROJECT_TO_DECK.md exists with the ZK build program; conservation proof quarantined | file exists (8,390 B; B1 "ZK BUILD COMMITMENT"); artifacts/manifest.json contains "quarantin" | match |
| R79 D155 L3372-3376 | 13 files per RAG_UPLOAD_MANIFEST.md; CLAUDE_RESUME_PROMPT.md excluded | manifest lists 13, all 13 exist in docs/collab/laptop-drafts/; CLAUDE_RESUME_PROMPT.md exists. Manifest status line still "pending upload"; WebUI has all 13 plus CLAUDE_RESUME_PROMPT.md (R29) | stale |
| R80 D155 L3376 | "final pitch deck PDF must be the corrected final export" | repo has only harmos-pitch/docs/HARMOS_MASTER_BLUEPRINT.pdf; three candidate PDFs in ~/Downloads; which is "final" cannot be determined | untestable |
| R81 F47 L3385-3387 | "test_bundle_guard.sh — 34 passed, 0 failed" | ran `bash test_bundle_guard.sh` (scratch only, mktemp) -> "34 passed, 0 failed", rc=0; 24 direct PASS + 10 `PASS drift` | match |
| R82 F47 L3386-3388 | "Supersedes 32 of 32 recorded 2026-11-13; the +2 are closure-drift cases" | current split is 24 direct + 10 drift; the 32 run cannot be reproduced (test_bundle_guard.before is an older script) | untestable |
| R83 F47 L3389-3392 | negative guard on real builder: merkle.py bundle -> `FAIL: excluded paths in bundle: harmos-backend/src/harmos/lib, harmos-backend/src/harmos/lib/merkle.py`, rc=1 | re-ran with a /tmp bundle holding HEAD merkle.py at that path -> identical string, rc=1, no BUNDLE_GUARD_OK | match |
| R84 F47 L3393-3397 | script SHA-512 (first 32 hex) b6e0ba01.., a65f7360.., 870725da.., 108336af.. | `sha512sum` today: bundle_guard.py b6e0ba01e9c3c8359ee27fa5f2be3638; snapshot_builder.sh a65f7360897bf2ac179db6d42e53f993; test_bundle_guard.sh 870725dacc3ac5b2884da0df78712ffa; test_closure_drift.py 108336afee7d04e68240474738148731. Line counts 560/904/276/107 match C21_SCRIPT_REVIEW §1 | match |
| R85 F48 L3404-3409 | report path; SHA-512 60c8c3cc9b2477b76aa75d78035b50c8; Source HEAD 2f9f7c65...; Baseline 01bec905... | `sha512sum report.txt` -> 60c8c3cc9b2477b76aa75d78035b50c8; report lines 1 and 7 equal the quoted strings; builder HEAD equals baseline | match |
| R86 F48 L3411-3420, L3421-3427 | V1-V7 lines, closure line, one SANITIZED_BUILDER_OK, zero FAIL lines "verbatim" | `diff` of ledger L3411-3420 (indent stripped) vs report lines 10-19 -> identical; closure line count 1; `grep -c SANITIZED_BUILDER_OK` -> 1; `grep -c '^FAIL'` -> 0 | match |
| R87 D156 §2a L3444-3447 | builder HEAD 01bec90, built from 2f9f7c6, 288/58 | see R76; `git ls-tree -r --name-only 2f9f7c6 \| wc -l` -> 523 = 288 + 235 excluded (report) | match |
| R88 D156 §2b-d L3449-3458 | V1-V7, closure 0 forbidden, one OK | see R86 | match |
| R89 D156 §2e L3460-3462 | founder battery 34/0 | see R81 | match |
| R90 D156 §2f-g L3464-3470 | guard OK on real bundle; T3 rejected rc=1 | see R75, R83 | match |
| R91 D156 §2h L3472-3474 | T3_ABSENT, NO_ALTERNATES, empty remote "re-measured read-only on 2026-11-15" | re-measured today, same results (R74) | match |
| R92 D156 §2i L3476-3478 | review "signed 2026-11-15"; "0 HIGH, 4 MEDIUM, 6 LOW, 3 INFO" | C21_SCRIPT_REVIEW.md §7 signature block present ("signed by instruction in session"); §2 counts 0/4/6/3 exactly. R14 (LOW) was added in §8 after signature, so the file now lists 7 LOW. Line 3 of the file still reads "Status: DRAFT FOR FOUNDER SIGNATURE. Not a lift."; §6 last row still "AWAITING FOUNDER SIGNATURE" | stale |
| R93 D156 §2j L3480-3486 | gitleaks whole-builder scan rc=0, "no leaks found" | re-ran `gitleaks detect --no-git --source /data/Omen/AI_Projects/harmos-builder --redact --no-banner` -> "no leaks found", rc=0 (1:54PM). Quoted run is stamped 1:51AM; the builder was created Nov 14 01:51 local. Time of the founder run not independently verifiable | match |
| R94 D156 §2k L3488-3501 | canary read denied from a builder session; rule for path with space matched | canary file `/data/Omen/AI_Projects/Harmos AI/.c21-canary.txt` no longer exists. builder `.claude/settings.json` has `Read/Edit/Write(//data/Omen/AI_Projects/Harmos AI/**)` and `(...Harmos AI)` (6 rules, space in path). Behavioural denial needs a live Claude Code session (network) | untestable |
| R95 D156 §3 L3503-3510 | covered script hashes | equal to R84 today; mtimes Nov 13 17:36 - Nov 14 01:51, none after | match |
| R96 D156 §5b-c L3546-3550 | guard 80,000 estimated-token cap; supersedes HANDOFF §10.9 "under 100K tokens" | bundle_guard.py:45 `DEFAULT_MAX_TOKENS = 80000`. HANDOFF.md:56 and :488 still say 100K | stale |
| R97 D156 §6e L3560-3561 | harmos-presenter/voice/ excluded by founder pattern | bundle_guard.py FOUNDER_PATTERNS contains `harmos-presenter/voice/` | match |
| R98 D156 §7 L3563-3570 | re-shut conditions a-e | builder HEAD still 01bec90 (a), hashes unchanged (b), no alternates/remote (d). (c), (e) need run history | match |
| R99 D157 §2a L3581 | HARMOS_PRESENTER_TTS_BASE_URL matches https://api.fish.audio | boolean test in this shell (value not printed) -> yes. Reflects this shell's environment; slot source not read | match |
| R100 D157 §2b L3582-3584 | consent slot names neither "Fish Audio direct" nor OpenRouter | boolean greps of HARMOS_PRESENTER_VOICE_CLONE_CONSENT for "fish", "openrouter", "direct" -> all no | match |
| R101 D157 §4 L3594-3600 | tts.py: FISH_REFERENCE_ID hardcoded; FISH_BASE_URL unused; model arg unused; header hardcodes s2.1-pro; UA says (OpenRouter); uncommitted | tts.py:65 FISH_REFERENCE_ID assigned a literal (value not printed); `grep -c FISH_BASE_URL` -> 1 (definition only); build_speech_payload ignores `model`; :143 header `"model": "s2.1-pro"`; :68 `_UA = "harmos-presenter-tts/1.0 (OpenRouter)"`; `git status` -> ` M tts.py`; `git show HEAD:...tts.py \| grep -c FISH_REFERENCE_ID` -> 0 and `git log --all -S` -> 0 commits, so the identifier is not in committed history. Docstrings L5, L13, L26 still say OpenRouter | match |
| R102 D157 §5 L3601-3602 | VOICE_PRESENTER.md §3, §4, §5 table, §5A rules 3, 4, 7 updated | VOICE_PRESENTER.md lines 65 (§3), 83 (§4), 97-113 (§5), 131 (§5A rule 3), 136 (rule 4), 154 (rule 7) reference D157; commit 8df0c1c | match |
| R103 D157 L3585-3586 (custody) | "§5A rule 2 ('presenter server ONLY') no longer describes where the voice lives. FLAGGED" | owner clip files (owner60.mp3, owner.wav.mp3, transcripts) sit in harmos-presenter/voice/ on disk, ignored by .gitignore:107 and not tracked | match |
| R104 C21 L3045-3048 / D156 L3436-3439 | first clause satisfied (guard exists); second clause permanent | guard exists and runs (R75, R83); builder boundary is a separate repo, not a deny list | match |
| R105 C23 L3054-3057 | no verification path rests on one implementation's self-attestation | one verifier implementation only: no .rs/.go/Cargo files in repo; no second verifier directory under /data/Omen/AI_Projects. Rule unmet today, as D101/D127 §8 say | gap |
| R106 C24 L3059-3061 | no economics figure in any retrievable corpus | filenames only checked (R50); document contents of 77 WebUI files not scanned | untestable |
| R107 F44 L3168-3174 | "disk file is 3,078 lines and Version 1.7" at 2026-11-13; snapshot 2,433 lines | history-bound; ledger is 3,602 lines now | untestable |
| R108 L3178-3179 (C26), C25, C19, C20, C22, C27 as rules | process rules | not measurable as file state. C27's builder properties measured in R66 | untestable |

## Presenter battery finding (vad.py, session.py)

Claims: `harmos-presenter/voice/vad.py` L33 "battery-provable on synthetic PCM"; `voice/session.py` L39 "the battery proves no path skips it"; `voice/asr.py` L31-33 and `voice/tts.py` L39-41 cite "the battery" the same way. `harmos-presenter/README.md` L9 says "every file landed with a battery; the receipts live in git" and L115 "Guards: 32/32 battery".

Measured:
- `find harmos-presenter -path '*/.venv' -prune -o ( -iname '*test*' -o -iname '*battery*' ) -print` -> no output.
- `git log --all --name-only --format= | grep -i "battery\|presenter.*test\|test_vad\|test_session\|test_chunking\|test_tts\|test_asr"` -> no output. `git log --all --diff-filter=A --name-only | grep -ci "presenter.*\(test\|battery\)"` -> 0. All 6 local and remote branches searched.
- Outside the repo, `find /data/Omen/AI_Projects /home/harmos -maxdepth 6 -iname '*battery*' -o -iname 'test_vad*' ...` -> only unrelated files (a COSMIC panel applet, whisper.cpp ruby tests, `noorix-gateway/tests/test_tts_asr_stage.py`). None imports `harmos-presenter/voice`.
- The only record of the results is prose in commit messages: efa3503 (vad.py) "battery 15/15 PASS", a5b1b86 (session.py) "battery 20/20 PASS", f7f9b20 (tts.py) "battery 16/16 PASS", d67a003 (chunking.py) "8-assertion proof". These were run inline and the scripts were not committed or kept.
- `harmos-presenter/scripts/verify_local.sh` (the only checked-in presenter check) loads imports, store counts and eval-set sizes. It does not exercise VAD, session or TTS logic.

Conclusion: the battery cited in the vad.py and session.py docstrings does not exist as an executable on disk or in git history. The 15/15, 20/20, 16/16, 8/8 and README 32/32 figures cannot be re-run. Verdict no-evidence for every presenter battery claim (R08 and the vad/session/tts/asr/guards docstrings and commit messages).

## Builder repo reachability

Present at /data/Omen/AI_Projects/harmos-builder (HEAD 01bec90587b6e426482f3636eedc4ff0d0d94a97) and the scripts at /home/harmos/harmos-setup/agent/. Every builder claim above (F46-F48, D152, D156) was measured directly. Not reachable or not testable: a live builder Claude Code session (canary, D156 §2k) and the founder's own run times.

## Gate definitions in this slice, quoted, with measured status

**C21_ACCEPTANCE_CHECKLIST.md Step 8** (docs/collab/laptop-drafts/C21_ACCEPTANCE_CHECKLIST.md L96-106), quoted verbatim:

```
L98  C21 is lifted only when ALL of the following hold:
L99  - V1 through V7 PASS on the real builder
L100 - closure reports 0 forbidden
L101 - exactly one SANITIZED_BUILDER_OK
L102 - founder battery all PASS
L103 - guard returns BUNDLE_GUARD_OK on a real bundle
L104 - independent check returns T3_ABSENT and NO_ALTERNATES
L106 Record the lift in the ledger with the measured counts. No claim of lift without all six.
```

| Step 8 criterion | Measured today | Status |
|---|---|---|
| V1-V7 PASS | report.txt L10-19, all PASS, diff vs ledger identical (R86) | met |
| closure 0 forbidden | `PASS closure: 58 Python files, 0 forbidden, 0 closure-excluded imports` | met |
| exactly one SANITIZED_BUILDER_OK | count 1 | met |
| founder battery all PASS | 34 passed, 0 failed (my run, scratch) | met |
| BUNDLE_GUARD_OK on a real bundle | reproduced, rc=0 | met |
| T3_ABSENT and NO_ALTERNATES | reproduced | met |

Other checklist steps: Step 3 expects ">= 32 passed" (34 measured). Step 10 destinations are not met as written: WIRE_FORMAT_V2_DRAFT.md is not at harmos-backend/docs/, and REMOTE_ACCESS_FIX.md and C21_ACCEPTANCE_CHECKLIST.md are not at docs/collab/ (they are in docs/collab/laptop-drafts/). Step 11 (close Section 9 READ items) not done: WIRE_FORMAT_V2_DRAFT.md still lists 18 READ rows. Steps 1 (SSH/ufw) and 12 (first product task) untestable.

**D146 §4 / D148 §4** (L3229-3230, L3276-3278), as quoted by the ledger: "C21 lifts only after the sanitized repo checks pass and the bundle guard rejects a T3 path with a non-zero exit"; "C21 remains shut until full script review, real sanitized repo, and bundle guard non-zero T3 rejection". All three measured as satisfied (R66, R83, R92). D156 §2 lists a-k; a-j match, k untestable (R94).

**D138 §3 anchor pre-flight** (L2996-3002), "all must hold":

| Item | Measured today | Status |
|---|---|---|
| (a) incident residue closed (D131 §4) | Stripe webhook secret literal in billing.py:98; DEBUG/JWT unmeasurable; 4 unencrypted pre-rotation DB snapshots exist (R43) | not met |
| (b) R1 primitive vectors pass: KAT and 24 verify self-tests | `pytest tests/test_verify_selftests.py tests/test_pq_kats.py` -> 69 passed (real tree) | met |
| (c) E13 second verifier agrees on first receipt | no second implementation in repo; zero anchored receipts | not met |
| (d) E6 clock skew measured | no E6 output on disk | not met |
| (e) format frozen, suite-agile (SHA-512 root, SLH-DSA co-sig, D95 decided) | WIRE_FORMAT.md is v1 (hash_alg SHA-256, L202); v2 only in laptop-drafts; slh_dsa import fails | not met |

**D156 §7 re-shut conditions** (L3563-3570): a, b, d measured not triggered (R98).

## Task 2: ledger structure

Entries after the "END OF LEDGER v1.7" marker (L3338):

| Lines | Entry | Heading date |
|---|---|---|
| L3340-3342 | banner "2026-11-14 LAPTOP DRAFT IMPORT, BUILDER GATE EVIDENCE, WIRE V2 ADOPTION" | 2026-11-14 |
| L3344 | FINDING ENTRY F46 | none in heading |
| L3353 | DECISION ENTRY D152 | none |
| L3360 | DECISION ENTRY D153 | none |
| L3366 | DECISION ENTRY D154 | none |
| L3372 | DECISION ENTRY D155 | none |
| L3378-3380 | banner "2026-11-15 C21 EVIDENCE: BATTERY AND NEGATIVE GUARD ON REAL BUILDER" | 2026-11-15 |
| L3382 | FINDING ENTRY F47 | none |
| L3402 | FINDING ENTRY F48 | none |
| L3429-3431 | banner "2026-11-15 C21 GATE SATISFIED" | 2026-11-15 |
| L3433 | DECISION ENTRY D156 | 2026-11-15 |
| L3574 | DECISION ENTRY D157 | 2026-11-15 |

That is 9 entries (F46, D152-D155, F47, F48, D156, D157) in L3340-3602, 265 lines. `git show 82c1084` and `343af00` add these (38 and 226 lines).

Revised date: L3 says "Revised: 2026-11-13". Latest entries are dated 2026-11-15 (F47, F48, D156, D157). The date is 2 days stale. L4-9 header text lists only through Appendix G.

Section 30 (L1921-1986), quoted:
- L1927: "This register is append-only by declaration (D34, D37, D65)."
- L1935-1944 (30.2 split rule): "Current State block | REPLACE between its markers | it says so in its own frontmatter"; "Gap register (§27) | REPLACE rows in place | a stale row is a retired gate a reader will execute"; "Production Grade Register (§31) | REPLACE rows in place | status"; "Task states, stage gates | REPLACE in place | status"; "Decision log (D-entries) | APPEND, never edit, never delete | audit trail; deleting one destroys provenance"; "Superseded text above | MARK in place, never delete".
- L1946-1963 (30.3): every replacement delivered in four parts: PATH, LOCATE, FIND and REPLACE (verbatim, never a diff), VERIFY.
- L1965-1969 (30.4): "Every FIND block must match EXACTLY ONCE."
- L1971-1975 (30.5): "One command allocates and appends the number; the append refuses if the number already exists (D65 §3)."
- L1977-1986 (30.6): complete only when five things exist, including "2. the ledger status REPLACED, delivered as the four parts in 30.3" and "5. the arithmetic: line-count delta stated and checked."

Measured against those rules:

1. Append-only on decision entries is upheld. `git show --numstat` for 82c1084 and 343af00 -> 38/1 and 226/0; the one removed line in 82c1084 is the final `====` line re-added with a newline (file had no trailing newline). `git diff 82c1084~1 HEAD` shows no other `-` line. D-number allocation has no duplicates: D125-D157 each appear once, F40-F48 once, C21-C27 once.
2. Status surface not replaced (30.2 "Current State block: REPLACE"). The Current State block (L14-~90) still says "Builder snapshot script passed scratch tests; real sanitized repo not yet created. Bundle guard does not exist." and lists "C21/D146/C27 ... Blocks first cloud-builder task" as blocker 6. Measured: builder exists, guard exists, D156 lifted the first clause. It also says "Tracked files 523" (now 540), "Claude Code 2.1.323" (2.1.325), "Suite 1,686 passed ... exit=0" (R14), "MEASURED THIS SESSION (2026-11-13)". `Revised:` (L3) not updated.
3. END marker is no longer an end. D148 §2 (L3268-3269) states "The END marker is corrected to v1.7." L3338 still reads "END OF LEDGER v1.7" with 264 lines of ledger content after it. The terminator is not at the end.
4. Appendix structure and C25. C25 (L3063-3067): "Every appendix part ends with a rolling marker whose count is verified." The L3340-3602 content has no "APPENDIX J" banner and no "END OF APPENDIX" marker; Appendix I's four addenda are each closed with their own END line but D148-D151 follow "END OF APPENDIX I — COMPLETE" (L3261). The first block after L3338 is labelled by date only.
5. Heading convention. Entries D152-D155, F46, F47, F48 carry no `(YYYY-MM-DD)` in the heading, unlike D1-D151 and F40-F45 (`F40 (2026-11-13) — ...`). F46-F48 use "FINDING ENTRY F46", a different form from F40-F45.
6. Earlier structural defects in this slice. D122 (L2386) and D123 (L2417) sit between "END OF APPENDIX E" (L2384) and "END OF APPENDIX F" (L2448); no "APPENDIX F" opening banner exists (`grep -n "APPENDIX F"` -> L2448 only). D124 (L2451) sits after the F end marker and belongs to no appendix. L2458 is a single 160-character `=` line, the merged-separator defect that commits 30d932a and eb53913 said they repaired.
7. 30.3 four-part delivery, 30.4 anchor count and 30.5 single-command numbering are procedural; the only measurable trace is that D156 §8 and D157 §5 say "edits nothing above" and the diff confirms it.
8. D156 §7 introduces new automatic re-shut rules. D156_DRAFT.md L155 says "these triggers are proposals. The ledger has no prior auto-re-shut rule." The ledger text carries them as binding with no note that they are new.

## Task 3: C21_SCRIPT_REVIEW fix-after items

Hashes of all four scripts equal the reviewed hashes (R84), and mtimes predate the review, so no script change has landed since. D156 §4 (L3528-3529): "Every F-A item is a script change. When one lands, the lift suspends." None has landed. Each item below is therefore unfixed.

| Item | Quoted | Measured today | Fixed? |
|---|---|---|---|
| R4 (F-A) | "R4 — MEDIUM — Builder settings file is not deny-protected ... the 399 deny rules cover the main repo, T3 patterns and closure paths. None covers `/{dest}/.claude/**`. ... Fix: add `Edit(//{dest}/.claude/**)` and `Write(//{dest}/.claude/**)`, and have V7 require them." | builder `.claude/settings.json` (37,920 B): 399 deny = Bash 1, WebFetch 1, WebSearch 1, Read/Edit/Write 132 each; `[x for x in deny if '.claude' in x]` -> `[]`. snapshot_builder.sh cmd_settings (L639-669) has no `.claude` rule | no |
| R7 (F-A) | "R7 — LOW — Battery fails open if the drift test crashes ... `DRIFT_OUT=$(...) \|\| true` ... Fix: propagate its exit code, or assert the expected total." | test_bundle_guard.sh:265 `DRIFT_OUT=$(python3 -I "$HERE/test_closure_drift.py" 2>&1) \|\| true`; no total asserted (tail lines 268-276) | no |
| R9 (F-A) | "R9 — LOW — Battery coverage gaps ... no cases for FOUNDER_PATTERNS ..., RETIRED_PATTERNS ..., audio or `.db` secret patterns, case variants, or a builder HEAD that has advanced" | `grep -n "voice\|FOUNDER\|RETIRED" test_bundle_guard.sh` -> L256-257 only (pattern-array drift check); no behavioural case. Total still not asserted | no |
| R10 (F-A) | "R10 — LOW — Drift test does not cover the path matcher or the build mode ... the drift cases run `package_closure` with `source=None`. The real build calls it with `source=head_py`" | test_closure_drift.py:90-91 call `package_closure(files, set(), PATS)` with no `source=`; snapshot_builder.sh:561 still passes `source=head_py`; no compile_pattern/first/matches comparison in the drift test | no |
| R14 (F-A) | "R14 — LOW, cosmetic — 132 path-scoped `Write(...)` deny rules are inert ... Drop the Write rules and their V7 requirement in the next script revision." | settings.json: Write 132 rules still present; snapshot_builder.sh L645, 653, 809, 823 still iterate `("Read", "Edit", "Write")` | no |
| R8 / case-insensitive pattern (F-A) | "R8 — LOW — Name patterns are case-sensitive and Python-only ... Fix: match names case-insensitively." | `compile_pattern` uses `re.compile(regex + r"\Z")` with no IGNORECASE (bundle_guard.py:91; snapshot_builder.sh:257). Probe with `first(compile_all(T3_NAMES), p, False)`: `x/merkle.py` -> `**/*merkle*.py`; `x/Merkle.py` -> None; `x/merkle.PY` -> None; `x/merkle.txt` -> None. The 7 named files are tracked in the builder HEAD (founder ruled them non-T3) | no |

Remaining F-A items not asked: R1 (guard pin of builder HEAD): no `--expect-head` option in bundle_guard.py argparse (L530-533) -> not fixed. R3 (digest in BUNDLE_GUARD_OK): final print at L549 is the bare string -> not fixed.

F-B items R2, R5, R6: R2 re-measured (R93, matches). R5/R6 depend on a live builder session (R94, untestable).

## Ranked gap and no-evidence list

1. R36 D130 §2/§4: Ollama is not loopback-only. `ss` shows `*:11434`; systemd OLLAMA_HOST=0.0.0.0; host LAN IP 192.168.18.114. The ledger and the earlier Current State both say nothing is exposed.
2. R29 D128 §10 / D155 §3: the WebUI knowledge collection links HARMOS_MASTER_LEDGER_v1.0.txt and CLAUDE_RESUME_PROMPT.md, both barred from RAG.
3. Presenter batteries (R08 and vad.py, session.py, tts.py, asr.py docstrings, README 32/32): no battery file anywhere in the tree, any branch, or /data/Omen/AI_Projects. Results survive only as commit-message prose (15/15, 20/20, 16/16, 8-assertion). no-evidence.
4. R14 D124: the "bare-shell exit=0, 1,686 passed" gate fails today. tests/test_epoch_anchor.py::test_threat_model_rows_cite_tests_that_exist fails since 2f9f7c6 (THREAT_MODEL T33 'DECIDED, UNBUILT'). Marked stale.
5. R43 D131 §4: unencrypted pre-rotation DB snapshots (4 files, 2026-10-30 to 11-02) and 2 full_backup tarballs exist outside the ledger's list. The two .enc backups the ledger names are already OpenSSL-encrypted.
6. Task 2 item 2: Current State block not replaced after D156; says guard does not exist and C21 blocks. Header Revised date 2026-11-13.
7. R09 D122: "226-line critical function" in merkle.py appears in no committed revision (max 82).
8. R31 D148 §3: staged corpus "all MATCH repo" and "manifest OK" false: 2 manifest failures, 4 content differences.
9. R35 D130 §1: open-webui is on the default bridge with restart=always, not noorix-webui / unless-stopped.
10. R22 D127/D141: 17 tags and 13 model blobs measured vs "Fifteen tags".
11. R64 D144 §3: 7 of 9 retired docs carry the banner; BACKEND_TO_FRONTEND.md and FRONTEND_TO_BACKEND.md lack it and begin with pasted shell text.
12. R69 D148 §4: "nested .claude exclusion unit tests 10/10", NESTEDMARK check: nothing on disk.
13. R51/R52 D136: no audit deliverable on disk; none of the eight named screens exist; no founder choice recorded in the ledger.
14. R105 C23: only one verifier implementation exists.
15. R11, R06 D122: verify.py 2,883 not 2,884; chunking.py 454 not 455.
16. R12 D122 §3: 35 functions over 80 lines in backend src (largest 224) while the 80-line law is stated as hard.
17. Task 3: R4, R7, R9, R10, R14, R8/case-insensitive, R1, R3 all unfixed (consistent with the unchanged hashes).

Stale (true when written, differs today): R02, R07, R13, R14, R18, R19, R28, R32, R46, R48, R62, R79, R92, R96.

Untestable: R04, R25, R41, R42, R55, R65, R80, R82, R94, R106, R107, R108.

## Uncovered ranges and limits

- Full read of L2301-3602: none uncovered.
- Not measured, by rule: any env-var or .env value (HARMOS_PRESENTER_*, FISH_*, OpenRouter, ZDR); WebUI secrets; decrypting the two .enc backups.
- Full pytest run was performed on a `git archive HEAD` copy under /tmp (with a placeholder SECRET_KEY) rather than in the repo tree, to avoid writes to harmos.db and var/. In the real tree only collect-only and three targeted test files were run. The copy's 3 skips come from gitignored ZK artefacts missing in the archive.
- Passages that are decisions, proposals or rationale with no checkable state (most of D126, D132-D135 prose, D137 §1-2, D139 advisor errors, D143, D147, C19, C20, C22, C25, C26) were read but have no row beyond R108.
- The builder-seat Claude Code session test (D156 §2k) and any founder-run timestamp cannot be reproduced read-only.
