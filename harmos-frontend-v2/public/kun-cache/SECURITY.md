# KUN Security Architecture

Document date: 2026-12-28. Status: draft for founder decision. Scope: the four layers KUN-1 (proof system), KUN-12 (conformance factory), KUN-313 (attack layer), KUN-50000 (evidence chain).

**Papers: separate, but one programme.** KUN-1 is the core paper and the citation root; KUN-12, KUN-313 and KUN-50000 quote its figures; the resubmission is KUN-1.

**The four concerns.** Soundness alone is not the goal. Every figure is published only when it is sound, fast, accurate and secure at the same time, and every claim is backed by an SRE-grade result a third party can reproduce.

**Reading rules for this document**

- Grades: **PROVEN** (established in-repo by a passing test or a proof whose hypotheses are closed in-repo), **CONJECTURED** (depends on a named open obligation), **HEURISTIC** (engineering judgement with no proof or test), **OPEN** (a named gap).
- Every number is a formula, or a figure a generator or harness printed, or arithmetic on those figures (marked). Where the brief gives no fact, the gap is named, not filled.
- A defence without a test is a wish. Each defence names its test and whether it exists.
- This document names no other project, company or product.

---

## 1. What KUN defends, and what it does not

| KUN defends | Grade | Test that proves it |
|---|---|---|
| A receipt that a computation was done correctly, with no trusted setup | PROVEN by construction (the only public inputs are the statement, the proof and the profile) | `verifier_inputs_are_public` (missing) |
| An offline verifier that does not depend on the prover | PROVEN (the verifier is a separate module that cannot import the prover) | `verifier_module_does_not_import_the_prover` (exists) |
| Byte parity between oracle, mirror and emitter up to Q=100000 | PROVEN (parity proven by test) | the parity test (exists) |
| Rejection of a swapped query index, executed rather than asserted | PROVEN (behaviour) | the executed swapped-index rejection (exists) |
| A claim gate that refuses claimable until H1, H2a and H3 close | PROVEN (behaviour) | `rung_conformance.py` (exists) |
| Witness hiding | OPEN (no blinding construction is named; without one, opened values are functions of the witness) | `proof_bytes_hide_witness` (missing) |

| KUN does not defend | Why, in plain words |
|---|---|
| A published soundness figure | Both halves of the published proximity term rest on disproved conjectures (section 8) |
| Quantum figures at the claimed level | The sponge rate question is unresolved (section 8) |
| Its own gateway state | An unauthenticated GET moves the published root (reproduced); the tree resets on restart (observed) |
| The signing path | Signing falls back to a reference-language signer when the seal service is unavailable |
| Production keys | `key_class=DEV` and `custody=SOFTWARE_DEV` are live |
| The build | Two pyo3 advisories remain, both unreachable; the yanked crates were cleared |
| Availability | One KUN-10000 verification takes 71.75 s on 16 threads |
| An air gap | Outbound clients exist |
| Physical events | KUN produces evidence about computations. It cannot sense or prevent a biological, nuclear or human event |
| The choice of statement | The ledger says nothing about whether the proven statement is the one that matters |
| Agent authority beyond the receipt | Spending-ceiling enforcement is not evidenced |

---

## 2. Adversary taxonomy

The adversary that matters is a machine. It fuzzes the verifier at machine rate, collects side channels automatically, scans the dependency graph continuously, searches for accepting proofs, and never sleeps.

| Adversary | Capability | Target | Answered today |
|---|---|---|---|
| Fuzzing machine | Mutates verifier input at machine rate | Verifier panic, malformed acceptance | No: no fuzz targets in this repository |
| Search-based forger | Generates adversarial proofs by search | Soundness | No: the soundness figure is not defensible (section 8) |
| Transcript grinder | Tries many first messages to bias a challenge | Fiat-Shamir term | No: the loss L is a placeholder, and grinding is not implemented |
| Quantum collision finder | Generic quantum collision search | Commitment layer | No: unresolved (section 8) |
| Quantum preimage search | Generic quantum preimage search | Challenge derivation | No: the same unresolved sponge bound |
| Side-channel collector | Automated timing and cache collection | Signer, comparisons | No: no constant-time evidence |
| Supply-chain automaton | Finds yanked or vulnerable dependencies | Build | Partial: two pyo3 advisories, both unreachable |
| State-machine attacker | Exploits unauthenticated writes and restarts | Gateway state | No: both defects are live |
| Availability attacker | Holds the verifier with large proofs | Gateway | Partial: a global rate limit exists |
| Fault injector | Physical perturbation of the signer | Keys | No: custody is software |
| Insider or compromised signer | Signs false receipts | Receipts | No: development keys are live |
| Toolchain attacker | Substitutes a compiler or build script | The binary | No: pinning a toolchain is not trust; no reproducible-build evidence |
| Cryptanalytic search engine | Searches differential trails and invariant subspaces | The sponge permutation | No: external cryptanalysis and the round-margin study are open |
| Composing machine (AGI-scale) | Runs all of the above together, without fatigue | Everything | No: the evidence-chain layer that would answer this is undefined |

---

## 3. Attack surface map

Each row follows the same rule: what a machine does, the defence, and the test that proves the defence.

| # | Surface | What a machine does | Defence | Test |
|---|---|---|---|---|
| S1 | Proof wire format (23107584 B compact, 736614528 B raw paths) | Sends a length field that triggers an allocation before the length is checked | Check every claimed length against remaining input and a profile cap before allocating | `parser_rejects_oversized_length_without_alloc` (missing) |
| S2 | Merkle path verification (`verify_path`, `node`) | Sends the input that panics: the artifact `[10,10]` | Length guard before `node`; every verify entry point returns a result and never panics | fuzz harness (missing in this repo); artifact replay (missing) |
| S3 | Transcript and challenge derivation | Reorders transcript elements so a different transcript still verifies | Canonical order and domain separation; rejection executed | swapped-index rejection (exists); `transcript_reorder_rejected` (missing) |
| S4 | Query-index sampling | Reuses or duplicates indices across queries | Indices re-derived from the seed, distinct by construction | the gate check that re-derives indices (exists) |
| S5 | Ledger arithmetic | Supplies a profile whose terms exceed 1074 bits, which raises | Log-space sum shifted by the minimum term | `total_bits_above_1074_returns_finite` (missing) |
| S6 | Figure generator | Gets a conjectural term printed as published | Hard stop when a binding term is not PROVEN | `generator_refuses_conjectural_binding_term` (missing) |
| S7 | `GET /v1/receipts/{receipt_id}/merkle-proof` | Appends a foreign leaf and moves the published root | Read-only handler; writes only on an authenticated command route | `get_does_not_move_root` (missing; reproduction exists) |
| S8 | Merkle tree storage | Restarts the gateway so the tree returns to the empty root | Rebuild from the receipt database before serving; persist the tree with the receipts | `root_survives_restart` (missing) |
| S9 | `/v1/merkle/status` | Reads a root published before the tree is rebuilt | Return 503 until the tree is rebuilt and checked against the database | `status_503_until_rebuilt` (missing) |
| S10 | Signing path | Stops the seal service (it is already not listening) and obtains fallback signatures | Fail closed with 503; no fallback signer in production | `signing_fails_closed_when_seal_unavailable` (missing) |
| S11 | Key configuration at boot | Boots production with development keys | Production profile refuses `key_class=DEV` | `prod_refuses_dev_key_class` (missing) |
| S12 | Dependency graph | Finds a yanked crate or an open advisory | Lockfile-only builds; a build that fails on any yanked version or open advisory | `lockfile_has_no_yanked` (missing); advisor gate in CI (missing as a blocking gate) |
| S13 | Build and toolchain | Substitutes a build script or a proc-macro | Pinned toolchain 1.99.1 plus bit-comparison of two independent builds | `builds_are_bit_identical` (missing) |
| S14 | Egress | Exfiltrates through an allowed outbound client | Default-deny egress enforced by the runtime, with logging | `boot_fails_on_egress_probe` (missing) |
| S15 | Sponge permutation | Searches reduced-round differential trails; the ladder is XOR and rotation only, so it is linear | External cryptanalysis (G11, G12); round-margin study (G13) | None exists. OPEN |
| S16 | Verifier resource use | Holds all verifier threads with concurrent large proofs | Bounded verification concurrency; proof size caps | `verifier_concurrency_capped` (missing) |
| S17 | Rate limiting | Spreads requests to stay under the global limit | Per-route limits, lockout, session TTL | parametrised limits test (missing) |
| S18 | HTTP responses | Caches or embeds receipt data in another origin | `Cache-Control: no-store` and a strict content security policy on every route | parametrised header test over the route table (missing) |
| S19 | Grinding parameter | Sets g > 0 to claim credit | Credit stays 0 while the prover raises; verifier checks the nonce when implemented | `prover_raises_on_grinding` (missing) |
| S20 | Model output | Feeds model output into a signing or policy decision | Whether any model output reaches such a decision is not stated | OPEN |

---

## 4. Defence layers, from the mathematics to the build

| Layer | What it is | State | Test |
|---|---|---|---|
| L0 KUN theorems (KUN-1) | KT-1 to KT-4 | all open | per-theorem tests in section 9 |
| L1 Primitive (KUN-1) | Wide sponge; installed digest 44 lanes, capacity 2304 bits, 12 rounds, rate 512 bits | External cryptanalysis and round-margin study are open | reduced-round collision-search harness (missing) |
| L2 Commitment (KUN-1) | Merkle layer over the installed digest identifier | Commit term rests on an unstudied permutation | commit term printed by the generator (exists) |
| L3 Proof protocol (KUN-1) | FRI queries, transcript, sampling | H2b closed in code; H2a open | executed swapped-index rejection (exists) |
| L4 Ledger (KUN-1) | Term-by-term soundness accounting | Underflow defect above 1074 bits, fixed in log space; minimum rule overstates the union bound | `total_bits_above_1074_returns_finite` (missing) |
| L5 Conformance factory (KUN-12) | A rung carries twelve checks and cannot be registered without them | Built: emitter, manifest, twelve checks | `rung_conformance.py` (exists) |
| L6 Attack layer (KUN-313) | Named in the brief; contents not defined | OPEN: whether 313 is a row count or a version is not stated | None. OPEN |
| L7 Evidence chain (KUN-50000) | Named in the brief; contents not defined | OPEN | None. OPEN |
| L8 Gateway service | Authentication, state, persistence, fail-closed behaviour | Two live defects | rows S7 to S9 above |
| L9 Key management | Key class, custody, rotation | Development keys live | section 10 |
| L10 Build and supply chain | Lockfile, advisor, fuzzing | Two pyo3 advisories, both unreachable; no fuzz targets here | rows S12 and S13 |
| L11 Detection and response | Signals and fail-closed responses | Not built | section 11 |
| L12 Governance | Erratum process; the founder decides on any figure change | Required by section 8 | erratum record with a generator reprint |

---

## 5. Machine-speed threats and their answers

| Threat | What the machine does | Answer | Status |
|---|---|---|---|
| Fuzz to panic | Mutates verifier input continuously | Length guards; no panic on untrusted input | Not answered: no fuzz targets here |
| Search-forged proofs | Searches for accepting proofs | A soundness figure with a proven basis | Not answered (section 8) |
| Transcript grinding | Tries many commitments for a favourable challenge | Per-round proof of work bound to the transcript prefix | Not implemented |
| Cross-profile replay | Feeds one profile's proof to another profile's verifier | Profile and digest identifiers bound into the transcript | Not tested |
| State-machine exploitation | Moves the root with an unauthenticated GET; restarts to orphan receipts | Read-only safe methods; durable tree; 503 until rebuilt | Not answered; live |
| Fail-open signing | Makes the seal service unavailable and collects fallback signatures | Fail closed | Not answered; live |
| Dependency churn | Inserts or finds yanked crates | Build fails on any yanked version or open advisory | Not answered |
| Side-channel collection | Measures signing time across many runs | Constant-time signing; no interpreted signer in production | Not answered |
| Verifier exhaustion | Keeps all threads busy for 71.75 s per proof | Bounded concurrency and size caps | Not answered |
| Build substitution | Replaces a compiler or build script | Bit-identical independent builds | Not answered |
| Permutation search | Searches differential trails through a linear ladder | External cryptanalysis | Not answered |
| Quantum search at scale | Generic quantum collision and preimage search | A resolved sponge bound and a rate sized to the target | Not answered |
| Composed attack | Runs every row above at once | KUN-50000, undefined | OPEN |

---

## 6. The ledger, derived term by term

eps_prox = q_p * ( log2(blowup) + log2(deep_blowup) )
eps_FS = d * log2(FP) + g - log2(t)
eps_commit = min(C, n)/2 - 2log2(QUERY_CAP)
published = -log2( 2^-eps_prox + 2^-eps_FS + 2^-eps_commit )
quantum = min( 4q_p , (FS - L)/2 , min(C,n)/3 )

| Term | Formula with the installed profile | Printed figure | What it assumes | Grade |
|---|---|---|---|---|
| `eps_prox` | 130 x (log2 16 + log2 16) = 130 x 8 | 1040.0 | the up-to-capacity correlated-agreement conjecture (first half) and the up-to-capacity deep list-decodability conjecture (second half). Both are disproved (section 8) | CONJECTURED, contradicted |
| `eps_FS` | 34 log2(3*2^30+1) + 0 - log2 t | 1057.888725 | that challenge entropy is the binding quantity, and that log2 t = 16 is a sound loss. t is not defined in the brief | HEURISTIC |
| `eps_commit` | min(2304,2560)/2 - 2 log2 4096 = 1152 - 24 | 1128.0 | that the sponge behaves as a random function of capacity C; whether the rate enters the classical term is not addressed | CONJECTURED |
| `published` | -log2(2^-1040 + 2^-1057.888725 + 2^-1128) | 1039.999994055274 | that each term is a valid bound. The implementation drops the commit term because it exceeds 1074 bits in float64 | Not defensible |
| quantum, term 1 | 4 x 130 | 520 | the same first proximity conjecture | CONJECTURED, contradicted |
| quantum, term 2 | (1073.888725 - 16)/2 | 528.94 | L = 16 as a placeholder; each bit of L costs half a bit of this term | HEURISTIC |
| quantum, term 3 | min(2304,2560)/3 | 768 | that the rate does not enter. Unresolved. If it enters: min(2560,512,2304)/3 = 170.67 | OPEN |
| `quantum` | min(520, 528.94, 768) | 520 | all three terms | CONJECTURED |

Three properties of the ledger must be stated:

- The quantum rule takes a minimum, which overstates the union bound by up to log2 3 = 1.585 bits when terms are balanced. The classical rule already uses the sum.
- The two built rungs have quantum figures 2004 = 4 x 501 and 10004 = 4 x 2501, below their ceilings of 2048 and 10069.33. If the rate enters, both ceilings become 512/3 and both figures fall to about 170.67.
- The arithmetic on the printed lane counts and capacities gives a rate of 512 bits for the two wide sponges as well (104 x 64 - 6144 and 480 x 64 - 30208).

---

## 7. Proven, conjectured, open, with the consequence if each is wrong

| Item | Grade | Consequence if wrong |
|---|---|---|
| No trusted setup | PROVEN by construction | a setup artifact would be a trust root |
| Oracle-mirror-emitter parity | PROVEN (behaviour) | a divergent emitter would publish a figure the oracle does not support |
| Distinct query sampling (H2b) | closed in code, not closed | repeated indices would reduce effective queries |
| H1: quantum accounting | OPEN | the quantum figure has no bound |
| H2a: Fiat-Shamir reduction with explicit L | OPEN | the Fiat-Shamir term has no bound |
| H3: proximity gap at the run parameters | OPEN | the per-query constant has no basis |
| Per-query constant log2 16 | CONJECTURED, contradicted | the published figure is unsupported (section 8) |
| Deep term log2 16 | CONJECTURED, contradicted | the second half of 1040 is unsupported |
| Sponge quantum bound form | OPEN | every quantum figure falls to about 170.67 |
| Sponge ideal-permutation assumption (G11, G12) | OPEN | the commit term and the sponge ceiling both fail |
| Round margin (G13) | OPEN | an unstudied permutation may fall to differential search |
| Witness hiding | OPEN | proofs would leak the witness |
| Verifier does not panic | PROVEN for the fuzzed corpus only | a panic in an offline verifier is a denial of service |
| Gateway state integrity | not held | receipts can be orphaned or the root poisoned |

---

## 8. The two invalidating findings, and who resolves them

| Finding | Resolution owned by KUN | Until it closes |
|---|---|---|
| Both halves of 1040 rest on disproved conjectures | KT-1, with the ledger printing c_K | the figure is CONJECTURED and contradicted |
| The sponge rate question is unresolved | KT-2, with the rate sized to the target | no quantum figure is published |

**Finding 1.** The per-query constant log2(blowup) = 4 bits is the up-to-capacity correlated-agreement regime. Crites and Stewart (ePrint 2025/2046) prove that conjecture false, and prove the up-to-capacity deep list-decodability conjecture false as well. The published proximity term uses the first; the deep term uses the second. The published 1040 has no proven basis, and the quantum figure of 520 uses the same constant, so it has none either.

**Finding 2.** The sponge rate is 512 bits. Whether the quantum collision bound is min(n,r,C)/3 or min(n,C)/3 is unresolved. If the rate enters, every quantum figure collapses to about 170.67 bits.

**What KUN owns.** A KUN theorem that claimed the up-to-capacity constant would contradict two published disproofs unless it exhibited an error in them. The way through is to own the theorem in the regime where it is true, and to print only what that theorem supports. That is KT-1.

## 9. The KUN Theorem Programme

KUN is built on theorems proven in-repo. External results are used for two purposes only: as constraints (a KUN theorem may not contradict them) and as a floor (a figure KUN may stand on if its own theorem is not yet proven, labelled as stood on).

### 9.1 Novelty register

| Item | Status |
|---|---|
| Ledger with obligation gating (N1), profile family (N2), stride ladder (N3), conformance factory (N4), oracle-mirror-emitter chain (N5), executed transcript rejection (N6), pre-settlement sidecar (N7) | KUN's own; each claim carries its grade |
| Sponge construction, FRI and low-degree testing, Fiat-Shamir, the quantum collision bound | prior art stood on, never claimed |
| The two external papers | constraints and floor, never novelty, never the foundation |
| KT-1 to KT-4 below | the research KUN owns; each is OPEN until proven |

### 9.2 The four theorems

KT-1 (target, OPEN). For every prover making at most Q queries to the
transcript oracle, on a statement with no valid witness:
Pr[KUN verifier accepts] <= eps_commit + eps_FS + eps_prox
eps_prox = q * c_K
c_K is the proven per-query constant at KUN's parameters.

c_K is not a number today. The ledger's 4 bits per query is the disproved value.

| Theorem | What KUN owns | Obligations | Grade | Test |
|---|---|---|---|---|
| KT-1 proximity | the constant c_K at KUN's distance, domain and field | state the KUN acceptance predicate and its distance parameter; prove the gap there; prove the deep step; prove the batching-layer reduction with the full-element challenge; compile with an explicit L | OPEN | mapping document, machine-checked proof or external referee report, generator print of c_K |
| KT-2 sponge | the rate-sizing rule for the profile family | settle whether the rate enters the quantum and classical terms; size min(r,c) at least 3 times the target | OPEN | `rate_sized_to_target` (missing) |
| KT-3 ladder | full-state dependency cone in one round, and its inverse | induction over the fixed ladder order | HEURISTIC until checked | machine-checked proof; the negative test that fails without the ladder |
| KT-4 ledger | the union-bound lemma: the published figure is a valid bound given the term bounds | prove published <= min(term) and the log-space computation | OPEN | `published_le_min` (missing) |

### 9.3 Rules that follow

- The ledger prints a figure as published only when every binding term carries a closed theorem.
- If KT-1 closes at a constant below log2 16, q is recalibrated and the ledger prints the proven figure.
- If KT-1 does not close, the ledger may print the floor figure at about twice the queries, labelled "stood on prior art, not KUN's theorem".
- The up-to-capacity forms are closed to KUN by the disproofs. KT-1 is stated at a distance where it is true.


---

## 10. Key management

| Aspect | State today | Policy | Test |
|---|---|---|---|
| Key class | `key_class=DEV` live | production profile refuses development keys | `prod_refuses_dev_key_class` (missing) |
| Custody | `SOFTWARE_DEV` | hardware custody for production; not available today (gap) | custody assertion at boot (missing) |
| Signing | falls back when the seal service at 127.0.0.1:8092 is unavailable | fail closed with 503 | `signing_fails_closed_when_seal_unavailable` (missing) |
| Rotation | not described | rotate; old receipts verify under the old public key | `old_receipts_verify_after_rotation` (missing) |
| Key identity in the proof | not described | key identifier bound into the transcript | `cross_key_replay_rejected` (missing) |
| Algorithm and sizes | not given | OPEN | OPEN |

---

## 11. Detection and response

| Signal | Detection | Response | Test |
|---|---|---|---|
| Root moved without an authenticated command | root-change log with a cause tag | alert; reject the command | `root_change_without_command_alerts` (missing) |
| Root went backwards at boot | consistency check of the rebuilt tree against the database | 503 until consistent | `root_regression_detected` (missing) |
| Fallback signing occurred | event log | alert; fail closed | `fallback_signing_alerts` (missing) |
| Advisory or yank change | advisor gate in CI | block the build | `advisor_gate_blocks` (missing) |
| Fuzz crash | fuzz harness in CI | block the release | fuzz harness (missing here) |
| Egress probe succeeded | boot self-check | refuse to boot | `boot_fails_on_egress_probe` (missing) |
| Generator refused a figure | hard stop | no publication | `generator_refuses_conjectural_binding_term` (missing) |
| Verifier rejection-rate anomaly | rejection rate per profile over time | investigate; suspend the profile | not built. OPEN |

---

## 12. Residual risk, stated plainly

- The published figure has no proven basis, and the quantum figures are unresolved.
- The live gateway has an unauthenticated state mutation and a non-durable tree.
- Signing can fall back, and development keys are live.
- Two pyo3 advisories remain, both unreachable; the yanked crates were cleared.
- There is no constant-time evidence and no reproducible-build evidence.
- KUN-313 and KUN-50000 are named but undefined.
- Witness hiding is unproven.
- No test exists for the permutation's resistance to cryptanalysis.
- For a 50-year horizon: the permutation is unstudied externally, and there is no migration path from one digest to another.

**Gap register: facts the brief does not give**

| Missing fact | Why it matters |
|---|---|
| delta, n, R for the installed profile | the recalibrated figure cannot be computed |
| definition of t in `eps_FS` | the Fiat-Shamir term cannot be audited |
| round counts of the two wide sponges | the round-margin study cannot be scoped |
| signature algorithm and key sizes | key management cannot be assessed |
| contents of KUN-313 and KUN-50000 | two of the four layers cannot be tested |
| whether any test pins the append-on-GET behaviour | the fix path for S7 is unknown |
| any benchmark for the installed profile | the cost of raising q is unknown |
| corpus coverage of the fuzz harness | executions without a crash are not a proof of absence |

---

## 13. Hard constraints

1. No test is weakened. A pin that must move moves with evidence in the commit message.
2. No security figure is invented. Every figure is a formula or a generator print.
3. Prior art is stood on and never claimed: the sponge construction, FRI and low-degree testing, Fiat-Shamir, the BHT collision bound.
4. No external theorem is imported as a claim. A bound with a hypothesis not established in-repo is labelled as such.
5. Every security claim is graded PROVEN, CONJECTURED, HEURISTIC or OPEN.
6. Every defence names a test. A defence without a test is not a defence.
7. Every open item is named as open.
8. The production core stays in the production core language. The reference language is reference, oracle and generators only, and never a signer in production.
9. The whitepaper is frozen. Any figure change is an erratum, and the founder decides.
10. No unauthenticated write to published state. Safe methods are read-only by construction.
11. Every signing and policy path fails closed with 503.
12. The generator refuses to print a published figure when the binding term is not PROVEN.
13. Development keys never boot in a production profile.
14. The build fails on any yanked version or open advisory.
15. Until Finding 2 is resolved, no quantum figure is published.
16. KUN is built on the KUN theorems. External results are constraints and floors, never the foundation.
17. No prior art is claimed. The novelty register is the only list of what is KUN's own.
18. No constant enters the system without a published derivation.

---

## 14. Threats the first draft missed

| Threat | Why it matters to KUN | Defence | Test |
|---|---|---|---|
| Statement substitution | a valid proof for a different statement | statement hash is the first transcript element | `proof_for_other_statement_rejected` (missing) |
| Proof malleability | a second valid proof enables double-counted receipts | canonical encoding; receipt id bound to the proof hash | `canonical_encoding_is_unique` (missing) |
| Verifier divergence | online and offline verifiers accept different sets | differential acceptance testing | `verifiers_agree_on_corpus` (missing) |
| Root equivocation | two clients see different roots | consistency proofs between published roots | `roots_are_consistent` (missing) |
| Non-atomic write | crash between receipt write and tree append | single transaction | `crash_leaves_both_or_neither` (missing) |
| Clock rollback | a stale receipt looks fresh after restart | persisted sequence numbers, not wall-clock time | `stale_receipt_rejected_after_restart` (missing) |
| Covert channel in proofs | proof bytes encode witness data | canonical encoding plus statistical witness hiding | `proof_bytes_hide_witness` (missing) |
| Trapdoored constants | field, round or ladder constants carry hidden structure | published derivation from a documented seed | `constants_match_published_derivation` (missing) |
| Secret design | the undisclosed ladder gives no defence against a machine holding the binary and blocks cryptanalysis | publish it; submit to G11 and G12 | external report (OPEN) |
| Receipt signature not post-quantum | a quantum machine forges receipts | post-quantum signature; scheme not named | OPEN |
| Alert flooding | a machine hides one real alert among many | tamper-evident logs; alerts ranked by root movement | `alert_storm_does_not_hide_root_movement` (missing) |
| Circular attestation | a receipt cites the gateway's own verified flag | verification is always re-executed | `circular_attestation_rejected` (missing) |
| False inputs | a correct proof over false inputs proves nothing | statement binds input provenance | `statement_binds_input_provenance` (missing) |
| Key compulsion | one party yields the signing key | quorum custody | `single_party_cannot_sign` (missing) |
| Storage corruption | bit rot over decades | error correction and periodic audit | `corruption_detected` (missing) |
| Format rot | the offline verifier cannot run in 50 years | minimal self-describing format and formal spec | `reimplementation_from_spec_agrees` (missing) |
| Erratum authority capture | one founder decision is one point of compromise | quorum with recorded ceremony | `erratum_requires_quorum` (missing) |
| Shared specifier error | two implementations share one mistake | formal verifier specification | OPEN |
| Prover-side leakage | prover timing reveals the witness | constant-time witness-dependent paths | statistical timing test on the prover (missing) |
| Model output reaching a security decision | an agent's output becomes a signing or policy input | no model output on a signing or policy path | `model_output_cannot_sign` (missing) |

---

## 15. Thinking ahead of the machine

A machine's edge is speed, scale and patience. The answer is properties that do not depend on how fast the attacker is. Each addition below builds one.

| Addition | What it buys against a machine | Test |
|---|---|---|
| Minimal offline verifier with a formal spec | a human and a machine can audit the whole trusted base | `reimplementation_from_spec_agrees` (missing) |
| Tamper-evident evidence log (this is KUN-50000) | a lying gateway is detectable whatever its speed | `roots_are_consistent` (missing) |
| Attack layer as an automated adversary in CI (this is KUN-313) | the defence runs at the attacker's speed on every commit | adversary harness in CI (missing) |
| Authority bounded by proof: ceilings in the statement | an agent cannot exceed authority without a valid proof | `ceiling_plus_one_rejected` (missing) |
| Fail closed on every path | more attempts do not help | rows S10 and S11 (missing) |
| Statistical witness hiding | proofs published today stay secret against a future machine | `proof_bytes_hide_witness` (missing) |
| Quorum for keys and errata | no single point of compulsion or capture | `single_party_cannot_sign` (missing) |
| Invariant SLO: zero unauthenticated state changes | an invariant, not an error budget | `get_does_not_move_root` (missing) |
| Game days: kill the seal service, restart mid-append, replay a receipt | fail-closed behaviour is rehearsed, not assumed | game-day record (missing) |
| Machine-checked proofs for changes to the verifier | review cannot be outrun by patch velocity | refinement proof per change (missing) |

**What KUN can and cannot do.** KUN can make a claim about a computation checkable without trusting the party that made it. It cannot read intent, verify the physical world, or stop an ASI. Its protection is narrower and real: an ASI with unlimited speed gains nothing against a proven bound, a fail-closed system, or a consistent public log. Every one of those depends on an open item above.

## 16. The rate enters the quantum bound

The published quantum collision bound for a sponge is governed by
min(n, r, c), not by the capacity alone, and the matching generic attack costs
about 2^(min(r,c)/3) quantum queries. The ledger's min(C, n)/3 omits r. With
r = 512 on every sponge, the ceiling is 170.67 bits, and no capacity can lift
it. The preimage bound is min(r/2, c/3), which is 256 bits at this rate.

At n = 60160, r = 60160, c = 60160 (W60160 widened, one squeeze): min(n,r,c)/3 = 20053.33 and min(r/2,c/3) = 20053. The lower rungs W2304/W6144/W30208 keep rate 512: their ceiling is 170.67 until widened.

To hold 20053 under this bound a sponge needs min(r, c) >= 60159 bits, which
means at least 1880 lanes, about double the state. That is a new digest and a
new cryptanalysis obligation.

Citation: Czajkowski, Groot Bruinderink, Hulsing and Schaffner, "Post-quantum
security of the sponge construction", IACR ePrint 2017/771, and its SHA3
application, ePrint 2017/302 (Theorem 1). "The Sponge Is Quantum
Indifferentiable", ePrint 2025/731, states the O(2^(min(r,c)/3)) attack.
ePrint 2026/2135 gives the tight form.

The consequence: if KUN publishes 20053 and the rate enters, every quantum
figure is overstated by a factor of about 118, and the 20000 target has no
sponge that supports it at 512-bit rate.
