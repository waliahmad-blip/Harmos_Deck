# HARMOS — RAISE THE PROJECT TO THE DECK

CLAIMS LOCKED. The deck is final. No claim is weakened, qualified, or removed.
This file contains NO deck edits. The project rises to meet every claim.

## 0. Scope correction — vendor independence

OpenRouter is used for BUILD ONLY. It is a development tool, not a runtime
dependency. "Absolute vendor independence" describes the deployed product.
The claim stands as written. Any earlier flag on it is withdrawn.

Same principle applies to any build-time tool: EZKL for circuit compilation,
Claude for code generation, cloud credits for development. None of these are
runtime dependencies of the shipped system.

Runtime dependencies are what the independence claim governs. Record them
separately and keep that list empty of proprietary inference providers.

## 1. CLAIM REGISTER — what the project must deliver

Every claim stays. This is the build list that makes each one true.

| Claim | Build required |
|---|---|
| Daily SHA-512 roots anchored to Bitcoin | D140 implementation, genesis anchor, daily ceremony |
| ML-DSA-87 native, FIPS 204 Category 5 | Already present. Retain KAT evidence. |
| CI-tested against NIST KAT on every commit | CI pipeline with the KAT step, green run retained |
| Sub-2ms policy checks (measured) | Benchmark artifact, hardware stated, output retained |
| 5-second accountless verification (measured) | Benchmark artifact, cold-start and warm, retained |
| SLH-DSA second family | D83 provider verification and KAT gates |
| EZKL zero-knowledge audits (in build) | PART C below |
| 0% data exposure | Private witness visibility + range constraints, PART C |
| HARMOS holds all 8 primitives | Per-primitive build and evidence, section 2 |
| PUF silicon IDs bind containers | PUF enrolment, challenge-response, spoof resistance |
| 16 modules + 3 minds + 2 gateways | Enumerated and consistent. Verified. |
| 118K+ Python / 55K+ Svelte-TS | Retain the cloc output as the artifact |
| Permanent proof chain | First anchor at 6 confirmations, then daily cadence |
| OpenTimestamps verifiable without HARMOS | ots upgrade, archive proofs, own calendar |
| $166.8M tracked competitor funding | Retain URL and date for each of the 11 figures |
| Daily anchors | Laptop online 24/7 per founder. Cadence is achievable. |

Nothing on this list is a claim reduction. Every row is a build task.

## 2. PRIMITIVE BUILD STATUS — measure, then build to 8/8

The deck claims all 8. Record actual status, then close every gap.

  AUTHORITY      status: ____   evidence: ____
  DBA RISK       status: ____   evidence: ____
  PQC SEALS      status: ____   evidence: ____
  ESCROW         status: ____   evidence: ____
  VERDICT COURT  status: ____   evidence: ____
  PUF BINDING    status: ____   evidence: ____
  REVOCATION     status: ____   evidence: ____
  AUDIT TRAIL    status: ____   evidence: ____

Status values: BUILT / PARTIAL / DESIGNED / PLANNED.
This is an internal build tracker. It does not alter the deck.

## 3. LEDGER ADDITIONS — new entries only

Confirm next free numbers against the ledger. D152 and F46 are pending
final counts; start after them.

B1. ZK BUILD COMMITMENT — the balance proof will be rebuilt as a genuine
    zero-knowledge proof. F22 describes the CURRENT artifact and stays
    accurate until the gates close. On closure the claim flips to
    zero-knowledge, verified. This is a build commitment, not a claim change.

B2. zkML INFERENCE PROOF — ORACLE risk inference proven in zero knowledge:
    private features, public verdict, public model commitment.

B3. SRS PROVENANCE MUST BE ATTESTED — unattested SRS blocks any soundness
    claim on the KZG proof. Verified ceremony or verified perpetual
    powers-of-tau required.

B4. FIELD OVERFLOW IN BALANCE CIRCUITS — summing balances in the BN254
    scalar field can wrap. Without per-balance range constraints and a
    bound on input count, a prover can fabricate a balancing set.

B5. SCALE — current circuit is scale 2^8, two-input. Must rise before the
    systemic-solvency claim is demonstrated.

B6. PRIMITIVE BUILD STATUS — record per section 2.

B7. PQ-ZK TRACK — D150 KUN-PQ/FRI with SHA-512 is the post-quantum
    zero-knowledge track. Near-term ZK is halo2/KZG, classical-secure.

B8. BUILD-TIME VS RUNTIME DEPENDENCIES — record the distinction.
    OpenRouter and other development tools are build-time. The vendor
    independence claim governs runtime only.

## 4. THE ZK BUILD PROGRAM

C1. TWO DISTINCT PROOFS
    (a) ZK SOLVENCY: public commitment to account state, public aggregate,
        public epoch; private balances and blinding factors.
    (b) zkML INFERENCE: public model commitment and verdict; private
        features and activations.

C2. COMMITMENT SCHEME
    Near-term: Poseidon(value || blinding), circuit-friendly in halo2.
    PQ track: SHA-512 commitment inside FRI per D150.

C3. REQUIRED CONSTRAINTS — solvency
    - Each balance bit-decomposed, every bit constrained boolean.
    - Bit width fixed and published.
    - Input count bounded so n * 2^width cannot reach the field modulus.
    - Sum of witnesses equals the public aggregate, no wrap.
    - Witness balances open the published state commitment.
    - Epoch/nullifier bound in, replay rejected.
    Without range constraints the proof is forgeable. This is the single
    most important line in this file.

C4. REQUIRED CONSTRAINTS — zkML
    - Model weights committed and public; prover cannot swap models.
    - Features private. Quantisation scale published and enforced.
    - Verdict is the only revealed output. Deterministic inference.

C5. EZKL VISIBILITY
    Verify against installed EZKL 23.0.5 which visibility values exist and
    how they map to public inputs vs witness. Read the installed schema.
    Do not assume keyword names.

C6. SRS / SETUP
    Verified perpetual powers-of-tau with published provenance, or own
    multi-party ceremony with published transcript. Record artifact digest
    and verification method. FRI needs no trusted setup and is the stronger
    long-term answer.

C7. SCALE-UP
    Raise scale and input count. Record proving time, verification time,
    and proof size at each scale. Publish the curve.

C8. GATES BEFORE THE ZK CLAIM FLIPS
    [ ] Visibility verified against installed EZKL
    [ ] Commitment scheme implemented and tested
    [ ] Per-balance range constraints implemented
    [ ] Overflow bound proven, adversarial inputs tested
    [ ] State-commitment opening verified in-circuit
    [ ] Epoch/nullifier binding, replay rejected
    [ ] Model commitment for zkML
    [ ] SRS provenance attested, or FRI track used
    [ ] Fabricated balancing set REJECTED
    [ ] Negative balance REJECTED
    [ ] Swapped model REJECTED
    [ ] Replayed proof REJECTED
    [ ] Scale and timing measured and published
    [ ] Independent verifier reproduces verification
    [ ] Third-party circuit review
    On closure: F22 flips, T21 closes, "(in build)" comes off.

C9. The ZK proof is not post-quantum until the FRI track lands. BN254
    pairings are Shor-breakable. That is a property of the curve, not a
    reduction of the claim.

## 5. ADDITIONS THAT PUT THE PROJECT AHEAD OF THE DECK

D1. Recursive proof aggregation — one proof for many receipts or epochs.
D2. Post-quantum zero-knowledge via FRI + SHA-512 (D150). Highest leverage.
D3. Revocation proofs — authority valid at time of act, revocation effective
    from a stated registry size.
D4. Audit-trail proofs — any historical act verifiable without HARMOS.
D5. PUF binding — enrolment, challenge-response, receipt binding, spoof
    resistance evidence.
D6. Verdict Court — case commitment, evidence inclusion, dual-signed ruling.
D7. Threshold signing — t-of-n within each family.
D8. Transparency witnesses — independent co-signing of observed roots.
D9. Public client-side verifier — no account, anchor check included.
D10. Published spec, vectors, KAT provenance.

## 6. ORDER OF WORK

1. Investor demo receipt. Does not depend on ZK. Ship first.
2. Benchmark artifacts for the two measured claims.
3. CI KAT pipeline.
4. Primitive status measurement, then build to 8/8.
5. ZK program C1-C7, then gates C8.
6. Part 5 in leverage order: D2, D3, D4, D9, D1, D7, D8, D5, D6, D10.

No claim is removed. Every claim is either already true or has a build task
above it.
