# KUN — Roadmap

**Papers: separate, but one programme.** KUN-1 is the core paper and the citation root; KUN-12, KUN-313 and KUN-50000 quote its figures; the resubmission is KUN-1.

**The four concerns.** Soundness alone is not the goal. Every figure is published only when it is sound, fast, accurate and secure at the same time, and every claim is backed by an SRE-grade result a third party can reproduce.

## 1. The rung ladder

Generator output from `profile_scale.profile_for(Q)`. The admissible degree is the smallest divisor of `FP-1 = 3*2^30` divisible by 4 that is at least the required degree.

| Q | q | n0 | degree required | degree admissible | lanes | capacity | squeezes | quantum | state |
|---|---|---|---|---|---|---|---|---|---|
| 2000 | 501 | 512 | 128 | 128 | 192 | 6144 | 1 | 2004.0 | built, 12 of 12 |
| 10000 | 2501 | 4096 | 634 | 768 | 944 | 30208 | 1 | 10004.0 | built, 12 of 12 |
| 20000 | 5001 | 8192 | 1267 | 1536 | 1880 | 60160 | 1 | 20001.07374449058 | built, round trip green 79.0s, statement-bound alpha |
| 50000 | 12501 | 16384 | 3167 | 4096 | 4688 | 150016 | 1 | 50004.0 | arithmetic only |
| 100000 | 25001 | 32768 | 6333 | 8192 | 9376 | 300032 | 1 | 100004.0 | arithmetic only |

`claimable` is false on every rung. The obligations H1, H2a, H3 and G11 to G13 are open.

## 2. What is built

| layer | state |
|---|---|
| sponge | W2304, W6144, W30208, W60160 (1880 lanes, rate 60160, one squeeze), all with the stride ladder |
| fields | degree 11, 34, 128, 254, 768, 1536 |
| Merkle | 6144, 30208, 60160 |
| FRI | 2000, 10000, 20000 in Rust; 20000 round trip green 78.2s |
| transcript | canonical order, H2a enforced by execution |
| ledger | union bound in log space, profile cap |
| factory | emitter, manifest, twelve checks |
| attack layer | KUN-313 scaffold: boundary test, corpus pending (W17) |
| evidence chain | does not exist |

## 3. The work register

Every item has an owner, a gate and an evidence file. An item without a gate is a wish.

| id | work | layer | gate | evidence |
|---|---|---|---|---|
| W1 | public API in `kun/__init__.py` with explicit exports | KUN-1 | every public name resolves and is documented | `tests/test_public_api.py` |
| W2 | independent verifier that does not link the prover | KUN-1 | verifies a proof produced by a separate process | `tests/test_independent_verifier.py` |
| W3 | published test vectors | KUN-1 | a third party can check them without the prover | `dev/vectors/` |
| W4 | CI in the KUN repo | all | lint, test, rust, gate, docs | `.github/workflows/` |
| W5 | wire format specification | KUN-1 | a verifier can be written from the document alone | `docs/WIRE.md` |
| W6 | packaging on PyPI and crates.io | all | `pip install kun` and `cargo add kun` work | release |
| W7 | policy documents: disclosure, licence date, export, ZK statement, limitations | all | each exists and is linked from the README | `docs/POLICY.md` |
| W8 | emitter generates modules, not only the manifest | KUN-12 | a new rung is emitted and passes twelve of twelve | `dev/kun/rung_conformance.py` |
| W9 | reproducibility package for the paper | KUN-1 | every figure regenerates from the commands | `dev/reproduce.sh` |
| W10 | `fri20000.rs` | KUN-1 | check 8 and check 11 pass for Q=20000 | `rust/src/fri20000.rs` |
| W11 | H2a record for Q=20000 | KUN-1 | `enforced_at_verification` true | `dev/kun/h2a_order_20000_record.json` |
| W12 | benchmark record for Q=20000 | KUN-1 | prove, verify, compact and opened bytes | `dev/kun/kun20000_benchmark_record.json` |
| W13 | Chai-Fan proven column in the ledger | KUN-1 | generator prints PROVEN and CONJECTURED | `kun/fri_config.py` |
| W14 | sponge rate citation | KUN-1 | the quantum ceiling is decided | `docs/SECURITY.md` |
| W15 | `kun-attack/` scaffold | KUN-313 | boundary test: never imported by KUN | `kun-attack/tests/test_boundary.py` |
| W16 | evidence chain and claim board | KUN-50000 | a figure traces to a generator | `kun-ledger/` |
| W17 | red team corpus: wrong witness, malformed proof | KUN-313 | every entry is rejected | `kun-attack/corpus/` |
| W18 | timing harness | KUN-313 | the constant-time claim is measured | `kun-attack/timing/` |
| W19 | move the five fuzz targets | KUN-313 | each runs clean for a fixed budget | `rust/fuzz/` |
| W20 | pyo3 upgrade to >= 0.29 | all | both advisories clear | `Cargo.lock` |
| W21 | integration guide | all | a consumer can depend on KUN in one page | `docs/INTEGRATION.md` |
| W22 | satellite documents | all | `verify_docs.py` passes on each | `docs/` |

## 4. The build order

1. W1 public API, because everything else depends on the contract.
2. W2 independent verifier, because it is the reason the library exists.
3. W3 test vectors, because they make the verifier checkable.
4. W4 CI, so none of the above rots.
5. W5 wire spec and versioning, before anyone depends on the format.
6. W6 packaging, so it can be installed.
7. W7 policy, before publication.
8. W8 emitter module generation, so the factory is real.
9. W10 to W12, so Q=20000 reaches twelve of twelve.
10. W13 and W14, so the published figure is proven.
11. W15 to W19, the attack layer.
12. W16, the evidence chain.
13. W9, the reproducibility package, before submission.

## 5. The gates

| gate | what it refuses |
|---|---|
| conformance | a rung that is not twelve of twelve |
| docs | a document whose figures do not match the code |
| ledger | a published figure whose binding term is not proven |
| boundary | a KUN module that imports a consumer |
| supply chain | a dependency with an open advisory |

## 6. The paper schedule

| order | output | depends on |
|---|---|---|
| 1 | KUN-1, the resubmission | W13, W14, W9 |
| 2 | KUN-50000 | W16 |
| 3 | KUN-313 | W15 to W19 |
| alongside | KUN-12 note | W8 |

## 7. The test expansion plan

The target is not a file count. The target is **5000 test functions across roughly 300 files**, with property-based and fuzz coverage carrying the volume. A file with one test is not a test file, it is a placeholder.

| family | files | functions | what it proves |
|---|---|---|---|
| per-module contract | 107 | 1070 | every module's public surface, positive and negative |
| property-based | 30 | 3000 | field axioms, round trips, convolution, fold linearity, Merkle binding, generated by hypothesis |
| differential | 20 | 400 | python oracle against rust mirror, per primitive |
| tamper | 20 | 400 | every bit flip on a small proof, every truncation, every reorder |
| boundary | 10 | 200 | 0, 1, p-1, p, max log size, max proof size |
| conformance | 5 | 60 | the twelve checks across five rungs |
| integration | 10 | 100 | end to end, prover in one process, verifier in another |
| fuzz | 10 | corpus | parsers and verifiers under hostile input |
| timing | 5 | 25 | constant-time paths, dudect style |

That is about 217 files and 5255 functions on top of the 142 that exist. The order is:

1. **per-module contract**, because it finds the undocumented and the untested first.
2. **property-based**, because it finds the edge cases a human does not think of.
3. **tamper**, because it proves the verifier rejects.
4. **differential**, because it proves the mirror matches the oracle.
5. **boundary**, because it proves the limits are enforced.
6. **integration**, because it proves the pieces compose.
7. **fuzz and timing**, because they need the harnesses that do not exist yet.

**The rule that keeps the count honest.** A test that cannot fail is not a test. Every test in this plan must have a mutation that makes it fail, and the mutation runner (W4) proves it. A suite of 5000 tests that all pass on a broken build is worse than 100 that bite.

## 8. The theorem programme as work items

The four theorems in `SECURITY.md` section 9 are the critical path. Nothing is published as proven until they close.

| id | work | gate | evidence |
|---|---|---|---|
| W23 | KT-1: the proximity constant c_K at KUN's distance, domain and field | a mapping document assigns n, R, delta and \|F\|; the gap is proven there; the deep step is proven; the batching reduction carries the full element; L is explicit | `docs/KT1.md` plus a machine-checked proof or a referee report |
| W24 | KT-2: the sponge rate-sizing rule | the rate question is settled with a citation; min(r,c) is sized at 3 times the target | `docs/KT2.md` |
| W25 | KT-3: the ladder induction | the cone reaches the full state in one round, proven by induction over the fixed order | `rust/src/wide_digest*.rs` proof or a Lean 4 development |
| W26 | KT-4: the union-bound lemma | published <= min(term) and the log-space computation are proven | `tests/test_ledger_union_bound.py` |
| W27 | the ledger refuses to print a published figure without a closed theorem | a generator call with an open binding term exits nonzero | `kun/fri_config.py` |
| W28 | the statement hash is the first transcript element | a proof for another statement is rejected | `tests/test_statement_binding.py` |
| W29 | the twenty missed threats as tests | each row in `SECURITY.md` section 14 has a test | `tests/test_threats_*.py` |
| W30 | KUN-313 as the automated adversary in CI | the adversary harness runs on every commit | `.github/workflows/attack.yml` |
| W31 | KUN-50000 as the tamper-evident evidence log | roots are consistent across restarts and clients | `tests/test_evidence_log.py` |

## 9. The quantum ceiling, stated as a decision

| bound form | W6144 | W30208 | W60160 | consequence |
|---|---|---|---|---|
| min(n,C)/3 | 2048 | 10069.33 | 20053.33 | the figures printed today |
| min(n,r,C)/3 | 170.67 | 170.67 | 170.67 | every quantum figure collapses |

The rate is 512 bits on W2304, W6144, W30208. W60160 was widened to rate 60160 bits (940 lanes, 1880 total), so its ceiling under min(n,r,c)/3 is 20053.33. The lower rungs are NOT widened: Q=2000 (rate 512) and Q=10000 (rate 512) still collapse to 170.67 under the rate-entering bound. Q=2000 needs min(r,c) >= 6012 bits (94 lanes rate); Q=10000 needs 469 lanes rate. Until those are widened, their quantum figures are 170.67, not 2004/10004.

W24 decides this. Until it closes, no quantum figure is published, and the classical figures are unaffected because they use min(C,n)/2.

## 10. Q=20000 status

| item | state |
|---|---|
| wide_digest60160 | built, 5 Rust tests, KAT parity against the oracle |
| ext_field1536 | built, 5 Rust tests, Capelli certified at import |
| merkle60160 | built, 5 Rust tests, merkle30208 API, KUN prefix |
| fold1536 | built, 3 Rust tests |
| challenge_sites1536 | built, 5 Rust tests, 512-bit rejection by overflow |
| fri20000_verify | built, parallel across queries, alphas cached per level |
| fri20000 | built, round trip ignored by default |
| profile_kun20000 | built, constants from the generator |
| conformance | 10 of 12 before the Rust layer, re-run pending |
| H2a record | missing, W11 |
| benchmark record | missing, W12 |

## 11. The advisor corrections as work items

W32. The level schedule. Implement the 21-level schedule in the CPU and CUDA
ladders, with the snapshot for level one. The parity tests are the guard. State:
the CUDA side is green, 18 of 18, FIRST_DIFF None, ONE_ROUND_FIRST_DIFF None.
The CPU side is the serial reference and stays.

W33. The quantum ceiling decision. The rate enters the bound, so the ceiling is
170.67 at 512-bit rate. Decide: reduce the target to 170.67, or raise the rate
to 60159 bits (1880 lanes). This is a founder decision.

W34. The proven column. Print rho, delta, R and n for the rung, then the
Chai-Fan proven column. The per-query constant depends on delta and is not 4.

W35. The GPU kernel design. The level schedule makes the sponge a batched,
latency-hiding workload. The design is one block per batch of hashes, each state
in shared memory, one thread per lane. No measurement exists yet.

W36. The verify improvements. The level schedule, deduplication of
authentication paths across queries, and vectorisation within a level. All three
leave the transcript byte-identical.
