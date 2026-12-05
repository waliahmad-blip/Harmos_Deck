# Harmos Threat Model (draft for audit engagement)

**Status:** DRAFT — K5 preparation. Not yet reviewed by the founder.
**Scope:** the seal layer, the KUN circuit, the ZKML adaptation, the
gateway, and the revocation plane.

## 1. Assets (what an attacker wants)

| Asset | Where | Impact of compromise |
|---|---|---|
| Genesis root key | SLH-DSA, 1-of-1 today / 3-of-5 at ceremony | forges revocation lists; every receipt verifiable-but-false |
| Delegated signer seeds | HARMOS_BAZAR_SIGNER_SEED env | seals arbitrary state transitions |
| Seal event streams | seal_events table | history rewrite (detectable via Merkle root) |
| Revocation bundles | ~/.config/harmos/ | disables verification or freezes it stale |
| KUN soundness | the 124.83-bit floor | false physics proofs accepted |
| ZKML claims | ml/ package | false inference proofs accepted |
| Tenant API keys | identity plane | impersonation of tenants |
| Fee ledger | fee_engine | financial manipulation |

## 2. Trust boundaries

1. Tenant -> gateway (HTTPS, API keys, rate limits)
2. Gateway -> seal layer (in-process; the guard is the boundary)
3. Gateway -> revocation store (signed bundles, freshness-checked)
4. Prover -> verifier (KUN proofs; the transcript is the boundary)
5. Operator -> genesis root (the ceremony; currently 1-of-1 provisional)

## 3. Attack surfaces, ranked

| # | Surface | Class | Mitigation status |
|---|---|---|---|
| 1 | Genesis root custody | key theft | 1-of-1, three physical copies; F1 ceremony pending |
| 2 | Signer seed in env | secret leakage | env-var; no HSM; PL4-adjacent |
| 3 | Revocation freshness | staleness attack | TTL + rotation timer; tested |
| 4 | Seal guard bypass | unsealed mutation | fail-closed guard; tested (multi-entity flush bug proved it) |
| 5 | Transcript manipulation | proof forgery | FS binding; formally argued (K3); axiom-level |
| 6 | Table poisoning (ZKML) | wrong exp values | table committed to transcript; LogUp membership proof = P3 m2 |
| 7 | Route auth gaps | unauthorized access | route-auth gate; tested |
| 8 | Dependency supply chain | malicious dep | pip-audit in ci.yml; 2 CVEs ignored (justified, docs/CVE-JUSTIFICATIONS.md pending) |

## 4. Adversaries

| Adversary | Capability | Defeated by |
|---|---|---|
| Remote unauthenticated | network access only | rate limits, auth, fail-closed guards |
| Authenticated tenant | valid API key | realm isolation, per-plane sealing |
| Malicious insider (dev) | repo write | review, CI gates, sealed history |
| Quantum attacker (Shor) | large QC | ML-DSA-87 + SLH-DSA (integrity/authorship only) |
| Quantum attacker (Grover) | large QC | 256-bit hash outputs; 124.83-bit proof floor |

## 5. What we claim, and what we do not

CLAIM: integrity and authorship of sealed state survive Shor.
CLAIM: every sealed transition is attributable and tamper-evident.
CLAIM: KUN proofs carry >= 124.83 bits of soundness.
DO NOT CLAIM: confidentiality (key custody is the weak point).
DO NOT CLAIM: truth of oracle content (the oracle is a claim, not a proof).
DO NOT CLAIM: the genesis root is ceremony-grade (1-of-1 provisional).

## 6. Open items the audit must resolve

1. The guard's edge cases (the multi-entity flush was found by a bug,
   not by an audit).
2. The transcript binding proof (currently an axiom in K3).
3. The exp-table membership proof (P3 milestone 2 — designed, /tmp).
4. Key-custody operational security (F1 ceremony design, drafted).
5. The two ignored CVEs (justified — docs/CVE-JUSTIFICATIONS.md pending
   promotion; ecdsa unused, python-jose restricted at the decode site).
