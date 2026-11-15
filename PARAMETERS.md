# PARAMETERS — the public parameter registry, with provenance for every value

| | |
|---|---|
| Status | IN BUILD — created 2026-11-08. Settled rows are sourced; founder rows are MARKED, never invented (the reason this file waited) |
| Authority | D93 M4 (tawātur), §26 (quorum), D96, D97, D118, E14, C10, C20 |
| Rule | a parameter without a provenance line does not belong here. A founder slot stays a slot until the founder fills it |

---

## 1 · Purpose and rules

1. This is the single home for every public parameter the system commits to
   (threshold constants), plus the physical constants the KUN operator
   carries, plus the interval registry E14 tests name values against.
2. **C20, binding:** no letter value, abjad sum, or name-derived number enters
   any parameter or interval endpoint. Provenance is a derivation, a
   standard, or a measurement — never a meaning.
3. Threshold changes are version releases, never query-time inputs (C10).
   The version id travels in every receipt that uses a threshold set.
4. Amendments arrive per the ledger's four-part replacement protocol
   (§30.3): PATH, LOCATE, FIND/REPLACE, VERIFY — with the line-count
   arithmetic checked (C17).

## 2 · Physical constants — Class B, CODATA provenance

| Symbol | Value | Provenance |
|---|---|---|
| $t_P$ (Planck time) | 5.391246e-44 s | CODATA; recomputed this session and matched |
| $\varepsilon_P$ (Planck energy) | 1.956e9 J | CODATA; recomputed this session and matched |
| $\hbar$ | 1.054571817e-34 J·s | CODATA 2018, exact-adjacent |
| $kT\ln 2$ (Landauer floor) | 2.87e-21 J/bit at 300 K | L4, Section 2 — observation costs |
| CMB temperature | 2.72548 K | Section 9, measured cosmology |
| $\alpha^{-1}$ | 137.035999084 | Section 9 |

## 3 · Cryptographic absolute lengths — never weakened

| Parameter | Value | Provenance |
|---|---|---|
| ML-DSA-87 signature | 4,627 B / 9,254 hex | FIPS 204; asserted by T1 on every call |
| ML-DSA-87 public key | 2,592 B / 5,184 hex | FIPS 204 |
| SLH-DSA-SHA2-256s signature | 29,792 B | FIPS 205; asserted when R2 lands (D83) |
| Checkpoint root digest (target) | SHA-512, 64 B | D140 — decided, unbuilt; free until the first anchor |
| Receipt digest | SHA-512, 64 B for new objects; v1 SHA-256 legacy | D140 withdraws D85 §3 root-only wording; D162 confirms; current code SHA-256, conforming change pending (D163 item 4) |

## 4 · ASK threshold set `ask-v1` — as committed in ASK_CONTRACT §5

| Constant | Value | Provenance |
|---|---|---|
| USE floor | S1 ≥ 0.75, ≥2 lineages | ask-v1, C10 |
| CHECK band | S1 ∈ [0.4, 0.75) | ask-v1 |
| Refusal mapping | S5 → UNKNOWN, never DO NOT USE | §23 |

## 5 · Tawātur — the independence threshold (D93 M4)

$$k > \frac{\log(V/C)}{\log(1/p)}$$

| Symbol | Meaning | Value |
|---|---|---|
| $V$ | value of a successful lie | **UNVERIFIED — founder decision** |
| $C$ | cost of mounting the attack | **UNVERIFIED — founder decision** |
| $p$ | probability one independent witness is suborned | **UNVERIFIED — founder decision** |
| $k$ | resulting minimum independent witnesses | derived from V, C, p once set |

Recorded from the register: today k = 2 is unstated and means nothing. The
constants must come from the founder's collusion-cost reasoning — E7's honest
test applies to each.

## 6 · Witness quorum (§26)

| Parameter | Value |
|---|---|
| Cosign algorithm | ML-DSA-44 (FIPS 204) — decided |
| Quorum k-of-n | n independent OPERATORS (C9 — replicas never count); k derived from §5 |
| Scope tuple | (epoch_day, tree_size, checkpoint_root, prev_root) |

## 7 · KUN constants — settled by the founder's brief; open slots marked

| Parameter | Value | Provenance |
|---|---|---|
| N (internal basis, v1) | 4 | the brief §3; N=8 only after v1 passes |
| M (spatial sites) | 8 | the brief §3 |
| Row budget | ≤ 2^12 | the brief, cross-verified |
| Witness cells | 208 | the brief, cross-verified |
| τ (residual bound) | public input per proof; range-checked | the brief §9 |
| q_kun | fires on exactly one row | the brief §5/§6 — D97's dt fix |
| dt (step size) | **UNVERIFIED — founder decision** | D97: required by the dimensional recheck and the q_kun merge; one line once set |
| m (mass) | a public constant, not a witness — **UNVERIFIED — founder decision** | the brief §6.2 |
| h (site spacing) | the Laplacian coefficient constant — **UNVERIFIED — founder decision** | the brief §3, §6.2 |
| The 16 parameters (γ, σ, α, ω) | **UNVERIFIED — founder decision** | uncalibrated; E5/E7 own their derivation; never a letter value (C20) |
| ln f lookup slack | **UNVERIFIED — not bounded analytically** | the brief's own open item; must close before any physical claim |
| Klein ceiling at N=4 | ln 4 = 1.386 | D96 §1 — theorem, not a choice |

## 8 · Governance slots — shapes fixed by their contracts, values the founder's

| Parameter | Contract | Value |
|---|---|---|
| S4 minimum sample size N_min | ASK §12 | **UNVERIFIED — founder decision**; below it S4 → `unqualified`, ceiling CHECK |
| Evidence-bundle byte cap | ASK §15 | **UNVERIFIED — founder decision**; above it `E_BUNDLE_TOO_LARGE` |
| Truth-witness byte cap | ASK §16.3 | **UNVERIFIED — founder decision**; above it `E_WITNESS_TOO_LARGE` |
| Per-receipt / per-IP rate caps | ASK §13 | **UNVERIFIED — founder decision**; shape fixed there |

## 9 · E14 interval registry — every endpoint from a bound or an attack

| Interval family | Values |
|---|---|
| Hash widths | 256 / 384 / 512 |
| PQ collision levels | 2^85.3 / 2^128 / 2^170.7 (BHT 2^(n/3)) |
| Signature sizes | 4,627 / 2,592 / 29,792 B |
| KUN structure | N=4 · M=8 · 2^12 rows · 208 cells · 12 tests · 16 parameters |
| Ladder | 7 rungs |

E14 runs name values against these and ONLY these; a landing is recorded as
coincidence, never relied upon (C20, the Thābit discipline).

## 10 · Operational ceilings — the verify validator slots

Read at import with no defaults (D69 §2); set by conftest only where unset,
so a developer with pqc.env sourced is unaffected.

| Parameter | Value | Provenance |
|---|---|---|
| HARMOS_VERIFY_MAX_PROOF_BYTES | 1,048,576 (4 MiB) | D69 §3 — the PROOF ceiling; 8 MiB here fails collection |
| HARMOS_VERIFY_MAX_ARTIFACT_BYTES | 8,388,608 (8 MiB) | measured, .env:38 — the ARTIFACT ceiling; a different slot |

## 11 · What this file refuses

- No parameter sourced from a name value, an abjad sum, or a meaning (C20).
- No threshold edited at query time (C10).
- No absolute length weakened (Section 3 — T1's rule).
- No founder slot filled by an AI, including this one. A slot that says
  UNVERIFIED — founder decision — stays a slot until the founder's word lands in it.