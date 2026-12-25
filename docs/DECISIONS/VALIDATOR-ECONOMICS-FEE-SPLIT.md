# Validator economics: the retired 70-20-10 fee split (PARKED)

Status: PARKED. No code change.
Record written: 2026-12-25T19:29:44Z
Ruling given by the founder: 2026-12-25
Ruling, quoted (em dash normalized to hyphen per the no-em-dash rule):
  "fee_engine.py 70-20-10 - PARK. Write a short record in docs/DECISIONS saying the
   split is retired from the frontend copy, still implemented in
   services/fee_engine.py, and pending a business ruling. No code change."

## What is true right now

- The 70 / 20 / 10 split (Provider 70, Treasury 20, Staking 10) is RETIRED from the
  frontend copy. It is no longer presented to users.
- The split is STILL IMPLEMENTED in the engine file named below.
- So the engine and the product copy disagree. The disagreement is deliberate and is
  recorded here rather than silently resolved.

## Evidence read at record time (printed by the landing, never typed by hand)

FILE: harmos-backend/src/harmos/services/fee_engine.py

3:70-20-10 Revenue Split Model: Provider Pool (70%), Treasury (20%), Staking Reserve (10%).
89:    """Formal 70-20-10 sovereign split result."""
91:    provider_pool_usd: float    # 70%
92:    treasury_usd: float         # 20%
93:    staking_reserve_usd: float  # 10%
155:            PaymentAsset.HARMOS: AssetPriceQuote(PaymentAsset.HARMOS, 10.0),
192:        cpu_credits = (cpu_time_ms / 1000.0) * 0.1
193:        gpu_credits = (gpu_vram_mb_ms / (1024.0 * 1000.0)) * 1.0

## Why this is parked and not fixed

- It has no effect on soundness, on the ledger, or on the published figure.
- The claim (H1, H2a, H2b, H3) is the long pole.
- The whitepaper is FROZEN: it is submitted to the Cryptology ePrint Archive as report
  2026/114722, and a revision moves it to the end of the review queue.
- Changing a payment split is a business decision, not an engineering one. It needs a
  ruling that names the percentages and the destinations.

## What would unpark it

A business ruling stating the intended split. On that ruling the change lands as its
own commit with its own tests, and this record is amended, not deleted.

## What this record does NOT do

- No code is changed. The engine file above is untouched by this commit.
- No test is changed.
- VALIDATOR-ECONOMICS.md is not edited. If that file still presents 70-20-10 as the live
  split, this record supersedes it for the split question only.
