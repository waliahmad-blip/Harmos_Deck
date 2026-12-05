# KUN-PQ — External Advisor Review (2026-12-05)

**Verdict:** Do not sign off on 124.83-bit soundness from the supplied
evidence. Three K5 findings open. A stronger commitment scheme would fix
none of them.

## K5-F1 — Modulus documentation mismatch

The advisor prompt stated `p = 2^31 - 2^1 + 1` (= 2^31 - 1, Mersenne).
The correct KoalaBear prime is `p = 2^31 - 2^24 + 1 = 2,130,706,433`,
with `p - 1 = 127 * 2^24`.

**Status:** the prompt was wrong; the code is correct (verified across
Python, Rust, Go, Lean — see the audit block). But the advisor's point
stands: byte-identical implementations can agree on the same mistake.
The verification is now recorded.

**Action:** none on the code. The prompt is corrected in
`docs/ADVISOR-KUN-ADVANCEMENT.md`.

## K5-F2 — SOS-to-convergence implication not established

A finite field has no compatible order. A sum of squares in KoalaBear
does not, by itself, establish nonnegativity or decrease over the reals.
The circuit proves "these steps were executed," not "the iteration
converges."

**Action:** distinguish the two claims in the docs. If a convergence
rate is required, state it separately and prove the mathematical theorem
connecting the checked certificate to that rate. Otherwise call the
result a *verified finite trajectory*.

## K5-F3 — Missing end-to-end soundness ledger

The advisor requires three items before accepting a numeric claim:

1. **An interactive soundness ledger.** Each challenge field, degree,
   domain size, code rate, FRI schedule, query count, and applicable
   theorem. Constraint batching, openings, lookups, folds. Union bounds
   where they apply; multiplication only where the composition warrants.
2. **A separate noninteractive security claim.** What the 17-bit
   correction corrects, which transcript choices it covers, under what
   adversarial budget. A grinding cost, a per-attempt acceptance
   probability, and a Fiat-Shamir bound are different quantities.
3. **An end-to-end recursion argument.** The Lean result concerns the
   fold; the transcript-binding axiom remains an assumption. Show the
   recursive verifier binds the same statement, parameters, encodings,
   and challenges as the specified verifier, including the
   Poseidon2/Blake3 boundary.

**Action:** write the ledger. It is the single highest-value document
for K5.

## K5-F4 — The 123.95-bit challenge-space check

If a decisive identity test uses ONE uniform challenge in the quartic
KoalaBear extension, the challenge space is `log2(p^4) ≈ 123.95 bits`.
If the ledger charges even `1/p^4` for that test, that term alone
exceeds the 2^-124.83 budget. A standard degree-d bound of `d/p^4` is
worse.

**Action:** check `KUN-SOUNDNESS.md` for the challenge field and degree
of every decisive test. If any uses a single quartic challenge, the
124.83 claim needs either a higher-degree extension (degree 8 gives
~247.9 bits) or a tighter protocol-specific argument.

## The K6/K7 queue (from the advisor)

| Candidate | Recommendation |
|---|---|
| Sumcheck for convergence | **Do not replace SOS on this rationale.** Sumcheck verifies a polynomial sum; it does not make a finite-field inequality meaningful. |
| LogUp | **K6 candidate** for repeated range checks or fixed nonlinear tables. Could directly help enforce fixed-point semantics. |
| WHIR or BaseFold | **K6 benchmark, not a drop-in upgrade.** Compare the entire reduction and opening protocol at the same justified soundness, with ZK enabled. |
| GKR | **K7 only if profiling justifies it.** Give dimensions, repetition count, and fraction of total prover cost first. |

**The advisor's one-line recommendation:** "The highest-value improvement
here is a precise convergence theorem, not a newer polynomial commitment."

## The redesign sketch (if KUN-PQ were rebuilt today)

- **Statement:** a transition AIR for a fixed number of KUN iterations,
  with explicit initial and final conditions. If a convergence rate is
  required, state it separately.
- **Field:** KoalaBear for trace arithmetic; a specified, tested
  degree-eight extension for random challenges and out-of-domain
  evaluations (~247.9 bits of challenge space before degree losses).
- **Commitment:** Merkle commitments to Reed-Solomon evaluation oracles
  with a fully specified DEEP-FRI opening and proximity protocol.
- **Transcript:** domain-separated SHA3-512 for the nonrecursive
  reference (simple specification over cheap in-circuit hashing).
- **Soundness:** prove the AIR-to-polynomial implication, apply a
  low-degree theorem valid for the selected parameters, account
  separately for commitments and Fiat-Shamir. Set a 128-bit target, not
  a 128-bit claim. Publish classical and quantum claims separately.
- **Recursion:** reintroduce only after its verifier-equivalence and
  composition obligations are explicit.

**Disposition:** open K5 findings for the modulus mismatch, the
SOS-to-convergence implication, and the missing end-to-end soundness
ledger. Queue LogUp and WHIR/BaseFold as K6 experiments; keep GKR
conditional on profiling. **Do not let a smaller proof close a soundness
finding.**

## K5-F4 RESOLVED — the doc already has the answer

Reading `KUN-SOUNDNESS.md` carefully:

| Config | ε_prox | ε_FS | Sum | Status |
|---|---|---|---|---|
| 32q, 16-bit grind | 2^-128 | 2^-124 | 123.9 | baseline |
| **32q, 17-bit grind** | 2^-128 | 2^-125 | **124.8** | **the 124.83 claim** |
| **33q, 24-bit grind** | 2^-132 | 2^-132 | **131** | **the doc's recommendation** |
| 32q, degree-8 ext | 2^-128 | 2^-232 | 128 | 2x fold cost |

The doc's math is internally consistent: `q/(2^124 * 2^g)` with q <= 2^16
and g=17 gives `2^-125`, and `2^-125 + 2^-128 ~= 2^-124.83`. The
advisor's finding is that the RAW challenge space is 123.95, and the
124.83 comes from grinding — which is correct, but only if the grinding
is actually applied.

**The honest fix:** state which config is deployed. If it is 32q + 17g,
the claim is 124.83 and it is defensible. If it is 33q + 24g, the claim
is 131 and it is better. The doc recommends 131; the claim is 124.83.
The gap is that the claim should be the recommendation, not the edge.

**Action:** update STACK-STRENGTH and the deck to state the deployed
config and claim the recommendation (131 bits), not the edge (124.83).
