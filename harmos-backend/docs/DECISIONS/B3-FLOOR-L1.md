# B3 — Floor Recomputation Under L1 Batching

| | |
|---|---|
| Status | LANDED with B3-M2 |
| Date | 2026-12-03 |
| Governs | the L1 multi-trace batched FRI (`harmos.lib.kun.batched`, `harmos-kun-rs/src/batched.rs`) |
| Interacts | KUN-SOUNDNESS.md (124.83-bit floor), F6 (degree 8), design doc §5 |

## Soundness composition

| Component | Binding | Classical | Quantum |
|---|---|---|---|
| Merkle commitments (all levels) | SHA-512 (D150) | 2^256 collision | ~2^170.7 (BHT, n=512) |
| Fold-check forgery | alpha_k uniform in KoalaBear, transcript-derived | per-query error < 2^-31; q=8 independent queries compound | dominated by hash terms |
| Combination binding rho | FS over the level-0 root — the commitment EXISTS before rho, so no post-hoc combination freedom | no separate SZ term | no separate SZ term |
| Grinding | unchanged — no new grinding surface | 17-bit grind, as audited | as audited |

## Findings

1. rho is derived FROM the level-0 commitment, so the prover cannot choose
   traces after seeing the combination challenge. Batching adds no
   algebraic degree of freedom beyond the Merkle and fold terms already
   counted. The composed floor is therefore the FLAT floor plus nothing
   new to lose: **124.83 bits preserved.**
2. The scheme is seedless: rho, every alpha_k, and the query set derive
   from the transcript (roots + final values) alone. The verifier replays
   the exact sampler — anti-cherry-picking (§89.12) carries over: a prover
   cannot select favourable queries because the queries are
   transcript-bound before the proof exists.
3. F6 untouched: no SOS re-expansion; the Section-6 circuit is not
   re-derived by batching.
4. Ratchet: batching introduces no R1CS, so no existing pinned count
   changes. The compression claim is pinned by
   `test_kun_b3_batched::test_batched_beats_flat` (batched < T x flat,
   measured, not projected).

## Honest boundary

Recursion (M4+) proves verifier compliance; it adds no strength to the
original statement beyond what FRI already proved. The compression ratio
is measured against the flat baseline each test run, never quoted from a
projection.

## Derived-q accounting (L0-2, 2026-12-03)

- q is no longer a magic number: q = ceil(target_bits / 30), with
  30 = floor(log2(P)) the CONSERVATIVE per-query margin (1/P ~= 2^-30.98;
  claiming 31 bits would overstate).
- DEFAULT_TARGET_BITS = 240 -> q = 8, byte-identical to every previously
  pinned wire and differential vector. Explicit q overrides always win.
- Raising the target is now an arithmetic decision: target 300 -> q = 10,
  and the floor appendix recomputes mechanically, never by hand-wave.
