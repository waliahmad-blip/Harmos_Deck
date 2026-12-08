# Advisor Addendum — FRI path, query counts, and the verifier map

Received: 2026-12-08 (founder-relayed, verbatim). Governing for the FRI path;
supersedes the assistant's (a)/(b)/(c) ranking with the modified path (e).

## Directive summary (all verbatim-faithful)

1. Modified path (e): keep 33 queries in KUN-REF, audit whether a stronger
   PROVED bound applies to that exact verifier, and choose the I300 query
   count independently. Do NOT commit to DEEP-FRI or to 404 queries yet.
2. Core correction: "can we justify the existing 33 queries?" and "how do we
   reach I300?" are DIFFERENT questions with different numerical answers.
3. Requirement table (a <= 2^(-s/q)) tops the REF theorem ledger (row 1:
   128 bits) and the I300 ledger (row 3: 303 bits illustrative).
4. 404 is NOT automatically certified: 303 bits from 404 queries requires
   a <= 2^(-303/404) ~= 0.5946 PLUS additive errors fitting the budget.
5. Path (c) splits: C1 = stronger analysis of UNCHANGED KUN (paperwork,
   lead with this); C2 = implement a DEEP protocol (new protocol ID, new
   fixtures, new gate). A proximity-gap result, a DEEP-FRI theorem, and an
   ethSTARK calculation are NOT interchangeable sources. Do not record that
   later papers prove Conjecture 3.4 without mapping precise statements,
   parameter ranges, and hypotheses.
6. FIRST EXPERIMENT: KUN-FRI-VERIFIER-MAP.md — trace one accepted proof
   backward, answering: (1) which oracle is actually tested (field, domain,
   degree, constraint polynomial); (2) is the P<->FP split on the ACCEPTING
   path (if the different-characteristic FRI is only a harness, mark it out
   of scope; if production, identify the checked relation); (3) what is
   committed before each challenge (fold arities, challenge fields, query
   sampling, terminal check; resolve 32 vs 33 vs 40 by tracing the accepting
   verifier, not a parameter table); (4) is there a genuine out-of-domain
   check (an extension-field challenge somewhere is NOT by itself a DEEP
   step); (5) where does statement falsity imply oracle distance or another
   checked failure.
   STOP RULE: if item 2 or 5 is missing on the accepting path, fix it before
   increasing queries. If only item 4 is missing, rule out the theorem
   variants that require it — not every possible improvement to plain FRI.
7. Query count becomes an OUTPUT of the gate: a soundness budget calculator
   per immutable profile. Inputs: sourced theorem+version, checked
   hypotheses, actual fields/domains/degrees/folds, target error, supported
   sizes. Output: smallest justified query count, or "unreachable by
   increasing queries" when a fixed term exhausts the budget. Run twice:
   q=33 fixed (what can REF claim?) and I300 budget fixed (what must I300
   run?). Re-run on the confidential profile when masking changes degrees.
8. Benchmark only surviving profiles; 404/33 ~= 12.24x query chains is not
   12.24x total prover time — measure serialized multiproof bytes, distinct
   opened nodes, verifier hash calls, prover time separately.
9. Date boundary: do not label any theorem "current as of December 2026"
   without a dated primary-source check. The arithmetic does not depend on it.

## Profile verdicts (verbatim-faithful)

- KUN-REF: freeze the existing verifier. Pursue C1. Keep 33 IF actually
  enforced; publish only the bound the matched theorem establishes. No
  conjectural headline.
- KUN-I300-EXP: the sourced ledger chooses the count. 404 = candidate, not
  certified fallback. If an additive term dominates, change the responsible
  field/reduction/protocol step — not the query count.
- KUN-DEEP-EXP: create only if the verifier map shows a missing DEEP step
  AND a pre-implementation calculation shows useful security/cost gain.
- KUN-Q300-EXP: separate; none of these interactive calculations establish
  quantum noninteractive forgery resistance.

Verdict quote: "preserve the 33-query product shape where you can, but do
not make preserving 33 the research objective. The more advanced
architecture is one that can tell you, reproducibly, '33 is justified here,
a different count is required there, and no query count fixes this missing
binding.'"
