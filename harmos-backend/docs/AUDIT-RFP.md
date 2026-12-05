# Harmos — Audit Request for Proposal (2026-12-05)

**Status:** ready to send. Target firms: Zellic, Veridise, OtterSec,
Least Authority, ABDK.

## 1. What we are

Harmos is a sealed, dispute-adjudicating commerce platform. Every state
transition is post-quantum signed (ML-DSA-87, FIPS 204) and sealed into
an RFC 6962 Merkle tree, anchored daily to Bitcoin via OpenTimestamps.
The ZK circuit (KUN-PQ) proves the physics kernel's convergence
certificate.

**Scale:** ~11k lines of novel crypto (Python + Rust + Go, byte-identical
differentials), 5,700+ tests, 1,737 NIST ACVP vectors green, a Lean
formalization of the fold, an EasyCrypt transcript game.

## 2. What we need audited

### Engagement A — the ZK circuit (the priority)

| # | Surface | What to check |
|---|---|---|
| 1 | The soundness ledger | Recompute every term. Verify the theorems are correctly applied. `docs/DECISIONS/KUN-SOUNDNESS-LEDGER.md` |
| 2 | The R1CS arithmetization | Does the circuit prove what it claims? Can a malicious witness satisfy the constraints with a false statement? |
| 3 | The FRI parameters | Are 33 queries + 24-bit grinding actually 131 bits? Is the proximity theorem correctly instantiated? |
| 4 | The transcript binding | Is the Fiat-Shamir transform secure? The EasyCrypt axiom — prove or bound it. |
| 5 | The convergence theorem | Does the SOS certificate prove a verified finite trajectory? Is the bridge (fixed-point encoding + no-wrap) sound? `docs/DECISIONS/KUN-CONVERGENCE-THEOREM.md` |
| 6 | The mirrors | Do Python, Rust, and Go actually agree? Are the differentials complete? |
| 7 | The formal artifacts | Are the Lean theorems real (no `sorry`)? Is the EasyCrypt game meaningful? |

**Estimated effort:** 6–8 weeks, 2–3 auditors.

### Engagement B — the seal layer

| # | Surface | What to check |
|---|---|---|
| 1 | ML-DSA-87 verification | FIPS 204 conformance, context separation, the 23-field contract |
| 2 | Revocation | The supersede chain, freshness, the rotation timer |
| 3 | The guard | Fail-closed, the multi-entity flush edge case |
| 4 | Key management | The genesis root (1-of-1), the signer seed, the bundle |
| 5 | The Rust microservice | Memory safety, the pyo3 boundary |

**Estimated effort:** 3–4 weeks, 1–2 auditors.

## 3. What we will provide

- Full source access (private repo, NDA)
- The soundness ledger, the convergence theorem, the audit scope
  (`docs/AUDIT-SCOPE.md`, 36 surfaces)
- A staging environment with the live gateway
- The test suite (5,700+ tests, all green)
- The formal artifacts (Lean + EasyCrypt)
- A named point of contact (the founder)

## 4. What we need from you

1. **A quote** — fixed-fee or time-and-materials, per engagement.
2. **A timeline** — start date, duration, report date.
3. **A team** — names, ZK/crypto experience, prior audits.
4. **A methodology** — manual review, tooling, formal methods.
5. **A deliverable** — a public report (we will publish it), a private
   findings list, a re-test window.

## 5. The budget

**Engagement A:** $60k–$120k
**Engagement B:** $30k–$60k
**Total:** $90k–$180k

Funded by the seed round. The deck says "third-party cryptanalysis and
external audit are funded milestones of this round."

## 6. The timeline

- **RFP sent:** 2026-12-05
- **Quotes due:** 2026-12-19
- **Engagement A start:** 2027-01-05 (target)
- **Engagement A report:** 2027-02-16 (target)
- **Engagement B start:** 2027-01-19 (target)
- **Engagement B report:** 2027-02-16 (target)

## 7. The questions we will ask

1. Have you audited a FRI-based proof system before? Which?
2. Have you audited a Poseidon2 implementation? Which field?
3. Have you worked with Lean or EasyCrypt?
4. What is your false-negative rate on ZK circuits?
5. Will you publish the report? (We want a public report.)

## 8. Contact

wali.ahmad@harmos.ai
