# KUN Verification Status

Last updated: 2026-12-29. Generated from executed tests, not claims.
Every number below was produced by a command run on the build box.

## What has been proven by execution

| Check | Plain words | Result |
|---|---|---|
| Full proof round trip (Q=20000) | A real proof was created and verified; three attacks were each caught: tampered final polynomial, swapped query index, substituted statement. | 4/4 PASS, 79.00s |
| GPU/CPU byte parity | CUDA sponge and Rust sponge produce identical output, 18/18 cases, 3.78-3.97x faster on GPU. | PASS |
| Oracle parity (KAT) | Python reference and production Rust agree byte-for-byte on known-answer vectors. | PASS (6144, 30208, 60160) |
| Statement binding | Every fold challenge binds statement hash + last root + level index. Audited line by line. | PROVEN |
| Avalanche | One input bit flip changes ~50% of output bits, measured over 32 pairs per rung. | 6144: 50.04%, 30208: 50.01%, 60160: 50.03% |
| Determinism | Same input hashed twice, byte-identical output. | PASS |
| Size-sweep differential | Oracle-vs-Rust byte equality across 10 sizes x 3 rungs. | PENDING: first full run | |
| Throughput | 64 MB through each rung. | 128.99 MB/s over 67108864 bytes in 0.4961s;86.05 MB/s over 67108864 bytes in 0.7437s;62.83 MB/s over 67108864 bytes in 1.0187s; |

## What is NOT yet tested (the honest gap list)

| # | Gap | Plain words | Status |
|---|---|---|---|
| 1 | Size-sweep differential | Oracle-vs-Rust across rate boundaries and 1 MB. | CLOSING: sweep written, first executed run pending. |
| 2 | Parallel determinism | Rayon Merkle build vs serial, byte-for-byte, not yet verified. | OPEN |
| 3 | Merkle stress at scale | Deep tree, every leaf path opened, one byte flipped, rejection proven. | OPEN |
| 4 | Fuzz targets | KUN-313 is a scaffold. No fuzzer has touched parsers, verifier, or sponge. | OPEN |
| 5 | Cryptanalysis | The 20053.33 sponge ceiling is a conjectured generic bound. No invariant-subspace sweep, differential, linear trail, or algebraic degree analysis on the 1880-lane sponge. Week-1 agenda. | OPEN |
| 6 | Lower-rung statement binding | fri10000 and fri2000 still use 2-arg alpha_of; statement substitution unbound on those rungs. | OPEN |
| 7 | Conformance re-run | KUN-12 twelve checks never re-run since the widening; last known 10/12. | OPEN |
| 8 | H2a + benchmark records | W11 (Fiat-Shamir reduction with explicit L) and W12 (benchmark record) do not exist. FS entropy term HEURISTIC until H2a closes. | OPEN |
| 9 | Machine-checked KT proofs | KT-1 proximity and KT-3 ladder cone have no machine-checked proofs. | OPEN |
| 10 | Audit triage | The 271-failure audit report (dev/kun/audit_report.json) is untriaged: 221 test gaps, 10 determinism, 1 dead code, 1 unsafe in cuda.rs. | OPEN |
| 11 | Stale doc formulas | SECURITY.md section 6 shows W2304-era figures; section 7 fs_alpha row not updated; HANDOFF/ARCHITECTURE ledger formulas still old min(C,n)/3 without rate. | OPEN |

## Soundness ledger (three columns, never merged)

| Term | Value | Grade |
|---|---|---|
| FRI proven (Thm 3.3, ell=5001, eta=1, rho=1/16, n=2^17) | 1625.7 bits | PROVEN, stands on prior art |
| Sponge collision ceiling (1880 lanes, 120320-bit state) | 20053.33 | CONJECTURED |
| Published quantum (challenge space) | 20001.07 | ACCOUNTING |
| Ladder max Q=100000 ceiling | 100010.67 | CONJECTURED |
| Ladder max Q=100000 published | 100004 | ACCOUNTING |

## Rung build status

| Rung | Lanes | Rate | Status |
|---|---|---|---|
| Q=2000 | 192 | 768 B | BUILT, CPU-only (no CUDA sponge for 6144) |
| Q=10000 | 944 | 3776 B | BUILT: cloned from the verified 60160 structure, differential 10/10, KAT green |
| Q=20000 | 1880 | 7520 B | BUILT, GPU parity, 79s round trip |
| Q=50000 | 4688 | - | Generator only, no module |
| Q=100000 | 9376 | - | Generator only, no module |
| Micro (Q=64) | - | - | Not started |
| Max (ell=61688) | - | - | Not started, ~26 GB deduped proofs expected |

## The four concerns

1. Soundness: the three-column ledger above. 1625.7 bits PROVEN, 20053.33 CONJECTURED, 20001.07 ACCOUNTING. Never merged.
2. Speed: 128.99 / 86.05 / 62.83 MB/s on the 6144 / 30208 / 60160 rungs, 64 MB measured. Q=20000 round trip 79.00s.
3. Attack surface: KUN-313 is a scaffold. No fuzz targets, no cryptanalysis run yet. The gap list above is the honest map.
4. Audit readiness: every pin move is recorded in a commit message with its evidence. The 271-failure audit report is untriaged (gap 10).

## Papers: separate, but one programme

KUN is one programme with four divisions, not four papers. KUN-1 is the proof system and the citation root. KUN-12 is the conformance factory (twelve checks, NOT_BUILT never PASS). KUN-313 is the attack layer (red team, fuzzing, adversary-in-CI; currently scaffold). KUN-50000 is the evidence chain (ledger, receipts, anchors). No fifth layer. The soundness ledger, the verification status, and the gap list below are the single source of truth across all four.

## Honesty rules

- Every number is labeled PROVEN / CONJECTURED / ACCOUNTING / HEURISTIC / OPEN.
- The three ledger columns are never merged.
- The gap list is the product's credibility, not an apology.
