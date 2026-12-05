# Advisor Prompt #2 — How to Build a Proof the World Accepts

**Status:** prompt for an external cryptography advisor. Paste the
"THE PROMPT" section into the advisor's chat.

## What the first review established

You reviewed KUN-PQ and found three issues:

1. **K5-F1** — the modulus was documented wrong (2^31 - 2^1 + 1 instead
   of 2^31 - 2^24 + 1). The code is correct; the prompt was wrong.
2. **K5-F2** — the SOS-to-convergence implication is not established. A
   finite field has no order; a sum of squares in KoalaBear does not
   prove nonnegativity or decrease over the reals.
3. **K5-F3** — the end-to-end soundness ledger does not exist.
4. **K5-F4** — one uniform quartic challenge = log2(p^4) = 123.95 bits,
   which is less than the 124.83-bit claim. If the ledger charges 1/p^4
   for a decisive test, that term alone exceeds the budget.

## THE PROMPT (paste this)

> You previously reviewed KUN-PQ and found four issues (K5-F1 through
> K5-F4). The modulus is now verified correct across four
> implementations. The remaining three are open.
>
> **The arithmetic you flagged:** KoalaBear p = 2,130,706,433.
> log2(p) = 30.99 bits. log2(p^4) = 123.95 bits. The claim is 124.83
> bits. One uniform quartic challenge gives 123.95 bits — less than the
> claim. A degree-8 extension gives 247.91 bits; two independent
> quartic challenges give 247.90 bits.
>
> **Question 1 — the honest number today.** Given the current
> construction (9-term operator, 6-section R1CS, FRI over KoalaBear,
> SOS certificate, ZK blinding, 17-bit grinding), what is the honest
> soundness number? Not the documented 124.83 — the number a
> cryptographer would defend. If it is 123.95, say so. If it is lower,
> say that.
>
> **Question 2 — the minimal fix.** What is the smallest change that
> makes the number defensible at 128 bits? Options I see:
> - Degree-8 extension for challenges (247.91 bits of challenge space)
> - Two independent quartic challenges (247.90 bits)
> - A tighter protocol-specific argument (no field change)
> Which is correct, and why? What does each cost in proof size and
> prover time?
>
> **Question 3 — the full structure of a world-acceptable proof.**
> Give me the complete structure, in order:
> 1. The precise statement (what does an accepting witness imply?)
> 2. The soundness ledger (every term, every challenge field, every
>    degree, every domain size, every FRI parameter)
> 3. The formal spec (what goes in Lean, what goes in EasyCrypt)
> 4. The audit scope (what an external auditor must check)
> 5. The reproduction instructions (how a third party verifies the
>    claim without trusting us)
>
> **Question 4 — the convergence theorem.** You said the highest-value
> improvement is "a precise convergence theorem, not a newer polynomial
> commitment." What does that theorem look like? State it. If the
> current SOS certificate does not imply convergence, what certificate
> would? Give the mathematical statement, not the implementation.
>
> **Question 5 — the honest boundary.** If we cannot reach 128 bits
> without a redesign, what is the honest claim? "124.83 bits" is
> currently at risk. Is "123.95 bits" defensible? Is "120 bits" the
> honest number? What does the deck say?
>
> Answer in order. Be blunt. Do not assume the construction is sound
> because it is documented. If the answer is "redesign the circuit,"
> say that.

## What to do with the answer

1. Record it in `docs/DECISIONS/KUN-ADVISOR-REVIEW-2.md`.
2. Any "minimal fix" becomes a K5 task.
3. Any "redesign" becomes a K6 candidate.
4. The honest number goes into STACK-STRENGTH and the deck.
