# Founder Ruling — I300-EXP query count (2026-12-08)

## The ruling (verbatim)

"so we need 900 queries, ok i dont mind i need to build this system at any
cost and go"

## Binding interpretation

1. KUN-I300-EXP adopts the PROVEN-theorem query count (Theorem 3.3,
   ECCC TR17-134 rev2 / ICALP 2018) — NOT the Conjecture 3.4 path.
2. The binding number is the BUDGET CALCULATOR'S OUTPUT at the current
   sourced parameters: 890 queries (target 300 bits on the FRI query term,
   minus the 9.4-bit commit term, a = 0.797363 effective acceptance factor).
   The founder's "900" is the colloquial round-up of that derived verdict.
3. The count is an OUTPUT, per the advisor's directive 7: it is re-derived
   automatically whenever the sourced parameters change. If the C1 sourcing
   (proximity-gap analysis of the unchanged batched chain) strengthens the
   effective acceptance factor, the count DROPS by itself. "At any cost"
   buys the proven path now; it does not freeze inefficiency in.
4. Advisor's levers note honored: the additive/commit term (9.4 bits) does
   NOT dominate — the query term does (a = 0.7974 is the weak factor), so
   the query count is the correct lever. The structural alternative
   (strengthening a via C1) remains the sanctioned way to reduce the count.
5. Caveats carried (FRI theorem module hypotheses, still open): evaluation
   domain pinning, degree-bound identification, cross-field consistency,
   fold-arity scope, terminal degree, challenge-sampler full-width
   consumption, committed-oracle model. The 890 count is justified UNDER
   THE SOURCED THEOREM conditional on those hypotheses — they are tracked,
   not waived.
6. Cost is accepted but MEASURED (advisor directive 8): the 33-vs-890
   benchmark (serialized multiproof bytes, distinct opened nodes, verifier
   hash calls, prover/verifier time, peak memory) runs in the same turn —
   890/33 ~= 27x query chains is NOT assumed to be 27x total cost.

## Consequences

- KUN-REF: unchanged, 33 queries, publishes only its honest ~10.8-bit
  query-term figure under the sourced theorem (no conjectural headline).
- KUN-I300-EXP: query count = calculator output (currently 890), derived
  not hardcoded, re-derived on parameter change.
- KUN-Q300-EXP: unaffected — interactive FRI arithmetic never establishes
  quantum noninteractive forgery resistance (advisor, verbatim).

## Amendment 1 (2026-12-08, same session — verbatim)

"infact lets keep 1000 few extra"

Binding interpretation: the ADOPTED I300-EXP query count is **1000** — the
founder's chosen margin above the derived minimum. The relationship:
  - derived minimum (calculator output, Theorem 3.3 parameters): **890**
  - adopted count (founder margin): **1000**
  - the derived number remains the FLOOR: any parameter change that lowers
    the derived count does not lower the adopted count (margin is kept);
    a change that RAISES the derived count above 1000 triggers a new
    founder ruling (the margin must never silently invert into a shortfall).
The 110-query surplus (~12%) is deliberate headroom against parameter
drift, hypothesis-resolution surprises, and measurement noise.

## Amendment 2 (2026-12-08, per Advisor Review-5 D3 — verbatim directives)

- The 1,000-query setting is endorsed **as an experiment**: ruling text
  amended to "1,000 experimental; certified minimum undetermined."
- The 890 derivation is **preserved in decision history as a SUPERSEDED
  derivation** — Review-5 correction 1: the 9.4-bit subtraction from the
  300-bit target was arithmetically invalid (probabilities compose before
  converting to bits). The corrected smallest integer count for 300 bits
  on the query term alone is **919** (unrounded a = 1633/2048), in the
  degree-11 extension where the commit-phase term is negligible. Over the
  base field at N=2^20, the commit-phase term (2^-9.4) alone exceeds the
  300-bit budget: **NOT_CERTIFIABLE at any query count** under Theorem 3.3.
- The inversion guard is replaced by the THREE-OUTCOME guard (WITHIN_CAP /
  EXCEEDS_CAP / NOT_CERTIFIABLE); open hypotheses force NOT_CERTIFIABLE.
- Domain accounting correction on record: KoalaBear v2(p-1)=24 caps
  radix-two multiplicative domains at 2^24; the degree-11 extension does
  NOT lift this (p^11-1 = (p-1)(odd factor)). Integer domain cardinality
  stored beside every numerical evaluation.

