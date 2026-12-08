# KUN Advisor Review 6 — Fold classification, degree gate, and query occupancy

**Disposition:** The verifier map establishes a useful fact: production commits to successive, shorter value arrays, with each fold challenge derived after the preceding root. It does **not yet establish** that the fold reduces Reed–Solomon degree or that the column commitments implement algebraic batching. Record D1 as **"array folding and column authentication observed; FRI fold identity and column-to-code relation unverified."** Keep the 1,000-query benchmark, but keep certification at `NOT_CERTIFIABLE`. <!-- HARMOS-STATUS:review-six-disposition --><span><strong>🟡 Geometry identified; theorem transfer unproved</strong></span><!-- /HARMOS-STATUS:review-six-disposition -->

**Evidence boundary:** This review uses the supplied loop, description of `_fold`, and theorem transcription. The body of `_fold`, the verifier-side equation, and the cited PDF revision were not independently inspected. No claim below depends on a December 2026 literature survey.

| Request | Recommendation |
|---|---|
| **R1 — Closest proved analysis** | Start with **ordinary binary FRI over multiplicative Reed–Solomon evaluation domains**, not DEEP-FRI. First test the exact local folding identity. Source a batching/proximity-gap lemma only if the verifier actually performs the corresponding algebraic batch. |
| **R2 — Degree-gate artifact** | Keep the four existing rows. Add **representation and fold identity**, and **column-to-first-fold linkage**. These distinguish a degree test from an authenticated reduction of an arbitrary array. |
| **R3 — Occupancy** | Keep the with-replacement calculation **if that is how queries are generated**. Duplicate Merkle openings can be removed without changing the sampling law. Do not infer the law from the proof size or the presence of repeats. |

## R1 — The closest analysis, and the test that decides whether to source it

**Decision:** Your first sourcing target is the **local completeness identity for a two-to-one multiplicative-domain FRI fold**, followed by the plain-FRI proximity theorem. The already-sourced ECCC TR17-134 revision and its reported Theorem 3.3 are the first theorem candidate—not yet a match. Locate the protocol definition it analyzes and verify its permitted domain family, fold map, and stopping rule before transferring its numerical bound. <!-- HARMOS-STATUS:closest-proved-analysis --><span><strong>🟡 Plain binary FRI is the candidate, not yet the classification</strong></span><!-- /HARMOS-STATUS:closest-proved-analysis -->

For a polynomial P over KoalaBear, write P(X)=E(X^2)+X*O(X^2). In the usual evaluation representation, the binary fold maps the fiber {x,-x} to x^2. Given u=P(x) and v=P(-x), the next value is G(x^2)=E(x^2)+alpha*O(x^2) = (u+v)/2 + alpha*(u-v)/(2x). This equation is why the domain can halve **and** the degree bound can decrease. Adjacency in storage does not establish that the two entries are x,-x. Nor is u+alpha*v on two raw evaluations generally the displayed fold. It can be appropriate if the entries already represent the **even and odd components**, but then KUN must establish how those components are linked to the committed evaluations.

**The most informative next commit is a one-polynomial fixture: P(X)=X.** Commit its evaluations in the exact production ordering. For a fixed nontrivial challenge, the standard fold gives G(x^2)=alpha on **every** fiber, since E=0 and O=1. A raw weighted sum P(x)+alpha*P(-x)=(1-alpha)x varies across fibers. Check both the prover's `_fold` and the **verifier's accepted local equation** against an independent field calculation. If KUN uses a different normalization, write down that normalization and its degree-preservation identity rather than insisting on byte equality with this convention. Passing this fixture is necessary evidence, not a general proof.

| What the supplied structure shows | What the theorem still needs |
|---|---|
| The array length halves each round. | The index-to-field-point map, correct fibers, and a verified fold that sends degree <k_i to degree <ceil(k_i/2), or a proved equivalent. |
| alpha depends on the preceding root and round number. | The verifier recomputes the challenge; the challenge distribution and transcript binding match the model. Local commit-then-challenge order alone is not a Fiat–Shamir proof. |
| Layer zero authenticates column values at queried positions. | The exact equation linking those **particular column values** to the first tested codeword. Packing columns in a Merkle leaf is not a random linear combination. |
| Terminal values are authenticated. | The verifier enforces membership in the claimed **terminal degree bound**, not just consistency with a terminal root. |
| No OOD check exists. | This excludes DEEP-requiring analyses. It is not itself an obstacle to plain FRI. |

**Sourcing branch after the fixture:**
- **If the fold identity matches:** map the plain-FRI theorem first. If KUN combines columns using a verifier challenge, then source the additional proposition using terms such as **"batched Reed–Solomon proximity testing," "random linear combination of Reed–Solomon words,"** and **"correlated agreement / proximity gaps."**
- **If every column is tested separately:** map that protocol instead. Do not introduce a batching challenge that is absent from the verifier, and do not count shared query paths as independent tests across columns.
- **If `_fold` is only a weighted sum of adjacent raw evaluations with no equivalent degree-reducing representation:** stop the direct C1 transfer. Preserve the authentication infrastructure and open a versioned candidate for an explicit RS low-degree test.

## R2 — Two missing rows in the degree gate

**Decision:** Retain the per-layer degree ledger, terminal trace, independent small-domain oracle, and statement-to-code implication. Add the following two rows as prerequisites. <!-- HARMOS-STATUS:degree-gate-review --><span><strong>🔴 Require representation and first-layer linkage</strong></span><!-- /HARMOS-STATUS:degree-gate-review -->

| New row | Required artifact | Acceptance criterion |
|---|---|---|
| **Representation and fold identity** | For each layer: what a stored value represents, the map from index to domain point, the two parent indices, their field coordinates, the child coordinate, and the verifier's equation. | Derive degree reduction for **all** polynomials in the declared degree range. Cross-check with independent constant, X, and degree-boundary fixtures. |
| **Column-to-first-fold linkage** | Trace one value from each statement-bound column, through its authenticated leaf, into the first object whose RS proximity is claimed. Record any batching coefficients, their sampling order, and which equation consumes them. | An independent reviewer can identify exactly which column claim would cease to be checked if that linkage were removed. |

**Terminal sanity check:** if the 256-point fixture really has code dimension k_0=16 at rate 1/16, four ordinary binary folds give 16->8->4->2->1. The terminal domain has **16 points**, but the terminal polynomial must have degree **less than one**: it is **constant**. Ask the verifier trace: *which check enforces that constant terminal claim?* If the answer is only "the 16 entries have valid authentication paths," the degree gate remains open.

## R3 — What 1,000 draws over 256 positions mean

**Decision:** Sampling with replacement remains mathematically valid even when q>N. Audit **how indices are generated**, then model that algorithm. <!-- HARMOS-STATUS:query-occupancy --><span><strong>🟡 With-replacement analysis conditional on sampler and transcript</strong></span><!-- /HARMOS-STATUS:query-occupancy -->

With independent uniform starts with replacement, Pr[all pass | fixed transcript]=(g/N)^q. At N=256, q=1000, expected distinct starts = 256(1-(255/256)^1000) ~= 250.9. Pin four items in the sampler fixture: the pre-query transcript, the ordered draws **before** deduplication, the canonical set actually opened, and verifier confirmation that every required draw is covered.

**Correction that matters for the benchmark:** the 256-point run cannot inherit the N=2^20 numerical term. At N=256, eta=1, rho=1/16, the cap is 11/64, giving a=53/64 **if the required distance reaches that cap**. The 1,000-query exponent in that example is about **272.1 bits**, not 326.7.

## Corrections to the execution record

1. **Guard state:** "seven hypotheses open" and "currently EXCEEDS_CAP" contradict the reported guard contract. The top-level result must be **NOT_CERTIFIABLE**. EXCEEDS_CAP is for a justified minimum above the founder's cap. <!-- HARMOS-STATUS:guard-precedence --><span><strong>🟣 RULE — missing hypotheses take precedence over cap arithmetic</strong></span><!-- /HARMOS-STATUS:guard-precedence -->
2. **Field term:** At N=2^20, 3N/p ~= 2^-9.40, not 2^-4.2. For a qualifying full-width degree-11 challenge, 3N/p^11 ~= 2^-319.29. **340.88 bits is the field's log-cardinality**, not the exponent of this error term.
3. **Exact-rational display:** a=1633/2048 gives approximately **10.78, 290.76, 300.23, 326.69** query-term bits at 33, 890, 919, and 1,000 queries. **919 remains the conditional minimum for the 300-bit query term.**
4. **Cross-field status:** The standalone FP harness concern is closed with the verifier-map reference. Keep open: which challenges in the **I300 profile** actually consume degree-11 field entropy as required by the theorem?

**Next action:** Before another sourcing pass or deployment-sized benchmark, land the **P(X)=X fold fixture** and the **terminal-constant verifier trace**. Together they answer: **does KUN check a low-degree polynomial through its recursion, or does it authenticate a sequence of shorter arrays?**
