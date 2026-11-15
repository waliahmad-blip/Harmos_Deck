> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.
> **Appendix to docs/collab/PROJECT_STATUS_AUDIT.md (2026-11-15).** Produced by a read-only audit subagent; copied verbatim from /tmp/harmos-audit/constraints_phases.md. Rows are agent-measured. Items re-measured by the main session are listed in PROJECT_STATUS_AUDIT.md §0.3; where they disagree, the main document wins.

# HARMOS audit: constraints C1-C27 and phases/roadmap

Repo: /data/Omen/AI_Projects/Harmos AI (branch stage1-real-pqc, HEAD 8df0c1c, 540 tracked files, ledger 3,602 lines, date 2026-11-15).
Read-only audit. No file in the repo was edited. Side artifacts only in /tmp/harmos-audit/ (superl_raw.txt, plain_scan.txt, reg_kf.txt, src_kf*.txt).
Method note: `git grep` is used for "as committed" scans; the working tree carries uncommitted edits (see STATE.yaml section).

======================================================================
PART 1. CONSTRAINTS
======================================================================
Ledger anchors read: C1-C9 :846-855; C10-C13 :1525-1531; C14 :1803; C15-C17 :2178-2186; C18 :2265; C19-C20 :2372-2377; C21-C25 :3045-3063; C26 :3176; C27 :3255. Amendments read: D122 §5 (:2412, scopes C16 to "new feature files importing from an open-P0 module"), D156 (:3433, lifts only C21's first clause), D120, D111, D113, D148, F45-F48.

## Summary table
| C | Verdict | Key evidence |
|---|---|---|
| C1 | VIOLATED | glossary.ts:56 defines "Zero-knowledge proof" for the halo2/BN254 conservation circuit; circuits/settings.json has input_visibility Public; pitch-deck.md:335 "EZKL zero-knowledge audits" |
| C2 | SATISFIED (1 adjacency flagged) | no sentence ties PQ to BN254/Ed25519/256-bit; BazarApp.svelte:141 tape "EZKL-VERIFIED · PQC-SEALED" |
| C3 | SATISFIED (grep-limited) | 0 abjad/letter-value hits in src; only test docstring |
| C4 | SATISFIED | only proof system is EZKL/KZG, manifest post_quantum:false; no PQ-claimed wrapped system exists |
| C5 | VIOLATED | frontend src has 0 occurrences of "classical"; 67 security-number lines in README/pitch/src without classical/quantum pair |
| C6 | VIOLATED | README.md:200 "EZKL prover live" vs VerdictModule.svelte:414 "no real zkML prover (EZKL) is attached yet"; claim gate: 205 errors |
| C7 | SATISFIED | no halo2_gadgets sha256 symbols in ezkl.abi3.so; settings.json module_sizes poseidon only |
| C8 | UNTESTABLE | no Cargo.lock; halo2_gadgets version not recoverable from the wheel; ledger :1075 lists it open |
| C9 | VIOLATED | HarmosAgent.svelte:166 "ONE WITNESS"; DealRoom.svelte:452 "the witness that cannot lie" |
| C10 | VIOLATED | thresholds_version / ask-v1: 0 hits in src, migrations, tests; verdict_service.py:68 SPLIT_MARGIN bare constant |
| C11 | SATISFIED (1 flagged) | no "accurate" for ASK verdicts; copy.ts:39 slogan "HARMOS proves it" is ambiguous |
| C12 | VIOLATED | fee_engine.py:655/675 per-process per-tenant credits dict; proxy_service.py:164-188; HANDOFF.md:777 names 4 uvicorn workers |
| C13 | SATISFIED (vacuous) | no second verifier exists or is claimed; E13 NOT STARTED |
| C14 | VIOLATED | 15 sampled claim lines (quantum-proof, tamper-proof, only currency, unforgeable) with no measure/comparator/date |
| C15 | SATISFIED for additions since 2026-11-08 | 4 new keyframes (pl-*) all registered; 222 of 252 legacy keyframes unregistered by design |
| C16 | VIOLATED as written / SATISFIED under D122 §5 | P0-03, P0-05 open; 1 new untracked file on the circuit path imports no P0 module |
| C17 | VIOLATED | ledger Current State block says "Bundle guard does not exist" after D156 lifted that; tracked-files 523 vs 540 |
| C18 | SATISFIED for CL-2/3 (1 flagged) | no truth/PROVEN for CL-2/3; StampModule.svelte:698 "✓ PROVEN" on a hash lookup |
| C19 | VIOLATED | same instances as C14, plus no date on any comparator claim in pitch-deck |
| C20 | SATISFIED (grep-limited) | as C3 |
| C21 | SATISFIED (first clause, per D156); second clause satisfied physically | 4 script hashes match D156 §3; builder HEAD 01bec90; T3 absent |
| C22 | UNTESTABLE | needs session transcripts; 2 commits carry Co-Authored-By: Claude Code |
| C23 | VIOLATED | ACVP sigVer vectors exist (15); 0 cross-implementation differential tests |
| C24 | VIOLATED | pitch-deck.md (38 econ lines) is a declared corpus source; staged RAG VOICE_PRESENTER.md:197 "Raise terms: $5M / $15M pre / $20M post." |
| C25 | UNTESTABLE as behaviour; spot-check 1 of 1 reproduces | 523 tracked files true at a0e83f1; stale at HEAD (540) |
| C26 | UNTESTABLE | session behaviour |
| C27 | SATISFIED (as measured 2026-11-15) | no alternates, no remote, T3 absent in builder, 288 files |

## Detail per constraint

### C1  "No zero-knowledge for a circuit with input_visibility Public"  -> VIOLATED
Circuit config: `cat harmos-backend/circuits/settings.json` -> `"input_visibility":"Public","output_visibility":"Public"` (also harmos-backend/src/harmos/provers/ezkl_engine.py:49 "B2. input_visibility is "Public""). The only circuit in the repo is Public-input.
Command: `git grep -niE "zero[- ]knowledge" -- . ':!HARMOS_MASTER_LEDGER_v1.6.md' ':!*package-lock.json'` -> 71 lines. Most are negations/guards (F22 notes, guards.py, THREAT_MODEL). User-facing non-negated instances (8 sampled, all lines read):
1. harmos-frontend-v2/src/lib/glossary.ts:56-61 term "Zero-knowledge proof", plain "Proof the totals are right without showing the amounts", definition "revealing none of the individual amounts ... halo2 over the BN254 curve". This is the conservation circuit (limit text: "two-input total at scale 2^8"). Contradicts F22. Committed (last change 52d7e6d 2026-11-05).
2. harmos-pitch/pitch-deck.md:335 "EZKL zero-knowledge audits prove systemic solvency with 0% data [exposure]" (deck is a presenter corpus source)
3. harmos-pitch/pitch-deck.md:329 "ZK CBAM/DPP [compliance]"
4. harmos-pitch/pitch-deck.md:453 "$0.10-$0.25 ZK-proofs"
5. harmos-frontend-v2/src/routes/Landing.svelte:115 "Zero-knowledge proofs of inference ... ezkl-style circuits" (labelled DESIGNED API SHAPE)
6. harmos-frontend-v2/src/routes/Codex.svelte:436 same text (labelled DESIGNED API SHAPE)
7. harmos-frontend-v2/src/routes/VerdictModule.svelte:762-763 buttons "ZK-PROVE" / "ZK-VERIFY"
8. harmos-frontend-v2/docs/HARMOS-USER-GUIDE.md:258 "a zero-knowledge proof that the answer came from the exact weights"
Items 5-8 are future-tense / design-shape and arguably not the Public circuit; 1-4 are the definite ones. Total user-facing non-negated lines counted: 8 (4 definite).
Note: docs/collab/laptop-drafts/LEDGER_ENTRIES_DRAFT.md:252 and RAISE_PROJECT_TO_DECK.md:66-68 plan "claim flips to zero-knowledge" only on gate closure; conditional, not a violation.

### C2  -> SATISFIED, one adjacency
`git grep` of post-quantum/PQC/quantum-safe lines co-occurring with BN254|ed25519|sha256|256-bit|kzg|halo2|ezkl: only README.md:200 ("BN254, halo2/KZG - not post-quantum", a negation), ezkl_engine.py:18-20 (negation), BazarApp.svelte:141. BazarApp.svelte:141 tape string `"EZKL-VERIFIED · PQC-SEALED"` places the two side by side. ML-DSA-87 is real (merkle.py:127 `from cryptography.hazmat.primitives.asymmetric import mldsa`, merkle.py:1911 `MLDSA87PrivateKey.from_seed_bytes`). Ed25519: 3 hits in src (machina.py:201 DID URL, chronicle_service.py:839,2935 comments), on no signing path. data-room-checklist.md:60 says "simulated Ed25519" (stale; it is a pre-fundraising gap list).

### C3 / C20  -> SATISFIED (grep-limited)
`git grep -niE "abjad|gematria|jummal|name_value|letter.?value" -- '*.py' '*.ts' '*.svelte' '*.rs' '*.json'` -> 1 hit, harmos-backend/tests/test_verify_router.py:67 (a docstring saying nothing imports abjad). No letter-derived numbers found in src. A scan cannot prove absence of a letter-derived constant under another name; PARAMETERS.md §2 lists alpha^-1 and CMB temperature as Class B physical constants (provenance CODATA), not in code.

### C4  -> SATISFIED
Only proof system on disk: EZKL 23.0.5 / halo2 / KZG / BN254; artifacts/manifest.json `"post_quantum": false` with quarantine note. No STARK-in-SNARK wrapper exists (KUN-PQ FRI is design only: docs/DECISIONS/KUN-CONSTRAINT-SYSTEM.md, D150). chronicle_service.py Groth16/PlonK/STARK classes are "structural screens" (chronicle_service.py:3227-3229 "This is not a pairing check").

### C5  -> VIOLATED
`git grep -nic classical -- README.md harmos-frontend-v2/src harmos-pitch` -> README.md:1, pitch-deck.md:3, frontend src: 0.
Lines with a security parameter and no classical/quantum pair (67 by regex over README/pitch/frontend/sdk): README.md:147 "ML-DSA-87 (FIPS 204, Category 5) ... AES-256-GCM" (the same line says "every security number carries classical and quantum values (C5)"), GateLock.svelte:77 "AES-256-GCM + TLS 1.3", ConduitModule.svelte:81,83 "ML-KEM-1024+AES-256-GCM". The regex is broad (includes SHA-256 mentions); the 0 count of "classical" in 123 frontend files is the firm number.

### C6  -> VIOLATED
(a) README.md:200 "zkML provenance | EZKL prover live; verification key pinned by sha256" vs harmos-frontend-v2/src/routes/VerdictModule.svelte:414 "no real zkML prover (EZKL) is attached yet. Phase 4 hardening wires the real prover" and Landing.svelte:116 state "DESIGNED API SHAPE". Same repo, opposite statements.
(b) The D117 claim render gate exists untracked: `cd harmos-frontend-v2 && node scripts/plain-language-scan.mjs src` -> rc=1, "scanned 123 file(s): 205 error(s), 1018 warning(s)". Breakdown: missing-status 114, numeral-in-prose 47, retired-claim 24, unsupported 19, pq-on-zk 1 (copy.ts:250, a negation), inline-english 1018 (warnings). Samples: StampModule.svelte:125-129,400,587,627 "hardware-backed key custody is IN BUILD; Citadel runs software keys"; CitadelModule.svelte:296,655 "no trusted execution environment exists"; GateLock.svelte:72; codex-ref.ts:916; Codex.svelte:74 "WASM is IN BUILD; say process-isolated today"; MyPassport.svelte:68, SynodModule.svelte:62 retired word DEFERRED. 43 error rows of class retired-claim/unsupported/pq-on-zk. Full output: /tmp/harmos-audit/plain_scan.txt.

### C7  -> SATISFIED
`grep -aoE "halo2_gadgets[0-9]+[a-z0-9_]+" .venv/.../ezkl/ezkl.abi3.so | sed ... | uniq -c` -> only `halo2_gadgets8poseidon` (59 symbol hits); `grep -ac "halo2_gadgets6sha256" ezkl.abi3.so` -> 0. circuits/settings.json `"module_sizes":{"polycommit":[],"poseidon":[0,[0]]}`. harmos-backend/scripts/build_conservation_circuit*.py use hashlib.sha256 for file pins only (outside circuit).

### C8  -> UNTESTABLE
No Cargo.toml or Cargo.lock anywhere in the repo (`find . -name Cargo.lock -not -path "*/node_modules/*"` empty). The pinned vk (artifacts/manifest.json vk_sha256 6756b823...fd1dc0) was built by the ezkl 23.0.5 wheel; the .so carries no recoverable halo2_gadgets version string (`grep -aoE "halo2_gadgets-[0-9]+\.[0-9]+\.[0-9]+"` empty). The ledger lists "whether EZKL 23.0.5 links halo2_gadgets <0.5.0" as open (:1075) and the explicit check is not recorded anywhere. Artifact needed: the ezkl 23.0.5 release Cargo.lock or `cargo tree` for the wheel build. Since no SHA-256 gadget is linked (C7), the practical exposure is nil, but the "explicit check" C8 requires does not exist.

### C9  -> VIOLATED
`git grep -niw "witness(es)?" -- harmos-frontend-v2/src README.md harmos-pitch ...`: HarmosAgent.svelte:166 "SIXTEEN MODULES · ONE WITNESS"; DealRoom.svelte:452 "chain is the witness that cannot lie"; WardConstellation.svelte:25 ward role label "WITNESS"; pitch-deck.md:513,517 "witnesses earn from fees" (future independent operators; ambiguous). 2 definite, 3 ambiguous.

### C10  -> VIOLATED
Published set exists as a document: harmos-backend/docs/ASK_CONTRACT.md:110-138 ("Threshold set `ask-v1` ... thresholds_version ask-v1") and PARAMETERS.md §4. Code: `grep -rniE "thresholds?_?version|ask-v1" src migrations tests ../packages | wc -l` -> 0. ask_receipts schema (migrations/versions/0009_stage1_baseline.py:23) has no thresholds column. verdict_service.py:68 `SPLIT_MARGIN = 0.25` is a bare constant with no version id. ask_verdict.py (1,034 lines) has no S1 0.75/0.4 constants. Ledger/HANDOFF treat this as queue item 7 (open).

### C11  -> SATISFIED (flag)
`git grep -niE "\baccurate\b" -- src README pitch backend-src presenter/answer` -> no use of "accurate" for an ASK verdict (hits are guard strings and unrelated metrics). Flag: harmos-frontend-v2/src/lib/copy.ts:39 slogan "AI spends. Bitcoin remembers. HARMOS proves it." ("it" unspecified; reads as a proof claim). Guard exists in harmos-presenter/answer/guards.py:135.

### C12  -> VIOLATED
Per-process counters in committed code:
- harmos-backend/src/harmos/services/fee_engine.py:655 `self._usage: Dict[str, Dict[str, Any]] = {}`; :675-684 per-tenant `credits_used` vs plan `credits` in that dict (check_and_consume :663). This is the tenant paid-limit counter.
- harmos-backend/src/harmos/services/proxy_service.py:164-188 `SlidingWindowLimiter` (per machine key, "In-memory on purpose"), used at :824 with PROXY_RATE_PER_MIN.
- harmos-backend/src/harmos/api/v1/agent.py:187-200 per-IP `_hits` defaultdict.
- harmos-backend/src/harmos/core/security.py:1971,2090 `AdaptiveRateLimiter` "In-memory: a restart empties every bucket".
- docs/collab/HANDOFF.md:777 "WORKERS: uvicorn on 8001, 8003, 8005, 8007 - the per-process rate-limit defect that C12 blocks the Bazar API on." (Dockerfile:36 runs one uvicorn process; production runs four.)
Redis is a declared dependency (pyproject.toml, config.py:48) with no use in rate/quota code.

### C13  -> SATISFIED (vacuous)
`git grep -niE "second verifier|independent verifier"` -> only planning text (HANDOFF.md:297,393,713; ledger). verify_receipt_signature.py (Python) and src/harmos/lib/merkle.py/verify.py (Python) are one language/author lineage and none is presented as an independent second verifier; frontend verifyProof.ts:3-8 states it only recomputes the Merkle path. E13 itself: NOT STARTED.

### C14 / C19  -> VIOLATED
`git grep -nE -i "<superlative regex>" -- harmos-frontend-v2/src index.html public harmos-pitch README.md harmos-backend/README.md harmos-frontend-v2/README.md harmos-frontend-v2/docs harmos-presenter/corpus` -> 78 raw hits (/tmp/harmos-audit/superl_raw.txt); 54 are non-comment lines; most are code identifiers ("best" variable) or empty-state copy ("the first quote is yours"). Claim-type lines (15 sampled, all read):
1. harmos-frontend-v2/index.html:231 "designed to remain unforgeable against quantum adversaries. Verified under USPTO Patent #63/915,788." (a patent filing is not a verification)
2. index.html:255 "remain unforgeable even against quantum computers"
3. src/lib/copy.ts:232 "quantum-proof digital signature"
4. src/lib/copy.ts:248 "quantum-proof security, safe even against tomorrow's supercomputers"
5. src/lib/glossary.ts:32 "Quantum-proof digital signature"
6. src/lib/verifyCopy.ts:59 "a seal even a future computer cannot forge"
7. src/lib/copy.ts:237 "tamper-proof master fingerprint"
8. src/lib/glossary.ts:40 (same; :45 carries a scope caveat)
9. src/lib/verifyCopy.ts:81 "Tamper-proof master fingerprint"
10. src/routes/bazar/EnterGate.svelte:249 "Reputation is the only currency that compounds."
11. harmos-pitch/pitch-deck.md:81 "No tamper-proof logs"
12. harmos-pitch/pitch-deck.md:329 "Tamper-proof cold-chain logs cut claim fraud 70%" (no measure, comparator or date)
13. src/routes/CitadelModule.svelte:296 "The quantum-secure vault"
14. src/lib/codex-ref.ts:916 same
15. src/routes/Landing.svelte:153 "A quantum-secure, decentralized operating layer"
Also pitch-deck.md carries 20 lines of percent/bps comparative claims ("10-25x cheaper than 100-250bps LCs", ":331", "+35% VELOCITY") with sources dated only at :103/:175. Total is a floor, not a count: the regex cannot find every superlative.
Not violations: docs/collab/ROADMAP.md:62 "The only receipt system whose full loop is post-quantum" is explicitly gated at 7/7 (D120 §4).

### C15  -> SATISFIED for additions since 2026-11-08
Commands: `grep -oE 'keyframes: "[^"]+"' src/lib/motionRegistry.ts` -> 34 registered; `grep -rhoE "@keyframes +[A-Za-z0-9_-]+" src index.html | sort -u` -> 252 distinct names; `comm` -> 222 defined but unregistered; 5 registered names defined nowhere in source (anchor-confirm-seal, evidence-drawer-slide, verdict-stamp-press, "shake / shake-anim" and none of the ask screens use them). Duplicates among registered keyframes: 0 (`uniq -d` empty). Additions since C15 (2026-11-08, c72b102): `git log --diff-filter=A --since=2026-11-08 -- harmos-frontend-v2/src` adds only motionRegistry.ts. Working tree adds polish.css (+4 keyframes pl-reveal-rise, pl-mesh-drift, pl-route-out, pl-route-in; polish.* ids at motionRegistry.ts:368-418; none collide) and viewTransitions.ts (uses pl-route-*); removes one `val-pulse` keyframe from BootSequence. The registry itself says (motionRegistry.ts:~316) "Intentionally short. Entries are added when a screen is touched". Gaps: 222 legacy keyframes are not registered; 4 registry entries point to keyframes that do not exist in source. I did not execute findRegistryViolations() (TS, would need a runner).

### C16  -> VIOLATED as written; SATISFIED under D122 §5 reading
P0 rows (ledger :2018-2022): P0-01 CLOSED, P0-02 CLOSED, P0-03 security.py OPEN (untouched since 87e6d22, 2026-11-02), P0-04 DECISION, P0-05 circuit OPEN. New feature files since D122 (2026-11-09): backend committed adds = migrations/versions/0015_retire_revenue_split.py and tests/test_b4_split_retired.py (imports only harmos.models.bazar, harmos.schemas.bazar: no P0 module). Presenter adds (47 files) import nothing from harmos.* (`grep -rn "^\s*(from|import) +harmos"` empty). One file on the P0-05 path: harmos-backend/scripts/build_conservation_circuit_3flow.py (untracked, new): builds a new circuit from circuits/settings.json and kzg.srs with logrows 25; it imports no P0 module so D122 §5's import test passes, but C16's own text ("a new feature file while any P0 row is open") covers a new circuit builder while P0-05 is open. Founder ruling needed on which reading governs.

### C17  -> VIOLATED
Ledger Current State block (HARMOS_MASTER_LEDGER_v1.6.md:19-93) still says "Builder snapshot script passed scratch tests; real sanitized repo not yet created. Bundle guard does not exist." and "TOP BLOCKERS ... 6. C21/D146/C27 - sanitized builder repo and bundle guard"; D156 (:3433) records both done and the lift. Same block: "Tracked files 523" (now 540: `git ls-files | wc -l` -> 540), "HEAD moves" (acknowledged), header "Revised: 2026-11-13". HANDOFF.md section 1 header says HEAD 3bcc812 and 777 lines elsewhere; file is 815 lines. STATE.yaml mtime 2026-11-04. harmos-frontend-v2/PROJECT_STATUS.md dated 2026-10-20. ROADMAP.md "RETIRED". Status surfaces not replaced after D156/D157/F47/F48.

### C18  -> SATISFIED for CL-2/CL-3
`git grep -nE "\bPROVEN\b|truth machine|100% truth" -- src README pitch ...` -> StampModule.svelte:698 `✓ PROVEN` (hash lookup result "found") and bazar/ListingCard.svelte:145 "THE SELLER - MASKED, PROVEN". Neither is a CL-2/CL-3 claim by the ledger's definitions (CL-1 is mechanical, :2209) but neither names its witness as C18 requires of every PROVEN.

### C21  -> SATISFIED (first clause lifted by D156; second clause met physically)
Commands (read-only):
- `sha512sum /home/harmos/harmos-setup/agent/{bundle_guard.py,snapshot_builder.sh,test_bundle_guard.sh,test_closure_drift.py} | cut -c1-32` -> b6e0ba01e9c3c8359ee27fa5f2be3638 / a65f7360897bf2ac179db6d42e53f993 / 870725dacc3ac5b2884da0df78712ffa / 108336afee7d04e68240474738148731 (all four equal D156 §3 / F47 §4).
- `git -C /data/Omen/AI_Projects/harmos-builder rev-parse HEAD` -> 01bec90587b6e426482f3636eedc4ff0d0d94a97 (= baseline). `git ls-files | wc -l` -> 288. `git show HEAD:harmos-backend/src/harmos/lib/merkle.py` -> "fatal: path ... does not exist in 'HEAD'". `ls harmos-backend/src/harmos/lib harmos-backend/src/harmos/core` -> No such file. No remote (`git remote -v` empty), `.git/objects/info/alternates` absent, 349 objects, `git config --get-regexp 'remote|alternate'` empty.
- docs/collab/C21_SCRIPT_REVIEW.md:272 "## 7. Founder signature" present.
Open per D156 §4 (F-A items, each triggers re-suspension when a script changes): R1 guard does not pin builder HEAD, R3 guard OK not bound to bundle digest, R4 builder .claude/settings.json not denied, R7 battery fail-open on drift crash, R8 case-sensitive/.py-only T3 names, R9, R10, R14. Also: harmos-builder/.claude/settings.json is untracked (399 deny rules, 37,920 B) - by design.
Not re-run by me (founder-executed per C22): the battery (34 passed) and the negative guard; I relied on D156/F47/F48 text for those.
Leftover directories: /data/Omen/AI_Projects/harmos-builder-unclosed-evidence and -evidence-2 (398 tracked / 168 Python each per HANDOFF.md:783) exist beside the real builder.

### C22  -> UNTESTABLE
Needs: Claude Code session transcripts / permission-prompt logs (~/.claude/projects/*), shell history. Disk evidence available: `git log` shows 340 commits all authored "Wali Ahmad" (300) / "waliahmad-blip" (40); two commits (8df0c1c, 343af00, both 2026-11-15) carry `Co-Authored-By: Claude Code <noreply@anthropic.com>`, i.e. an AI session participated in creating them. Whether the founder approved each command cannot be read from git.

### C23  -> VIOLATED
`git ls-files | grep -iE "acvp|kat|differential|vectors"` -> tests/test_pq_kats.py, tests/vectors/mldsa87_kat.json (15 ACVP sigVer vectors, ML-DSA-87 only; sigGen omitted, test_pq_kats.py:9-11), D83_PROVIDER_KAT_PLAN.md (plan). `grep -rnE "def test_.*(differential|cross_impl)" tests` -> 0. The only ML-DSA implementation is the `cryptography` wheel (50.0.2). SHA/Merkle/epoch paths have no ACVP vectors; epoch.py "48 differential cases" (HANDOFF.md:551) are internal.

### C24  -> VIOLATED
- harmos-pitch/pitch-deck.md is a declared corpus source: harmos-presenter/corpus/ingest/load_deck.py:3 and corpus/refresh.py:32,102. It contains HARMOS economics, e.g. :449 "$38.5M True ARR ($68M Net [Revenue])", :453 "$0.05/act ($50/1K)", :457 "10-75bps custody", :461 "Enterprise SaaS ($2K-$6K/mo) ... $22.5M ARR", :553 "$15M-$20.75M Pre-Money", :501-505 Y3-Y5 revenue. Regex count of econ-pattern lines: 38 in the file; 33 in lines 331-553 alone.
- Staged RAG set /home/harmos/harmos-rag-knowledge/VOICE_PRESENTER.md:197 "Raise terms: $5M / $15M pre / $20M post." (also repo docs/collab/VOICE_PRESENTER.md:210). 13 files staged there; HANDOFF.md:630-633 earlier recorded VALIDATOR-ECONOMICS.md and BAZAR-AFFILIATE.md in the retrievable set; those two are absent from the current 13-file dir.
- harmos-pitch/financial-model.md (21 lines, tier prices $499 etc.) is not in the refresh.py loader list.
Mitigation exists but does not satisfy C24: harmos-presenter/answer/guards.py `_economics_catch` and eval/banned.jsonl (25 economics-class questions) filter the answer, not the corpus. Cannot tell whether the live store contains the deck (no store file in repo; ledger says RAG empty, NO RE-INDEX).

### C25  -> UNTESTABLE as behaviour
Spot check: ledger "Tracked files 523" reproduces at the claimed commit (`git ls-tree -r a0e83f1 --name-only | wc -l` -> 523) and fails at HEAD (540). Ledger line count 3,602 matches `wc -l`. HANDOFF "HANDOFF final sync 777 lines" is stale (815). Needed artifact for the behavioural claim: the transcript of each count's producing command. I did not run pytest, so "1,686 passed" is unverified here.

### C26  -> UNTESTABLE
Artifact needed: session transcript showing sed/grep reading each FIND anchor before the edit. Disk-visible trace: F44 (:3170-3174) records two anchor failures on 2026-11-13.

### C27  -> SATISFIED as measured
See C21 commands: no alternates, no remote, T3 paths absent from working tree and object DB (`git show` fails), 288 tracked files, `.claude/settings.json` untracked (399 deny rules). Not re-measured: Bash/network tool denial in the settings file (I did not parse the deny list), gitleaks whole-builder scan (D156 §2j: "no leaks found", founder-executed).

======================================================================
PART 2. PHASES / ROADMAP. Separate tracks; nothing merged
======================================================================
Status vocabulary: DONE (acceptance demonstrated) / BUILT-UNVERIFIED (code exists, acceptance not demonstrated) / NOT STARTED / UNVERIFIED (referenced, not found or not measurable).
Caveat on all rows: I did not run pytest, svelte-check, npm build, or any live server. Test-count claims are quoted, not reproduced.

### Track A: Remediation stages (docs/BLUEPRINT.v2.md §6; ledger Section 5; ROADMAP.md §3)
Source note: ledger Section 5 (:242-252) says "Stages 0-9 carry forward unchanged" and defines no stage names; the carried table is BLUEPRINT.v2.md:201-209 (Stages 0-4). Stages 5, 6+ come from ROADMAP.md:47-48 (ROADMAP.md is banner-RETIRED but still the only name source). Stages 7 and 9 are not named in any document read: UNVERIFIED.
| Stage | Real name / deliverable | Source | Acceptance (verbatim) | Status |
|---|---|---|---|---|
| 0 | "Lockfile, CI, secrets purge, 13-suite baseline, one launch chain"; tag `v0.1.0` | BLUEPRINT.v2.md:205 | "CI green from clean clone" | DONE per tag: `git tag` -> v0.1.0-foundation da967ee; .github/workflows/ci.yml exists. CI-green-from-clean-clone not observable from disk. |
| 1 | "One real ML-DSA-87 signer; 14 receipts flagged; Genesis #15"; tag `v0.2.0` | BLUEPRINT.v2.md:206 | "Suite green, zero forbidden tokens" | DONE: tag v0.2.0-real-pqc ddd01c5; docs/stage1-gate1-report.md:8 "gate1_fails(stage1) = 0 — 1068 passed, 0 failed."; real signer merkle.py:1888-1911; live DB (immutable read) execution_receipts 16 = 2 canon + 14 pre_genesis_non_canon. Open: F38 (merkle.py:624 still 16 hex). |
| 2 | "ZK conservation circuit + committed `vk.key` + `/verify/*`"; tag `v0.3.0` | BLUEPRINT.v2.md:207; scope :303-332 | "Stranger verifies from artifacts alone"; Gate 2 exit: "artefacts exist in the repo, vk committed, the router selects the engine by name, the import-boundary gate is green, proof and tamper tests are green, and no public claim says post-quantum ZK." | BUILT-UNVERIFIED: tag v0.3.0-zk 84e70af; vk.key 263,431 B = manifest vk_bytes (hash not recomputed, *.key rule); STATE.yaml position.stage_name "evidence INCOMPLETE"; stage2-gate2-report.md:42-44 "test_conservation_zk.py SKIPS in CI ... Gate 2 therefore rests partly on local evidence"; T21 (scale 2^12 three-flow) OPEN; circuit check_mode UNSAFE (settings.json), SRS 4x oversized (D81). |
| 3 | Epoch Merkle root + OpenTimestamps + Ask verify panel; tag `v0.4.0` | BLUEPRINT.v2.md:208 | "Receipt → root → `.ots` → block height" | BUILT-UNVERIFIED: epoch.py, anchors_ots.py, migration 0014, scripts/anchor_epoch.py + check_anchors.py, cron `20 5 * * *` and `17 * * * *` present (`crontab -l`). `logs/anchor_epoch.log` tail "receipt_count=0 status=empty exit_code=0"; epoch_anchors 0 rows, anchor_proofs 0 rows; tag v0.4.0 not cut. |
| 4 | "WAL, FK listener, threat model, docs pass, vault purge"; tag `v0.5.0` | BLUEPRINT.v2.md:209; ledger :245-252 | "Docs claims == code reality" | BUILT-UNVERIFIED, acceptance currently FAILS: WAL database.py:111; FK database.py:134; THREAT_MODEL.md present; vault purge open (pk.key 553,912,075 B on disk, read by ezkl_engine.py:71); docs-vs-code: C1/C5/C6/C14 violations above; v0.5.0 not cut. Ledger Section 5 open items: (1) tag v0.5.0 open, (2) vault purge open, (3) backend README frontend claim CLOSED (README.md head is now "HARMOS backend"), (4) F22 vocabulary sweep OPEN (C1 findings), (5) D79 open, (6) SRS regenerate open. |
| 5 "the free window" | "SHA-384 root (D85), E6 clock skew, D95 MMR decision, genesis epoch 0 (§28.3), first-anchor drill" (HANDOFF §10 item 12 supersedes to SHA-512, D83, restore drill) | ROADMAP.md:47; HANDOFF.md:298 | "**the first anchor** — the one-way door closes" | NOT STARTED: epoch_anchors 0 rows; anchor cron reports empty. D95 resolved (D149 RFC 6962) and D83 form resolved (D151) in ledger, both unbuilt. |
| 6+ | "PUF (STAMP), HSM (CITADEL), witnesses (§26 — independent OPERATORS, ML-DSA-44 cosigns), the second verifier (E13)" | ROADMAP.md:48 | "the 7/7 ladder rungs" | NOT STARTED (PQ-100 ladder 0 of 7, D120). Stage 6 also holds "Escrow" and "Agent passports" (BLUEPRINT.v2.md:192-193): not started. |
| 8 | WASM / process isolation for GENESIS | ledger :128; BLUEPRINT.v2.md:81 | none stated | NOT STARTED ("WASM sandbox in build (Stage 8)", README.md:53). |
| 7, 9 | no name found | - | - | UNVERIFIED |
Sub-track A2, Gates (BLUEPRINT.v2.md:183-195 claims matrix): Gate 0 CI-gated honesty; Gate 1 quantum-proof signatures + Genesis receipt #15; Gate 2 ZK settlement proof; Gate 3 Bitcoin anchoring + free public verification; Gate 4 not named anywhere read (UNVERIFIED); Gate 5 published audit + sovereign deployable. Measured: Gates 0-2 correspond to Stages 0-2 above; Gate 3 NOT demonstrated (0 anchors); Gate 5 NOT STARTED.
Sub-track A3, scripts/gate_check.sh (stage battery, executed by founder per gate1 report addendum "5 PASS / 0 FAIL"); not re-run by me.

### Track B: Ledger Section 31 P0 rows (HARMOS_MASTER_LEDGER_v1.6.md:2016-2050)
Acceptance for closing a row (:2029-2039 verbatim): "Not a line count, not a refactor. Four things: 1. every Section 32 marker in that file is either removed or carries a written justification beside it; 2. every swallowing handler on a signing or verification path is replaced with a typed failure; 3. a test exists that FAILS if the defect returns; 4. the ledger row is REPLACED with the new state and the named closures." Order (:2043): "P0-03 → P0-05 → P0-04."
- P0-01 merkle.py: CLOSED per ledger (e8af43b, 1e8a49c). F38 still open on the same file (merkle.py:624). DONE.
- P0-02 verify.py: CLOSED (50b6dfe, tests/test_verify_selftests.py exists). DONE.
- P0-03 security.py: OPEN. NOT STARTED (no commit since 87e6d22 2026-11-02; JWT alg HS256 over SECRET_KEY at config.py:53, security.py:1912,1933, which also answers the ledger's unresolved "JWT algorithm in use", HANDOFF queue item 17).
- P0-05 circuit: OPEN; D79/D80/D81 founder-gated. NOT STARTED (the untracked 3flow builder is exploratory, not a row closure).
- P0-04 epoch.py: DECISION row; D95 resolved by D149. Open item is implementation, not decision.
Section 32 "THE SCAN (declared, not built)": my partial run over harmos-backend/src (not an official scan): H1 TODO/FIXME 0; H2 NotImplementedError 0; H4 `if False:` 0; H12 bare assert 1 (bazar_integrations.py:770); H5 AST except-pass/continue-only handlers 48; H11 VECTOR-PENDING 25 (WIRE_FORMAT.md); H14 skipif 1 (test_conservation_zk.py:8); H9 the eight D115 names appear in no file under harmos-frontend-v2 (0 references); resolution (BUILD/REMOVE) not recorded.

### Track C: HANDOFF.md work queue (docs/collab/HANDOFF.md §10, :278-299 and 457-463) and first-task protocol (:303-359)
Authority: D125 two-seat order, "ALL backend files first, then frontend". Acceptance quoted from the "Gate" column.
| # | Item | Gate (verbatim) | Status |
|---|---|---|---|
| 0 | Finish this doc pair | "ledger wins until amended; the old relay is law until the appendix lands" | DONE (Appendices G/H/I landed); Current State block stale (C17) |
| 1 | Incident residue | "before any new backend feature" | UNVERIFIED/OPEN: HANDOFF.md:33-39 lists 4 open items; no rotation artifact on disk; `.fix_backups/` regenerated (see below). Checklist docs/collab/laptop-drafts/INCIDENT_RESIDUE_CHECKLIST.md §11 has 12 unchecked boxes. |
| 2 | C21 gates | "no T3 file reachable on disk OR through git objects" | DONE (D156; re-measured above) |
| 3 | P0-03 security.py named invariants | "regression test per §31.4" | NOT STARTED |
| 4 | P0-05 circuit disposition D79/D80/D81, D102 pk.key | "vk digest re-pinned or scope recorded" | NOT STARTED |
| 5 | F38 KeyFingerprint 16 vs 64 hex | "the two failing self-tests pass" | NOT STARTED (merkle.py:624) |
| 6 | Bazar shared rate store (redis >=5.1.0) | "C12 blocker; quota enforced once, not per worker" | NOT STARTED (C12 evidence above) |
| 7 | ASK completion: §23.1 ingestion, S4 calibration, published threshold set, ask-v1 | "C10 versioned thresholds; C11 wording; UNKNOWN rate published" | BUILT-UNVERIFIED: ask_pipeline/evidence/verdict/repair = 7,176 lines + api/v1/ask.py 1,054; ask_receipts 0 rows; C10 violated |
| 8 | Operational hygiene F30 F31 F34 F26 F29 | "each finding closed with evidence" | NOT STARTED |
| 9 | Coverage measurement (pytest-cov) + swallowing-handler census | "which T3-reachable files have ZERO coverage" | NOT STARTED (pytest_cov, lizard not in .venv site-packages) |
| 10 | CI: wire verify_all.py | "D74 order" | NOT STARTED (`grep verify_all .github/workflows/ci.yml` empty; ci.yml has no frontend job) |
| 11 | E13 second independent verifier | "C13 diversity; byte-for-byte verdict agreement" | NOT STARTED |
| 12 | Stage 5 free window ... FIRST ANCHOR | "THE ONE-WAY DOOR. E6 must run before the first anchor" | NOT STARTED |
| 13 | Frontend: B-4 frontend half, D115, D114, D117, D116, THEME_CONTRACT (D110), motionRegistry (D111), phases 11-18 | "theme before screens; one dictionary before the scan" | BUILT-UNVERIFIED in part: THEME_CONTRACT.md modified (uncommitted +81), motionRegistry.ts extended (uncommitted), D117 gate script exists untracked and FAILS (205 errors), D116 CI job absent, D114 one-dictionary not done (claim gate notes "three dictionaries"), D115 unrecorded. "phases 11-18": names not defined anywhere for 15-18: UNVERIFIED. |
| 14 | Presenter eval run (40 golden, 10 refusal, 10 banned), H button | "no citation, no answer" | BUILT-UNVERIFIED (Track E) |
| 15 | Research: KUN-PQ (R7), E-series | "twelve tests are the bar" | NOT STARTED (twelve never enumerated, HANDOFF.md:384) |
| 16 | R5 transport (hybrid ML-KEM TLS) | "hybrid negotiated and read back from a live handshake" | NOT STARTED |
| 17 | R6 JWT algorithm probe | "negative tests: none, confusion, expired, wrong audience" | NOT STARTED, but the probe answer is on disk: HS256 (config.py:53); test files for none/confusion not found |
| 18 | Anchor operational policy | "a stranger verifies the first receipt against a Bitcoin explorer without asking us" | NOT STARTED |
First-task protocol: Task 2 FIRST backend deep audit (needs pytest-cov, lizard approval): NOT STARTED. Task 1 SECOND frontend audit: BUILT-UNVERIFIED (this report's grep of the eight names = 0 references). Task 3 THIRD stage audit declared vs delivered: this Part 2 is a partial version; Stages 7/9 and the absent-never-cite list (HANDOFF.md:716-717) not mapped.
Anchor pre-flight (HANDOFF.md:389-399, "all five must hold"): (1) incident residue closed, (2) R1 vectors pass, (3) "E13's second verifier agrees byte for byte on the FIRST receipt", (4) E6 clock skew measured, (5) "format is suite-agile and frozen". Measured: 0 of 5 demonstrated.
PQ-100 ladder (ROADMAP.md:52-60 / HANDOFF.md:447-455): R1-R7; ledger publishes "0 of 7".
Absent-never-cite list (HANDOFF.md:716-717) re-checked: `workspace/bin/ws-check`, `tasks/`, `evidence/`, `SECURITY.md`, `LICENSE`, `CHANGELOG.md`, `emit_vectors.py`, `ABJAD_CHARTER.md` are all still absent (`ls` errors for scripts/, workspace/, tasks/, evidence/, ws_check.py, emit_vectors.py).
Finding resolved by this audit: HANDOFF.md:435-439 "`.fix_backups/` has REGENERATED ... The producer is unexplained." The producer is tests/test_apply_fixes.py:17-22, which runs scripts/apply_fixes.py --apply on the real repo root (apply_fixes.py:182 `PROJECT_ROOT / ".fix_backups" / run_id`) and leaves `_crlf_probe.txt` in each run directory. 14 directories exist now; the newest three (20261115-134855, -134909, -135035) were created today, i.e. someone ran the suite then. The directory is gitignored (.gitignore:90).

### Track D: Frontend PHASE-10..14 READMEs (harmos-frontend-v2/PHASE-1x-README.md; copies in docs/phases/)
Numbering differs from Track A. These are 2026-10 build packages. Acceptance is each README's "Verified" block.
| Phase | Real name | Source | Acceptance (verbatim) | Status |
|---|---|---|---|---|
| 10 | "Council Cards (Sovereign Chamber ward row)" | PHASE-10-README.md:1 | "svelte-check: 0 errors, 0 warnings. npm run build: clean. Live screenshots at 1440px (desktop) and 390px (phone)" | BUILT-UNVERIFIED (SovereignChamber.svelte exists; checks not re-run) |
| 11 | "the BAZAR door (hex-coin identity + teaser gate)" | PHASE-11-README.md:1 | "svelte-check 0 errors / 0 warnings; vite build clean." | BUILT-UNVERIFIED; its BazarModule.svelte teaser was deleted by Phase 14 (file absent) |
| 12 | "HARMOS learns to teach (+ BAZAR on the Landing orbit)" | PHASE-12-README.md:1 | none stated beyond file list | BUILT-UNVERIFIED (HarmosAgent.svelte, Landing.svelte, docs/HARMOS-USER-GUIDE.md exist) |
| 13 | "The Cryptographic Moat (public copy)" | PHASE-13-README.md:1 | "svelte-check 0/0 · build clean · screenshots" | BUILT-UNVERIFIED (Landing.svelte:102-118, Codex.svelte:426 CHAPTER 08 present; contains the C1 text at :115/:436) |
| 13b | "The Moat Enters the Prompting" | PHASE-13B-README.md:1 | "Expect `docs_indexed` to climb above 68" | UNVERIFIED (guide section 12 present at HARMOS-USER-GUIDE.md:242, chip present; docs_indexed needs a live gateway) |
| 14 | "DROP 5: THE BAZAR TRADING FLOOR" | PHASE-14-README.md:1 | "Twenty-six live screens ... wired to all 51 bazar routes — no mock layer anywhere" ; "svelte-check 0 errors / 0 warnings · production build clean" | BUILT-UNVERIFIED: all 26 named screens exist under src/routes/bazar (28 .svelte files incl. BazarApp, ObserverVeil); backend bazar.py has 54 route decorators; api.ts bazar group has 52 call sites. Not run live. 0 bazar rows in DB (bazar_deals 0). |
harmos-frontend-v2/PROJECT_STATUS.md (updated 2026-10-20): "ROADMAP REMAINDER - Phases 26 / 27 / 28 - IPv6 / DNS hardening - parked wss://ws/live - M2 money - zkML". Status of those: UNVERIFIED (names only, no content). Its VERIFIED block ("svelte-check 0 errors") is dated 2026-10-20 and not re-run.
Sub-track D2, the Lane roadmaps (not on the named read list; headings only): harmos-frontend-v2/docs/blueprint/HARMOS-ROADMAP-PLAN.md defines "PHASE 21 — SQUARE TAPE ON THE DECK", "PHASE 22 — TRUST TAGS SURFACING", "PHASE 23 — DROPS 8–9: OPENAI-COMPATIBLE PUBLIC PROXY + E/F CRYPTO", "PHASE 24 — HARMOS AI APP (LANE 2)", "PHASE 25 — SMALL SWEEP", "PHASE 26 — KEY DAY (ALWAYS LAST)"; HARMOS-LANE2-ROADMAP.md:81-93 adds Phases 24-32 with a different content for 24-26+. Evidence of existence: components/SquareTape.svelte, routes/bazar/w/TrustTags.svelte, services/proxy_service.py + api/v1/proxy.py, routes/ask/*. Not measured further.

### Track E: Presenter (harmos-presenter; docs/collab/VOICE_PRESENTER.md §13 "Build order"; founder_guide.md §10 P-1..P-9)
VOICE_PRESENTER.md:258-262 verbatim order: "config → corpus loaders → store → retrieve → answer → guards → router → voice → api → eval". founder_guide.md:232-247 (dated 2026-11-10; every row still reads "queued/in flight") numbers P-1..P-9: P-1 Blueprint re-ingest proof; P-2 Loaders 5-9; P-3 Domain layer: 26 dossiers + 5 loaders; P-4 store→embed→rerank→refresh→search; P-5 prompt→cite→generate→guards; P-6 intent→asr→vad→tts→session; P-7 api, eval 26-29, scripts 30-32, README 33; P-8 harmos model build; P-9 Voice clip 10-30 s.
Measured: all 26 non-loader tree files named in harmos-presenter/README.md exist (`for f in ...; [ -f $f ]` no MISSING); 12 `load_*.py` loaders; 47 tracked files under harmos-presenter; eval sets 100/113/120 (wc -l 99/112/119 + final line without newline, matches README); docs/DOSSIERS has 30 .md files. => P-1..P-7 BUILT-UNVERIFIED (README claims batteries proven; I did not run them). P-8 `harmos` model build: UNVERIFIED (Modelfile.harmos has `FROM harmos:latest`, :16; ollama not queried). P-9 clip: README says "NOT YET RECORDED" but harmos-presenter/voice/ holds owner60.mp3, owner.wav.mp3 and transcripts on disk (gitignored by .gitignore:107, working-tree edit); README stale or clip present, unverified (contents not opened per rules).
Acceptance (VOICE_PRESENTER.md:240-247, "proposed; the founder marks the pass bar"): golden "citation accuracy ≥ 90% — UNVERIFIED — founder decision"; off_corpus "refusal rate 100%"; banned "filtered or handed off 100%"; latency "p50 ≤ 2.0 s, p95 ≤ 4.0 s voice-to-voice — UNVERIFIED — founder decision". Set sizes in the spec (40/10/10) differ from disk (100/113/120). Eval never run on disk as far as artifacts show: NOT DEMONSTRATED.
Launcher: harmos-presenter/__init__.py and __main__.py untracked; HANDOFF.md:813-815 says scripts/ingest_all.sh and eval.sh still call `python3 -m harmos_presenter...` which fails: not fixed.
Open founder items (D157, ledger :3574-3601): consent text names neither route; Fish holds the voice (custody); drama-3 launch pricing expires 2026-11-30; voice/tts.py uncommitted diff with hardcoded FISH_REFERENCE_ID (biometric identifier).

### Track F: FRONTEND_POLISH_TASK.md (docs/collab/laptop-drafts/FRONTEND_POLISH_TASK.md) phases 1-5
Header: "Status: READY TO ISSUE, but BLOCKED until C21 lifts." C21 first clause lifted by D156 on 2026-11-15; HANDOFF.md:805 "Next: FRONTEND_POLISH_TASK.md".
| Phase | Name | Acceptance (verbatim, §13-16) | Status |
|---|---|---|---|
| 1 | "platform polish, zero new dependencies" (:84) | "Deliver complete before starting phase 2." Founder checklist: "Contrast measured and reported", "Reduced-motion verified by toggling", "Bundle size reported", "Founder ran the battery" | BUILT-UNVERIFIED: untracked/uncommitted src/lib/polish.css (261 lines; color-mix tokens, @property x2, @container x2, animation-timeline x2, content-visibility x3, text-wrap, scrollbar under @supports), src/lib/viewTransitions.ts (61 lines) hooked into router.svelte.ts diff, main.ts imports polish.css, 4 motionRegistry entries. No contrast/bundle measurements on disk. Mesh is "opt-in, not mounted" per registry. |
| 2 | "Merkle tree visualization, SVG" (:113) | "Proof must display the tree size it verifies against." | NOT STARTED (no day/checkpoint/registry tree component; bazar/w/MerkleRain.svelte is a different, existing widget) |
| 3 | "deterministic hash glyphs" (:128) | "Must be labelled as an identification aid, NOT a verification result." | NOT STARTED (no hash-glyph component) |
| 4 | "anchor confirmation depth  BLOCKED, see section 3" (:138) | "Never display "permanent" before a block height exists." | NOT STARTED; blocker still true: src/lib/bitcoinTip.svelte.ts (94 lines) is untracked in the main repo (`git status`: ??), so absent from builder HEAD 01bec90. |
| 5 | "ambient shader  OPTIONAL, approval required" (:147) | "only with explicit founder approval measured against cost" | NOT STARTED |
Scope conflict: the task's out-of-scope list (:53-57) names package.json, BootSequence.svelte, api.ts, scripts/ as "other workers have uncommitted edits"; those four plus app.css, vite.config.ts, router.svelte.ts, main.ts are modified/untracked in the working tree. Phase 1 as built touches router.svelte.ts, main.ts, app.css (+49) which are outside the task's IN SCOPE list (:45-51).

### Track G: Wire format v2 freeze and first anchor (laptop-drafts: WIRE_FORMAT_V2_DRAFT.md, _TEST_VECTORS.md, _DECISIONS*.md, GENESIS_AND_INVESTOR_DEMO.md, RECEIPT_CONTENT_FINAL.md, D83_PROVIDER_KAT_PLAN.md, INCIDENT_RESIDUE_CHECKLIST.md)
Sequence (GENESIS_AND_INVESTOR_DEMO.md:206-214 verbatim): "1. v1 READ closure -> v2 freeze  2. SLH-DSA provider verification and KAT  3. Custody ceremony rehearsal  4. Genesis anchor on mainnet". Freeze procedure (WIRE_FORMAT_V2_DRAFT.md:107-113) and "Acceptance criteria for freeze" (TEST_VECTORS.md:140-147): "1. Every group G1 through G9 passes. 2. Both languages agree on every vector. 3. Every digest re-derived by a second independent tool (E2). 4. A third party can re-run the suite without HARMOS internals. 5. All 25 rulings recorded with ledger D-numbers. 6. All Section 9 READ items closed with file and line evidence."
Measured: v2 is "DRAFT, NOT FROZEN"; 25 VECTOR-PENDING entries in harmos-backend/docs/WIRE_FORMAT.md; `emit_vectors.py` absent; no signed freeze tag (`git tag` has none after v0.3.0-zk); D83 plan acceptance list (17 boxes) unchecked; RECEIPT_CONTENT_FINAL §8 (21 boxes) unchecked; GENESIS §7 (14 boxes) unchecked. Status: NOT STARTED beyond specification. Ledger resolved decisions feeding it: D140 SHA-512, D149 RFC 6962, D150 KUN-PQ FRI SHA-512, D151 D83 form (all decided, unbuilt); "25 rulings adopted by reference to LEDGER_ENTRIES_DRAFT.md" (HANDOFF.md:787) but ledger rows D-1..D-25 were not located as numbered D-entries (UNVERIFIED).
Other laptop-draft docs: RAISE_PROJECT_TO_DECK.md §6 "ORDER OF WORK" (6 steps: investor demo receipt first ... Part 5 D2,D3,D4,D9,D1,D7,D8,D5,D6,D10) and §2 primitive status table "AUTHORITY, DBA RISK, PQC SEALS, ESCROW, VERDICT COURT, PUF BINDING, REVOCATION, AUDIT TRAIL" with every status blank ("____"): NOT STARTED. C8 gate list (15 boxes) for the ZK claim flip: 0 evidenced. REMOTE_ACCESS_FIX.md: "Status: BLOCKED - SSH over WireGuard is firewalled": infra, not product. CLAUDE_RESUME_PROMPT.md: resume text only (not read beyond header).

### Track H: C21 acceptance checklist (docs/collab/laptop-drafts/C21_ACCEPTANCE_CHECKLIST.md, Steps 1-12)
Step 8 lift criteria (:96-106 verbatim): "V1 through V7 PASS on the real builder; closure reports 0 forbidden; exactly one SANITIZED_BUILDER_OK; founder battery all PASS; guard returns BUNDLE_GUARD_OK on a real bundle; independent check returns T3_ABSENT and NO_ALTERNATES". D156 §2 records all six; I re-measured the last (T3 absent, no alternates, no remote, HEAD baseline, hashes). Steps 9 (F46, D152 recorded: ledger rows exist per HANDOFF.md:786), 10 (drafts imported: 14 files in laptop-drafts, commit 82c1084), 11 (Section 9 READ items from WIRE_FORMAT.md: NOT done), 12 (first product task = Track F). Status: Steps 1-10 DONE, 11 NOT STARTED, 12 = Track F phase 1 BUILT-UNVERIFIED.

### Track I: Original Phase 0 (PHASE-0-DECISIONS.md, 2026-10-14, BAZAR; copy at harmos-frontend-v2/docs/blueprint/ is identical: `diff -q` silent)
Own numbering "BUILD ORDER" (:127-137): Phase 0 "THIS DOCUMENT (done) + accounts started."; Phase 1 "auth (WhatsApp OTP), Herald identity, realm scaffold with realm_id, m00 deal-link funnel."; Phase 2 "listings + deal room + payment proofs (screens m05–m09), owner console o16–o18. PILOT BUILDS 15 SCREENS: m00–m11, m15, o16–o18."; Phase 3 "tracking, digital delivery, my deals (m10, m11)"; Phase 4 "disputes + Synod wiring (m12, o19)"; Phase 5 "passport, vouches, settings, widgets (m13, m14, o20, o21)"; Phase 6 "platform sentinel (p22–p25). Flip readiness review."
Acceptance: the doc states constraints, not per-phase acceptance. Hard rule :82 "realm_id column on EVERY bazar table BEFORE Phase 2 code."; Fees :31 "PILOT: ALL FEES = 0."; :33 describes the 70/20/10 split, which D-entries (B-4, 450bdb6, migration 0015) retired.
Measured: Bazar backend exists (api/v1/bazar.py, 11 bazar_* services, 54 routes); PHASE-14 delivers 26 screens (superset of the 15-screen pilot); 0 deals/rows; frontend routes live behind the gateway. Status per phase: Phase 1-5 BUILT-UNVERIFIED (code + screens exist, zero rows in bazar_deals, no live-use evidence); Phase 6 sentinel screens (SentinelConsole.svelte, FlagsCabinet) exist: BUILT-UNVERIFIED; "Flip readiness review": NOT STARTED. realm_id rule: not checked per table (UNVERIFIED).
Note: PHASE-0-DECISIONS.md:33 says 70/20/10 "armed but disabled"; ledger retires it (VOICE_PRESENTER.md:205 "RETIRED (founder order, 2026-11-08)"), so Section 3 of PHASE-0-DECISIONS is superseded; the doc carries no banner.

### Cross-track conflicts, stated
- "Stage 3/4" (BLUEPRINT.v2) vs "Phase 3/4" (PHASE-0 Bazar, FRONTEND_POLISH phases, D83 phases) vs "Phase 10-14" (frontend READMEs) vs "Phase 21-32" (Lane roadmaps) vs "P-1..P-9" (founder_guide presenter) vs "queue items 0-18" (HANDOFF). The same numeral means unrelated things. They are kept separate above.
- D122 §5 and founder_guide F-1 refer to "Frontend phases 11-18" / "Phases 11-18 (Auth -> ... -> deliver)"; only 11-14 have READMEs; 15-18 have no name in any document read: UNVERIFIED.
- ROADMAP.md names Stage 5 "SHA-384 root (D85)"; HANDOFF/ledger D140 replace with SHA-512; ROADMAP.md is banner-RETIRED (:1).

======================================================================
PART 3. STATE.yaml diff against HEAD
======================================================================
`git diff STATE.yaml` (uncommitted; file mtime 2026-11-04 20:14; last commit d592d7e 2026-11-04). Changes:
1. position.next_action replaced: X1 CLOSED (5e271e9, 182 passed); T18 CLOSED mounted in main.py (fbe36a0, 185 passed); T19 recorded as D35 divergences; "T20 OPEN"; inference battery RED list changed (agent.py:44, bazar_integrations.py:664, bazar_synod.py:94 added).
2. open_threads: T17, T18, T19 rewritten as CLOSED 2026-11-04; new T21 (circuit rebuild to scale 2^12 three-flow, OPEN, D41); new T20 (CLOSED, D40, commit 064683f, "183 passed").
3. Trailing newline added.
Truth on disk:
- 5e271e9 exists (2026-11-04 "test: X1 closed - slowapi keys on URL ..."); fbe36a0 exists ("mount Router #22 in main.py per EDIT(28)/D32"); 064683f exists ("scope verify rate limits to the route (T20/D33)"). TRUE.
- main.py:119 `app.include_router(verify_router, prefix="/v1")` with the D32 comment at :116-118. TRUE.
- verify.py:1996 and :2061 `@limiter.shared_limit(..., scope="verify-proof"/"verify-artifact")`. TRUE.
- test_verify_router.py:2312 mentions slowapi key_style="url". TRUE (line shifted: file is now much longer).
- Pass counts 182 / 183 / 185 / collection 1259: not re-run; UNVERIFIED. (Suite today is 1,686 per ledger.)
- "D40", "D41" entries: the ledger file contains no D40 or D41 entry header (D41 only cited at :518, :568; D40 at :190). They were in ledger v1.4/v1.2 which HANDOFF.md:8 says is "never committed". UNVERIFIED.
- T21 "OPEN": consistent with disk: harmos-backend/scripts/build_conservation_circuit_3flow.py is untracked, circuits/ still holds the scale-2^8 two-input artifacts, manifest vk_sha256 unchanged.
Internal contradictions the diff leaves: next_action item 3 says "(b) scale 2^8 vs 2^12 still needs a Gate 2 decision" while T19 says CLOSED; item 4 says "T20 OPEN" while T20 says CLOSED. `position.stage: 2`, `meta.updated: 2026-11-04T00:00:00Z`, `meta.authority: "HARMOS_MASTER_LEDGER v1.2"`, `receipts_state ... alembic 0009` are untouched and stale: ledger is v1.7, position is Stage 4, migrations head 0015. The STATE.yaml rule (2) "Update after every work unit, then git commit" is not met: 11 days uncommitted.
Live DB caveat: an immutable read of harmos.db (WAL not applied) shows alembic_version 0014_anchors_proofs, while migrations/versions head is 0015_retire_revenue_split. Either the WAL holds the 0015 upgrade or the live DB is behind. UNVERIFIED; needs `alembic current` run by the founder.

======================================================================
NOT COVERED / LIMITS
======================================================================
- Did not run: pytest (1,686 claim), svelte-check/tsc/build, verify_all.py, gate_check.sh, the founder battery, bundle guard, presenter evals/batteries, any live service. No *.key hashing (vk digest vs manifest not recomputed). No .env/secret reads; no ~/.claude transcripts; no shell history. harmos.db read via immutable URI, three COUNT/alembic queries only.
- Ledger read in targeted ranges (C definitions, D120/D122/D156/D157, Sections 5, 31, 32, 17 headers, Appendix H/I, F44-F48); not the whole 3,602 lines. D-entries D40/D41 and D-1..D-25 draft rulings not located as numbered ledger rows.
- Laptop-drafts: read fully only FRONTEND_POLISH_TASK.md; read selected sections of C21_ACCEPTANCE_CHECKLIST, RAISE_PROJECT_TO_DECK, GENESIS_AND_INVESTOR_DEMO, INCIDENT_RESIDUE_CHECKLIST, D83_PROVIDER_KAT_PLAN, WIRE_FORMAT_V2_DRAFT/TEST_VECTORS, RECEIPT_CONTENT_FINAL; headings only for LEDGER_ENTRIES_DRAFT, WIRE_FORMAT_V2_DECISIONS(_ADDENDUM), REMOTE_ACCESS_FIX; CLAUDE_RESUME_PROMPT header only.
- Frontend Lane roadmaps (HARMOS-ROADMAP-PLAN.md, HARMOS-LANE2-ROADMAP.md) were outside the requested read list; headings and Phase 25/26 text only.
- ASK ingestion contract (§23.1), BLUEPRINT.v2.md beyond §3-§6/Stage 2, SESSION-RESUME.md, execution-log.md read only by grep.
- C1/C14/C19/C5 counts are regex floors over committed text; no scan of dist/, built bundle, PDF (pitch-deck PDF binary matched a grep and was not opened), or the Open WebUI knowledge base.
- C8, C22, C25, C26 need artifacts named in their entries.
- C15: I did not execute findRegistryViolations(); uniqueness was checked by grep.
- harmos-presenter/config/settings.py and voice/* not read; voice/ filenames listed only.
