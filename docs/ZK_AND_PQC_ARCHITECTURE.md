> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# Zero-Knowledge Conservation and Post-Quantum Signatures: Two Separate Guarantees

**Scope of this document.** HARMOS makes two cryptographic guarantees and one availability guarantee. They rest on different mathematics, fail independently, and are pinned by different artifacts. This document separates them so that a reader cannot merge them, and states the limit of each claim in the same section as the claim. Where a number appears, it is measured or computed from the pinned artifacts, not estimated. Where a component is not built, it is named as not built.

**How to falsify this document.** Every claim below is tied to a byte string and a SHA-256 digest, a FIPS publication number, or an arithmetic identity that can be recomputed from the constants given. If a digest does not match, the corresponding claim is void. If the manifest field `post_quantum` reads `true`, the ZK claims in Section 3 are void.

---

## 1. Summary table

| Guarantee | Mechanism | Quantum-resistant? | What it proves | What it does not prove |
|---|---|---|---|---|
| **Signature authenticity** | ML-DSA-87, FIPS 204, NIST category 5. Signature 4,627 bytes; public key 2,592 bytes per receipt. | **Yes**, under the ML-DSA-87 assumption: forgery costs $\approx 2^{192}$ classical and $\approx 2^{128}$ quantum operations (NIST Category 5 floor — both values, always: C5). | That the exact receipt bytes were signed by the holder of the private key matching the pinned public key. | That the signer was authorized, that the key was not stolen or misused, that the receipt's contents are true, or anything about the ZK layer. |
| **Arithmetic conservation (scoped)** | EZKL 23.0.5, halo2/KZG proof system, BN254 curve. Statement `sum(amounts) - claimed_total == 0` at scale $2^8$, two inputs. Verification key pinned by SHA-256. | **No.** `artifacts/manifest.json` records `post_quantum: false`. Security rests on BN254 discrete logarithms, which Shor's algorithm breaks. | That the committed witness satisfies the pinned relation under the pinned verification key. | That the amounts correspond to real, distinct, or authorized funds; that `claimed_total` is correct for any purpose outside the equation; that the deferred three-flow model (T21) exists or works. |
| **Permanence / existence in time** | Daily epoch Merkle root embedded in a Bitcoin `OP_RETURN`; each receipt carries an `.ots` proof chaining receipt → daily root → Bitcoin block. | Not a discrete-log claim. v1 rests on SHA-256 preimage resistance (Grover: $2^{256} \rightarrow 2^{128}$); D140 requires SHA-512 for new objects (Grover preimage $2^{512} \rightarrow 2^{256}$). Bitcoin consensus is out of scope. Not the same class of claim as row 1. | That the daily root existed no later than a specific Bitcoin block height. | When the receipt itself was created (only an upper bound), that the receipt is truthful, or that a shallow reorg cannot move the anchor. |

The three rows are not interchangeable and are not cumulative. Row 1 does not strengthen row 2; row 2 does not strengthen row 1; row 3 is about time, not about truth or authorship.

---

## 2. Post-quantum signatures

### What exists

Each receipt is signed with **ML-DSA-87**, the parameter set standardized in **FIPS 204** at **NIST security category 5**. The measured sizes are:

| Object | Bytes | Hex characters |
|---|---|---|
| Signature | 4,627 | 9,254 |
| Public key | 2,592 | 5,184 |

These sizes are large relative to classical signature schemes. That is a storage and bandwidth cost paid per receipt, and it is the reason the design carries signatures off-chain and anchors only a root (Section 4). Size is not a security property in either direction.

### The forgery arithmetic

The security target is $2^{192}$ operations to forge one signature. Converting that operation count to energy at $2.87\times10^{-21}$ J per operation:

$$2^{192} \times 2.87\times10^{-21}\ \text{J} \approx 1.8\times10^{37}\ \text{J}$$

The Sun's total output is $3.828\times10^{26}$ W, so the time to emit that energy is:

$$\frac{1.8\times10^{37}\ \text{J}}{3.828\times10^{26}\ \text{W}} \approx 4.7\times10^{10}\ \text{s} \approx 1{,}491\ \text{years}$$

Against humanity's annual electricity consumption of roughly $9.7\times10^{19}$ J, the probability that one year of global electricity yields a forgery is:

$$\frac{9.7\times10^{19}\ \text{J}}{1.8\times10^{37}\ \text{J}} \approx 5.4\times10^{-18}$$

which is five in a quintillion.

Read that number for what it is: a cost estimate for one forgery attempt against one key, derived from an assumed per-operation energy. It is not a proof of impossibility, and it says nothing about a key that is extracted rather than forged.

### What it proves

That the receipt bytes are bound to a specific private key, and that producing a different signature over different bytes without that key is infeasible at the stated cost. Verification is a deterministic function of the pinned public key, the receipt bytes, and the signature.

### What it does not prove — stated here, not elsewhere

- It does not prove the signer was authorized to sign, or that the signing device was uncompromised. A stolen key produces valid signatures.
- It does not prove the receipt's contents are true. It proves only who signed which bytes.
- The $2^{192}$ figure is an assumption about the hardness of lattice problems as analyzed for this parameter set. It is the best available estimate, not a theorem, and it is the assumption on which the entire row-1 claim rests.
- It says nothing about Section 3. The ZK layer is not covered by, protected by, or made post-quantum by these signatures.

---

## 3. Arithmetic conservation (scoped) — the current build is verifiable computation, not zero-knowledge (F22)

### What exists

| Field | Value |
|---|---|
| Engine | EZKL 23.0.5 |
| Proof system | halo2 / KZG |
| Curve | BN254 |
| `post_quantum` (from `artifacts/manifest.json`, verbatim) | `false` |
| `input_scale` | `8` |
| `param_scale` | `8` |
| `input_visibility` (measured, settings.json) | `Public` — nothing is hidden in this deployment (F22) |

`post_quantum: false` is recorded in the manifest by the build, not by this document. It is the accurate description: **BN254 is an elliptic curve whose security depends on the discrete logarithm problem, and Shor's algorithm solves that problem on a sufficiently large quantum computer.** The proof system is not post-quantum and is not claimed to be.

The statement proved is exactly:

$$\sum \text{amounts} \;-\; \text{claimed\_total} \;=\; 0$$

with fixed-point quantization at scale $2^8$ ($2^{-8}$ granularity), as recorded by `input_scale: 8` and `param_scale: 8`.

### Accepted scope

The only model that is built, verified, and pinned is the **two-input model at scale $2^8$**. That is the accepted scope. Anything outside it is not covered by the verification key below.

### T21 — the deferred model, and why it blocks a public claim

The scale $2^{12}$ three-flow model, whose statement is

$$\sum \text{in} \;-\; \sum \text{out} \;-\; \sum \text{fees} \;=\; 0$$

is **deferred and remains open as T21**. It is not built. It is not pinned. No verification key exists for it.

**T21 blocks any public "conservation" claim until the three-flow model is rebuilt and re-pinned.** We therefore make no public conservation claim. Internally the two-input check is called conservation; externally, the claim we are entitled to make is the narrower one: a pinned verification key accepts proofs of a two-input total equation at scale $2^8$. That is all.

### Pinned artifacts

| Artifact | Size | SHA-256 |
|---|---|---|
| Verification key | 263,431 bytes | `6756b82378ca0608d1051281c1f7f22c0fed8670459774a5f4fd461896fd1dc0` |
| `kzg.srs` (proving system parameters) | 16,777,476 bytes | `41509f380362a8d14401c5ae92073154922fe23e45459ce6f696f58607655db7` |

If either digest does not match, the proof is being checked against parameters we did not commit to, and the claim is void.

### Determinism: which digest is the acceptance test

Measured on this machine:

- **`onnx` → `compiled` is not byte-stable.** The same source model can compile to different bytes.
- **`compiled` → `vk` is byte-stable.** The same compiled model yields the same verification key bytes.

Therefore the acceptance test is **the verification key digest**, and never a compiled-model digest. A compiled-digest test would fail for reasons that have nothing to do with correctness.

The limit of this fact: verification-key stability demonstrates determinism downstream of the compiled model. It does not demonstrate that the ONNX source is identical across machines; that must be checked by the source digest separately. Stable output from an unstable input is exactly what the vk digest tests, and it is all it tests.

### What it proves

That a prover holding a witness satisfying the pinned relation can produce a proof that the pinned verification key accepts. **Measured correction (F22, 2026-11-08): the deployed circuit sets `input_visibility: Public` — the amounts are revealed; this build is verifiable computation, not a hiding proof.** The hiding property is a capacity of the halo2/KZG design under its classical assumptions, not a property of this deployment — and it is void against a quantum adversary in any case (BN254). Soundness rests on BN254 and on the pinned KZG parameters.

### What it does not prove — stated here, not elsewhere

- **It is not post-quantum, quantum-safe, or quantum-resistant in any form.** A cryptographically relevant quantum computer breaks BN254, and with it both the soundness and the hiding property of this proof. Under that adversary only the signature layer of Section 2 survives, and it survives as a signature over bytes whose arithmetic relation is no longer provable.
- It does not prove the amounts are real, distinct, authorized, or controlled by the prover. The equation is arithmetic; nothing outside it is covered by the pinned vk.
- It does not prove the amounts are correctly totalled against any external source of truth. `claimed_total` is an input to the statement, not a fact about the world.
- It does not cover fees, outflows, or any three-flow relation. T21 is open.
- It does not cover scale $2^{12}$. Only $2^8$ is pinned.
- It does not bind to the signature layer. The two guarantees are independent; the proof does not attest to who signed, and the signature does not attest to the arithmetic.

---

## 4. Permanence

### What exists

- **Receipts never go on Bitcoin.** No receipt, no amount, no signature, and no public key is written to the chain.
- Once per day, the **epoch Merkle root** over that day's receipts is embedded in a Bitcoin transaction output as an **`OP_RETURN`**. Bitcoin records the root and nothing else.
- Each receipt carries an **`.ots` proof** that chains it: receipt → daily root → Bitcoin block.
- Verification therefore terminates in a **Bitcoin block height**, and that height is publicly visible on `mempool.space`. A verifier does not need to trust us, our servers, or our database; they need the receipt, its `.ots` file, and a Bitcoin node or block explorer.
- **Two independent calendars (alice and bob)** are used, so that no single aggregator can censor a submission or lose a root.

### What it proves

That a specific Merkle root — and therefore a specific receipt, via its inclusion path — existed no later than a specific Bitcoin block.

### What it does not prove — stated here, not elsewhere

- It proves **existence by a block height**, not creation at a time. The block height is an upper bound on when the root existed; it is not a lower bound on when the receipt was made.
- It does not prove the receipt is truthful, or that the signature is valid, or that the arithmetic holds. It proves only that a commitment existed and when.
- **Reorg risk.** A shallow reorg can move the transaction to a different block, or orphan it. Verification must require confirmations before the anchor is treated as final; an anchor in the most recent block is not final.
- **Calendar availability.** Two independent calendars reduce the chance that a root is censored or lost; they do not eliminate it. If both are unavailable at verification time, the `.ots` proof can still be upgraded directly against Bitcoin by a holder of the root, but that requires the root and the tooling. Permanence is not the same as guaranteed retrievability by a third party with no other information.
- The anchoring inherits Bitcoin's assumptions. It is a hash-based and consensus-based claim, not a discrete-log claim, and it should not be read as borrowing the $2^{192}$ figure from Section 2.

---

## 5. The combination

The exact sentence that is true is: **"Post-quantum signatures plus a scoped, public-input conservation proof with a committed verification key, anchored into Bitcoin."** That sentence is a conjunction of three independent guarantees, and it is true only because each conjunct is separately true and separately limited. The signature layer (row 1) is post-quantum and proves authorship of bytes, but proves nothing about arithmetic and can be defeated by key theft. The conservation-proof layer (row 2) proves the arithmetic relation under a pinned verification key, but it is public-input, not zero-knowledge (F22), and not post-quantum — `post_quantum: false` in the manifest — and its scope is a two-input equation at scale $2^8$, with the three-flow model deferred and open as T21, which blocks any public conservation claim. The permanence layer (row 3) proves that a root existed by a Bitcoin block height, but proves nothing about truth or authorship and is subject to reorg and calendar availability. The product is the combination, not any single component, and the combination is only as strong as its weakest conjunct: an adversary who breaks BN254 voids the arithmetic guarantee while leaving signatures intact, and a lost calendar voids the retrieval path while leaving the on-chain root intact. We present the three together because each covers a different question — who signed, what is the arithmetic, when did it exist — and we present them separately because merging them into a single adjective would overstate every one of them.

---

## 6. What we never claim

The following are forbidden claims. They are not made in this document, in any sales material, in any pitch, in any patent filing, or in any response to a diligence request. If any of them appears, the document containing it is wrong.

**Forbidden capabilities — none of these is built:**

- no hardware attestation
- no WASM
- no on-chain verification
- no hybrid channels
- no HSMs

**Forbidden characterization of the conservation proof:** the conservation proof must never be described as zero-knowledge, post-quantum, quantum-safe, or quantum-resistant, in any form, including as a compound phrase, including in a slide title, including where the adjacent signature layer *is* post-quantum. The manifest records `post_quantum: false`; that field governs the description.

**Also not claimed:** that the scale $2^{12}$ three-flow conservation model exists (it does not; T21 is open and blocks any public conservation claim until rebuilt); that receipts are stored on Bitcoin (only the daily Merkle root is, in an `OP_RETURN`); that a Bitcoin block height proves when a receipt was created (it proves only that the root existed by that height); and that the verification key digest proves the ONNX source is identical across machines (it proves the compiled model maps to a stable vk).