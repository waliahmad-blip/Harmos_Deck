# ZK GATE REGISTRY V1

**Status:** SPEC — binding on W1 (implemented, Stage 5) and W2 (unbuilt, unfunded)
**Authority:** Founder. No gate may be added, removed, weakened, or renumbered
without a founder-signed amendment recorded in §7.
**Supersedes:** the unenumerated "12-gate" bar referenced in the D15 strategy
document. That bar was never written down, therefore never enforceable, therefore
never a bar. This file is the bar.
**Renumbering:** gates are numbered from GATE-00. The previous informal
numbering (1–12) is void. Any document citing "gate 3" or "gate 12" from the
D15 strategy is citing a dead identifier.

---

## §0 — WHY THIS FILE EXISTS BEFORE THE PROVER

A gate that is not enumerated cannot be a ratchet. A gate without a negative
control cannot fire, and a gate that cannot fire is a vacuous pass. Both failure
modes are already present in this project's history: the PQ ratchet's length
checks (`== 64`) escaped a defect because the pattern set was incomplete, and
`verify_all` required a `--self-test` mode precisely because detectors that
never fire look identical to detectors that pass.

Therefore every gate below carries:

- **Pass criterion** — the deterministic condition that must hold.
- **Negative control** — the specific mutation that MUST make the gate fail.
  A gate whose negative control does not fail is itself a defect and blocks
  the label.

The order is deliberate: the bar is written before the prover exists, so the
prover cannot define its own bar.

---

## §1 — RETIREMENT RECORD (closes the previous work)

The following were removed in Stage 5. This section is the only place in the
repository permitted to name them, and it is allowlisted by exact path in the
tombstone ratchet with a maximum match count.

### §1.1 — Removed: EZKL / BN254 conservation engine

| Artifact | Disposition |
|---|---|
| `src/harmos/provers/ezkl_engine.py` | deleted |
| `src/harmos/services/zk_router.py` | deleted |
| `circuits/conservation.onnx`, `circuits/conservation.compiled` | deleted |
| `artifacts/manifest.json`, `proof.json`, `proof_bad.json`, `vk.pub` | deleted |
| `staging/t21/conservation_3flow.onnx` | deleted |
| `scripts/verify_conservation_proof.py` | deleted |
| `scripts/build_conservation_circuit.py` | deleted |
| `scripts/build_conservation_circuit_3flow.py` | deleted |
| `scripts/make_conservation_model.py` | deleted |
| `scripts/gen_srs.py` | deleted |
| `tests/test_conservation_zk.py` | deleted |

**Why removed:** pairing-based proof system over a 254-bit curve. Broken by
Shor's algorithm. It was never post-quantum, and no label it carried was
defensible.

### §1.2 — Removed: Chronicle ZKML screen

Thirteen disjoint regions of `src/harmos/services/chronicle_service.py`,
including the model registry, the structural screen, the scalar-field
arithmetic, and the sponge emulation. Six routes removed from
`src/harmos/api/v1/chronicle.py`.

**Why removed:** the screen did not verify proofs. It checked packet shape and
returned `VALID_CONSTITUTIONAL_CIRCUIT`. Its sponge emulation derived
challenges from constants stretched out of SHA-256 — a non-NIST construction on
a path that fed a signing digest.

### §1.3 — Removed: G18 fabricated-proof path

`generate_accelerated_proof()` constructed `pi_a`, `pi_b`, `pi_c` as
`SHA-512("PI_A_" + input_digest)` and hardcoded `constraints_count: 42890`,
then the engine signed the result with ML-DSA-87 under a ZKML attestation
domain. A real post-quantum signature vouching for invented content.

**Disposition of historical records:** every receipt produced through that path
is revoked in the append-only revocation ledger with
`evidence_label: "NONE"` and
`revocation_reason: "DEFECT_G18_FABRICATED_INNER_PROOF"`.
`/v1/verify` returns `verified: false` for those receipt IDs.

**Dependency:** this revocation is only real if revocation and freshness are
consulted inside `verify_integrity` (open debt G3). Until G3 lands, the
revocation is recorded but not enforced, and the claim must not be made.

### §1.4 — Removed: Verdict ZKML placeholders

`POST /v1/verdict/{id}/zkml/prove` and `/zkml/verify`. These were honest
placeholders — no prover existed — so they are deleted rather than revoked.
No evidence claim was ever made through them.

### §1.5 — Historical EZKL proofs, if any exist in the chronicle database

Label `NONE` with
`crypto_posture: "HISTORICAL_SUB_PQ_BN254_NO_PQ_CLAIM"`.
Not `EXTERNAL_RECORDED` — that label means an external protocol format with no
evidence claim (Stripe HMAC, SigV4). These were our own artifacts, and they
were sub-post-quantum. The correct label for our own broken artifact is `NONE`.

### §1.6 — Registry

The `zkml` surface is removed from `SURFACES` in `src/harmos/lib/planes.py`.
No replacement surface is registered: conservation verification is served by
the existing `verify` surface.

---

## §2 — LABEL MATRIX

| Label | Meaning | Permitted on |
|---|---|---|
| `MLDSA87` | ML-DSA-87 signature over a canonical statement, verified from public fields | W1 conservation receipts, after GATE-00…05 pass |
| `NONE` | No evidence claim | W2 prover output until GATE-06…17 pass; all revoked G18 records; all historical sub-PQ records |
| `EXTERNAL_RECORDED` | External protocol format, no evidence claim | Stripe HMAC, SigV4, TOTP, webhook HMAC, OTS proof hashes |
| `SHARED_SECRET_MAC` | Internal ephemeral IPC only | Never on a portable record |
| `PROTOCOL_MANDATED` | External protocol format, no evidence claim | As `EXTERNAL_RECORDED`, where the protocol is mandated |

**Rule:** a W2 proof may not be signed `MLDSA87` until GATE-06 through GATE-17
all pass in CI. Until then, any artifact containing a W2 proof carries `NONE`
with internal diagnostic tag `UNVERIFIED_EXPERIMENTAL_PROVER`, and the
import-boundary gate blocks `PQCSigner` from signing any receipt containing an
unverified proof module.

---

## §3 — W1 GATES (signed recomputation) — IMPLEMENTED IN STAGE 5

W1 proves conservation by recomputation, not by zero-knowledge. A stranger
verifies from public fields alone: fresh process, no secrets, no database, no
network. Evidence label `MLDSA87`.

### GATE-00 — Signature and agility binding

**Protects:** the claim that the statement was signed by a real ML-DSA-87 key
of the correct class, under the correct context, and cannot be replayed into
another plane.

**Pass criterion:**
- `alg_id == "ML-DSA-87"`, `alg_version` present and known.
- `key_class` present and one of the enforced classes (PROD/DEV). A DEV key
  presented as PROD fails.
- `key_id` equals the SHA-512 fingerprint of the verifying public key.
- FIPS 204 context is exactly `HARMOS-SIG-V2:receipts:conservation`.
- `digest_algorithm` present and equal to `SHA-512`. A missing field is a
  refusal, never a default.
- Signature verifies over the length-prefixed canonical transcript.

**Negative control:** re-sign the same statement under context
`HARMOS-SIG-V2:escrow:conservation`; verification MUST fail. Separately, omit
`digest_algorithm`; verification MUST refuse rather than default.

**Blocks:** `MLDSA87`.

---

### GATE-01 — Merkle inclusion

**Protects:** the claim that each declared input leaf is genuinely a member of
the committed input set.

**Pass criterion:**
- Every leaf hash recomputed from its fields under its own domain tag.
- Every audit path folds to `inputs_merkle_root` using the project's single
  Merkle implementation: odd-node promotion, never duplication, 64-byte
  digests, domain-separated interior tags.
- No second Merkle implementation is introduced for this purpose.

**Negative control:** swap two sibling digests in one audit path; verification
MUST fail. Present a leaf whose `leaf_domain_tag` differs from the one used at
insertion; verification MUST fail.

**Blocks:** `MLDSA87`.

---

### GATE-02 — Leaf-set completeness (the omission gate)

**Protects:** the claim that the statement covers the *whole declared set*, not
a convenient subset of it. Without this gate, an issuer omits a large input,
presents the remainder, and the statement balances perfectly and verifies.
Merkle inclusion proves membership; it does not prove completeness.

**Pass criterion:**
- `leaf_count` is signed and present.
- Every `leaf_index` in `[0, leaf_count)` appears exactly once. No gaps. No
  duplicates. No index outside the range.
- The count of presented leaves equals `leaf_count`.

**What this gate does NOT do — corrected 2026-11-18:**
This gate does **not** bind `inputs_merkle_root` to an anchored epoch root. An
earlier draft of this registry required that binding; the implementation does
not perform it, and no anchor-verification path exists. The statement carries
`input_root_source` and `anchor_record_id` as issuer-declared metadata, and the
verifier does not check either.

**Consequence, stated plainly:** `completeness_bound` is **false on every
response**. The verifier never claims that the declared set is the whole set.
`MLDSA87` means signature, membership, arithmetic and invariant digest verified
— it does not mean "the whole set conserved".

**Negative control:** remove one leaf from a statement that otherwise
balances; verification MUST fail on the gap. Duplicate one `leaf_index`;
verification MUST fail. Declare `leaf_count` larger than the presented leaves;
verification MUST fail.

**Blocks:** `MLDSA87` only in the sense that a gap fails the verdict. It does
not block the label on completeness grounds, because completeness is never
claimed.

**Open item:** binding the input root to an anchor the verifier checks
cryptographically is unbuilt. Until it exists, no surface may claim
completeness. Tracked as stage 9.

---

### GATE-03 — Exact arithmetic and residual

**Protects:** the claim that the sums are exact and that the issuer did not
choose the answer.

**Pass criterion:**
- Every `quantized_amount` is a strict integer in `[0, 2^62 - 1]`.
- Zero floating-point operations anywhere in the verification path.
- `Σ inputs - Σ outputs == public_residual`.
- `public_residual == 0`, or the residual is independently bound to a signed
  field the issuer does not control. An issuer-chosen residual is a fail-open
  field and is refused.
- `Σ basis_points == 10000`.

**Negative control:** set `public_residual = 1` with no independent binding;
verification MUST fail. Pass an amount of `2^62`; verification MUST fail. Pass
a float amount; verification MUST fail at parse.

**Blocks:** `MLDSA87`.

---

### GATE-04 — Invariant digest binding

**Protects:** the claim that the digest a verifier checks is recomputed from
fields, not carried as an attacker-controlled assertion.

**Pass criterion:**
- `invariant_digest` recomputed as
  `SHA-512("HARMOS:INV:SUM:v1\x00" || length-prefixed inputs || length-prefixed outputs || residual)`.
- Comparison is constant-time.
- A carried digest is never trusted without recomputation.

**Negative control:** mutate one output amount and leave `invariant_digest`
unchanged; verification MUST fail. Supply a digest of the correct length but
wrong value; verification MUST fail.

**Blocks:** `MLDSA87`.

---

### GATE-05 — Sovereignty and label

**Protects:** the claim that any stranger can verify, and that the label is
earned rather than asserted.

**Pass criterion:**
- Verification runs in a fresh process with no secrets, no database handle, no
  network access, from the object's public fields alone.
- A second, independent verifier implementation agrees byte-for-byte on the
  same receipt.
- `MLDSA87` is emitted only when GATE-00 through GATE-04 pass. Any failure
  forces `NONE`.
- The import-boundary gate blocks `PQCSigner` from signing a receipt whose
  verification did not pass.

**Negative control:** hand the verifier a database session; it MUST refuse to
run. Corrupt one field after signing; the second verifier MUST disagree.
Attempt to sign a receipt with a failing GATE-02; the boundary gate MUST exit
non-zero.

**Blocks:** `MLDSA87`.

---

## §4 — W2 GATES (lattice prover) — UNBUILT, UNFUNDED

W2 exists only for secret-witness conservation: proving that a pool conserved
without revealing individual legs to each other. It is not needed for any
current requirement. It is specified here so that when it is funded, the bar
already exists.

**Construction ruling:** lattice, not hash-based. Module-SIS is the same
assumption family as ML-DSA-87 and ML-KEM-1024. One assumption family across
the platform is a stronger claim than two. The published construction for this
exact statement is a zero-knowledge proof of balance (sum of committed values
equals zero) and proof of asset (range proof) over lattice commitments under
MLWE and MSIS.

**Explicitly rejected for W2:** pairing-based systems, discrete-log systems,
groups of unknown order, Poseidon-family hashes, non-NIST hashes, and any
wrapper that reintroduces a pairing. Also rejected: forking a sponge
implementation to change its padding. A crate that shipped a padding collision
defect must not be hand-patched into compliance; use a maintained FIPS 202
implementation or do not ship.

**Until GATE-06 through GATE-17 pass:** every W2 output is `NONE`.

---

### GATE-06 — Known-answer test

**Pass criterion:** fixed witness and seeded randomness produce byte-identical
proof bytes; the verifier accepts. The vector is committed to the repository.

**Negative control:** flip one byte of the committed proof; verifier MUST
reject.

---

### GATE-07 — Soundness floor (computed, not conjectured)

**Protects:** the security claim itself. This is the gate that the hash-based
plan could not pass honestly, because its deployed parameter regime rested on a
conjecture that was later disproved.

**Pass criterion:** the Module-SIS error is computed from the concrete
parameters (modulus, dimension, rank, challenge set) and is at most `2^-128`
classical and `2^-64` quantum. Parameters that fall below the floor refuse to
load. The computation is in CI, not in a document.

**Negative control:** set the dimension to 256 with a small modulus; the loader
MUST raise rather than run.

---

### GATE-08 — Completeness

**Pass criterion:** 10,000 randomly generated valid statements all verify.

**Negative control:** inject an off-by-one into the balance relation; the suite
MUST fail.

---

### GATE-09 — Malleability

**Pass criterion:** every single-byte mutation and every re-encoding of a valid
proof is rejected.

**Negative control:** accept one mutated proof; the gate fails.

---

### GATE-10 — Statement binding and replay refusal

**Pass criterion:** a proof verifies only under its own FIPS 204 context and
statement digest. Cross-plane replay is refused.

**Negative control:** present a receipts-plane proof to the escrow-plane
verifier; it MUST reject.

---

### GATE-11 — Range and overflow

**Pass criterion:** amounts at `0` and `2^62 - 1` pass; `2^62` and negative
values reject; zero floating-point operations in the path.

**Negative control:** pass a float amount; reject at parse.

---

### GATE-12 — Balance invariant

**Pass criterion:** `Σ in == Σ out + residual`; a non-zero residual is
rejected unless independently bound.

**Negative control:** set residual to 1; reject.

---

### GATE-13 — Leaf-set completeness

**Pass criterion:** identical to GATE-02, enforced inside the circuit as well
as at the statement layer. Gapless indices, no duplicates, root equals the
anchored epoch root.

**Negative control:** drop one leaf; reject.

---

### GATE-14 — Sovereignty

**Pass criterion:** a standalone verifier binary, with no Python and no
secrets, agrees byte-for-byte with the in-process verifier on the same proof.

**Negative control:** give the standalone verifier a database handle; it MUST
refuse to run.

---

### GATE-15 — Determinism

**Pass criterion:** same inputs produce the same proof bytes. No ambient
randomness, no clock, no environment dependence.

**Negative control:** two runs differ; the gate fails.

---

### GATE-16 — Assumption purity

**Pass criterion:** no pairing, no discrete log, no unknown-order group, no
Poseidon-family hash, no non-NIST hash anywhere in the dependency graph. The
prover commit is pinned to an audited SHA. An SBOM is generated and diffed in
CI.

**Negative control:** add a curve-library import; the gate MUST fail.

---

### GATE-17 — Label enforcement

**Pass criterion:** a W2 proof cannot be signed `MLDSA87` unless GATE-06
through GATE-16 all pass. Unverified prover output is forced to `NONE`. The
import-boundary gate blocks `PQCSigner` from signing any receipt containing an
unverified proof module.

**Negative control:** attempt to sign an unverified proof; the boundary gate
MUST exit non-zero.

---

## §5 — RATCHET INTEGRATION

1. **Tombstone ratchet.** Scans tracked files for the retired identifiers. The
   only permitted matches are this file (exact path, maximum match count) and
   the Stage 5 deletion ledger entry. Implemented on the existing PQ ratchet
   machinery: exact-count ledger, `--regen`, every entry classified, any
   `UNREVIEWED` entry blocks the commit. Not a bespoke substring scanner.

2. **Gate ratchet.** Each implemented gate is a test with a paired negative
   control. The negative control is a test that asserts failure. A gate whose
   negative control passes is a defect and blocks the label.

3. **`verify_all` pins.** The three pins that currently assert the presence of
   the removed engine are replaced in the same commit that removes it. If they
   are left in place, the gate passes on a tree with no verifier at all, which
   is worse than no gate. Replacements: a W1 conservation known-answer vector,
   a signature-verification self-test, and a Merkle-inclusion self-test.

4. **Self-test obligation.** `verify_all --self-test` must prove every new
   detector fires. A detector that cannot fire is a vacuous pass.

---

## §6 — WHAT W1 DOES NOT CLAIM

Stated here so no document, deck, or README can overclaim it later.

- **No zero-knowledge.** A verifier sees every leg's `quantized_amount`.
- **No witness hiding.** If a customer requires proving conservation to a
  regulator without revealing individual payouts to one another, that is W2,
  and W2 is unbuilt.
- **No confidentiality.** The statement is public by construction.
- **No claim over the transport.** If a CDN terminates TLS, client-to-API
  confidentiality is outside the post-quantum claim.
- **No claim over the database.** Persistence of a conservation receipt is
  subject to the column-width migration. A 128-character SHA-512 hex digest
  does not fit a 64-character column, and SQLite will not tell you.

---

## §7 — CHANGE CONTROL

No gate may be added, removed, weakened, renumbered, or have its negative
control relaxed without a founder-signed amendment appended below. Silence is
never consent. A gate that is inconvenient is not a gate that is wrong.

| Amendment | Date | Change | Founder sign-off |
|---|---|---|---|
| 1 | 2026-11-18 | GATE-02 corrected: the anchored-root binding was specified but never implemented. `completeness_bound` is now false on every response. | FOUNDER SIGN-OFF REQUIRED |
