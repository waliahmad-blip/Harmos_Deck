# K1 — NOVA-STYLE VERIFIER FOLDING: DESIGN APPENDIX

**Status:** DESIGN — the gate before the 4–6 week build. No code lands until this is reviewed and signed.
**Authority:** §90.4 (honest boundary), founder ruling B (2026-12-03, A7 inner hash), floor §5 discipline.
**Predecessor:** B3 (recursive proof compression) closed at §90 — batched f=4, 7.74× compression, floor 124.83 bits preserved at every stage.

---

## 1. The problem

B3's accumulator aggregates and orders certificates:

    link_i = H(DOMAIN ‖ link_{i−1} ‖ stmt_i)
    tip    = H(link_N)

Verification cost is **O(links)** — every link must be recomputed to check the tip. At N=8 that is 8 hash chains; at N=1000 it is 1000.

K1's target: **O(1) verification**. A verifier checks one folded proof, not N links.

## 2. What Nova-style folding does

Nova (Kothapalli–Setty–Tzialla, 2021) folds two R1CS instances into one: given instances (A, B) with the same structure, produce a folded instance whose witness is a random linear combination. Repeat N times, verify once.

The key property: the folded instance is **smaller than the sum of its parts** — the verifier's work is constant in N.

## 3. What folds and what does not

**Folds:**
- The per-link statement hash check (`link_i = H(...)`)
- The per-link FRI verification (each link's proof)
- The chain-order commitment (`tip = H(link_N)`)

**Does NOT fold:**
- The outer FRI proof itself (the folded instance still needs one FRI proof)
- The witness (the prover still holds all N witnesses)
- The soundness floor (folding preserves it, does not raise it)

## 4. The honest boundary (from §90.4)

Recursion proves verifier compliance; it adds no strength beyond the outer FRI. Folding reduces verifier **work**, not verifier **trust**. A folded proof is exactly as sound as the outer FRI — no more, no less.

The accumulator aggregates and orders; it does NOT fold verifier work. Nova-style folding is the post-launch payoff — this document is the design for that payoff, not a claim it has landed.

## 5. Floor §5 discipline — the soundness statement

Before any code: state the floor. The folded proof must preserve **124.83 bits**.

**Claim:** folding N instances of a 124.83-bit-sound R1CS preserves 124.83 bits.

**Argument:** the folded instance is a random linear combination of the originals. A cheating prover must break at least one original instance's soundness — the combination is only as hard as the hardest component. The random challenge (Fiat–Shamir) binds the combination; a prover cannot choose the challenge after seeing the witnesses.

**Falsifier:** if the folded instance verifies at < 124.83 bits on a known-bad witness, the claim is false.

## 6. A7 — Blake3 vs Poseidon2 measurement protocol

Founder ruling B (2026-12-03): Blake3 for the inner circuit, work deferred to K1's design phase; Poseidon2 to be measured against Blake3.

**Superseded 2026-12-05 (founder ruling C):** Poseidon2 is the in-circuit inner hash; Blake3 remains the native transcript/commitment layer. See docs/DECISIONS/A7-INNER-HASH-RULING.md.

**What gets measured:**

| Axis | Unit | Corpus |
|---|---|---|
| Prover time | seconds per folded proof, N=8 | `dev/kun/b3_baseline.json` |
| Verifier time | milliseconds per folded proof | same |
| Proof size | bytes, folded vs flat | same |
| Constraint count | R1CS gates for the hash, per instance | same |
| Soundness | bits, both hashes | same |

**What decides:** the hash that wins on (prover time × proof size) at equal soundness. If Blake3 wins, ruling B stands. If Poseidon2 wins by >20% on both axes, a new founder ruling is required before the build.

**What does NOT decide:** FIPS status (neither is FIPS; both are proposed), community adoption (irrelevant to the circuit), or the outer layer (stays SHA-512, D150).

## 7. Acceptance criteria before code lands

1. This document reviewed and signed
2. The A7 measurement run, results recorded
3. The floor §5 statement proven on paper (the argument above)
4. The honest boundary accepted in writing (§90.4)
5. The build plan below approved

## 8. The build plan (4–6 weeks)

| Week | Deliverable |
|---|---|
| 1 | Folded R1CS structure — the combination function, the challenge derivation |
| 2 | Python reference — fold N instances, verify once, differential vs flat |
| 3 | Rust mirror — byte-identical folded proof |
| 4 | The A7 measurement — Blake3 vs Poseidon2 on the corpus |
| 5 | Integration — the accumulator's tip becomes a folded proof |
| 6 | The floor proof — 124.83 bits preserved, tested |

## 9. What this document does NOT claim

- That folding has landed (it has not — this is the design)
- That folding raises soundness (it does not — it preserves the floor)
- That Blake3 is chosen (it is measured, not assumed)
- That the 4–6 week estimate is certain (it is the plan, not the promise)

## 10. The one-line summary

K1 folds N verifier checks into one, preserving the 124.83-bit floor, with the inner hash decided by measurement (Blake3 vs Poseidon2) rather than by ruling alone.
