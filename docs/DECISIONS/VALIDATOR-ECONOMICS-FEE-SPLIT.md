# Validator economics: the parked fee-split engine discrepancy (PARKED)

Status: PARKED. Record only, no code change.
Record written: 2026-12-25T19:31:23Z
This file is subordinate to VALIDATOR-ECONOMICS.md, which records the founder retirement
order of 2026-11-08 and states that the retired split is never re-described, even as
history. In obedience to that rule this record does NOT restate the percentages. Where
this file and VALIDATOR-ECONOMICS.md differ, VALIDATOR-ECONOMICS.md governs.

## The two decisions this record sits between

1. RETIREMENT, founder order 2026-11-08. Recorded in VALIDATOR-ECONOMICS.md: the old
   revenue split was retired and the earning design was rebuilt.
2. PARK, founder ruling 2026-12-25. Quoted, with the em dash normalized to a hyphen per
   the no-em-dash rule:
     "fee_engine.py 70-20-10 - PARK. Write a short record in docs/DECISIONS saying the
      split is retired from the frontend copy, still implemented in
      services/fee_engine.py, and pending a business ruling. No code change."
   The split label appears here only inside this quoted ruling.

## What is true right now

- Frontend copy: GONE. A read-only grep of harmos-frontend-v2/src for the split label
  returned 0 hits at record time.
- Engine: STILL IMPLEMENTS IT. harmos-backend/src/harmos/services/fee_engine.py carries
  the retired split in its module docstring at line 3, its result docstring at line 89,
  and the three field comments at lines 91 to 93. The percentages are not repeated here;
  read the file.
- So the engine contradicts the 2026-11-08 retirement order and no longer matches any
  user-facing copy. The contradiction is recorded, not resolved.

## Why parked and not fixed

- No effect on soundness, on the ledger, or on the published figure.
- Claim work (H1, H2a, H2b, H3) is the long pole.
- The whitepaper is FROZEN: submitted to the Cryptology ePrint Archive as report
  2026/114722, and a revision moves it to the end of the review queue.
- A payment split is a business decision. It needs a ruling naming the split and the
  destinations.

## What would unpark it

A business ruling. On that ruling the change lands as its own commit with its own tests,
and this record is amended, not deleted.

## What this record does NOT do

- No code changed. fee_engine.py is untouched.
- No test changed.
- VALIDATOR-ECONOMICS.md is not edited.
