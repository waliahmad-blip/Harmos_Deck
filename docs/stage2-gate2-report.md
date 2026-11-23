> STATUS 2026-11-18 (Cross-Verified & Reconciled): Historical Stage 2 / Gate 2 milestone report (`2026-11-03`) audited and reconciled against `HARMOS_MASTER_LEDGER_v1.6.md` (Appendix J and Current State block — governs wherever any historical snapshot disagrees), `HARMOS — Platform Overview (2026-11-18)` (branch `main`, Stage 5 complete `commit 32e573b`, `G3` signed revocation wave in flight), `HARMOS — Canonical Technical & Governance Blueprint (v3)`, `CycloneDX 1.6 CBOM v2 (2026-11-18)`, `HARMOS — Execution Log & Provenance Ledger`, and `SYSTEM PROMPT — HARMOS PQC ARCHITECT (v3.1)`.
> **Canonical `2026-11-18` Supersession Notice (`Stage 5`, `commit 32e573b`, `D15`):** Every historical metric, circuit specification, SHA-256 hash, and limitation from `2026-11-03` is preserved verbatim below for provenance. In **Stage 5 (`commit 32e573b`, Decision `D15`)**, the entire sub-post-quantum `EZKL / halo2 / KZG` `BN254` zero-knowledge stack documented in this report was **deleted** (archived at tag `archive/d15-ezkl-final`) and replaced by **BUILT** `NIST FIPS 204 ML-DSA-87` signed recomputation over canonical statements, `SHA-512` Merkle leaf inclusion, and exact `int64` quantized arithmetic at **Router #22 (`POST /v1/verify/conservation`)** (`zero_knowledge: false`, `completeness_bound: false`).

# Stage 2 — Gate 2 Report (ZK Conservation)

**Historical Milestone Date:** `2026-11-03` *(Cross-Verified & Reconciled: `2026-11-18`)*
**Historical Branch:** `stage1-real-pqc` *(Current Branch of Record `2026-11-18`: `main`)*
**Governing Authority:** `HARMOS_MASTER_LEDGER_v1.6.md` (`D02`, `D15`, `D32`, `D33`, `D75`, `D77`, `D79`, `D80`, `D140`, `D162`, `C2`, `F2`, `F50`)

---

## 1 · Historical Gate 2 Result (`2026-11-03`) & Current Suite Comparison

### 1.1 · Gate 2 Measurement (`2026-11-03`, Verbatim)
* **Gate Battery:** **`7 PASS / 0 FAIL`** *(was `6` before Stage 2)*.
* **Test Suite:** **`1,076` passed**, `3` of them ZK conservation tests (`tests/test_conservation_zk.py`).

### 1.2 · `2026-11-18` Cross-Verified Suite State (`main`, Post-Stage 5 `32e573b`)
* **Total Automated Suite:** **`1,832` passing tests** (`285` post-quantum-grade tests).
* **Conservation & Integrity Replacement Self-Tests:** **`31` known-answer self-tests** covering **Router #22 (`POST /v1/verify/conservation`)** (`6` fail-closed verification gates), alongside `151` import-boundary tests (`ADR-2026-11-17`), `23` simulated-KEM kill-switch proof tests, `22` revocation self-tests (`G3` wave), and the 8-gate `verify_all --self-test` suite.

---

## 2 · What Existed at Gate 2 (`2026-11-03` Verbatim Inventory — Now Archived at `archive/d15-ezkl-final`)

### 2.1 · Historical Circuit & Prover Parameters
* **Circuit Specification:** `sum(amounts) - claimed_total`, output public:
  * `inputs`: `amounts[1,4]`, `claimed_total[1,1]`
  * `output`: `residual`, public
  * `scale`: `input 8, param 8` *(shipped scale-`2^8` two-input circuit; differed from Ledger's specified scale-`2^12` three-flow design per `BC1` audit `fb4057c`)*
* **Proving Engine:** `ezkl 23.0.5`, `halo2/KZG` over `BN254` *(with `torch 2.15.0+cu132` and `onnx 1.23.2` per `F47`)*. **NOT post-quantum** — discrete-log pairing curve `BN254` (`~2^128` classical, broken by Shor's algorithm; unattested SRS trusted setup).

### 2.2 · Historical Artefacts & Exact Cryptographic Digests (`2026-11-03`)
* **Artefacts Committed at Gate 2:**
  * `conservation.onnx`
  * `settings.json` *(carries a generation timestamp; validated, never regenerated blindly per `BC1`)*
  * `vk.key` (**`263,431 bytes`**)
  * `manifest.json` *(declaring `post_quantum: false`)*
  * `example proof.json`
* **Artefacts Not Committed at Gate 2 (Regenerable, Gitignored):**
  * `pk.key` (**`553 MB`**)
  * `kzg.srs` (**`16 MB`** / **`16,777,476 bytes`**)
  * `conservation.compiled` *(note: `BC1` `scripts/build_conservation_circuit.py` recorded `onnx -> compiled` non-determinism `0984a464` vs. `609f4ecf`, while `compiled -> vk` was byte-stable)*
* **Pinned Public SRS Digest (`SHA-256`):**
  * `41509f380362a8d14401c5ae92073154922fe23e45459ce6f696f58607655db7` (`16,777,476 bytes`, downloaded from the public source EZKL ships with; `srs_provenance_id` unattested by a HARMOS ceremony).
* **Pinned Verifying Key Digest (`SHA-256`):**
  * `6756b82378ca0608d1051281c1f7f22c0fed8670459774a5f4fd461896fd1dc0` (`263,431 bytes`).

### 2.3 · `2026-11-18` Disposition of All Gate 2 EZKL Artefacts
* Under **Decision `D15` (`Stage 5`, `commit 32e573b`)**, `ezkl_engine.py`, `zk_router`, the Chronicle ZKML screen, `G18`, 5 build/check scripts, all `.onnx` / `.srs` / `vk.key` / `manifest.json` / `proof.json` artefacts, and the `ezkl` dependency were **deleted from `main`** (preserved solely at git archive tag `archive/d15-ezkl-final` and recorded as `DELETED` in `CycloneDX 1.6 CBOM v2` component `crypto/kzg-bn254`).
* Dropping the legacy `zkml_status` database column is scheduled in **Stage 8** alongside additive-first `PostgreSQL` column widening (`202` `String(64)` columns across `10` models → 128-hex `SHA-512`).

---

## 3 · The Defect That Mattered (`F50`) — Preserved Mathematical Invariant

### 3.1 · Gate 2 Root-Cause & Redesign (`2026-11-03`, Verbatim)
* **The Defect (`F50`):** The initial circuit proved only that a sum was computed. A batch claiming `41.0` against amounts summing to `40.0` verified `True`, because `claimed_total` was never an input to the circuit. The proof was real and the claim was empty.
* **Redesign:** The claim became an explicit circuit input (`claimed_total[1,1]`), the residual (`sum(amounts) - claimed_total`) became a public output, and the verifier enforced **`residual == 0`**. A valid cryptographic proof of a non-zero residual is a strict rejection (`unbalanced_residual` returns HTTP `200` with `balanced: false`).
* **Gate 2 Verification Evidence (Verbatim):**
  * `balanced   -> verified True,  residual 0,  balanced True`
  * `unbalanced -> verified True,  residual -1, balanced False`
  * `tampered   -> not accepted`

### 3.2 · How `F50` Carries Forward into Stage 5 (`2026-11-18`)
* While the `EZKL/BN254` prover was deleted in Stage 5 (`D15`), the **`F50` conservation invariant** (`residual == 0` over explicit inputs and claimed total, rejecting valid signatures over unbalanced ledgers with HTTP `200` + `balanced: false`) is preserved and enforced deterministically inside **Router #22 (`POST /v1/verify/conservation`)** using exact `int64` quantized arithmetic (`INT64_EXACT_QUANTIZED_1E8`, floating-point inputs refused at parse).

---

## 4 · Gate 2 Limitations (`2026-11-03`) & Chronological Resolution Log

| # | Gate 2 Limitation (`2026-11-03`, Verbatim) | Chronological Progression & `2026-11-18` Resolution |
|---|---|---|
| **1** | **`test_conservation_zk.py` SKIPS in CI.** `pk.key` (`553 MB`) and `kzg.srs` (`16 MB`) are gitignored, so the dynamic proof tests run only on a machine where the artefacts were generated. Gate 2 therefore rests partly on local evidence. | **RESOLVED BY STAGE 5 REPLACEMENT (`32e573b`):** Because `POST /v1/verify/conservation` (`BUILT`) uses deterministic `ML-DSA-87` signed recomputation and `SHA-512` Merkle leaf verification with zero `.srs` or `553 MB` proving-key files, all **`31` conservation known-answer self-tests** run in-memory without external SRS artefacts. *(Project-wide `FIPS 204 ACVP KATs` and CI `PostgreSQL`/`mypy` jobs remain tracked for Stage 9.)* |
| **2** | **The API surface named in the Ledger (`api/v1/verify.py`, router #22, `POST /verify/proof/{batch_id}`) is DEFERRED.** No consumer exists yet, and building an HTTP surface for an unconsumed proof is scaffolding. | **BUILT & EVOLVED (`2026-11-04` → `2026-11-18`):** One day after Gate 2 (`2026-11-04`), `src/harmos/api/v1/verify.py` (Router #22) was built and mounted in `main.py:119` (`5bb044b`, `fbe36a0`, rate-limited via `@limiter.shared_limit` at `064683f`). In **Stage 5 (`32e573b`, `D15`)**, the legacy EZKL proof routes were replaced by the **BUILT** **`POST /v1/verify/conservation`** surface (`6` fail-closed gates, `31` self-tests), with **`GET /v1/verify/revocation-list`** (`G3` Part B) in flight. |
| **3** | **`BN254` has a finite security lifetime and is not post-quantum.** The manifest declares `post_quantum: false` and `check_zk_artifacts.py` fails the gate if that ever changes. | **RESOLVED BY `D15` DELETION (`32e573b`):** `KZG/BN254` pairings are permanently forbidden on PQ-labelled boundaries and deleted from the repository (`archive/d15-ezkl-final`). All active verification boundaries use post-quantum `FIPS 204 ML-DSA-87` and `FIPS 180-4 SHA-512`. |

---

## 5 · Canonical Stage 5 Replacement (`POST /v1/verify/conservation`) & `KUN-PQ` (`R7`)

### 5.1 · Router #22 — `POST /v1/verify/conservation` (**BUILT**, Stage 5 `commit 32e573b`)
* **Six Fail-Closed Verification Gates (`31` Known-Answer Self-Tests):**
  1. `ML-DSA-87` (`NIST FIPS 204` Category 5) signature verification over the canonical statement (`HARMOS-SIG-V2:<plane>:<object>`).
  2. `SHA-512` (`64-byte` / `128-hex`) Merkle leaf inclusion proof using odd-node **promotion** (eliminating `CVE-2012-2459`).
  3. Exact `int64` quantized arithmetic (`INT64_EXACT_QUANTIZED_1E8`) — floating-point inputs are refused at parse time.
  4. Recomputed conservation invariant digest (`residual == 0` enforced per `F50`).
  5. Strict fail-closed environment configuration at import (`extra="forbid"` — retired slots refused from `os.environ`).
  6. Rejection returns HTTP `200` with an explicit per-gate failure breakdown — never a helpful upgrade.
* **Explicit Honest Boolean Caveats (`Overview §3.4`):**
  * `"zero_knowledge": false` — verifies a signed statement over visible legs, never claimed as a zero-knowledge proof.
  * `"completeness_bound": false` — Merkle inclusion proves membership, not omission-exclusion, until an external existence anchor is cryptographically verified (`"anchored": false`, `"block_number": null` everywhere today).

### 5.2 · Platform Zero-Knowledge Doctrine & Founder's `KUN-PQ` (`R7`)
* **Zero-Knowledge Doctrine (`Blueprint v3 §6.2`, `PQC Architect Prompt v3.1`):** No zero-knowledge claim is permitted anywhere in HARMOS until a post-quantum-sound prover passes its verification bar. Every proposed proof requirement first asks whether `ML-DSA-87`-signed recomputation plus `SHA-512` Merkle-committed inputs suffices.
* **`KUN-PQ` (`R7` — `PLANNED`, Post-Stage 9):** Co-Founder & CEO Wali Ahmad's proprietary equation and hash-based proof system (`FRI + Fiat-Shamir`, STARK-family, raw proofs never `Groth16`-wrapped, `SHA-512` inner hashing per `D162`, mandatory exact integer/rational arithmetic because Term 9 is `~10^36×` larger than the remaining terms, `dt`/`m`/`h` + 16 founder-gated parameters per `C20`, unbounded `ln f` slack, functions `≤ 80` lines per `D122`, and a 12-test enumerated gate under *"false until it succeeds"*). Specification runs in parallel now; implementation follows Stage 9.
