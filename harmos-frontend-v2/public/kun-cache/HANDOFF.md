# KUN — COMPLETE HANDOFF

**Papers: separate, but one programme.**

1. **Different claims, different reviewers.** A cryptographer reviewing KUN-1 does not want to read a tool paper about the attack layer, and a security reviewer does not want to audit a soundness proof. Mixing them gets both rejected.
2. **The core paper is the citation root.** KUN-12, KUN-313 and KUN-50000 all quote KUN-1's figures. If KUN-1 is not settled, the other three have nothing to cite.
3. **The resubmission is KUN-1.** That is the paper that must lose every reference to the previous project and stand on the proof system alone.

**The four concerns.** Soundness alone is not the goal. Every figure in this document is published only when it is sound, fast, accurate and secure at the same time, and every claim is backed by an SRE-grade result that a third party can reproduce from the commands in `TESTING.md`. A number that is sound but slow is not shipped. A number that is fast but unproven is not published. A result that cannot be reproduced by someone outside this project is not a result.

Version 1.0, 2026-12-28. Extracted from the parent tree at commit `f4fefea`. Package at `/data/Omen/AI_Projects/kun`.

---

## 1. What KUN is

KUN is a transparent proof system. It proves that a computation was done correctly, without a trusted setup and without revealing the witness. It is built from four things: a wide sponge, a family of extension fields, a Merkle commitment layer, and FRI. On top of those sits a ledger that decides what may be published.

KUN is not an application. It has no receipts, no HTTP, no database, no marketplace. It is a library that any project can depend on.

## 2. The four layers

| layer | what it is | the claim it makes | audience |
|---|---|---|---|
| **KUN-1** | the proof system: sponge, extension fields, Merkle, FRI, transcript, ledger | soundness, and the published figure | cryptographers |
| **KUN-12** | the conformance factory: emitter, manifest, twelve checks | a rung cannot be registered half-dressed | engineers, reviewers |
| **KUN-313** | the attack layer: offence and defence | the system survives an adversary and can answer one | security researchers |
| **KUN-50000** | the ledger and evidence chain: accounting, claim board, receipts, anchors | every published figure is traceable to a generator | auditors, compliance |

There is no fifth layer. The verifier belongs to KUN-1, the deployment and API belong to KUN-50000, and the fuzzing and red team belong to KUN-313.

## 3. The philosophical grounding (METHOD register)

KUN is named from **Kun Fayakun**, "Be, and it is" (36:82, 2:117). The founder works in the tradition of the Sufi metaphysicians, and the method of this project is drawn from that tradition. It is recorded here because it shapes how the work is done, not because it is evidence for any cryptographic claim.

- **tahqiq over taqlid.** A number is accepted only when it is realized in code and printed by a generator. Imitation of authority is not proof.
- **the barzakh.** The ledger is a barzakh: three terms meet, and none may silently become the whole. The published figure is the union bound over all three, never the minimum presented as if it were the only term.
- **la takrar fi'l-tajalli.** No repetition in self-disclosure. This is why query indices are sampled distinctly, and why a repeated index is a rejection, not a rounding.
- **the 28 letters.** One symbol, one meaning. `q_p`, `t` and `QUERY_CAP` are three different things and are never conflated.
- **the numbers tradition.** Abjad numerals assign values to the 28 Arabic letters; `bismillah al-rahman al-rahim` is 786 and `Allah` alone is 66. The founder holds that the numerical knowledge of the early Muslim scientists and Sufis was deeper than what survives, and that this project is a continuation of that inquiry.

**Honest boundary.** Huruf letter-numerology is a later tradition (Fazlallah Astarabadi, 1340 to 1394) and is not Ibn Arabi's method. None of section 3 is evidence for a cryptographic claim. The two registers never mix.

## 4. The one rule

Two registers, never mixed:

- **METHOD**: philosophical, in the tradition above.
- **MEASUREMENT**: what a machine prints.

No sentence from METHOD is evidence in MEASUREMENT. A figure is published when a generator prints it **and** the binding term is proven. A generator printing a conjectured figure is not sufficient; that mistake produced the 1040 that had to be withdrawn.

## 5. The numbers hierarchy

| symbol | meaning | enters |
|---|---|---|
| `q_p` | proof queries | `eps_prox = 8*q_p` |
| `t` | adversary oracle queries, 2^16 | `eps_FS = d*log2(FP) + g - log2(t)` |
| `QUERY_CAP` | max accepted proof queries | `eps_commit -= 2*log2(QUERY_CAP)` |
| `C` | sponge capacity | `capacity/2` and `capacity/3` |
| `n` | digest output bits | `min(C,n)/2` and `min(C,n)/3` |
| `d` | extension degree | `challenge_bits = d*log2(FP)` |
| `g` | grinding bits implemented, 0 | `eps_FS` |
| `L` | QROM loss, open | `(FS-L)/2` |

## 6. The ledger

published = -log2( 2^-eps_prox + 2^-eps_FS + 2^-eps_commit )
quantum = min( 4*q_p , (FS - L)/2 , min(C,n)/3 )

The union bound is computed in log space with a shift by the minimum, so no term underflows and none is silently dropped. The minimum is a label, never the published figure.

## 7. The profiles

Generator output from `profile_scale.profile_for(Q)`, not typed:

| Q | q | n0 | degree required | degree admissible | lanes | capacity | squeezes | quantum |
|---|---|---|---|---|---|---|---|---|
| 2000 | 501 | 512 | 128 | 128 | 192 | 6144 | 1 | 2004.0 |
| 10000 | 2501 | 4096 | 634 | 768 | 944 | 30208 | 1 | 10004.0 |
| 20000 | 5001 | 8192 | 1267 | 1536 | 1880 | 60160 | 1 | 20001.07374449058 |
| 50000 | 12501 | 16384 | 3167 | 4096 | 4688 | 150016 | 1 | 50004.0 |
| 100000 | 25001 | 32768 | 6333 | 8192 | 9376 | 300032 | 1 | 100004.0 |

Two degrees, two jobs. The **required** degree is what the ledger uses: `challenge_bits = d*log2(FP)`, and a smaller `d` gives a smaller FS term, so the published figure cannot be inflated by the field choice. The **admissible** degree is what the field module must actually have: the smallest divisor of `FP-1 = 3*2^30` divisible by 4 that is at least the required degree. For Q=10000 that is 768 against a required 634, and for Q=20000 it is 1536 against 1267. Confusing the two is how a wrong 768 got into this table on the first pass.

## 8. The rung factory

One command writes a rung. The factory exists so that the two defects that cost a session each, a constant lead block and a reused deep domain tag, can never ship again.

| role | file | duty |
|---|---|---|
| oracle | `kun/profile_scale.py` | prints the ledger of a rung |
| mirror | `rust/src/profile_scale.rs` | parity proven by test |
| emitter | `rust/src/bin/gen_rung.rs` | Q in, whole rung out |
| gate | `dev/kun/rung_conformance.py` | refuses a half dressed rung |
| board | `kun/claim_status.py` | what is claimable |

Nothing about a rung is typed twice. If the oracle and the emitter disagree, the emitter stops.

## 9. The conformance gate

A rung is not registered unless all twelve pass. A check whose primitive does not exist reports `NOT_BUILT`, never `PASS`. The names below are the gate's own names, quoted verbatim from `dev/kun/rung_conformance.py`, so the document and the code cannot drift.

| # | check (gate name) | what it proves |
|---|---|---|
| 1 | cone full state at round 1 | the ladder reaches the full state in one round |
| 2 | cone short without the ladder | the negative test fails when the ladder is off |
| 3 | lead8 binding 4 of 4 | four inputs give four distinct leading 8 bytes |
| 4 | permute round trip | permute then permute_inv is the identity |
| 5 | KAT parity python == rust | the mirror matches the oracle byte for byte |
| 6 | ledger recomputed from profile_for | no figure is typed |
| 7 | required_query_cap | the cap is the smallest power of two at or above q |
| 8 | H2a order enforced by execution | a swapped index is rejected, not asserted |
| 9 | merkle leaf and root parity | the commitment layer matches the oracle |
| 10 | domain tags disjoint | no tag collides with legacy or another rung |
| 11 | benchmark record | prove, verify, compact and opened bytes are recorded |
| 12 | claim-status row | the rung is IN DEVELOPMENT and not claimable |

## 10. File hierarchy

kun/
pyproject.toml
README.md
LICENSE
kun/ python package, 107 modules
profile_scale.py the oracle
wide_digest*.py sponges
ext_field*.py extension fields
merkle*.py commitment layer
challenge_sites*.py exact-uniform draws
fold*.py folding
fri*.py prove and verify
profile_kun*.py per-rung profiles
rung.py rung descriptor
tests/ pure KUN tests
rust/
Cargo.toml
src/ 73 modules
profile_scale.rs
rung.rs
wide_digest*.rs
ext_field*.rs
merkle*.rs
fri*.rs
bin/gen_rung.rs the emitter
dev/
kun/ records and generators
docs/ this document and its satellites

## 11. Test structure

| layer | what it proves | where |
|---|---|---|
| known-answer | the primitive matches its oracle | `tests/`, `rust/src/*.rs` |
| property | field axioms, round trips, convolution | `tests/` |
| tamper | every bit flip, truncation, wrong index | `tests/` |
| boundary | 0, 1, p-1, p, max log size | `tests/` |
| determinism | identical output across runs and thread counts | `tests/` |
| differential | python oracle vs rust mirror | `tests/`, `rust/src/bin/*_diff.rs` |
| conformance | the twelve checks | `dev/kun/rung_conformance.py` |
| fuzz | parsers and verifiers | `rust/fuzz/` |

## 12. Protocols

- **Domain tags.** Every sponge has a `HASH_ID`. Every profile has `LEAF_PREFIX`, `NODE_PREFIX` and `DEEP_DOMAIN`. Tags are disjoint across rungs and from the legacy profile. The hybrid KEM tag is `kun/hybrid/x25519-mlkem768/v1`.
- **Transcript order.** Canonical: protocol id, field id, hash parameters, blowup, query count, grinding bits, domain sizes, constraint digest, public inputs, then every commitment in order. Every prover message is absorbed before the challenge that depends on it.
- **Query sampling.** Distinct, without modulo bias, derived from the committed roots.
- **Wire format.** Version byte, then the fields in canonical order, little-endian, no trailing bytes.

## 13. Open obligations

| id | obligation | status |
|---|---|---|
| H1 | quantum accounting, A1 to A4 | OPEN |
| H2a | transcript order, full reduction with explicit L | OPEN |
| H2b | distinct index derivation | CLOSED_IN_CODE |
| H3 | proximity gap, Branch B, no delta | OPEN |
| G11 | H3 at degree 128 | OPEN |
| G12 | external cryptanalysis of the W family | a request |
| G13 | round margin at 948 lanes | OPEN |

`claimable` is false on every rung until these close.

## 14. Rulings

| id | question | state |
|---|---|---|
| R1 | commit term uses the profile's declared `QUERY_CAP` | settled by `profile_kun2000` and `profile_kun10000`; `profile_scale` now takes the cap |
| R2 | merkle-proof route: raw leaf field or hash-accepting verifier | OPEN |
| R3 | tree rebuild from the database, 503 until rebuilt | OPEN |
| R4 | erratum for the frozen paper | founder |
| R5 | pyo3 advisories: upgrade or ignore with expiry | OPEN |

## 15. Dead ends, already measured

- Raising rounds does not fix diffusion. Non-monotonic. The stride ladder did.
- Half-state Feistel mixer at offset `LANES/2` fails, because `LANES/2` is in the rotation subgroup.
- Pure-Python blake3 is correct but 112x slower at 256 B and 5818x at 65536 B.
- Per-query alpha or serial verification. Alpha is cached per level and queries are parallel.
- Comparing two different messages for avalanche. Flip one bit in one message.
- Publishing a figure because a generator printed it. The binding term must also be proven.

## 16. Roadmap

| step | content | gate |
|---|---|---|
| 1 | green the pure suite | 144 test files pass |
| 2 | move the decision records and references into `docs/` | sha256 verified both sides |
| 3 | write the seven satellite documents | founder review in VS Code |
| 4 | Chai-Fan proven bound as a second proximity column | generator prints PROVEN and CONJECTURED |
| 5 | raise q until PROVEN reaches the published figure | generator prints the query count |
| 6 | settle the sponge rate question with a citation | quantum ceiling decided |
| 7 | `fri20000.rs` and the H2a record | check 8 green |
| 8 | benchmark record | check 11 green |
| 9 | Q=20000 at 12 of 12 | claimable still false |
| 10 | KUN-313 scaffold | separate package, boundary test |
| 11 | papers KUN-1, KUN-50000, KUN-313, note KUN-12 | submission order |

## 17. Papers

| output | kind | claim | order |
|---|---|---|---|
| KUN-1 | paper | the proof system and its ledger | 1, the resubmission |
| KUN-50000 | paper | the evidence chain | 2 |
| KUN-313 | paper | the adversarial layer | 3 |
| KUN-12 | note | the twelve checks and the factory | alongside |

## 18. The next action

Green the pure suite, then move the records, then write the satellites. Nothing else starts until the suite is green, because a red suite makes every later result unverifiable.

## 19. The file budget

A library is not finished when the core works. It is finished when a stranger can install it, verify it, cite it and attack it. This is the budget, and every line of it is a work item in `ROADMAP.md`.

| family | now | target | missing |
|---|---|---|---|
| python modules | 110 | 130 | the KUN-313 and KUN-50000 packages, the wire codec, the vector loader |
| rust modules | 79 | 95 | `fri20000`, the compact proof, the H2a record, the benchmark, the independent verifier binary |
| test files | 148 | 180 | vectors, fuzz, timing, mutation, the integration test |
| documents | 9 | 14 | WIRE, POLICY, INTEGRATION, LIMITATIONS, SECURITY-POLICY |
| CI workflows | 0 | 3 | test, rust, docs |
| dev generators | 145 | 160 | the vectors, the reproduce script, the mutation runner |

The tree now holds 110 modules in `kun/`, 79 modules in `rust/src/`, and 148 test files.

**The quality bar is the twelve-point rule in `TESTING.md` section 2, not a line count.** A 40-line module that meets all twelve is finished. A 2000-line module with a TODO is not started. The audit that checks every file against the twelve points is work item W4 and it does not exist yet.

**What "enough" means.** Enough is when a person who has never met us can do all five of these without asking a question:

1. install KUN from a package index
2. read the wire format and write a verifier
3. run the published vectors against their verifier
4. reproduce every figure in the paper from a script
5. run the attack corpus and see it rejected

Until all five are true, the file count is not the measure and the work is not done.

## 20. The theorem programme

KUN is built on theorems proven in-repo. External results are constraints and floors, never the foundation. The full statement is in `SECURITY.md` section 9.

| theorem | what KUN owns | grade | gate |
|---|---|---|---|
| KT-1 proximity | the constant c_K at KUN's distance, domain and field | OPEN | a mapping document, a machine-checked proof or a referee report, and a generator print of c_K |
| KT-2 sponge | the rate-sizing rule for the profile family | OPEN | the rate question settled with a citation, min(r,c) sized at 3 times the target |
| KT-3 ladder | full-state dependency cone in one round, and its inverse | HEURISTIC until checked | a machine-checked proof, plus the negative test that fails without the ladder |
| KT-4 ledger | the union-bound lemma | OPEN | `published_le_min` |

**The rules that follow.**

- The ledger prints a figure as published only when every binding term carries a closed theorem.
- If KT-1 closes at a constant below log2 16, q is recalibrated and the ledger prints the proven figure.
- If KT-1 does not close, the ledger may print the floor figure at about twice the queries, labelled "stood on prior art, not KUN's theorem".
- The up-to-capacity forms are closed to KUN by the disproofs. KT-1 is stated at a distance where it is true.

## 21. The quantum ceiling, as a decision

| bound form | W6144 | W30208 | W60160 |
|---|---|---|---|
| min(n,C)/3 | 2048 | 10069.33 | 20053.33 |
| min(n,r,C)/3 | 170.67 | 170.67 | 170.67 |

The rate is 512 bits on every sponge. If the rate enters, reaching 2004 bits needs min(r,c) at least 6012 bits, which is a rate of 94 lanes, a different design rather than a parameter change. KT-2 decides this. Until it closes, no quantum figure is published. The classical figures are unaffected, because they use min(C,n)/2.

## 22. The novelty register

| item | status |
|---|---|
| ledger with obligation gating (N1), profile family (N2), stride ladder (N3), conformance factory (N4), oracle-mirror-emitter chain (N5), executed transcript rejection (N6), pre-settlement sidecar (N7) | KUN's own, each claim carries its grade |
| sponge construction, FRI and low-degree testing, Fiat-Shamir, the quantum collision bound | prior art stood on, never claimed |
| the two external papers | constraints and floor, never novelty, never the foundation |
| KT-1 to KT-4 | the research KUN owns, each OPEN until proven |

## 23. The language rule

Production properties are tested in Rust. Python tests exist only for the oracle, the generators and the KATs. The same verification is 1.49 seconds in Rust and 355 seconds in Python, so a Python test of a production property is 238 times more expensive than it needs to be.

Two thresholds, both enforced by review:

1. A test that takes more than a few seconds in Python belongs in Rust.
2. A test that takes more than a few seconds in Rust debug belongs in release, or behind a shared fixture.

This rule exists because it was broken twice in one session: a verifier test was written in Python at 355 seconds, and then three Rust tests each rebuilt a proof at 324 seconds total. Both were fixed by moving the test and sharing the fixture, not by raising a timeout.

## 24. Large deliverables: never paste, always fetch

A paste over about 200 lines truncates in the terminal. It has happened repeatedly. For any deliverable larger than that, do not paste it into the terminal.

**The rule.** Write the script into the repository under `scripts/`, commit it, push it, and give the founder one command:

```bash
curl -fsSL https://raw.githubusercontent.com/waliahmad-blip/KUN/master/scripts/<name>.sh -o /tmp/script.sh || wget -qO /tmp/script.sh https://raw.githubusercontent.com/waliahmad-blip/KUN/master/scripts/<name>.sh; bash /tmp/script.sh
The script writes the files, runs the build, and prints the result. The founder copies the output.

Why this works. The repository is the only host available. It is public, so raw.githubusercontent.com serves any committed file without authentication. The terminal only ever sees a short command.

What the script must do.

Write every file with a heredoc, one file per block.
Print the line count of every file it wrote.
Run the build and the tests.
Print a SUMMARY block at the end.
Never call exit on a success path.
Never use set -e.
What the founder does. One paste, one Enter, copy the SUMMARY.

## 25. The GPU rule

Every GPU test and every GPU run uses **GPU 1**, never GPU 0. GPU 0 carries the desktop and ComfyUI; GPU 1 is reserved for KUN.

Every command that touches CUDA sets both variables:

```bash
CUDA_VISIBLE_DEVICES=1 LD_LIBRARY_PATH=/data/Omen/AI_Projects/kun/cuda <command>
A test that does not set CUDA_VISIBLE_DEVICES=1 is a test that may run on the wrong device, and its timing is not comparable to any other run.

## 26. The advisor corrections, as of this session

The advisor answered the sponge and soundness questions. Three corrections:

1. The ladder is already invertible and already diffuses fully. The problem is
only the evaluation order. It can be evaluated as a level schedule, 21 wide
parallel levels instead of 9480 serial steps, and it computes exactly the same
function. The CUDA side is green, 18 of 18, FIRST_DIFF None,
ONE_ROUND_FIRST_DIFF None. The snapshot for level one is the t buffer.

2. The quantum ceiling is 170.67, not 20053. The rate enters the bound, and 512
bits caps it. To hold 20053 the sponge needs min(r, c) >= 60159, which is about
1880 lanes. That is a founder decision.

3. The split point for the 512 stride is 872, not 76. The level schedule uses
it.

The first three actions: print rho, delta, R and n for the rung; run the closure
script; fix the split point. Only then can the ledger print a proven column.
