# HANDOFF — the baton

Updated by whoever finishes a stage. A session that ends without updating this
file leaves the next session guessing.

---

## NOW · 2026-11-08
position: Stage 4 hardening · HEAD 04421be · suite 1655 passed (bare shell)
P0 rows open: 5 (merkle.py, circuit, verify.py, security.py, MMR decision)
ledger: HARMOS_MASTER_LEDGER_v1.6.md · 2094 lines · D1–D117 · C1–C17
contract: 6385dc233d6ab75a9c20343f5da2515a256f4aa9f74e1871639d6e52084779cf


The digest above MUST equal `sha256sum docs/collab/CONTRACT.md`. A mismatch is a
boundary change without a CR.

## CLOSED THIS SESSION

| Item | Evidence |
|---|---|
| D69 — suite runs from a bare shell | 1655 collected, 1655 passed, 0 errors; commit `cb2023a` |
| Ledger tracked in git | commit `04421be` |
| `docs/collab/` boundary created | CONTRACT.md 217 lines, 6 files |

## NEXT SINGLE ACTION

`P0-01 lib/merkle.py` — 33 of the project's 56 swallowing handlers sit in the
signing module. C16 bars every new feature file until it closes.

## BLOCKED ON

- **D79** — recompile `check_mode: SAFE` or record UNSAFE as accepted scope.
  This changes the vk digest, so everything downstream pins to the answer.
- **D80** — keep the proof, or recompute-and-attest.
- **D95** — MMR or RFC 6962. Free today, impossible after the first anchored root.

## WHAT THE NEXT SESSION MUST NOT DO

- `git add -A` — six files carry other workers' edits
- claim "zero-knowledge" for the conservation proof (F22)
- claim "most advanced" or any superlative (C14, D109)
- create a new screen before `THEME_CONTRACT.md` exists (§29)
- create a new feature file while a P0 row is open (C16)