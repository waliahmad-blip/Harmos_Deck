# CLAUDE_RESUME_PROMPT.md — HARMOS resume state
# Updated 2026-11-15. Supersedes the 2026-11-13 version (which described
# the resolver-fix/rebuild task as pending; that task is now COMPLETE).

=====================================================================
RESUME STATE — HARMOS project, 2026-11-15 (VERIFIED BY DEEP AUDIT)
=====================================================================
HARMOS.AI: Post-quantum trust infrastructure for autonomous agents and
global trade. Seed round in progress. Founder: Wali Ahmad. Co-founder:
Noorish Sabah.

---------------------------------------------------------------------
CURRENT STATUS — VERIFIED
---------------------------------------------------------------------
REBUILD: COMPLETE.
- Sanitized builder: /data/Omen/AI_Projects/harmos-builder
  288 tracked files, 58 Python files, closure-clean.
- Unclosed evidence preserved in TWO repos (measured 2026-11-15):
    harmos-builder-unclosed-evidence    HEAD 02a8e50, source 9428797
    harmos-builder-unclosed-evidence-2  HEAD e79bc6e, source 2f9f7c6
  Each: 398 tracked files, 168 Python files. Closure difference: 110 Python.
- Sanitized builder HEAD 01bec90, source 2f9f7c6.
- Independent checks: T3_ABSENT, NO_ALTERNATES, empty git remote.
- Guard: BUNDLE_GUARD_OK (frontend package.json bundle).

RESOLVER FIXES: COMPLETE.
- Embedded in /home/harmos/harmos-setup/agent/snapshot_builder.sh,
  function package_closure() (~line 415), source-aware via source=head_py.
- Absent-__init__ rule + multi-root/SDK resolver are live.
- There is NO separate closure_core.py in permanent tooling. The copy
  under .claude/jobs/ was scratch only. Do NOT look for closure_core.py.
- False positives (harmos.client, non-package dirs) are gone.

LEDGER: file HARMOS_MASTER_LEDGER_v1.6.md; content Version 1.7 (header
line 3; filename kept per D148 §2). F46, D152, D153, D154, D155 recorded
(commit 82c1084), appended AFTER the "END OF LEDGER v1.7" marker. Header
"Revised" date still reads 2026-11-13. Highest D-number: D155.
HANDOFF: 2026-11-14 entry present. DOCS: committed (82c1084).
RAG: 13 markdown files + corrected final pitch deck uploaded and indexed.

---------------------------------------------------------------------
THE ONE OPEN CLOSURE ITEM — C21 FORMAL LIFT
---------------------------------------------------------------------
C21 is NOT yet formally lifted. The ledger's last explicit C21 statement
is "C21 remains shut." F46 records measured surface ONLY (its point 7
says so). Lift conditions are NOT yet evidenced in the ledger. D146 §4
and D148 §4 require the guard to REJECT a T3 path with a non-zero exit;
F46 records only BUNDLE_GUARD_OK on a clean bundle. Also unrecorded: the
post-resolver-fix battery result (last recorded 32/32 predates the
Nov 14 01:51 edits to bundle_guard.py and snapshot_builder.sh), rebuild
V1-V7 / closure 0 forbidden / one SANITIZED_BUILDER_OK, and the D148
full script review. C21 lift is a FOUNDER decision. Do NOT auto-lift.

2026-11-15: founder chose Option 1. C21 NOT lifted. Founder ran under C22:
battery 34 passed / 0 failed; negative guard on real builder rejected T3
merkle.py with rc=1, no BUNDLE_GUARD_OK. Recorded as F47.
STILL OPEN: D148 full script review; rebuild output (V1-V7 PASS, closure
0 forbidden, exactly one SANITIZED_BUILDER_OK). Do NOT draft D156 until
both are in hand and the founder approves the lift.
2026-11-15 FINAL: C21 GATE SATISFIED, recorded as D156 in the ledger.
Script review signed (R14 added in §8, initialled W.A.). Fix-before-lift
items met: R2 by the whole-builder gitleaks scan (no leaks, rc=0), R5/R6
by the canary (both probes denied). The lift covers only the four script
hashes in D156 §3, and §7 lists the re-shut triggers. All fix-after items
(R1, R3, R4, R7-R10, R14) are script changes. Each one suspends the lift
until it is re-reviewed. Rebuild audit report recorded verbatim as F48:
~/.local/state/harmos/snapshot-audit/20261113T205150Z-1183965/report.txt
(source 2f9f7c6, baseline 01bec90, PASS V1-V7, closure 58 files 0
forbidden, one SANITIZED_BUILDER_OK, 0 FAIL).

---------------------------------------------------------------------
TRACKED WORKSTREAM — HARMOS-PRESENTER (voice)
---------------------------------------------------------------------
D157 (2026-11-15): TTS route = Fish Audio DIRECT, not OpenRouter.
voice/tts.py stays held, uncommitted. Flags open: consent text names
neither route; custody change; drama-3 off-route, pricing expires
2026-11-30. Do NOT touch config/settings.py, voice/*, env slots or
~/.bashrc (founder order, 2026-11-15).
Do NOT modify presenter code. Seat per D152, measured 2026-11-15 against
builder HEAD 01bec90 (40 of 47 main-tracked presenter files in builder):
  harmos-presenter/voice/tts.py        LOCAL seat. Tracked in main, has
                                       uncommitted edits. Excluded by
                                       FOUNDER_PATTERNS harmos-presenter/voice/
  harmos-presenter/config/settings.py  CLOUD-eligible (in builder HEAD)
  harmos-presenter/voice/owner60.mp3   LOCAL only. Untracked, gitignored
  harmos-presenter/voice/owner.wav.mp3 (.gitignore:107), *.mp3 secret pattern
  docs/collab/VOICE_PRESENTER.md       CLOUD-eligible (in builder HEAD)
Also local seat: voice/__init__.py, asr.py, session.py, vad.py (pattern),
api/app.py (closure: imports voice.tts), eval/run_eval.py (closure:
imports api.app).
NOT in the 13 RAG uploads (RAG_UPLOAD_MANIFEST.md has no presenter or
voice entry).
Frontend v2 has NO audio wiring. AudioToggle.svelte only flips
cockpit.audioEnabled; nothing reads it. src/ has no Audio, AudioContext,
<audio> or media-file references.

---------------------------------------------------------------------
YOUR CURRENT TASK
---------------------------------------------------------------------
1. Read HARMOS_MASTER_LEDGER_v1.6.md (C21 + F46/D152) and
   docs/collab/HANDOFF.md to confirm the verified state above.
2. Independently re-verify the builder boundary (READ-ONLY):
     B=/data/Omen/AI_Projects/harmos-builder
     git -C "$B" show HEAD:harmos-backend/src/harmos/lib/merkle.py \
         >/dev/null 2>&1 && echo T3_LEAK || echo T3_ABSENT
     git -C "$B" remote
     test ! -e "$B/.git/objects/info/alternates" && echo NO_ALTERNATES
     git -C "$B" ls-files | wc -l          # expect 288
     git -C "$B" ls-files '*.py' | wc -l   # expect 58
3. Present the C21 lift evidence to the founder. Await explicit approval.
4. ONLY after approval: record the C21 formal lift entry (next D-number),
   citing F46 measurements + guard pass.
5. Then begin the first product task: Svelte 5 additive frontend polish
   (docs/collab/laptop-drafts/FRONTEND_POLISH_TASK.md). Read package.json
   and svelte.config.js first. Founder runs the test battery, not you.

Do NOT rebuild (already done). Do NOT re-implement resolver fixes
(already done). Do NOT touch T3, ZK, or SLH-DSA.

---------------------------------------------------------------------
STANDING CONSTRAINTS
---------------------------------------------------------------------
- T3 never goes to cloud. Local seat only.
- Founder reviews every diff and commits by explicit path. Never git add -A.
- Incident residue comes before new backend features.
- D83 gates the first anchor.
- No superlative without measure, comparator, date.
- No invented version numbers. No claim of a test you have not run.
- Read package.json and svelte.config.js before assuming commands.
- Wire v2: 25 rulings adopted (D153); 18 READ items blocked until read
  from v1 on disk. No guessing READ items.
- OpenRouter is build-time only, never a runtime dependency.
- Pitch deck locked: 16 modules, SHA-512, ~2^170.7, $166.8M, 8 primitives.
  ZK and SLH-DSA are "in build" only.

---------------------------------------------------------------------
WHAT TO DO NOW
---------------------------------------------------------------------
Confirm you understand the verified resume state. Re-verify the builder
boundary read-only. Present C21 lift evidence and await founder approval.
Do not rebuild, do not re-implement fixes, do not touch quarantined items.
