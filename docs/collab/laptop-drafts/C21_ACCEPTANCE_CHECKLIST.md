# C21_ACCEPTANCE_CHECKLIST.md — execute in order once SSH is restored

Status: prepared 2026-11-13 from laptop. Nothing here has been run.
Rule: every step must produce its stated expected result before the next step runs.

## Measured state at time of writing

| Item | Value |
|---|---|
| Repo HEAD | 2f9f7c6 — 10 corpus docs committed, banners verified at HEAD |
| Ledger commit | 1ce0b28 — D151 |
| Ledger entries | D148, D149, D150, D151 each present once |
| Guard scratch battery | 32 of 32 PASS |
| Real builder | exists, NOT closure-clean under current rules |
| Gate 0 read-only | 118 of 168 tracked Python excluded, 280 tracked files remain |
| Known false positives | migrations absent-__init__ (10 files), SDK package root (harmos.client) |
| Counts above | PROVISIONAL — will change after the two resolver fixes |
| WebUI | knowledge 60b0ebb9 live, strict template, top_k 8, retrieval verified |

Area breakdown, package-aware, before resolver fixes:
frontend 144/144, docs 47/47, config 24/24, backend API 3/26, services 0/30, models/schemas 0/26, backend other 5/19, tests 6/25, other 51/57.

## Step 1 — confirm access

    ssh harmos@10.77.0.1
    tmux attach -t harmos
    sudo ufw status numbered
    sudo wg show

Expected: SSH login works, tmux session attaches, the two wg0 allow rules sit ABOVE the 22 deny rule.
If SSH still times out, stop. The firewall fix did not apply.

## Step 2 — confirm repo state

    cd "/data/Omen/AI_Projects/Harmos AI"
    git log --oneline -3
    git status --short
    ls -d /data/Omen/AI_Projects/harmos-builder*

Expected: HEAD 2f9f7c6. Other workers have uncommitted edits — do NOT touch them. Never git add -A.

## Step 3 — founder battery

    bash /home/harmos/harmos-setup/agent/test_bundle_guard.sh

Expected: 32 passed, 0 failed (or higher if Claude added cases).
Any failure: stop, paste output, do not rebuild.

## Step 4 — send Claude the resolver decisions

    Decisions:
    1. Absent __init__ rule: only require an ancestor __init__.py if it exists in source HEAD. Non-package directories such as migrations/versions are exempt from the package rule. Keep import-edge exclusions fully strict.
    2. SDK resolver: add harmos-sdk-python as a package root. Search all tracked Python package roots in builder HEAD, not only harmos-backend/src. Fix the harmos.client false positive.
    3. Boundary: do NOT narrow T3 to make more backend cloud-buildable. Accept the smaller cloud surface. Backend API/services/models stay local.

    Implement both resolver fixes in scratch, rerun the full battery, paste PASS/FAIL per case. Then run read-only Gate 0 on the real builder and report corrected excluded count and area breakdown. Do not rebuild yet.

Expected: scratch battery all PASS, corrected Gate 0 counts reported.

## Step 5 — preserve evidence and rebuild

    mv /data/Omen/AI_Projects/harmos-builder /data/Omen/AI_Projects/harmos-builder-unclosed-evidence-2

    HARMOS_SNAPSHOT_ALLOW_REAL=1 \
    HARMOS_SNAPSHOT_REPO="/data/Omen/AI_Projects/Harmos AI" \
    HARMOS_SNAPSHOT_DEST="/data/Omen/AI_Projects/harmos-builder" \
    bash /home/harmos/harmos-setup/agent/snapshot_builder.sh

Expected: PASS V1 through V7, closure 0 forbidden, exactly one SANITIZED_BUILDER_OK.
If closure reports any forbidden import, stop. Do not proceed.

## Step 6 — independent boundary check

    B="/data/Omen/AI_Projects/harmos-builder"
    git -C "$B" show HEAD:harmos-backend/src/harmos/lib/merkle.py >/dev/null 2>&1 && echo T3_LEAK || echo T3_ABSENT
    git -C "$B" remote
    test ! -e "$B/.git/objects/info/alternates" && echo NO_ALTERNATES
    git -C "$B" ls-files | wc -l

Expected: T3_ABSENT, empty remotes, NO_ALTERNATES, file count matching the build report.

## Step 7 — guard on the real builder

    B=/data/Omen/AI_Projects/harmos-builder
    OUT=/home/harmos/harmos-bundles/C21-acceptance
    mkdir -p "$OUT/bundle/harmos-frontend-v2"
    cp "$B/harmos-frontend-v2/package.json" "$OUT/bundle/harmos-frontend-v2/"
    python3 /home/harmos/harmos-setup/agent/bundle_guard.py \
      --bundle "$OUT/bundle" \
      --builder "$B" \
      --main-root "/data/Omen/AI_Projects/Harmos AI" \
      --max-tokens 80000

Expected: BUNDLE_GUARD_OK.

## Step 8 — C21 lift criteria

C21 is lifted only when ALL of the following hold:
- V1 through V7 PASS on the real builder
- closure reports 0 forbidden
- exactly one SANITIZED_BUILDER_OK
- founder battery all PASS
- guard returns BUNDLE_GUARD_OK on a real bundle
- independent check returns T3_ABSENT and NO_ALTERNATES

Record the lift in the ledger with the measured counts. No claim of lift without all six.

## Step 9 — record the finding

After the corrected counts are measured, record:
- F46: backend is T3-coupled. Direct importers, transitive exclusions, and remaining surface, all measured.
- D152: cloud builder surface is the transitive non-T3 closure. Seat routing is by builder membership: file present in builder means cloud eligible, absent means local seat.

Do not write these with the provisional counts. Use the post-fix numbers.

## Step 10 — move local drafts into the repo

Drafts live at C:\Users\ahmad\Documents\Harmos-Drafts on the laptop.
Transfer by explicit path, review, then commit by explicit path. Never git add -A.

Server destinations:
- WIRE_FORMAT_V2_DRAFT.md -> harmos-backend/docs/WIRE_FORMAT_V2_DRAFT.md (do NOT overwrite WIRE_FORMAT.md)
- REMOTE_ACCESS_FIX.md -> docs/collab/REMOTE_ACCESS_FIX.md
- C21_ACCEPTANCE_CHECKLIST.md -> docs/collab/C21_ACCEPTANCE_CHECKLIST.md

## Step 11 — close Section 9 READ items

    cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend/docs"
    sed -n '1,140p' WIRE_FORMAT.md
    grep -nE "canonical|serial|CBOR|TLV|field order|u32|u64|bytes32|bytes64|endian|domain|context|deterministic|hedged" WIRE_FORMAT.md
    grep -n "CHECKPOINT_DOMAIN\|log_id\|epoch_day\|OP_RETURN\|calendar\|reorg" WIRE_FORMAT.md

Paste the output. Items 1, 7, 13, 23, 24, 33 are the critical path and block freeze hardest.

## Step 12 — first product task

Svelte 5 plus Vite 6. Additive polish only. Every duration and easing registers in motionRegistry.ts. Every colour derives from THEME_CONTRACT.md tokens. No second motion library. No framework migration. prefers-reduced-motion honoured. Output a diff and a test plan; the founder runs the battery.

## Standing constraints

- T3 never goes to cloud. Local seat only.
- Founder reviews every diff and commits by explicit path.
- Incident residue comes before new backend features: Stripe rotation, DEBUG check, pre-rotation DB backups, JWT signing-secret rotation.
- D83 gates the first anchor. No anchor until both signature families verify.
- No superlative without measure, comparator, date.
