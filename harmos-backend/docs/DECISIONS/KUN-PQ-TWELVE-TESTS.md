# KUN-PQ — THE TWELVE TESTS (D137 §5d)

**Status:** SIGNED — 2026-12-01, Wali Ahmad
**Authority:** D137 §5d, D120 §5, PQ-VERIFICATION.md §5
**Blocks:** KUN-PQ implementation claim
**Last updated:** 2026-11-29

---

## Why this document exists

D137 §5d states verbatim:

> "The twelve-test gate is referenced (D120 §5) and NEVER ENUMERATED in
> this register. The founder's brief lists TEN. Owed: the full twelve,
> enumerated, before any KUN implementation claim."

This document enumerates all twelve. Ten from the founder's brief
(PQ-VERIFICATION.md §5), two from KUN-PQ v2 §3 additions.

---

## The ten from the founder's brief

| # | Test | Expect | What it proves |
|---|---|---|---|
| 1 | Golden vector, N=4, residual 10^-12 | accept | The circuit accepts a known-good witness |
| 2 | Perturb one ψ cell by 1 ulp | reject | The circuit is sensitive to single-cell changes |
| 3 | Set ⟨φ\|ψ⟩ = 1+ε | reject | Biorthogonality is enforced |
| 4 | Pure state (ρ=\|ψ⟩⟨ψ\|) | terms 5, 6 constant — assert they still evaluate | Purity and entropy terms work on pure states |
| 5 | Ω = 1 | ln Ω = 0 | The universe term handles the trivial case |
| 6 | Negative λ_i | reject | Density matrix eigenvalues are non-negative |
| 7 | λ_i not summing to 1 | reject | Density matrix trace is 1 |
| 8 | Non-Hermitian ρ | reject | Density matrix is Hermitian |
| 9 | τ too small | reject | The threshold is meaningful (not trivially passable) |
| 10 | All 16 parameters varied ±10% | no panic, only residual change | The circuit is stable under parameter perturbation |

---

## The two KUN-PQ v2 additions

| # | Test | Expect | What it proves |
|---|---|---|---|
| 11 | SHA-512 inside FRI commitment layers (64-byte digests, D150) | verify | The commitment layer uses SHA-512, not SHA-256 |
| 12 | No SRS anywhere; transparent setup; soundness inside proven Johnson regime | verify | The setup is transparent (no trusted setup), soundness is unconditional in QROM |

---

## What each test catches

| # | Failure mode caught |
|---|---|
| 1 | Circuit rejects valid witness (false negative) |
| 2 | Circuit accepts perturbed witness (false positive) |
| 3 | Biorthogonality not enforced (⟨φ\|ψ⟩ ≠ 1 accepted) |
| 4 | Purity/entropy terms crash on pure states |
| 5 | Universe term crashes on Ω=1 (ln 1 = 0 edge case) |
| 6 | Negative eigenvalues accepted (invalid density matrix) |
| 7 | Non-normalised density matrix accepted (trace ≠ 1) |
| 8 | Non-Hermitian matrix accepted (invalid density matrix) |
| 9 | Threshold trivially passable (τ too small) |
| 10 | Circuit panics on parameter perturbation (numerical instability) |
| 11 | SHA-256 used instead of SHA-512 (downgrade) |
| 12 | Trusted setup introduced (SRS) or soundness in conjectured regime |

---

## Test 1 detail — why N=4 in the golden vector

Test 1 uses **N=4** as a test case, not the production N.

- **Production N=7** (D100-3 recommendation): ~1,000 rows, structural
- **Test N=4**: ~200 rows, faster, easier to verify by hand

Both are valid. The golden vector uses N=4 because it's small enough
to verify manually. Production uses N=7 for soundness.

---

## Test 10 detail — the 16 parameters

The 16 parameters are the D100 residual (founder-gated). Varying each
±10% must:
- Not panic (numerical stability)
- Only change the residual (not the circuit structure)

If a parameter change causes a panic or structural change, that
parameter is load-bearing in a way the design didn't intend.

---

## Test 11 detail — SHA-512 in FRI commitment layers

D150 rules SHA-512 (64-byte) inside the KUN-PQ FRI commitment layers,
superseding the SHA-384 (48-byte) draft wording.

- PQ collision bound ~2^170.7 (BHT 2^(n/3), n=512)
- Soundness designed inside the proven Johnson regime, not the conjectured one
- No SRS; transparent setup

Test 11 verifies the commitment layers actually use SHA-512, not SHA-256
or SHA-384.

---

## Test 12 detail — no SRS, transparent setup

KUN-PQ replaces KZG (which needs a trusted setup / SRS) with FRI-class
commitments (transparent setup, no SRS).

Test 12 verifies:
- No SRS anywhere in the circuit
- Setup is transparent (anyone can verify without trusted parameters)
- Soundness is unconditional in the quantum random oracle model (QROM)

This is the property that makes KUN-PQ "the only rung with unconditional
soundness" (PQ-VERIFICATION.md §3).

---

## What happens after these 12 pass

1. KUN-PQ rung 7 of PQ-100 is achieved.
2. The E-series (E1, E3, E5, E7, E12, E13, E14) run against the constraints.
3. The 7/7 claim of D120 §4 activates: "The only receipt system whose
   full loop is post-quantum."
4. Until then, the published surface is the ladder table itself: 0 of 7.

---

## Sign-off

**Founder:** Wali Ahmad  **Date:** 2026-12-01

- [x] Ten from founder's brief confirmed (PQ-VERIFICATION.md §5)
- [x] Two KUN-PQ v2 additions confirmed (SHA-512, no SRS)
- [x] Test 1 uses **N=7** as the gate; N=4 kept as the smallest sub-case
- [x] Test 10 varies 16 parameters ±10%
- [x] Test 11 verifies SHA-512 in FRI layers
- [x] Test 12 verifies no SRS + transparent setup

**Notes:**

The twelve are the bar until we succeed. They bind KUN-PQ and are not
negotiable. A failing test is published as failing; that is the programme
working, not the programme failing.

**The residual doctrine, recorded:**

Test 1 says "residual 10^-12". That is the honest floor, not the goal. The
founder's ruling: *"we will go with our maximum towards 0 by any means or
near to it."* The circuit drives toward zero. τ = 10^-12 is where the
arithmetic stops being able to tell the difference, not where the work stops.

**The N doctrine, recorded:**

Test 1 uses N=7, the production floor. N=4 is kept as the smallest sub-case
so the circuit can be checked by hand before it is checked at scale. N=8, 9,
10+ follow, each gated by these twelve tests. The ladder is climbed one rung
at a time.

**What this unblocks:**

D137 §5d said: *"The twelve-test gate is referenced and NEVER ENUMERATED."*
They are enumerated and signed. KUN-PQ rung 7 has its acceptance gate.
