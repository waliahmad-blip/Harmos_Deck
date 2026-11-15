> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.
> RETIRED 2026-11-13 (D125). Workflow authority: docs/collab/HANDOFF.md + ledger Appendix G/H. Retained for provenance and the stage audit. Do not execute.

# docs/collab — the two-AI boundary

Two AIs work on this project. Neither calls the other. They communicate through
these files, carried by the human, who is the only executor.

## Reading order — every session, no exceptions

1. `HANDOFF.md`                      where the baton is
2. `SESSION_START.md`                four probes, paste all output
3. `CONTRACT.md`                     the frozen interface
4. `BACKEND_TO_FRONTEND.md`          if you are the frontend AI
   `FRONTEND_TO_BACKEND.md`          if you are the backend AI
5. `COMMAND_PROTOCOL.md`             the only permitted command shapes

## Ownership

| File | Who writes | Who reads |
|---|---|---|
| `CONTRACT.md` | nobody alone — CR required | both |
| `COMMAND_PROTOCOL.md` | nobody alone | both |
| `BACKEND_TO_FRONTEND.md` | backend AI appends | frontend AI |
| `FRONTEND_TO_BACKEND.md` | frontend AI appends | backend AI |
| `HANDOFF.md` | whoever finishes a stage | both |
| `SESSION_START.md` | nobody — it is probes | both |
| `CHANGE_REQUESTS/*` | either AI | both |

## The three rules that make this work

1. **No command outside `COMMAND_PROTOCOL.md` formats A–D.** A bare command is a
   defect in the AI's output and may be rejected.
2. **A backend change to a rendered surface produces a CR block in the SAME
   session.** Not later. A frontend session with no CR is working from a stale
   contract.
3. **Every new file request carries a transfer prompt** so a different model can
   produce the same file without the conversation.

## What this directory is not

Not the wire format (`harmos-backend/docs/WIRE_FORMAT.md` governs encodings).
Not the ledger (`HARMOS_MASTER_LEDGER_v1.6.md` governs status). Not the module
list (`lib/planes.py` computes it).