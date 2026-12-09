# KUN Advisor Review 7 — From a working low-degree test to statement soundness

**Decision:** Keep the K6 verifier wired into KUN-I300-EXP, retain 1,000
queries as an experimental setting, and keep the profile NOT_CERTIFIABLE.
The wiring milestone is real: KUN now has a candidate that tests a named
Reed-Solomon degree bound instead of merely authenticating shorter arrays.
The next milestone is different: show that the word being tested attests
to a true KUN computation. <!-- HARMOS-STATUS:review-seven-disposition --><span><strong>🟡 K6 wiring accepted as reported; statement soundness remains open</strong></span-->

## Rulings
- R1: prove falsity -> failed relation check, far oracle, or bounded bad
  event. "False implies the trace is far" is GENERALLY FALSE. New artifact:
  KUN-RELATION-TO-ORACLE-GATE. Weakest link: low-degree columns vs
  "columns jointly encode a satisfying assignment". First commit: the
  valid-codeword / invalid-computation fixture with two independent
  verdicts (low_degree=pass, relation=reject) and a named rejection path.
- R2: 2^-2 = 1/4 — NO rate discrepancy as transcribed; superscripts in
  the request were visibly ambiguous; preserve the page expression before
  calling a typo. Do not certify the eps_C exponent by matching one
  example (RULE: example reproduction is not a finite security bound).
  Sweep correction: at alpha=7/96, 76 queries = 287.10 bits (< 300);
  80 = 302.21. Print m, alpha, s, alpha^s, eps_C, eps_total per row.
- R3: keep degree 11 / 1,000 queries as the baseline; degrees 12-14 are
  benchmark candidates, not approved profiles. ALGEBRAIC WARNING:
  F_p^11 embeds into F_p^d only if 11 | d — none of 12/13/14 qualifies.
  Keep evaluation domain and challenge field separately typed. Rename the
  batching challenge batch_challenge (symbol collision with code rate).
  "12x queries" is a workload ratio, not 12x security headroom.

## Label narrowing
- "linkage closed" = VALUE linkage, not batching soundness (the
  correlated-agreement lemma remains the open theorem side)
- "4/4 mutations killed" applies to those four mutants, not all proofs
- VerifiedClaim identifies the experimental relation; no I300 strength
  assertion

## Next build turn
Land the valid-codeword / invalid-computation fixture and its named
rejection path. If KUN already rejects it for the right algebraic reason,
that path is the spine of the falsity-to-distance proof. If not, the
missing verifier obligation is the finding.
