> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.
> RETIRED 2026-11-13 (D125). Workflow authority: docs/collab/HANDOFF.md + ledger Appendix G/H. Retained for provenance and the stage audit. Do not execute.

# COMMAND PROTOCOL

Four formats. A command outside them is a defect in the AI's output.

The human is the only pair of hands. The AI never assumes a command ran. Nothing
is DONE without pasted proof.

---

## FORMAT A — run a command

Every bash block is PASTE-ONLY: no labels outside the fence, no diff markers.
The path is a `cd` line INSIDE the block.
cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend"


RULES
- Reads may batch freely.
- State-changing commands: ONE per message when order matters (R10).
- Every block states what the expected output is.
- If the output differs, STOP and report. Do not continue.

WHY THIS FORMAT: three times in this project a label (`PATH:`, `RUN:`,
`-Version:`) was placed where bash could reach it and bash tried to execute it.
A diff block is not executable. Never send one.

---

## FORMAT B — open a file
cd "/data/Omen/AI_Projects/Harmos AI"
code -g "path/to/file:LINE"


`code -g` with a line number, so the cursor lands at the anchor.

---

## FORMAT C — replace exact lines

Four parts, in this order. Never a diff.

PART 1 — PATH, alone on a line.
PART 2 — LOCATE: executable bash that prints the line numbers. State the numbers
         you expect. If they differ, STOP.
PART 3 — FIND: verbatim current lines, then REPLACE: verbatim new lines.
PART 4 — VERIFY: re-print the region, confirm the anchor matched exactly once,
         and confirm the line-count delta matches the arithmetic.

ANCHOR RULE: every FIND must match EXACTLY ONCE. The tool refuses on any other
count. This is D24's exactly-once rule, applied to documentation.

T3 CLASS (D30 item 4): any file reachable from signing, verification or
canonicalisation is a HAND edit. No batch script, ever.

---

## FORMAT D — permission request for a new file

Nothing is created until the human replies `approved`.
ID: NEW-00NN
PATH: absolute path
LINES: approximate
NEW FILE — nothing created until you reply "approved"

PURPOSE
one paragraph

WHY THIS FILE AND NOT CODE
what it unblocks, and what happens if it is refused

CONSTRAINT
what it must never do (read .env, log a seed, touch a P0 file)

IF REFUSED
the consequence, stated plainly


---

## THE TRANSFER PROMPT — required for every new code file

Whichever model writes a new file, it also emits a **transfer prompt**: the full
specification, written so a DIFFERENT model can produce the same file from the
prompt alone.

Shape:
TRANSFER PROMPT —
PURPOSE one sentence
CONTRACT public signatures, inputs, outputs, failure modes
CONSTRAINTS forbidden tokens, no defaults, fail-closed, T3 status
ACCEPTANCE wc -l, py_compile, ruff, token scan, targeted pytest
DEPENDENCIES package, reason, size
DO NOT what the implementer must not invent


WHY: the model that wrote the contract is not always the model that should write
the code, and a 500+ line file may exceed one model's reliable output. This is
D36's file-creation packet, extended so the packet is portable between models.

---

## RELAY — backend to frontend

When the backend changes anything the frontend renders, the backend appends one
block to `BACKEND_TO_FRONTEND.md` in the SAME session:
CR-NNNN · YYYY-MM-DD · backend → frontend
STATUS: OPEN

What changed
Why
Exact contract delta (old → new)
Files on the frontend that must change
The rule the frontend must not break
Verification the frontend owes back
Consequence if ignored

The human pastes that block to the frontend AI. The frontend replies with
commands, and appends its answer to `FRONTEND_TO_BACKEND.md` with the CR id.

---

## WHAT A COMPLETION LOOKS LIKE (C17)

Five things, all required:
1. gate evidence, with output on disk;
2. ledger status REPLACED, not appended;
3. CR block appended if a rendered surface changed;
4. PGR row (§31) updated from old grade to new, defects named as closed;
5. the line-count arithmetic stated and checked.