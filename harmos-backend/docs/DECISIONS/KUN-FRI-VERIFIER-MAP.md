# KUN-FRI-VERIFIER-MAP — backward trace of one accepted proof

Generated: 2026-12-08, per advisor addendum (first experiment).
Method: deterministic fixture through the PRODUCTION verifier path,
every claim backed by file:line from the actual source read this turn.

## Q1 — Which oracle is actually tested?

- Constraint/accumulation field: `P` (imported at batched.py; KoalaBear 2130706433).
- Evaluation domain: n0 = power-of-two leaf count per level (batched.py `_query_indices(n0, q, transcript)`); leaves are per-column trace commitments (`_leaf0([traces[t][i] for t in range(T)])`).
- Degree bound: the batched layer commits TRACE COLUMNS and folding levels, not a single polynomial degree; the degree question transfers to the R1CS reduction (K5 item: actual enforced degree UNIDENTIFIED — carried as an open hypothesis, not assumed).
- Tie to the six-section statement: `witness_from_query(pr, qp, alphas)` (batched_r1cs.py:183) derives the witness from a REAL BatchedProof query; `recursion.verify_inner` then checks the witness against the statement's own FS-derived alphas (`alphas_fs` check) and constraint satisfaction (`satisfy(L2, cs, witness)`).

## Q2 — Is the P <-> FP split on the ACCEPTING path?

- batched.py imports from fri modules: NO (grep over full source, this turn)
- The production accepting path (batched prove -> batched_verify -> recursion.verify_inner) runs ENTIRELY over KoalaBear P with its own domain-tagged sha512 Merkle layers (`_h`, `_leaf0`, `_leafk`, `merkle_levels`). The FP=3221225473 FRI (`fri.py`) is a STANDALONE harness: no production caller imports it on the accepting path (caller map, turn 8 Section 1).
- VERDICT per the advisor's stop rule: the differing-characteristic FRI is OUT OF SCOPE for the production claim. The sourced Theorem 3.3 application must therefore target the BATCHED layer's own structure (a Merkle-based folding chain over P), OR the production path must adopt the FRI layer with an explicit checked relation linking its polynomial to the KoalaBear computation. Neither is assumed here.

## Q3 — What is committed before each challenge?

- Commit order (batched.py prove path): per-level stacks are built FIRST (`merkle_levels` over leaf0/leafk at lines ~239, ~253), THEN `_query_indices(n0, q, transcript)` derives query positions from the transcript (line ~157), THEN the proof's query chains are assembled (`QueryProof`/`LevelQuery`, lines ~175-274).
- Challenge derivation: `kb._challenge(b'kun/batch/alpha', roots[k], k.to_bytes(4,'big'))` (recursion.py:89,141) — alphas are FS-bound to the committed roots, and `verify_inner` RE-DERIVES them (`alphas_fs` check) rather than trusting the statement's copy.
- Query count: `batched_verify` enforces `len(pr.queries) != pr.q -> 'query_count'` (batched.py:285-286). The DECLARED q travels in the proof; what the transcript binds is the INDICES. The 32-vs-33-vs-40 question resolves to: the production layer enforces consistency, not a specific count — the count is a profile parameter (exactly the advisor's calculator shape).
- Terminal check: final values are committed (`fin_stack` line ~298) and checked inside the query chains; the terminal DEGREE is not separately declared (open item, carried).

## Q4 — Is there a genuine out-of-domain (DEEP) check?

- grep 'out.of.domain|ood|deep' over batched.py: 0 hits (NONE).
- VERDICT: NO out-of-domain sampling step exists in the production verifier. Query indices are IN-DOMAIN positions of the committed layers. Per the advisor's stop rule: this rules out theorem variants that REQUIRE a DEEP step (C2 territory) — it does NOT block C1 analyses of plain FRI/folding-chain proximity.

## Q5 — Where does statement falsity imply oracle distance / checked failure?

- Chain: a false six-section statement -> either the witness fails `satisfy(L2, cs, witness)` (recursion.py, constraints check), or the FS alphas mismatch (`alphas_fs`), or the committed folding levels disagree with the claimed nv/cb bindings (`nv_bind{k}`, `cb_bind{j}`).
- Distance implication: the batched layer authenticates leaf VALUES along query chains (`_verify_path` with SIDE_L/SIDE_R orientation, batched.py:89-98) and checks per-level folding consistency; a prover whose oracle is far from the committed folding chain fails the path or level checks. The IMPLICATION 'falsity -> oracle far from the LOW-DEGREE polynomial' is the step that requires the degree story (Q1 open item) — recorded as the map's principal open link, matching the advisor's warning that FRI can certify proximity to the WRONG polynomial.

## Stop-rule application (advisor's own rule)

- Item 2 (P<->FP on accepting path): RESOLVED — FP FRI is out of scope; production is P-native. No fix required; scope corrected.
- Item 5 (falsity -> distance): PARTIAL — constraint/FS/bindings checks exist; the degree-bound leg is open (K5 item). FIX BEFORE increasing queries: the degree-binding work (turn 15/16) is the prerequisite line.
- Item 4 (OOD): MISSING — rules out DEEP-requiring variants (C2), permits C1.
- CONSEQUENCE: C1 (proximity-gap-style analysis of the UNCHANGED batched folding chain over P) is the admissible research lane; C2 (KUN-DEEP-EXP) is deferred until the degree leg is closed and a pre-implementation calculation justifies it.

## Artifact provenance

- Generated from source read + module load this turn; deterministic fixture path: batched prove -> batched_verify -> recursion.verify_inner.
- Advisor directive: docs/DECISIONS/KUN-ADVISOR-REVIEW-3-ADDENDUM-FRI-PATH.md

<!-- M5-D3-WIRE-BEGIN -->
## M5 verifier-path note

For a serialized BatchedProof, the round-root section contains only the final
root. The verifier derives `r` from `n0 = final_size * f^r`, checks the final
root against the Merkle root of `final_values`, and then verifies per-query
fold chains against `qp.chain_roots`. Earlier global `round_roots[0..r-2]` are
not part of the wire and are not trusted. See
`docs/DECISIONS/KUN-M5-D3-WIRE-REDESIGN.md`.
<!-- M5-D3-WIRE-END -->

<!-- E1E2E3-VERIFIER-PATH-BEGIN -->
## E1/E2/E3 verifier-path note

After M5, the serialized BatchedProof wire carries only the final round
root. E1/E2 sourcing must now map external FRI proximity theorems to the
current verifier path and CURRENT parameters. E3 figure assembly remains
blocked; no end-to-end I300 figure is established.
<!-- E1E2E3-VERIFIER-PATH-END -->

<!-- A2-VERIFIER-PATH-NOTE-BEGIN -->
## A2 verifier-path note

The A2 wide-digest benchmark does not alter the production verifier path.
The serialized BatchedProof wire still carries only the final round root
after M5, and r is still derived from domain shape.
<!-- A2-VERIFIER-PATH-NOTE-END -->

<!-- Q300-CLOSEOUT-VERIFIER-BEGIN -->
## Q300 closeout verifier-path note

The Q300 closeout dossier does not alter the production verifier path.
The M5 final-root-only serialized BatchedProof wire remains authoritative.
<!-- Q300-CLOSEOUT-VERIFIER-END -->
