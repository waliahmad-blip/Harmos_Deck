# KUN Advisor Review 5 — FRI path after sourcing

**Decision:** Keep **33 queries in REF** and **1,000 queries in I300-EXP**. Change what those numbers mean in the ledger: 33 is the deployed setting; 1,000 is the founder-selected experimental setting. **Neither is currently a certified soundness result.** The next gate is not another query benchmark or another literature search. It is identifying the low-degree code, if any, that the production verifier actually tests. <!-- HARMOS-STATUS:fri-path-disposition --><span><strong>🟡 Retain both profiles; certification remains open</strong></span><!-- /HARMOS-STATUS:fri-path-disposition -->

**Evidence boundary:** This review uses the execution report and the theorem expression transcribed in it. The arithmetic corrections below follow directly from the supplied expressions.

| Decision | Recommendation |
|---|---|
| **D1 — C1 sourcing** | Lead with **(iii): map the production fold to a specified batched Reed–Solomon proximity protocol**. Use proximity-gap results only for a named missing lemma. Use ethSTARK as a cross-check, not as the foundation. |
| **D2 — Degree leg** | Run a **verifier-first degree audit**. Static analysis establishes what is enforced; an independently interpolated fixture checks that the analysis matches the implementation. |
| **D3 — 1,000 queries** | Endorse **1,000 as an experiment**, not the reported derivation from 890. Correct the calculator and make the guard fail closed on missing hypotheses. |
| **D4 — Public wording** | **Publish the audit finding now. Do not publish 10.8 bits as proved REF soundness.** It is a conditional theorem-model calculation, not yet a property of the deployed verifier. |

## Corrections to the execution record

**1. The 890-query derivation does not follow from a=0.7974.** For a query term a^q, its bit exponent is q(-log2 a). Using the rounded input in the report: 33 -> 10.78 bits; 890 -> 290.7; 919 -> 300.2; 1000 -> 326.6. For this input, **919**, not 890, is the smallest integer count for 300 bits on the query term alone. Use unrounded parameters for the repository result. If 890 came from subtracting 9.4 "commit bits" from 300, that subtraction is the error. A bad commitment-phase event does not give the query phase 9.4 bits of credit.

If the sourced theorem yields an upper bound of the form epsilon_total <= epsilon_fixed + a^q, the calculator must first require epsilon_fixed < 2^-s, then solve a^q <= 2^-s - epsilon_fixed. If the fixed upper bound is 2^-9.4, **this bound cannot certify 300 bits at any query count**. If the theorem has a sharper conditional expression, implement that expression with its locator. Also rename commit_bits to identify the actual event: a FRI **commit-phase algebraic error** is not SHA-512 Merkle collision resistance. <!-- HARMOS-STATUS:budget-composition --><span><strong>🟣 RULE — compose probabilities before converting to bits</strong></span><!-- /HARMOS-STATUS:budget-composition -->

**2. The reported cap is not automatically the rejection guarantee.** In the transcription the rejection lower bound is min{delta, c}, where c=(1-3rho-2^eta/sqrt(N))/4. Using a=1-c requires establishing the relevant **distance delta >= c**. With the falsity-to-distance leg open, the 10.78-bit calculation is conditional even if every numerical substitution is right. Likewise, 16^-33=2^-132 arithmetically, but neither the code rate nor citing a conjecture establishes that a false KUN statement produces a word at distance 1-rho. The reported 121-bit discrepancy is a discrepancy between calculations, **not a measured attack or an exact loss in deployed security**.

**3. Reconcile the domain sizes before freezing any number.** The request prints N=2^2 in one place and N=2^25 elsewhere. Taken literally, N=4, eta=1, rho=1/16 gives a negative cap, not 0.203. Store the **integer domain cardinality** beside every numerical evaluation. Distinguish trace length, initial evaluation-domain length, and each folded layer length.

There is a second, KUN-specific check here: if N=2^25 is intended as a **radix-two multiplicative domain**, it does not fit KoalaBear, since v2(p-1)=24. **The degree-11 extension does not fix this:** p^4^-1=(p-1)(1+p+...+p^10), and the second factor is odd. A larger **challenge field** can improve a term such as 3N/|F| if the verifier actually samples there and the theorem permits it. It does not create the missing domain. If N means something else in that calculation, record its theorem definition explicitly. <!-- HARMOS-STATUS:domain-accounting --><span><strong>🔴 Resolve exact domain and field before sign-off</strong></span><!-- /HARMOS-STATUS:domain-accounting -->

## D1 — Prioritize protocol identification over proximity-gap sourcing

**Decision: (iii) first, then (i) if needed, then (ii) as corroboration.** The verifier map has retired one genuine concern: on the reported evidence, the standalone FP harness is not a missing link in production. Do not spend another cycle constructing a cross-characteristic bridge that production does not use. The unresolved distinction is **column folding versus degree-reducing domain folding**. <!-- HARMOS-STATUS:c-one-sourcing --><span><strong>🟡 Identify the tested code before choosing the theorem</strong></span><!-- /HARMOS-STATUS:c-one-sourcing -->

Write the production fold as an equation with **two separate indices: column j and evaluation point x**. For each round, show which index changes:

- **Across columns at fixed x:** a random linear combination can batch columns. By itself, it does not test whether the resulting vector is the evaluation of a polynomial below the claimed degree.
- **Across related points in the domain:** a FRI-style round can reduce a degree claim, provided the verifier enforces the required fiber, weights, challenge order, domain map, and terminal condition.
- **Both:** identify the batching lemma and the proximity lemma separately. Merkle paths authenticate which values were used; they do not supply either lemma.

If the chain is only the first kind, **stop C1 as a direct FRI-theorem transfer**. That is a useful result, not a failed audit: retain the column commitments if useful, and open a separately versioned K6 candidate for an explicit low-degree test. If both operations are present, seek the closest proved analysis of that exact batched protocol. A proximity-gap paper becomes valuable once you can name the proposition it must prove.

**Boundary:** No OOD step rules out analyses that require one; it does not rule out all plain-FRI improvements. Conversely, working over KoalaBear rather than FP is not what makes the production chain unlike FRI. Its **verified equations** decide that.

## D2 — Establish enforced degree from the verifier

**Decision: create `KUN-FRI-DEGREE-GATE`.** Begin with static verifier analysis, then use a deterministic experiment to test the resulting map. Prover instrumentation alone answers "what degree did our honest prover produce?" The gate must answer "what degree claim does an accepting verifier enforce, with what error?" <!-- HARMOS-STATUS:degree-audit --><span><strong>🔴 Prerequisite for a deployed proximity claim</strong></span><!-- /HARMOS-STATUS:degree-audit -->

| Gate artifact | Required content |
|---|---|
| **Per-layer degree ledger** | Domain D_i, code dimension k_i, convention degree < k_i, committed object, fold equation, and expected next dimension. Identify the exact verifier check for each transition. |
| **Terminal check trace** | Show what prevents an arbitrary terminal word from passing. A single authenticated terminal value is not, by itself, evidence that the initial word had the asserted low degree. |
| **Independent small-domain oracle** | For a tiny domain, reconstruct the committed words and interpolate them independently of the prover. Compare actual degrees and recomputed folds against the ledger, including fixtures at k_i - 1 and k_i. Keep this diagnostic separate from the production verifier. |
| **Statement-to-code implication** | State why a false KUN claim must either fail another bounded-error algebraic check or leave a word far enough from the identified code. This is where the delta used by the calculator is earned. |

**One improvement:** add a **full-opening reference mode for tiny public fixtures**. It can check all evaluations and degree bounds directly, giving the sampled verifier a simple mathematical reference independent of its own fold implementation. It is a test instrument, not ZK, and not a production proof format.

## D3 — Keep 1,000; strengthen the guard

**Decision: endorse the founder's 1,000-query setting for I300-EXP.** Do not spend time optimizing the margin from 1,000 to 919 now. The uncertainty in the protocol-to-theorem mapping matters more than those 81 queries. Amend the ruling to say **"1,000 experimental; certified minimum undetermined."** Preserve 890 in the decision history as a superseded derivation. <!-- HARMOS-STATUS:thousand-query-posture --><span><strong>🟡 Experiment approved; derived floor withdrawn</strong></span><!-- /HARMOS-STATUS:thousand-query-posture -->

The inversion guard needs **three outcomes**, not two: WITHIN_CAP, EXCEEDS_CAP, and NOT_CERTIFIABLE. An open degree, distance, sampler, terminal, or theorem-composition hypothesis must produce the third outcome. A benchmark may run in that state; a release claim may not.

**Most valuable missing benchmark dimension: query occupancy at the actual evaluation-domain size.** Record requested draws, distinct initial positions, distinct positions per folded layer, and distinct authenticated nodes. State whether positions are sampled with replacement, without replacement, or deduplicated after sampling. A 256-point trace is not necessarily a 256-point query domain. If the query domain really is 256 points, 1,000 draws must revisit points. That does not by itself invalidate an independent-with-replacement analysis, but it materially changes benchmark interpretation. Repeat at a deployment-sized domain, with bounded verifier memory and maximum accepted proof bytes recorded.

## D4 — Publish the correction, not a conditional headline

**Decision: update STACK-STRENGTH.md now.** Holding all wording until C1 closes leaves the old 132-bit impression uncorrected. Publishing "10.8 proven bits plus 9.4 commit bits" replaces it with another unsupported impression. Use this instead: <!-- HARMOS-STATUS:interim-label --><span><strong>🟢 Disclosure approved; deployed bit figure withheld</strong></span><!-- /HARMOS-STATUS:interim-label -->

> **KUN-REF uses 33 queries. Its deployed end-to-end soundness has not yet been certified.** The former 132-bit query estimate used the code rate as an acceptance factor; it is not established by the sourced FRI theorem. An illustrative evaluation of that theorem's query term gives approximately 10.8 bits at 33 queries **if** the stated domain, distance, and protocol hypotheses hold. Applicability to KUN's column-folding verifier and its enforced degree remains open. KUN-I300-EXP uses 1,000 queries as a research setting, not as a 300-bit certification.

Keep the conjecture, exact arithmetic, and source locators in the technical ledger. In the public summary, lead with **what the verifier does** and **what remains unproved**.

**Next commit recommended:** correct the 890 derivation, make the calculator return NOT_CERTIFIABLE for the current profile, and add a regression test that **no bit figure can graduate from "theorem example" to "KUN verifier bound" without both a degree-gate ID and a distance-implication ID**. That single change preserves the value of the sourcing work and prevents the same class of error from returning under a newer theorem.
