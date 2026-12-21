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
