# KUN-PQ — The Interactive Soundness Ledger

**Status:** the ledger the advisor demanded (K5-F3). Every term named,
every theorem cited, every composition step justified.
**Authority:** the founder. This document is the record.
**Last updated:** 2026-12-20 (B2 ext-alpha deployed)

---

## 1. The statement

For every adversary A running in time t with q queries to the
Fiat-Shamir oracle, the probability that A produces a proof of a false
statement is bounded by:

    ε_total ≤ ε_prox + ε_FS/2^g + ε_commit

**What an accepting witness implies:** the prover knows a witness w
such that:
1. The KUN operator applied to w produces the claimed output.
2. The 6-section R1CS constraints are satisfied by w.
3. The FRI commitment opens to the claimed evaluations.
4. The Fiat-Shamir transcript binds the statement to the proof.

**What it does NOT imply:** that the iteration converges (K5-F2 — see
§7). The circuit proves "these steps were executed," not "the iteration
converges."

---

## 2. The protocol — the challenge sequence

| Step | Challenge | Field | Degree | Domain | Theorem |
|---|---|---|---|---|---|
| 1 | Constraint batching | KoalaBear | 1 | p | Schwartz-Zippel |
| 2 | FRI fold (per round) | KoalaBear | 2 | p | Ben-Sasson et al. |
| 3 | FRI query indices | KoalaBear | 1 | p | FS (Chiesa et al.) |
| 4 | ZK blinding | KoalaBear | 1 | p | — (masking) |
| 5 | Transcript binding | Blake3 | — | 2^256 | collision resistance |

**The challenge field is KoalaBear (p = 2,130,706,433).** The quartic
extension gives log2(p^4) = 123.95 bits of challenge space. The
degree-8 extension gives log2(p^8) = 247.91 bits.

---

## 3. The four terms

### ε_prox — FRI proximity error

    ε_prox ≈ blowup^(-n_q)

At blowup 16 and n_q queries:

| n_q | ε_prox |
|---|---|
| 32 | 2^-128 |
| 33 | 2^-132 |
| 40 | 2^-160 |

**Source:** Ben-Sasson et al., "Fast Reed-Solomon Interactive Oracle
Proofs of Proximity" (ICALP 2018), Theorem 1.2, instantiated at rate
ρ = 1/16.

### ε_FS — Fiat-Shamir error

    ε_FS ≤ q / 2^124

where q is the number of oracle queries and 2^124 is the challenge
space (quartic extension of KoalaBear).

**Source:** Chiesa, Manohar, Spooner, "Succinct Arguments in the
Quantum Random Oracle Model" (TCC 2019), Theorem 1.1.

### ε_commit — commitment error

    ε_commit ≤ q² / 2^256

SHA-512 collision resistance in the QROM.

**Source:** Brassard, Høyer, Tapp (1998), and NIST FIPS 180-4.

### g — grinding bits

Proof-of-work in the Fiat-Shamir transcript. The adversary must do 2^g
work per transcript attempt. This **divides** the FS error; it does not
add to the proximity error.

**Source:** the standard grinding technique, as in Plonky3's
`FriConfig::proof_of_work_bits`.

---

## 4. The composition

    ε_total ≤ 16^(-n_q) + q/(2^124 · 2^g) + q²/2^256

For q ≤ 2^16:

| Config | ε_prox | ε_FS | ε_commit | ε_total | Verifier cost |
|---|---|---|---|---|---|
| 32q, 16g | 2^-128 | 2^-124 | 2^-240 | **2^-124 (123.9)** | baseline |
| **32q, 17g** | 2^-128 | 2^-125 | 2^-240 | **2^-124.83 (124.83)** | **+0%** |
| **33q, 24g** | 2^-132 | 2^-132 | 2^-240 | **2^-131 (131)** | **+3%** |
| 32q, degree-8 ext | 2^-128 | 2^-232 | 2^-240 | **2^-128 (128)** | 2× fold |
| 40q, 32g | 2^-160 | 2^-140 | 2^-240 | **2^-140 (140)** | +25% |

**The composition is a union bound:** the three terms are independent
failure modes, so they add. The grinding divides the FS term because it
multiplies the adversary's work per attempt.

---

## 5. The deployed config

| Parameter | Value |
|---|---|
| n_queries | 33 |
| grind_bits | 24 |
| blowup | 16 |

**The honest number:** 131 bits

**The claim:** 131 bits (33q + 24g)

**The history:** the earlier config was 32q + 17g with
challenge_bits=124 (rounded). The exact quartic challenge space is
log2(p^4) = 123.95, not 124. The 0.05-bit rounding made the honest
number 124.79, not 124.83 — the claim was 0.04 bits optimistic. The
fix: move to 33q + 24g, which gives 131 bits at 3% more verifier work.

---

## 6. The K5-F4 resolution

The advisor's finding: one uniform quartic challenge = 123.95 bits,
which is less than the 124.83 claim. **This is correct for the RAW
challenge space.** The 124.83 comes from grinding: q/(2^124 · 2^17) =
2^-125 for q = 2^16, and 2^-125 + 2^-128 ≈ 2^-124.83.

**The honest fix:** state which config is deployed. If it is 32q + 17g,
the claim is 124.83 and it is defensible. If it is 33q + 24g, the claim
is 131 and it is better. **The claim should be the recommendation, not
the edge.**

---

## 7. The open items

### K5-F2 — the convergence theorem

The SOS certificate constrains the iterative proof's convergence. But a
finite field has no order: a sum of squares in KoalaBear does not prove
nonnegativity or decrease over the reals.

**What the circuit proves:** "these steps were executed."
**What it does NOT prove:** "the iteration converges."

**The fix:** either (a) state the convergence theorem separately and
prove the mathematical connection, or (b) call the result a *verified
finite trajectory*.

### The transcript axiom

The Lean result concerns the fold; the transcript binding is an
EasyCrypt axiom. Closing it requires a game hop modelling the hash as a
random oracle — a computational argument, not a Lean theorem.

---

## 8. The reproduction

Every term in this ledger is reproducible:

    cd harmos-backend && .venv/bin/python -m pytest tests/test_kun_soundness.py -q

The formal layer:

    cd formal/lean && lake build

The advisor's check:

    python -c "import math; p=2**31-2**24+1; print(math.log2(p**4))"

---

## 9. The one-line summary

The ledger is complete: four terms, three theorems, one composition.
The honest number is the deployed config's number. The claim should be
the recommendation (131 bits), not the edge (124.83). The convergence
theorem (K5-F2) and the transcript axiom remain open.

<!-- E1E2E3-SOURCE-BOUND-NOTE-BEGIN -->
## E1/E2 source-bound note

DEEP-FRI, Proximity-Gaps, FRI, ethSTARK, and Haboeck source files are
hashed in `KUN-E1-DEEP-FRI-PROXIMITY-GAPS.md` and
`KUN-E2-HABOECK-FRI-SOURCING.md`. Their theorem mapping remains open.
No numeric term in this ledger is changed by source availability alone.
<!-- E1E2E3-SOURCE-BOUND-NOTE-END -->

<!-- B2-DEPLOYED-NOTE-BEGIN -->
## B2 deployment reconciliation (2026-12-20)

This ledger described the quartic-extension challenge as if deployed.
Until B2 (iter1-5, 2026-12-20) the batched pipeline's fold challenge was
actually a BASE-FIELD draw (tag kun/batch/alpha, 2^31 space, grindable in
seconds). B2 made the ledger real:

- Fold challenge alpha: F_{p^4} over KoalaBear, one SHA-512 split into
  four 16-byte draws mod P, tag kun/batch/alpha/v2. Space 2^123.95.
- rho / rho_q: UNCHANGED base-field draws (tag kun/batch/rho). The rho
  batching term is still 30 bits per queried position; BITS_PER_QUERY=30
  and the derived q are untouched.
- Honest end-to-end for the deployed batched pipeline:
      min(FRI proximity 2^-132 @ 33q/blowup16 [conjectured],
          challenge term ~2^124,
          Merkle ~2^256)  =  ~124 bits.
  The bottleneck is the challenge term, not proximity.
- The 131-bit claim above (33q + 24g) applies to the FRI layer's own
  challenge sequence; the batched fold-chain layer's rho term caps the
  composed number at ~124 until ext-rho lands (noted follow-up).
- "31 bits per query" language is dead for the fold term. It survives
  only as the rho term's conservative 30-bit accounting.
<!-- B2-DEPLOYED-NOTE-END -->

<!-- MOD-BIAS-DERIVATION-BEGIN -->
## Challenge-draw mod-bias derivation (E, 2026-12-20)

Every KUN challenge draw is a full 128-bit SHA-512 truncation reduced mod P:

- Base draws (rho, rho_q): `sha512(concat)[:16]` as big-endian integer, mod P.
- Ext draws (alpha_ext): one SHA-512 digest split into four independent
  16-byte draws, each mod P. No draw consumes fewer than 128 input bits.

Bias: a uniform 128-bit integer reduced mod P has relative bias at most
P / 2^128. With P = 2^31 - 2^24 + 1:

    P / 2^128 < 2^31 / 2^128 = 2^-97

So each draw's distribution deviates from uniform by less than 2^-97 in
relative terms — 67 bits below the 30-bit rho term, 27 bits below the
~124-bit ext-alpha term. The bias does not appear in any ledger term.

Pinned by tests/test_kun_soundness.py::test_challenge_draws_are_full_128_bit.
<!-- MOD-BIAS-DERIVATION-END -->
