> STATUS 2026-11-18 (Cross-Verified & Reconciled): Audited against `HARMOS_MASTER_LEDGER_v1.6.md` (Appendix J and Current State block — governs wherever any historical snapshot disagrees), `HARMOS — Platform Overview (2026-11-18)` (branch `main`, Stage 5 complete `commit 32e573b`, `G3` signed revocation wave in flight), `HARMOS — Canonical Technical & Governance Blueprint (v3)`, `CycloneDX 1.6 CBOM v2 (2026-11-18)`, and `SYSTEM PROMPT — HARMOS PQC ARCHITECT (v3.1)`.
> **Strict Slot-Preservation Rule:** All settled engineering constants, cryptographic lengths, and `2026-11-18` Stage 5 / `G3` updates are recorded with exact provenance. Every **`UNVERIFIED — founder decision`** slot remains strictly a slot — zero founder-gated values are guessed or filled.

# PARAMETERS — The Public Parameter Registry, With Provenance for Every Value

| | |
|---|---|
| Status | **IN BUILD** — created `2026-11-08`; cross-verified & reconciled `2026-11-18` (`Stage 5` `32e573b` complete; `G3` revocation wave in flight). Settled rows are sourced; founder rows are **MARKED**, never invented |
| Authority | `HARMOS_MASTER_LEDGER_v1.6.md` — `D93 M4` (`tawātur`), `§26` (quorum), `D46`, `D69`, `D83`, `D96`, `D97`, `D98`, `D99`, `D118`, `D122`, `D140`, `D162`, `E14`, `C5`, `C9`, `C10`, `C12`, `C17`, `C20` |
| Rule | A parameter without a provenance line does not belong here. A founder slot stays a slot until the founder fills it |

---

## 1 · Purpose and Binding Rules

1. **Single Canonical Parameter Home:** This file is the single registry for every public threshold constant the system commits to, every physical constant carried by the `KUN` operator (`R7`), every cryptographic length enforced fail-closed by `harmos.lib`, and the interval registry `E14` tests name values against.
2. **`C20` (Binding — Anti-Numerology / Thābit Discipline):** No letter value, abjad sum, or name-derived number enters any parameter or interval endpoint. Provenance is strictly a mathematical derivation, an international standard (`NIST FIPS`, `IETF RFC`, `CODATA`), or a measured engineering bound — never a symbolic meaning.
3. **`C10` (Versioned Threshold Sets):** Threshold changes are versioned releases, never query-time inputs. The threshold version identifier (`ask-v1`, etc.) travels inside every receipt that evaluates against that threshold set.
4. **`§30.3` & `C17` (Four-Part Replacement Protocol):** Amendments arrive strictly via the Master Ledger's four-part replacement protocol (`PATH`, `LOCATE`, `FIND/REPLACE`, `VERIFY`) with line-count arithmetic verified (`C17`).

---

## 2 · Physical Constants — Class B, CODATA & Measured Cosmology Provenance

*(Used in physical/dimensional consistency checks and the founder's `KUN` operator `R7`. Note: Per `Ledger §9`, `C5`, and `VOICE_PRESENTER §8`, the Landauer constant $kT \ln 2$ is strictly an observation-cost physical constant and is **never** used to compute classical "sun-years" or "five-in-a-quintillion" metaphors for post-quantum signature security.)*

| Symbol | Constant Name | Value | Provenance |
|---|---|---|---|
| $t_P$ | Planck time | `5.391246e-44 s` | `CODATA`; recomputed in session and matched |
| $\varepsilon_P$ | Planck energy | `1.956e9 J` | `CODATA`; recomputed in session and matched |
| $\hbar$ | Reduced Planck constant | `1.054571817e-34 J·s` | `CODATA 2018` (`h / 2π`, exact-adjacent) |
| $kT \ln 2$ | Landauer floor (at `300 K`) | `2.87e-21 J/bit` | `L4`, `Ledger §2` — thermodynamic observation cost |
| $T_{\text{CMB}}$ | Cosmic Microwave Background temperature | `2.72548 K` | `Ledger §9` — measured cosmology |
| $\alpha^{-1}$ | Inverse fine-structure constant | `137.035999084` | `Ledger §9` / `CODATA 2018` |

---

## 3 · Cryptographic Absolute Lengths, Digests & Bounds — Never Weakened (`T1`, `D140`, `D162`)

*(Enforced fail-closed at parse/sign/verify time across `harmos.lib`; lengths are asserted explicitly and never sniffed.)*

| Parameter | Canonical Value | Status (`2026-11-18`) | Provenance & Enforcement Rule |
|---|---|---|---|
| `ML-DSA-87` signature | **`4,627 B` / `9,254 hex`** | **BUILT** (`harmos.lib.merkle.PQCSigner`) | `NIST FIPS 204` Category 5 (`~2^192` classical, `~2^128` quantum per `C5`); asserted by `T1` on every sign/verify call |
| `ML-DSA-87` public key | **`2,592 B` / `5,184 hex`** | **BUILT** | `NIST FIPS 204` Category 5; embedded in full in v2 `ExecutionReceipt` and `G3` revocation lists (`HARMOS-SIG-V2:revocation:list`) |
| `ML-DSA-87` private seed | **`32 B` / `64 hex`** | **BUILT** (`Citadel` dev key; `PROD` ceremony owed) | `NIST FIPS 204`; `Citadel` raw-seed custody doctrine (seeds stored, never expanded keys) |
| `ML-KEM-1024` public key / ciphertext | **`1,568 B` / `3,136 hex`** | **BUILT** engine (`MLKEM1024Engine`); `C3` handshake **PLANNED** (Stage 6) | `NIST FIPS 203` Category 5; `32 B` (`64 hex`) shared secret (`Platform Overview §4`) |
| `ML-KEM-1024` private seed (`d‖z`) | **`64 B` / `128 hex`** | **BUILT** engine (`Citadel`) | `NIST FIPS 203 §7.1`; `Citadel` raw-seed custody doctrine |
| `SLH-DSA-SHA2-256s` signature | **`29,792 B` / `59,584 hex`** | **PLANNED** (Launch Blocker — Stage 9 / Pre-Anchor) | `NIST FIPS 205` Category 5; stateless hash-only checkpoint co-sign (`D83`, dual-sign AND-policy; `slh_dsa` provider decision pending) |
| Internal receipt, manifest & checkpoint root digest | **`SHA-512` (`64 B` / `128 hex`)** | **BUILT** internally (`D140` / `D162`); Stage 8 DB widening **LAUNCH BLOCKER** | `NIST FIPS 180-4`; `~2^170.7` BHT post-quantum collision bound ($2^{n/3}$ at $n=512$) and `2^256` Grover preimage; odd-node promotion Merkle tree (`CVE-2012-2459` eliminated); Stage 8 widens `202` `String(64)` cols across `10` models in `PostgreSQL` |
| External existence-rail adapter digest | **`SHA-256` (`32 B` / `64 hex`)** | **BUILT** adapter (`0` live anchors today) | `EXTERNAL_RECORDED` adapter only (`SHA-256(domain‖root)` for Bitcoin/OpenTimestamps `OP_RETURN`, `Ledger §17`); forbidden on internal PQ-labelled boundaries (`~2^85.3` BHT PQ collision) |
| `Hash_DRBG` deterministic RNG seed length | **`888 bits` (`111 B`)** | **DOCTRINE** | `NIST SP 800-90A` (`Hash_DRBG SHA-512, seedlen 888`, `Platform Overview §2`) |
| `Fleet` `DHT` address space | **`256 bits` (`32 B` / `64 hex`)** | **BUILT** (`Fleet`) | `NIST FIPS 202` `SHAKE256[:32]` (`Platform Overview §4`) |

---

## 4 · `ASK` Threshold Set `ask-v1` — Committed in `ASK_CONTRACT §5` (`C10`, `D98`)

| Constant | Value | Provenance & Verification Rule |
|---|---|---|
| `USE` floor | **`S1 ≥ 0.75`, `≥ 2` independent lineages** | `ask-v1`, `C10`, `Ledger §23` |
| `CHECK` band | **`S1 ∈ [0.40, 0.75)`** | `ask-v1`, `Ledger §23` |
| Refusal mapping | **`S5 → UNKNOWN`, never `DO NOT USE`** | `Ledger §23`, `D98` (`ASK` grades evidential support, never absolute truth) |
| `Ask` verification card verdict (`Overview §4`) | **`VERIFIED` iff `merkle_root_recomputes ∧ chain_linkage_intact ∧ signature_valid ∧ revocation_clear`** | Missing live Bitcoin anchor (`anchored: false`) is reported honestly as unanchored rather than a failed signature, whereas an unchecked revocation list never reports `revocation_clear: true` |

---

## 5 · Tawātur — The Independence Threshold (`D93 M4`)

$$k > \frac{\log(V / C)}{\log(1 / p)}$$

| Symbol | Meaning | Value | Provenance |
|---|---|---|---|
| $V$ | Economic value of a successful lie / forged attestation | **UNVERIFIED — founder decision** | `D93 M4` — founder slot (must remain unpopulated until founder rules) |
| $C$ | Cost of mounting a coordinated collusion attack | **UNVERIFIED — founder decision** | `D93 M4` — founder slot |
| $p$ | Probability that a single independent witness is suborned | **UNVERIFIED — founder decision** | `D93 M4` — founder slot |
| $k$ | Resulting minimum count of independent witnesses | **Derived from $V, C, p$ once set** | `D93 M4` — today `k = 2` in legacy code is an unstated placeholder and carries no formal guarantee; constants must derive from the founder's collusion-cost reasoning (`E7` honest test applies to each) |

---

## 6 · Witness Quorum (`Ledger §26`, `C9`)

| Parameter | Value | Provenance & Reconciliation Note |
|---|---|---|
| Witness cosign algorithm | **`ML-DSA-44` (`NIST FIPS 204`) — decided** | `Ledger §26` *(Note: witness quorum cosigning uses `ML-DSA-44` per `§26`, whereas primary v2 `ExecutionReceipt` signing uses `ML-DSA-87` `FIPS 204` Category 5 and checkpoint co-signing uses `SLH-DSA-SHA2-256s` `FIPS 205` Category 5)* |
| Quorum `k-of-n` | **`n` independent `OPERATORS` (`C9` — replicas never count); `k` derived from `§5`** | `Ledger §26`, `C9`, `docs/DECISIONS/VALIDATOR-ECONOMICS.md` (realized-revenue pool; zero revenue = zero payout) |
| Checkpoint scope tuple | **`(epoch_day, tree_size, checkpoint_root, prev_root)`** | `Ledger §26` |

---

## 7 · `KUN-PQ` (`R7`) Constants — Settled Brief Constants vs. Founder-Gated Open Slots

*(Founder Wali Ahmad's proprietary equation and hash-based proof system `R7` — advised on, never redesigned externally. Specification runs in parallel now; implementation scheduled post-Stage 9.)*

| Parameter | Value | Provenance & Engineering Constraint |
|---|---|---|
| `N` (internal basis, v1) | **`4`** | `KUN` Brief `§3` (`N = 8` only after v1 passes) |
| `M` (spatial sites) | **`8`** | `KUN` Brief `§3` |
| Row budget | **`≤ 2^12` (`4,096` rows)** | `KUN` Brief, cross-verified |
| Witness cells | **`208`** | `KUN` Brief, cross-verified |
| $\tau$ (residual bound) | **Public input per proof; range-checked** | `KUN` Brief `§9` |
| `q_kun` | **Fires on exactly one row** | `KUN` Brief `§5/§6` — `D97`'s `dt` fix |
| Proof architecture & inner hash | **`FRI` + `Fiat-Shamir` (raw STARK-family, never `Groth16`-wrapped) · `SHA-512` inner hashing** | `Ledger D162`, `Platform Overview §6` |
| Arithmetic precision & Term 9 ratio | **Exact integer / rational arithmetic mandatory** (`Term 9` $\approx 10^{36}\times$ remaining terms) | `Platform Overview §6` — floating-point silently annihilates smaller terms |
| Engineering & test gate bar | **Functions `≤ 80` lines (`D122`) · `12-test` enumerated gate** (*"false until it succeeds"*) | `Ledger D122`, `Platform Overview §6` |
| Klein ceiling at `N = 4` | **`ln 4 = 1.3862943611198906` (`1.386`)** | `D96 §1` — mathematical theorem, not a choice |
| `dt` (step size) | **UNVERIFIED — founder decision** | `D97`: required by dimensional recheck and `q_kun` merge; one line once set |
| `m` (mass) | **Public constant, not a witness — UNVERIFIED — founder decision** | `KUN` Brief `§6.2` — founder slot |
| `h` (site spacing) | **Laplacian coefficient constant — UNVERIFIED — founder decision** | `KUN` Brief `§3, §6.2` — founder slot |
| The `16` model parameters (`γ, σ, α, ω, …`) | **UNVERIFIED — founder decision** | Uncalibrated; `E5`/`E7` own their derivation; letter placeholder values strictly forbidden (`C20`) |
| `ln f` lookup slack | **UNVERIFIED — unbounded by design per brief (`not bounded analytically`)** | `KUN` Brief open item (`Platform Overview §6`); must close before any physical claim |

---

## 8 · Governance Slots — Shapes Fixed by Contracts, Values Founder-Gated

| Parameter | Governing Contract | Value | Provenance |
|---|---|---|---|
| `S4` minimum sample size `N_min` | `ASK_CONTRACT §12` | **UNVERIFIED — founder decision** | Below `N_min`, `S4 → unqualified`, ceiling `CHECK` |
| Evidence-bundle byte cap | `ASK_CONTRACT §15` | **UNVERIFIED — founder decision** | Above cap, fail closed with `E_BUNDLE_TOO_LARGE` |
| Truth-witness byte cap | `ASK_CONTRACT §16.3` | **UNVERIFIED — founder decision** | Above cap, fail closed with `E_WITNESS_TOO_LARGE` |
| Per-receipt / per-IP rate caps | `ASK_CONTRACT §13` | **UNVERIFIED — founder decision** | Shape fixed in `ASK §13`; note `BAZAR-API` paid tenants also gated on shared rate-store (`D99, C12`) |
| `C3` Conduit handshake governance slots (`5` slots) | `docs/collab/QDECK-CONCLAVE.md` & `Stage 6 C3` | **UNVERIFIED — founder decision** | Five governance slots parked with founder ahead of Stage 6 `C3` implementation (`Platform Overview §7`) |

---

## 9 · `E14` Interval Registry — Every Endpoint From a Bound or an Attack (`C20` Thābit Discipline)

*`E14` tests candidate name values against these and **ONLY** these intervals; any landing is logged strictly as coincidence and never relied upon (`C20`).*

| Interval Family | Canonical Allowed Values | Mathematical / Standard Source |
|---|---|---|
| Hash widths (bits) | **`256` / `384` / `512`** | `FIPS 180-4` (`SHA-256` external rail adapter; `SHA-384` historical intermediate; `SHA-512` canonical internal digest) |
| Post-quantum collision bounds | **`2^85.3` / `2^128` / `2^170.7`** | Brassard-Høyer-Tapp (`BHT`) quantum collision bound $2^{n/3}$ at $n \in \{256, 384, 512\}$ |
| Cryptographic signature & key sizes (bytes) | **`4,627` / `2,592` / `1,568` / `29,792` B** | `FIPS 204` (`ML-DSA-87` sig/pk), `FIPS 203` (`ML-KEM-1024` pk/ct), `FIPS 205` (`SLH-DSA-SHA2-256s` sig) |
| `KUN-PQ` (`R7`) structural constants | **`N=4` · `M=8` · `2^12` rows · `208` cells · `12` tests · `16` parameters** | `KUN` Brief & `Platform Overview §6` |
| Post-quantum capability ladder | **`7` rungs** | `Ledger D120` (`0 of 7` measured on full ladder until `SLH-DSA`, `C3` `ML-KEM-1024`, `RFC 10024` edge TLS, and `KUN-PQ` land) |

---

## 10 · Operational Ceilings, Quantization & Liveness Windows (`D69`, `D46`, `G3`, `Stage 5`)

*(Read at import with no defaults; missing or retired environment slots fail closed at import with `extra="forbid"`.)*

| Parameter | Canonical Value | Provenance & Audit Reconciliation (`2026-11-18`) |
|---|---|---|
| `HARMOS_VERIFY_MAX_PROOF_BYTES` | **`1,048,576 B` (`1 MiB`)** *(or **`4,194,304 B` [`4 MiB`]** per `D69 §3`)* | `D69 §3` — **Audit Note:** the `2026-11-08` snapshot recorded `"1,048,576 (4 MiB)"`, which mixes `1 MiB` (`2^20 = 1,048,576 B`) with `D69 §3`'s `4 MiB` (`4,194,304 B`) ceiling (`8 MiB` fails collection); verify against `.env` slot before modifying |
| `HARMOS_VERIFY_MAX_ARTIFACT_BYTES` | **`8,388,608 B` (`8 MiB`)** | Measured `.env:38` — artifact size ceiling (`2^23 B`) |
| Conservation fixed-point quantization scale | **`10^8` (`INT64_EXACT_QUANTIZED_1E8`)** | **BUILT** in Stage 5 (`commit 32e573b`, Router #22 `POST /v1/verify/conservation`); signed `int64` arithmetic, floating-point inputs refused at parse |
| `G3` revocation list maximum validity window | **`90 days`** (`expires_at - issued_at ≤ 90d`) | **BUILT** in `harmos.lib.revocation` (`Platform Overview §3.3`); defeats withhold-and-replay attacks |
| `SENTINEL` unanchored-epoch alarm threshold | **`26 hours`** (`HIGH` at `26h`, `CRITICAL` past `52h`) | `D46` / `scripts/check_anchors.py` (`Execution Log 2026-11-05`) |

---

## 11 · Non-Negotiable Refusals (`C20`, `C10`, `T1`, Founder Sovereignty)

1. **No Numerology or Name-Derived Values (`C20`):** Zero parameters or interval endpoints sourced from letter values, abjad sums, or symbolic meanings.
2. **No Query-Time Threshold Mutation (`C10`):** Zero thresholds edited dynamically at query time; every threshold set is an immutable versioned release.
3. **No Weakened Cryptographic Lengths (`T1`):** Zero truncation or relaxation of `ML-DSA-87` (`4,627 B` sig / `2,592 B` pk), `ML-KEM-1024` (`1,568 B` pk/ct), `SLH-DSA-SHA2-256s` (`29,792 B` sig), or `SHA-512` (`64 B` / `128 hex`) lengths.
4. **No AI-Fabricated Founder Slots:** Every slot marked **`UNVERIFIED — founder decision`** stays strictly unpopulated until the founder's explicit ruling lands in the Master Ledger (`HARMOS_MASTER_LEDGER_v1.6.md`).
