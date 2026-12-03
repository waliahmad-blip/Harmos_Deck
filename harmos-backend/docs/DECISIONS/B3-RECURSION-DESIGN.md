# B3 — Recursive Proof Compression: Design

| | |
|---|---|
| Status | DESIGN — M0 (profiler + this document) landed; M1+ gated on the measured baseline |
| Date | 2026-12-03 |
| Governs | all B3 milestones |
| Interacts | KUN-SOUNDNESS.md (124.83-bit floor), F6 (SOS degree 8), constraint ratchet (5803/458 at d=7), A7 (Blake3 inner Merkle), docs/FRI.md |
| Discipline | measure before building; the floor is re-derived, never assumed; existing pinned counts are additive-only |

## 1. Objective

Reduce the shipped proof size of the KUN-PQ system without weakening the
124.83-bit soundness floor, violating the F6 degree-8 ruling, or mutating
any existing pinned constraint count. Compression is staged: cheap wins
first, true recursion last.

## 2. Measured baseline

Harness: `dev/kun/profile_fri_proof.py` (landed with this document). It
censuses `harmos.lib.kun.fri`, attempts proof generation by replaying
literal arguments harvested from the module's own tests and by
signature-guided synthesis, then accounts proof bytes per top-level
component.

Persistent baseline: `dev/kun/b3_baseline.json`. The census lands even in
CENSUS-ONLY mode; M1's first act is pinning the harness to the real entry
point so `mode: PROFILED` is achieved and the byte table is authoritative.

Rule: no B3 milestone above M1 merges against estimated numbers.

## 3. Anatomy of the flat FRI proof

With degree D, folding factor f, domain N0, q queried positions:

- rounds r = ceil(log_f D); domain shrinks N_i = N0 / f^i
- commitments: r x 64 B (SHA-512, D150)
- openings: q positions x r rounds x leaf_i, where leaf_i carries the f
  evaluations needed to check the fold
- authentication paths: at most q x r x log2(N_i) x 64 B before sibling
  dedup — historically the dominant term
- final polynomial: (D / f^r + 1) coefficients x 4 B (KoalaBear < 2^1^ —
  field elements serialize in 4 bytes; the profiler's 8-byte int estimate
  is deliberately conservative)
- Fiat-Shamir transcript bytes: challenges, domain separators

## 4. Compression levers, ranked by win over risk

| # | Lever | Expected win | Risk | Stage |
|---|---|---|---|---|
| L1 | Multi-trace batching: one FRI over a random linear combination of all section witness columns | divides per-trace commitment + path overhead by the trace count; the composition chain (spectral -> power sums -> Newton -> eigenpair -> SOS) emits several committed traces | combo challenge adds kappa bits to the transcript — counted in the floor; Schwartz-Zippel on the combination | M2 |
| L2 | Folding factor 4:1 instead of 2:1 | halves round count -> halves commitments and path chains | leaf carries 4 evals; verifier field work per position rises; net effect measured, not assumed | M3 |
| L3 | Auth-path sibling dedup across nearby query indices | modest (shared ancestors) | path verification logic branches — differential-tested | M3 |
| L4 | Verifier arithmetization: leaf-hash, path, and fold checks as R1CS | enables recursion | SHA-512 in-circuit is the cost center; A7 (Blake3 inner Merkle) interacts — any inner-hash change is a committed-layer change and obeys test-14 cross-field discipline | M4 |
| L5 | Accumulation (STIR/Nova-style): fold the verifier instance round-by-round instead of one deep recursion | keeps inner circuits small; composes cleanly with the ratchet | accumulation soundness is a fresh analysis — new appendix before it ships | M6 |

## 5. Soundness composition (the floor is re-derived, never assumed)

- Flat floor today: 124.83 bits (17-bit grinding,
  docs/DECISIONS/KUN-SOUNDNESS.md).
- L1 adds the combination challenge: +kappa bits of Schwartz-Zippel room,
  but the floor recomputation is mandatory before M2 merges.
- L4/L5 compose outer and inner soundness by union bound:
  eps_total <= eps_outer + eps_inner; the pair must keep the total at or
  above 124.83 bits. Grinding inside an inner proof adds its grind bits to
  the transcript accounting.
- The verifier replays Fiat-Shamir challenges inside the circuit — the
  sampler is transcript-bound, so the circuit checks exactly the sampled
  positions; anti-cherry-picking discipline (HANDOFF §89.12) carries over.

## 6. F6 interaction

The SOS degree-8 expansion (300-800 gates, advisor §85.4) is the seed
budget for the recursion's inner circuit. The inner circuit verifies the
Section-6 checks without re-expanding beyond degree 8; a violation is an
F6 escalation, which requires a recorded degree-8 failure and a new signed
ruling — never a silent parameter bump.

## 7. Ratchet interaction

New B3 modules pin their own constraint counts. The existing 15 pinned
counts (5803 mult / 458 linear at d=7) are additive-only: no existing
count may change. The ratchet aggregate grows; the per-module pins are
new rows.

## 8. Build order

| M | Deliverable | Gate |
|---|---|---|
| M0 | profiler + this document (landed) | harness tests green |
| M1 | harness pinned to the real FRI entry point; PROFILED baseline committed | byte table authoritative; fourteen still green |
| M2 | L1 multi-trace batching, Py+Rust, differential | floor recomputation appendix; differential byte-identical; ratchet extended |
| M3 | L2 folding-factor decision (measured) + L3 path dedup | measured win or honest rejection recorded |
| M4 | FRI verifier arithmetization as R1CS modules | differential Py<->Rust; inner-hash ruling recorded if A7 lands first |
| M5 | one-level recursion: inner proof of the outer verifier | composed-floor appendix; fourteen green |
| M6 | accumulation loop + final compression report vs baseline | end-to-end differential; compression ratio reported against dev/kun/b3_baseline.json |

## 9. Honest boundaries

- Recursion proves verifier compliance; it adds no strength to the
  original statement beyond what FRI already proved.
- The compression ratio is measured against the flat baseline, never
  quoted from a projection.
- An inner hash different from SHA-512 changes the committed layer — it
  is a protocol change, not an optimization, and follows the A7/test-14
  discipline.
- The descent remains a heuristic; certificates remain the proof.
  Recursion does not change that.

## 10. Open items for the Founder

- None blocking M1-M3. L4's inner-hash choice (stay SHA-512 vs adopt A7
  Blake3) benefits from a ruling before M4; default is stay-SHA-512 until
  A7 lands.
