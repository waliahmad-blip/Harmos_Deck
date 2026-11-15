> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.
> RETIRED 2026-11-13 (D125). Workflow authority: docs/collab/HANDOFF.md + ledger Appendix G/H. Retained for provenance and the stage audit. Do not execute.

# SESSION START — run all four, paste all output

Every session begins here. No AI may write code before these four outputs are on
the record.
cd "/data/Omen/AI_Projects/Harmos AI"
echo "== 1 baton =="
tail -40 docs/collab/HANDOFF.md
echo "== 2 contract digest =="
sha256sum docs/collab/CONTRACT.md
echo "== 3 recent commits =="
git log --oneline -5
echo "== 4 dirty tree =="
git status --short | head -20


## The check that matters

`CONTRACT.md` digest from probe 2 must equal the digest recorded in `HANDOFF.md`.
A mismatch means one side changed the boundary without a CR.

If they differ: STOP. Do not write code. Report the mismatch and the two digests.

## The check that catches the other failure

Probe 4 lists other workers' in-flight edits. `STATE.yaml`, `api.ts`,
`BootSequence.svelte`, `package.json`, `BLUEPRINT.v2.md`, `wire_audit.py` are
known-dirty. **No `git add -A` in this tree, ever. Commit by explicit path only.**

## Position, after the probes

State where the project is in one line, derived from the outputs — never from
memory:
position: · HEAD · suite passed · P0 rows open


If any of those three is unknown, say unknown. Do not estimate.
4 · docs/collab/BACKEND_TO_FRONTEND.md
# BACKEND → FRONTEND

Append-only. The backend AI writes here in the same session as the change.
The human carries each block to the frontend AI.

Reading rule: read the newest OPEN block first. A block marked ANSWERED in
`FRONTEND_TO_BACKEND.md` is history.

---

## TEMPLATE — copy this for each change
CR-NNNN · YYYY-MM-DD · backend → frontend
STATUS: OPEN

What changed
one paragraph, no code

Why
the defect or requirement, with its ledger reference

Exact contract delta
OLD
NEW

Files on the frontend that must change
path — what to do

The rule the frontend must not break
the specific invariant, e.g. block_height null renders "not anchored"

Verification the frontend owes back
the command to run and the pass condition

Consequence if ignored
what breaks, in user-visible terms


---

## OPEN

_none_

---

## ANSWERED

_none_
