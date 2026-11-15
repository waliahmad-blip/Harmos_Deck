> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# D156_DRAFT.md — C21 formal lift, DRAFT FOR FOUNDER REVIEW

Status: APPENDED to HARMOS_MASTER_LEDGER_v1.6.md on 2026-11-15, on the
founder's explicit approval. The ledger copy is authoritative. This file is the
working draft, kept for its reviewer notes.

---------------------------------------------------------------------------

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

---------------------------------------------------------------------------

Reviewer notes. These are not part of the entry; delete them before appending.
- §2f and §5c: RESOLVED by the founder on 2026-11-15. F46 is accepted as
  recorded, and the 80,000 cap binds.
- §7: these triggers are proposals. The ledger has no prior auto-re-shut rule.
- harmos-presenter/voice/tts.py: held, uncommitted, separate decision. It is
  not referenced by this entry except §6e.
