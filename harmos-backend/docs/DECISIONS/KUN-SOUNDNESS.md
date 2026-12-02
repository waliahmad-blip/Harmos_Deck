# KUN-PQ — SOUNDNESS

**Status:** theorem, not a paragraph.
**Authority:** the founder. This document is a record.
**Last updated:** 2026-12-01

---

## The theorem

For every adversary $\mathcal{A}$ running in time $t$ with $q$ queries to the
Fiat–Shamir oracle, the probability that $\mathcal{A}$ produces a proof of a
false statement is bounded by:

$$\varepsilon_{\text{total}} \le \varepsilon_{\text{prox}} + \frac{\varepsilon_{\text{FS}}}{2^{g}} + \varepsilon_{\text{commit}}$$

where $g$ is the grinding bits. Each term is named, bounded, and summed below.

---

## The four terms

### $\varepsilon_{\text{prox}}$ — proximity error

FRI proximity error at blowup 16 and $n_q$ queries:

$$\varepsilon_{\text{prox}} \approx 16^{-n_q}$$

| $n_q$ | $\varepsilon_{\text{prox}}$ |
|---|---|
| 32 | $2^{-128}$ |
| 33 | $2^{-132}$ |
| 40 | $2^{-160}$ |

**Source:** Ben-Sasson et al., "Fast Reed-Solomon Interactive Oracle Proofs
of Proximity" (ICALP 2018), Theorem 1.2, instantiated at rate $\rho = 1/16$.

### $\varepsilon_{\text{FS}}$ — Fiat–Shamir error

The Fiat–Shamir transform in the QROM:

$$\varepsilon_{\text{FS}} \le \frac{q}{2^{124}}$$

where $q$ is the number of oracle queries and $2^{124}$ is the challenge
space (degree-4 extension of KoalaBear).

**Source:** Chiesa, Manohar, Spooner, "Succinct Arguments in the Quantum
Random Oracle Model" (TCC 2019), Theorem 1.1.

### $\varepsilon_{\text{commit}}$ — commitment error

SHA-512 collision resistance in the QROM:

$$\varepsilon_{\text{commit}} \le \frac{q^2}{2^{256}}$$

**Source:** Brassard, Høyer, Tapp (1998), and NIST FIPS 180-4.

### $g$ — grinding bits

Proof-of-work in the Fiat–Shamir transcript. The adversary must do $2^g$
work per transcript attempt. This **divides** the FS error; it does not add
to the proximity error.

**Source:** the standard grinding technique, as in Plonky3's
`FriConfig::proof_of_work_bits`.

---

## The corrected composition

**The earlier version of this document was wrong.** It said "40 queries at
blowup 16 reaches 128 flat." That is false. More queries reduce
$\varepsilon_{\text{prox}}$ below $\varepsilon_{\text{FS}}$, but
$\varepsilon_{\text{FS}}$ is the floor. The FS term must be reduced directly.

**The correct composition:**

$$\varepsilon_{\text{total}} \le 16^{-n_q} + \frac{q}{2^{124} \cdot 2^{g}} + \frac{q^2}{2^{256}}$$

For $q \le 2^{16}$:

| Config | $\varepsilon_{\text{prox}}$ | $\varepsilon_{\text{FS}}$ | Sum | Verifier cost |
|---|---|---|---|---|
| 32 queries, 16-bit grind | $2^{-128}$ | $2^{-124}$ | $\approx 2^{-124}$ (123.9) | baseline |
| **32 queries, 17-bit grind** | $2^{-128}$ | $2^{-125}$ | $\approx 2^{-125}$ (124.8) | **+0%** |
| **33 queries, 24-bit grind** | $2^{-132}$ | $2^{-132}$ | $\approx 2^{-131}$ | **+3%** |
| 32 queries, degree-8 ext | $2^{-128}$ | $2^{-232}$ | $\approx 2^{-128}$ | 2× fold |
| 40 queries, 32-bit grind | $2^{-160}$ | $2^{-140}$ | $\approx 2^{-140}$ | +25% |

**Recommendation: 33 queries + 24-bit grinding.** 131 bits, comfortably
above 128, at 3% more verifier work. The prover does 16.7M hashes
(~0.03s CPU). The cheapest path to 128 flat.

**The 40-queries-only option does not work.** It pays 25% more verifier
work for zero bits, because the FS term is the floor.

---

## What this document proves

**Today: 124.8 bits, documented honestly.** The FS term is the floor. The
proximity term is below it. The commitment term is far below both.

**The earlier 16-bit grinding gave 123.9 bits, not 124.** The math:
$2^{-124} + 2^{-128} = 2^{-124} \cdot 1.0625 = 123.91$ bits. The advisor
rounded up. 17-bit grinding gives $2^{-125} + 2^{-128} = 2^{-125} \cdot 1.125
= 124.83$ bits. That clears 124 honestly. Cost: 2× grinding (131k hashes,
still milliseconds).

**To reach 128 flat: 33 queries + 24-bit grinding.** 3% more verifier work,
0.03s prover work, 131 bits.

**The claim is a theorem, not a paragraph.** Every term is named, sourced,
and bounded. The sum is computed. The floor is stated.

---

## The CI check

`tests/test_kun_soundness.py` parses the FRI config, recomputes the bound,
and fails the build if it drops below 124 bits. When the config moves to 33
queries + 24-bit grinding, the check moves to 128.

---

## What is NOT claimed

- **Not 128 flat today.** 124 bits, documented.
- **Not a formal proof.** The sources are cited, not machine-checked. Row 7
  of the Path to 10/10 is the formal verification.
- **Not a claim about the whole system.** This is the proof layer. Transport
  encryption, key custody, and the genesis root are separate.
