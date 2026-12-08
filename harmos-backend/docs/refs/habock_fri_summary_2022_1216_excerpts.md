# Haboeck — A summary on the FRI low degree test (eprint 2022/1216)

Provenance: founder web-scrape, 2026-12-08 (curl receives an HTML
interstitial from eprint; the scrape is the acquisition path — same
pattern as the ECCC FRI paper). **Version: December 17, 2024 — the
CURRENT revision** (updates correct Section 3.7 on adding
zero-knowledge). Author: Ulrich Haboeck, Polygon Labs.

This is the plain-FRI sourcing target per Advisor Review-6 R1: after the
C1 stop (raw fold is not the RS folding identity), the K6 candidate
sources its proximity theorem from THIS document's synthesis of
[BCI+20 = Proximity Gaps], [BGKS20 = DEEP-FRI], [BBHR18a = FRI], [KPV19],
[Sta23].

## Document map (verbatim ToC — the two lemmas we must map are marked)

1. Introduction (1.1 Notation)
2. **Correlated agreement**  <- LEMMA 1 (the batching side: random linear
   combinations of domain evaluations; "the most advanced result" for
   proving that if a combination is theta-close then the components are)
3. FRI proof of proximity
   3.1 Reduction
   3.2 Sampling phase
   3.3 **Batching**  <- LEMMA 1 application surface
   3.4 **Soundness**  <- LEMMA 2 (the proximity theorem proper)
   3.5 Example parameters — 3.5.1: 66 bits; 3.5.2: 112 bits; 3.5.3:
       128 bits (NOTE: no 300-bit example — our I300 ledger extends the
       method to that target; the KUN-CONSTRAINT-SYSTEM.md degree-3/
       128-bit framing is the same principle at a lower target)
   3.6 Conjectured security
   3.7 Adding zero-knowledge (corrected in this version)
4. FRI as a polynomial commitment scheme (unique decoding regime,
   refined scheme, multi-point queries, list commitments)
5. DEEP-ALI (algebraic linking, extractability, boosting soundness —
   5.3.1 using extension fields, 5.3.2 increasing protocol challenges,
   5.4 beyond the Johnson bound?)
A. Appendix: Berlekamp-Welch, Sudan + Guruswami-Sudan decoders,
   weighted correlated agreement

## Key framing statements (verbatim from the scrape)

- "FRI ... is a low degree test for functions on an FFT domain, i.e. a
  smooth multiplicative subgroup D of a finite field F." — our K6
  CosetDomain is exactly this shape (multiplicative coset, power-of-two).
- Proximity: "f agrees with p(X) on a set A subseteq D, |A|/|D| >= 1-theta."
- RS_k[F,D] with rate rho = k/n — matches our ledger's k/n convention.
- "building random linear combinations is the core reduction argument in
  FRI. While the soundness of it is easily proven in the polynomial
  model, this is not the case for domain evaluations" — this is WHY the
  advisor separated the batching lemma from the proximity lemma, and why
  our linkage row needs the correlated-agreement theorem rather than a
  polynomial-model argument.
- "The most advanced result is the correlated agreement theorem (or
  proximity gap theorem)" — Section 2 is the sourcing anchor for the
  rho-combination linkage our production verifier performs.

## Sourcing obligations before any bit figure graduates (graduation rule)

1. Map our K6 chain onto Section 3's protocol definition: domain family
   (smooth multiplicative subgroup — our coset qualifies), fold map
   (our fiber equation vs theirs), stopping rule (our terminal-constant
   vs their terminal degree).
2. Source the Section 3.4 soundness theorem's exact constants and
   hypotheses; re-derive the query count via the budget calculator.
3. Source Section 2 / 3.3 for the rho-combination batching lemma (the
   linkage row's theorem side).
4. Reconcile with KUN-CONSTRAINT-SYSTEM.md's degree-3/128-bit framing
   (same principle, lower target) and the kun-equation-2027 canon's
   FRI-based commitment migration.
