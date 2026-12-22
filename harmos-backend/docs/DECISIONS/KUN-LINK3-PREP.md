# Link 3 Prep — correlated-agreement mapping (turn 36b)

Read-only groundwork while the deep audit runs. The two sourced
lemmas (BCI+20 Thm 1.4 lines / Thm 1.5 curves) mapped onto the
production batching shape: our rho-combined word is a degree-(T-1)
parameterized curve, so Thm 1.5 applies with l=T-1 and the l*eps
error factor (already present in the calculator's l_sum term).

Matched preconditions: curve structure, coefficient distribution
(FS binding — partially ENFORCED in production: the 'rho' check
re-derives the challenge from root0), field size, per-column
conclusions.

Open (the actual Link-3 work):
1. delta bookkeeping — scoped narrowly: the chain's fold-consistency
   + terminal-constancy deliver 'the accepted combined word is
   delta-close to SOME degree-<k codeword' on the full-opening
   profile (the advisor's correction respected: no 'false -> far'
   claim).
2. l*eps factor in the ledger (present: l_sum).
3. density handoff to the relation check = Link 4 composition.

## Link-3 delta bookkeeping (record)

Status: delta conclusion NOT delivered by the current sampled checks;
full-opening profile still required. No verdict, figure, or gate
change. NO_I300_END_TO_END_FIGURE_ESTABLISHED stands.

What batched_verify delivers today (inspection of batched.py): per
query, Merkle range proofs against root0 / chain_roots[k], and
fold-consistency along the single sampled index path
(expected == levels[k].values[i % f], terminal == qfinal), with
alpha_qk = FS("kun/batch/alpha", chain_roots[k], k). This binds the
sampled path to the committed roots and the FS challenges.

What it does not deliver: "the accepted combined word is delta-close
to SOME degree-<k codeword." A single sampled path per query cannot
bound the global distance of the level. The delta conclusion needs
the full-opening profile: all final_size terminal values opened and
a proximity argument over the whole level (the same shape as the
§14 folded-column opening landed for the raw deep path in 985b571).
The advisor's correction is respected throughout: no "false -> far"
claim.

Open after this record: (1) full-opening batched profile design and
implementation; (2) l*eps ledger factor (already present as l_sum
in k6_i300_budget_calculator.py); (3) density handoff to the
relation check = Link 4 composition. Advisor review required before
any figure or gate change.

<!-- LINK3-DELTA-MAPPING-BEGIN -->
## Link 3 delta bookkeeping - the theorem and its l (BCI+20 Thm 1.5)

Quote + sha256 in dev/kun/kun_link3_delta_mapping.json.

BCI+20 Theorem 1.5 (correlated agreement for low-degree parameterized curves):
for u = {f_0, ..., f_l} subset F^D, if delta in (0, 1-rho) and
`Pr_{z in curve(u)}[ Delta(f, V) <= theta ] > l * eps`, then there exist D' subset D
with |D'|/|D| >= 1-theta and polynomials p_0..p_l agreeing with f_0..f_l on D'.

Mapping to Link 3:
* the rho-combined word over T batched traces is the degree-(T-1) parameterized
  curve h(z) = sum_{t<T} z^t f_t, so **l = T-1** - the same invariant
  relation_link3 enforces as NOT domain-derived;
* the **l*eps factor is the probability threshold** (Pr > l*eps, not Pr > eps);
* eps is Theorem 1.2's parameter (eps_U = n/q; or the closed-form eps_J).

This also settles the earlier open question: the calculator's `l_sum = 2*rounds`
is NOT this l. l here is the curve degree; l_sum sits in the commit-phase
approximation, where the exact Lemma 8.2 uses prod_i l^(i) (the product of fold
ratios) - which is what bci20_commit_error_exact carries.

Still missing, and stated as such: the implication from "the verifier accepts" to
the theorem premise (Pr > l*eps). The full tail opening and per-query fold
consistency are live and measured (febd14d4); the implication itself is not
written, so delta_conclusion_delivered stays False.
<!-- LINK3-DELTA-MAPPING-END -->
