# CLAUDE_RESUME_PROMPT.md — paste this into Claude when you reattach

Paste the entire content of this file into Claude as your first message.

=====================================================================
RESUME STATE — HARMOS project, 2026-11-13

=====================================================================
PROJECT OVERVIEW
=====================================================================
HARMOS.AI: Post-quantum trust infrastructure for autonomous agents and
global trade. Seed round in progress. Founder: Wali Ahmad. Co-founder:
Noorish Sabah.

=====================================================================
CURRENT STATUS
=====================================================================

SANITIZED BUILDER:
- Source HEAD: 2f9f7c6 (10 corpus docs committed, banners at HEAD verified)
- Ledger commit: 1ce0b28 (D151)
- Guard scratch battery: 32 of 32 PASS
- Real builder: exists, NOT closure-clean under current rules
- Gate 0 read-only: 118 of 168 tracked Python excluded, 280 tracked files
  remain
- Known false positives identified (see below)

CLOSURE CORE (in harmos-setup/agent/closure/):
- 12 of 12 core tests passing
- Includes: transitive chain, package __init__ exclusion, ambiguous
  symbol fail-closed, plain symbol allowed, absent required __init__,
  local harmos.* missing import, third-party fastapi.security allowed,
  hyphenated directory exempt

SNAPSHOT INTEGRATION (done, scratch only):
- Closure runs on allowed set BEFORE anything is written
- closure-exclusions.txt stays in the audit directory
- V6: every closure-excluded path checked unresolvable at builder HEAD
- V7: deny rules cover all closure-excluded paths for Read/Edit/Write

GUARD INTEGRATION (in progress):
- Gate 0: verify builder HEAD is closure-clean
- Resolve imports/package chains against BUILDER HEAD only
- No external --closure-exclusions argument
- Drift cases: all 8 passing
- Real builder read-only check: 118 of 168 Python excluded

TWO RESOLVER FIXES IDENTIFIED

absent __init__ rule::
1. Absent __init__ rule: require an ancestor __init__.py only if it
   EXISTS in source HEAD. Non-package directories (migrations/versions,
   script dirs) are exempt from the package rule.
2. SDK resolver: add harmos-sdk-python as a package root. Search ALL
   tracked Python package roots in builder HEAD, not only
   harmos-backend/src. Fix the harmos.client false positive.

BOUNDARY DECISION:
Do NOT narrow T3 to make more backend cloud-buildable. Accept the smaller
cloud surface. Backend API/services/models stay local. Frontend/docs/config
plus the true non-T3 remainder go to cloud.

MEASURED CLOUD SURFACE (package-aware, before resolver fixes):
  frontend         144/144   all to cloud
  docs              47/47    all to cloud
  config            24/24    all to cloud
  backend API        3/26
  backend services   0/30
  models/schemas     0/26
  backend other      5/19
  tests              6/25
  other             51/57

FRONTEND FACTS:
  Svelte 5.19.0, Vite 6.1.0, NOT SvelteKit
  96 .svelte files, 11 .svelte.ts/.svelte.js runes files
  0 .jsx/.tsx/.vue files in builder HEAD
  All 144 frontend files survive closure

WIRE FORMAT:
- v1 on disk, normative for format_version=1 objects
- v2 drafted, decisions accepted, awaiting READ closure
- Genesis will use v2 format
- D83 gates the first anchor (SLH-DSA provider verification)

OPENROUTER SCOPE CLARIFICATION:
OpenRouter is used for BUILD ONLY. It is a development tool, not a
runtime dependency. The vendor independence claim governs runtime only.
This clarification is recorded.

=====================================================================
YOUR CURRENT TASK — implement both resolver fixes
=====================================================================

1. In closure_core.py, update the absent-__init__ rule: require an
   ancestor __init__.py only if it EXISTS in source HEAD. Non-package
   directories (those without __init__.py in source) are exempt from the
   package execution rule. Keep import-edge exclusions fully strict.

2. In closure_core.py, update the resolver to search ALL tracked Python
   package roots in builder HEAD, not only harmos-backend/src. Add
   harmos-sdk-python as a package root. Fix the harmos.client false
   positive.

3. Rerun the full scratch battery. It must still pass all 32 cases.

4. Rerun Gate 0 read-only on the current real builder at
   /data/Omen/AI_Projects/harmos-builder using only git ls-tree and
   git cat-file. Report:
     - corrected excluded count
     - corrected remaining count
     - area breakdown with corrected numbers
     - whether the two false positives are gone

5. Do NOT rebuild yet. Do NOT modify the real repo or the real builder.
   Scratch only.

6. After you report the corrected counts, wait for founder approval
   before any rebuild.

=====================================================================
SEQUENCE AFTER THIS TASK (founder will direct)
=====================================================================

Step A: Founder reviews corrected counts.
Step B: Preserve evidence and rebuild:
         mv /data/Omen/AI_Projects/harmos-builder \
            /data/Omen/AI_Projects/harmos-builder-unclosed-evidence-2
         HARMOS_SNAPSHOT_ALLOW_REAL=1 \
         HARMOS_SNAPSHOT_REPO="/data/Omen/AI_Projects/Harmos AI" \
         HARMOS_SNAPSHOT_DEST="/data/Omen/AI_Projects/harmos-builder" \
         bash /home/harmos/harmos-setup/agent/snapshot_builder.sh

Step C: Expect PASS V1 through V7, closure 0 forbidden, exactly one
         SANITIZED_BUILDER_OK.

Step D: Independent boundary check:
         B=/data/Omen/AI_Projects/harmos-builder
         git -C "$B" show HEAD:harmos-backend/src/harmos/lib/merkle.py \
             >/dev/null 2>&1 && echo T3_LEAK || echo T3_ABSENT
         git -C "$B" remote
         test ! -e "$B/.git/objects/info/alternates" && echo NO_ALTERNATES
         git -C "$B" ls-files | wc -l

Step E: Guard on the real builder:
         B=/data/Omen/AI_Projects/harmos-builder
         OUT=/home/harmos/harmos-bundles/C21-acceptance
         mkdir -p "$OUT/bundle/harmos-frontend-v2"
         cp "$B/harmos-frontend-v2/package.json" \
            "$OUT/bundle/harmos-frontend-v2/"
         python3 /home/harmos/harmos-setup/agent/bundle_guard.py \
           --bundle "$OUT/bundle" \
           --builder "$B" \
           --main-root "/data/Omen/AI_Projects/Harmos AI" \
           --max-tokens 80000
         Expect: BUNDLE_GUARD_OK

Step F: C21 lifts. Record F46 and D152 with the corrected measured counts.

Step G: First product task: Svelte 5 additive frontend polish.

=====================================================================
STANDING CONSTRAINTS
=====================================================================

- T3 never goes to cloud. Local seat only.
- Founder reviews every diff and commits by explicit path.
- Never git add -A.
- Incident residue comes before new backend features.
- D83 gates the first anchor.
- No superlative without measure, comparator, date.
- No invented version numbers for dependencies.
- No claim of test passing that you have not run.
- Read package.json and svelte.config.js first before assuming commands.
- All wire format rulings are in LEDGER_ENTRIES_DRAFT.md on the founder's
  laptop; they will be committed to the ledger once you confirm the
  resolver fixes are in.

=====================================================================
WHAT TO DO NOW
=====================================================================

Confirm you understand the resume state, implement the two resolver fixes
in scratch, rerun the battery, rerun Gate 0 read-only on the real builder,
and report the corrected counts. Wait for approval before any rebuild.
