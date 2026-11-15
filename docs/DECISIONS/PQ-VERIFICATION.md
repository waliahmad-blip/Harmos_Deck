> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# PQ-VERIFICATION — the after-completion post-quantum test programme

| | |
|---|---|
| Status | IN BUILD — the programme is defined here; it is NOT RUN. It executes when the platform is complete, per the founder's order |
| Authority | the founder's order, 2026-11-08: "after completing the project... we will test with the equations... adapt and test in the end after completing the project" |
| Governs | PQ-100 rung acceptance (D120), the KUN-PQ twelve, the E-series against the constraints, the NIST floor |
| Ledger | D120, D121, D83, D85, D92, D100, D108, D118, C5, C16, C17, C19, C20 |

---

## 1 · What this file is

The single test programme that runs when the platform is complete. Before it:
build. After it: the 7/7 claim of D120 §4 — or the honest ladder table showing
which rungs failed. A failing rung is published as failing; that is the
programme working, not the programme failing.

Three layers, one programme:

| Layer | What it is | Authority |
|---|---|---|
| The floor | NIST conformance — FIPS 203/204/205 primitives, IR 8547 timeline | the standards the primitives already are |
| The wall | the PQ-100 ladder, R1–R7, one passing test per rung | D120 |
| The invention | the founder's equations — the twelve, tawātur, E14, KUN-PQ itself | this stage's decrees, D120–D121 |

The floor is checked, never trusted. The invention is where "more advanced
than anyone in the post-quantum world" is earned — measured, per C19.

## 2 · Preconditions — what must be true before this programme runs

### 2.1 · Phase A — before the first anchor (the free window; measured open: zero receipts, zero anchors)

| Item | Test that closes it |
|---|---|
| SHA-512 digests built (D140 — decided, unbuilt) | root digest 64 bytes, re-derived by two tools |
| E6 clock skew (must run before the first anchor) | skew < the signed_at→anchor gap |
| D95 tree semantics decided and recorded (D149: RFC 6962, all three trees) | ledger row exists |
| Genesis epoch 0 written (§28.3) | log_id reproducible from the genesis statement |
| D83 second family resolved | SLH-DSA wheel present, dependency added, or D84 LMS — founder's, evidenced |

### 2.2 · Phase B — platform completion

| Item | Test |
|---|---|
| P0 rows closed: P0-01, P0-03, P0-05 | each closed by a regression test that fails if the defect returns (C16, §31.4) |
| Suite green from a bare shell | 1,682+ passed, exit=0 (the 2026-11-08 gate ran 1,682) |
| `verify_all.py --self-test` | PASS — every detector fired |
| KUN-PQ v2 built, or the ladder honestly shows R7 NOT RUN | build evidence or an honest row — no third option |
| E13 second verifier exists (§25, D101, C13) | two independent implementations agree byte-for-byte over the corpus |

### 2.3 · Phase C

First anchor cut, receipts flowing — then this programme runs end to end,
§11's order.

## 3 · The PQ-100 ladder — rung acceptance tests (D120 §2)

| Rung | Acceptance test | Pass condition | Classical / quantum |
|---|---|---|---|
| R1 ML-DSA-87 receipts | KAT vectors (`tests/vectors/mldsa87_kat.json`, 348,766 B, measured) round-trip; `len(sig) == 4,627` and `len(pk) == 2,592` asserted on every call | all KAT pass; one flipped byte → reject with the correct error | ~2^192 / ~2^128 (Cat 5, Module-LWE/SIS) |
| R2 SLH-DSA daily root | second-family signature verifies; `len(sig) == 29,792` asserted | independent assumption documented — if the lattice breaks, daily roots remain attributable | ~2^192 / ~2^128 (Cat 5, hash-only) |
| R3 SHA-512 digests | root digest re-derived by two independent tools (G0 pattern); consistency proofs under SHA-512 | byte-for-byte agreement | collision 2^256 / ~2^170.7 (BHT 2^(n/3), n=512) |
| R4 hash-only permanence | the anchor path greps clean of every number-theoretic primitive; OTS proof verifies against a Bitcoin header | zero hits, proof verifies | none needed — hashes only |
| R5 ML-KEM transport | hybrid handshake completes; the wheel's `mlkem` module was measured present 2026-11-08 | key establishment succeeds; the classical leg, if any, documented | ML-KEM-768: Category 3 (≈ AES-192: 2^192 / 2^96 under Grover) |
| R6 session tokens | the JWT algorithm probe recorded — the one unresolved row of the 2026-11-08 posture | HS256 passes (HMAC-SHA-256: 2^256 / 2^128 key search); ES256/RS256 fail the rung (Shor) | per algorithm |
| R7 KUN-PQ | the twelve (§5) + the E-series over the constraints (§6) + E13 agreement on the proof transcript | all twelve green; rank gate clean; two implementations agree | unconditional in the quantum random oracle model — no believed-hard assumption (the only rung with this property) |

One passing test establishes a rung (the status vocabulary). The ladder is
published exactly as measured: **0 of 7 today.**

## 4 · The NIST floor

| Check | Test |
|---|---|
| FIPS 204 conformance | the KAT file; sizes asserted; domain separation present |
| FIPS 205 conformance | SLH-DSA vectors once the second family lands (D83 §5's wheel check was measured absent 2026-11-08 — the dependency decision is the founder's) |
| FIPS 203 conformance | ML-KEM encaps/decaps round-trip |
| IR 8547 timeline | every algorithm in the CBOM carries its deprecation row (quantum-vulnerable PKC deprecated after 2030, disallowed after 2035 — the clock on R5, R6) |
| SP 800-208 | if LMS is chosen (D84): the stateful discipline — counter in the TPM (F34's access gap measured 2026-11-08), one-time keys never reused |

## 5 · The KUN-PQ twelve — "the bar until we succeed" (D120 §5)

Carried from the founder's brief; these bind KUN-PQ and are not negotiable:

| # | Test | Expect |
|---|---|---|
| 1 | Golden vector, N=4, residual 10^-12 | accept |
| 2 | Perturb one ψ cell by 1 ulp | reject |
| 3 | Set ⟨φ\vertψ⟩ = 1+ε | reject |
| 4 | Pure state ($\rho=\vert\psi\rangle\langle\psi\vert$) | terms 5, 6 constant — assert they still evaluate |
| 5 | Ω = 1 | ln Ω = 0 |
| 6 | Negative λ_i | reject |
| 7 | λ_i not summing to 1 | reject |
| 8 | Non-Hermitian ρ | reject |
| 9 | τ too small | reject |
| 10 | All 16 parameters varied ±10% | no panic, only residual change |

KUN-PQ additions (v2 §3): SHA-512 inside the FRI commitment layers (64-byte
digests, D150); no SRS anywhere; transparent setup; soundness designed inside the
proven Johnson regime, not the conjectured one.

## 6 · The E-series against the constraints

| ID | Method against KUN | Falsifier |
|---|---|---|
| E1 Khayyām (RUN — the method, re-applied) | Jacobian rank at the witness, all nine terms | rank < unknowns → an under-constraint hole |
| E3 al-Bīrūnī | total error budget vs τ | error > τ |
| E5 Ibn al-Shāṭir | fix subsets of the 16 parameters at zero, re-solve | a load-bearing parameter drops out with no residual change |
| E7 Thābit | every constant's interval provenance | an endpoint derived from a name value (C20) |
| E12 al-Kāshī | per-step bounds through the quantisation chain | accumulated bound < measured error — a step's bound was wrong |
| E13 ijmāʿ | two independent implementations agree on the proof transcript | any disagreement — a P1 finding about one of the two |
| E14 ihsāʾ (NOT RUN) | the counting, both conventions | any landing relied upon rather than recorded |

D108 binds: the E-series buys **quality, not security**. The rungs (§3) carry
the security claims; the E-series makes them verifiable. No surface may
conflate the two.

## 7 · The founder's equations

### 7.1 · Tawātur

$$k > \frac{\log(V/C)}{\log(1/p)}$$

with $V$, $C$, $p$ published in `PARAMETERS.md` §5 (committed b3939ca; the values remain UNVERIFIED — founder decision). Recorded: today k = 2
is unstated and means nothing. The equation fires at completion over the
witness quorum (§26) and completes D93's M4.

### 7.2 · The twelve

§5 — rung 7's acceptance gate. "The twelve are the bar until we succeed."

### 7.3 · The ladder

§3 — the founder's measured-superlative instrument (D120, C19). At 7/7 the
permitted compound claim of D120 §4 activates; until then the published
surface is the table itself.

## 8 · Adversarial tests

| Test | Expect |
|---|---|
| Tamper-must-fail (the N-rays gate) | one flipped byte in a signature, proof, digest or receipt → reject, correct error code, no silent pass |
| Mutation harness (E8) | every surviving mutation is a finding |
| Differential testing (E9) | two Merkle implementations; old-vk vs new-vk circuits on identical inputs |
| Prompt injection (ASK §14) | checker-directed instructions never raise a score; ceiling CHECK; forged receipt fields → DO NOT USE |
| Non-convergence | raise — never a partial witness (the brief's §13) |

## 9 · Evidence storage

One file per test: `evidence/pq/<test-id>.out`, hashed into the append-only
evidence log per QUALITY_GATE's `ws-check` specification (the script is
specified, not built — until it exists, the outputs follow the ledger's
pasted-evidence pattern). The `evidence/` tree does not exist today
(measured 2026-11-08); this programme's first run creates it.

## 10 · What this programme does not prove

- Not the continuous equation, not physical truth, not the calibration of
  the 16 parameters — the brief's own §1 caveats, carried.
- Not that the Names or the Records secure anything (C20; E14 measures,
  it never consumes).
- Not a break of Shor — nothing breaks a theorem; the rungs sidestep it by
  using no problem it touches. No surface may claim otherwise.
- D108: the E-series is quality, not security — verbatim.
- No superlative without its measure, comparator and date (C19).

## 11 · Order of execution

Phase A (§2.1) → Phase B (§2.2) → first anchor → the floor (§4) → the rungs
R1→R7 (§3) → the twelve (§5) → the E-series (§6) → adversarial (§8) →
publish the ladder table as measured. A rung that fails is published as
failed and the 7/7 claim does not activate.

## 12 · Status

NOT RUN. Defined 2026-11-08. Executes at platform completion, per the
founder's order. Until then, the ladder is the claim: 0 of 7, zero receipts,
zero anchors — published as it is.