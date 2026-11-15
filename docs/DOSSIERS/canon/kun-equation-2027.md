> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# KUN EQUATION — 2027 dossier

| | |
|---|---|
| Compiled | 2026-11-10 |
| Tier | canon |
| Sources | docs/DECISIONS/KUN-CONSTRAINT-SYSTEM.md — v2 body + Appendix B (the implementation brief, carried verbatim), read in full from disk 2026-11-10; HARMOS_MASTER_LEDGER_v1.6.md — D96, D97, D100 (read 2026-11-10), D92 §2 (al-Karaji, E2), D120 §5; PARAMETERS.md §7/§9 (read 2026-11-10); the founder's domain-knowledge order of 2026-11-09 (the frame). The KUN document and the ledger remain the sources of record; where they and this dossier disagree, they win. |
| Rule | dated + sourced or it does not exist |

## 1. What KUN is (the scope, as the brief states it)

- A zero-knowledge constraint system attesting: there exist a
  state |psi>, a mixed density matrix rho-hat, a left dual
  <phi|, and a record size Omega such that the discretised KUN
  operator acting on |psi> has residual below a public
  threshold tau (Appendix B §1).
- It IS a proof about a truncated, discretised system. It is NOT
  a proof about the continuous equation, not physical truth,
  not that the 16 free parameters are correct (Appendix B §1 -
  the three caveats, verbatim in substance).
- Status: IN BUILD - design complete (the v2 document),
  implementation not started; rung 7 of the PQ-100 ladder, the
  only rung that is this project's own invention (v2 header).
  PQ-100 today: 0 of 7, zero receipts, zero anchors (v2 §4).

## 2. The nine terms (Appendix B §6, none stubbed)

1. i hbar d/dt - the time term; with t frozen, constant hbar
   (D97: hbar/dt once dt is stated).
2. -hbar^2/2m nabla^2 - the kinetic/Laplacian term; 3-point
   stencil, coefficient hbar^2/(2mh^2) fixed, m a public
   constant.
3. hbar w0 |0><0| + hbar w1 |1><1| - the two-level projector
   term; diagonal, rows n in {0,1}.
4. hbar w_Sigma e^{-i H0 t/hbar} - the free-evolution term;
   precomputed constant pairs off-circuit.
5. hbar w_rho Tr(rho^2) - the purity term; sum of squares, one
   complex-mul per entry.
6. hbar w_S S(rho) = -hbar w_S sum_i lambda_i ln lambda_i - the
   entropy term; see sections 4 and 7.
7. 8 hbar delta(t-t0) sigma_1 - the kick; q_kun is the delta,
   fires on exactly one row (PARAMETERS §7, the brief §5/§6).
8. hbar(6g1+15g2+40g3+150s1+300s2+600s3+100a1+300a2) - the
   weight term; constant coefficients, merged with term 7's
   150 sigma_1 explicitly so no one "fixes" it.
9. (hbar/t_P) ln Omega - the universe's own term: Planck time
   and record size; Omega a public input, bit-decomposed, ln
   built from 64 precomputed constants, NO lookup table for
   Omega (a 2^14 table cannot index 2^64).
- Dimensional check: every term is J (cross-verification); term
  9 exceeds every other by ~10^36 - the reason for the shift
  (section 6).

## 3. Complex encoding as (re, im) pairs (Appendix B §2)

- Every complex quantity is a pair of advice cells (re, im);
   there is no sqrt(-1) in the field. Complex multiplication:
   (a+bi)(c+di) = (ac-bd) + (ad+bc)i - four multiplications,
   two additions, one gate. Conjugation (re, -im) is free.

## 4. Newton's identities replace the determinant (Appendix B §7)

- No in-circuit determinant. Lambda_i supplied as witness,
  constrained by Newton's identities: p_k = Tr(rho^k) uniquely
  determines the characteristic polynomial - al-Karaji's
  sums-of-powers lineage (E2, v2 §3.2); removes the degree-8
  determinant. Then ln lambda via lambda = 2^e f, lookup ln f
  in a 2^12 table (nearest point plus slack), add e ln 2.

## 5. Exact biorthogonality (Appendix B §8)

- The operator is non-Hermitian; a bare residual check admits
  spurious near-solutions. The constraint instead:
  <phi|K|psi> = E_res <phi|psi> with <phi|psi> = 1 normalised
  EXACTLY - an equality, not a nonzero check; assert_satisfied
  fails if <phi|psi> != 1.

## 6. The shifted residual (Appendix B §9)

- Prove [K(rho) - eps_P ln Omega]|psi> = E_res|psi>. Without
  the shift the residual is lost in float64 (eps_P ln 2 =
  5.888e8 J vs hbar w_S = 1.055e-27 J; ratio 7.78e-37 -
  cross-verification). Public inputs: E_res re/im, tau, Omega,
  commitments to |psi> and rho. Soundness: |res|^2 <= tau^2 as
  a range check - this replaces the convergence proof.

## 7. D96 - Klein and Fannes-Audenaert close the slack

- KLEIN: 0 <= S(rho) <= ln N; at N=4 the ceiling is ln 4 =
  1.386 - term 6 bounded above by a constant, not an
  assumption (ledger, D96 §1).
- FANNES-AUDENAERT (Audenaert 2007, sharp): |S(rho)-S(sigma)| <=
  T log(N-1) + h(T); rounding N^2 entries to k fractional bits
  gives T <= N^2 2^-(k+1) - the quantisation effect on term 6
  becomes a COMPUTED number (ledger, D96 §2).
- D96's own verdict: the "ln f slack is unbounded" defect is
  closed by two published theorems - "the slack is not a hole;
  it is an interval" (D96 §3).
- DISCREPANCY RECORDED, NOT ADJUDICATED: PARAMETERS §7 still
  lists "ln f lookup slack - UNVERIFIED - not bounded
  analytically" (read 2026-11-10). D96 says closed;
  PARAMETERS §7 says open. Both are carried here as written;
  the reconciliation is the founder's, not this dossier's.

## 8. D97 - the dt fix

- As written, term 1 carries J.s into an equation whose terms
  are J, and term 7's delta carries s^-1 into a dimensionless
  selector (ledger, D97 §1).
- The fix, one symbol: define dt. i hbar d/dt -> hbar/dt;
  delta(t-t0) -> q_kun/dt. The (8 hbar q_kun + 150 hbar)
  sigma_1 merge becomes dimensionally exact only with dt stated
  (D97 §§2-3).
- dt is unset in every document - a founder slot (PARAMETERS
  §7: UNVERIFIED - founder decision); it is one line once set.

## 9. D100 resolved by the brief

- D100 posed three decisions that were not the ledger's to
  make: composition, q_kun's firing count, and N (ledger, D100).
- The brief answers them: composition = the nine terms of §6,
  none stubbed (Appendix B; v2 §3.2 "the nine terms, none
  stubbed"); q_kun fires on exactly one row (PARAMETERS §7,
  the brief §5/§6); N=4 for v1, N=8 only after v1 passes
  (PARAMETERS §7, the brief §3). Until these were answered KUN
  was a specification, not a circuit (D100 §5).

## 10. The test plan (count discrepancy recorded)

- Appendix B §12 lists a TEN-row mandatory test table: golden
  vector N=4 residual 1e-12 accept; 1-ulp psi perturbation
  reject; dual normalisation 1+epsilon reject; pure state
  terms 5,6 still evaluate; Omega=1 gives ln Omega=0; negative
  lambda reject; lambda not summing to 1 reject; non-Hermitian
  rho reject; tau too small reject; all 16 parameters varied
  10 percent - no panic, only residual change.
- Appendix B §15 says "All 10 tests green"; the v2 document
  §3.2, D120 §5 and PARAMETERS §9 all say "the twelve mandatory
  tests". DISCREPANCY RECORDED: the brief's table has ten rows;
  the v2/D120/PARAMETERS naming says twelve. Both counts are
  carried with their sources; the founder names the canonical
  count. Either way the bar binds "until we succeed" (D120 §5).

## 11. KUN-PQ, rung 7 - the QROM-unconditional successor (v2 §3)

- What changes (v2 §3.1): KZG over BN254 -> FRI-based hash
  commitments; trusted setup/SRS 16.7 MB -> none, transparent;
  SHA-256 inside the layers -> SHA-384 minimum [SUPERSEDED by D140/D162: SHA-512] (classical 2^192
  collision, quantum 2^128 BHT); proofs ~150 KB at 2^128 without
  grinding, 99-149 KB at 2^112 with - the price of PQ, paid.
- What survives verbatim (v2 §3.2): the encoding canon, the
  nine terms, Newton's identities, exact biorthogonality, the
  shifted residual, off-circuit iteration with soundness from
  tau, the PQC hook, the test bar.
- The claim, with its sources (v2 §3.3): FRI compiled
  non-interactively via Fiat-Shamir (BCS) is unconditionally
  secure in the quantum random oracle model (ePrint 2023/1071);
  a STRONGER class than believed-hard lattice claims. Honest
  limits: designed INSIDE the proven Johnson-bound regime
  (BCI+20 Conjecture 8.4 stays a conjecture); production FRI
  exists (Starknet circle-FRI) but KUN-PQ at 2^12 rows with
  nine-term complex constraints is design-and-build work, not a
  download; proof size is the price.
- What the document does not claim (v2 §4): it does not break
  Shor - the problems Shor solves are simply not used; it does
  not claim rung 7 complete; the ladder is the claim (D120).
- Naming layer (v2 §3.4, Class A): al-Kashi stage (per-step
  bounds), al-Biruni stage (quantisation budget), Khayyam gate
  (rank), Thabit gate (interval provenance), ijma gate (two
  independent implementations agree).

## 12. Open items, stated rather than hidden

- The 16 parameters (gamma, sigma, alpha, omega) uncalibrated -
  founder slots, never a letter value (PARAMETERS §7; C20).
- dt, m, h: UNVERIFIED - founder decision (PARAMETERS §7; D97).
- The ln f slack: D96 closes it mathematically; PARAMETERS §7
  still lists it UNVERIFIED - the section 7 discrepancy stands
  until the founder reconciles.
- Cross-references: the Names-measured-two-ways layer and the
  two Records live in scientific-canon-2027.md (2.15) - this
  dossier does not restate them.

## 13. What this dossier does not say

- No physical claim; the three §1 caveats stand (Appendix B).
- No founder slot filled by an AI, including this one
  (PARAMETERS §11).
- No security number without its classical AND quantum values
  (2.3.4, C5) - all security figures above carry both.

## 14. Refresh contract

- Re-dates only when the KUN document, its ledger entries, or
  PARAMETERS §7 change - the monthly feed pass checks for that
  (live-feed-sources.md, 2.14).
- Tier: canon. Retrieval class: canon questions.