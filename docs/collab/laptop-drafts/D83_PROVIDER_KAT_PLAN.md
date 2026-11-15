# D83_PROVIDER_KAT_PLAN.md — SLH-DSA provider verification and KAT gates

Status: PLAN. No provider selected. No provider verified. No anchor permitted.
Marks: [L] writable now   [S] needs server access   [P] partial

D83 form is resolved by D151: every daily checkpoint requires ML-DSA-87 AND
SLH-DSA-SHA2-256s over the same canonical SHA-512 checkpoint_digest.
This plan covers the SLH-DSA side. It does not claim the second family is built.

## 0. Non-negotiables

- No anchor until BOTH signature families verify.
- No fallback to ML-DSA-only.
- No optional second signature.
- No pure-Python reference implementation in production.
- No LMS/XMSS. Stateful key-state reuse is a forgery risk.
- No provider use before provenance, pinning, and KAT gates pass.
- No private key ever leaves its custody machine.
- No signing if any gate fails. Fail closed, log, stop.

## 1. Parameter set and expected sizes

Algorithm: SLH-DSA-SHA2-256s. FIPS 205. Category 5.
Internal hash: SHA-256. This is algorithm-internal, not a HARMOS object digest. [Approved in principle 2026-11-16 (Appendix J); FIPS 205 internal-hash list UNVERIFIED.]
HARMOS object digests remain SHA-512 per D140.

| Item | Expected | Note |
|---|---|---|
| Public key | 64 bytes | 2n, n=32. Verify against provider. |
| Secret key | 128 bytes | 4n. Verify against provider. Never transmitted. |
| Signature | 29792 bytes | Fixed for this parameter set. |
| Checkpoint digest signed | 64 bytes | SHA-512, per D140/D151. |

ML-DSA-87 companion, for the same checkpoint_digest:
public key 2592 bytes, signature 4627 bytes.

Do not hardcode unverified constants. Assert them at implementation time and
record the measured values.

## 2. Provider requirements

A candidate must satisfy ALL of the following before it is eligible.

### 2.1 Algorithm support
- Implements SLH-DSA-SHA2-256s exactly, not a different parameter set.
- Supports key generation, signing, verification.
- Supports the context string required by D-1.
- Supports deterministic signing for KAT and hedged signing for production,
  per D-2. If only one mode exists, the candidate is ineligible unless the
  founder explicitly rules an exception.
- Exposes raw public key and raw signature bytes, not only PEM or opaque
  containers.

### 2.2 Provenance and pinning
- Exact version string.
- Artifact digest of the installed wheel, shared library, or binary.
- Source repository and commit or release tag.
- Build flags and CPU feature dispatch recorded.
- License reviewed and compatible.
- Maintenance status checked. Unmaintained candidates are rejected.
- No network access required at runtime.

### 2.3 Implementation quality
- Constant-time claims documented for secret-dependent operations.
- No secret-dependent branches or table lookups in the signing path.
- OS-backed entropy. No custom RNG.
- Entropy health checks available or documented.
- Key material zeroization on free where the language permits.
- No core dumps or swap exposure of key material. Document mitigations.
- Fault-injection posture documented. SLH-DSA signing is expensive and
  stateful internally; fault resistance matters.

### 2.4 Operational fit
- Runs on the custody machine without requiring a GPU.
- Signing latency acceptable for a daily checkpoint.
- Verification latency acceptable for third-party verifiers.
- No telemetry. No phone-home. No license server.

## 3. Candidate discovery  [S]

Search is unavailable in the current advisor window. Do not name a provider as
available until it is measured on the server.

Candidate families to investigate, availability UNVERIFIED:
- pyca/cryptography. Measured fact: cryptography 50.0.2 lacks SLH-DSA.
  Check whether a newer release adds it.
- liboqs via a Python binding. Check parameter-set support and binding
  maintenance.
- OpenSSL provider path. Check whether the installed OpenSSL exposes
  SLH-DSA-SHA2-256s and whether the Python binding can reach it.
- Any other native FIPS 205 implementation with published KAT evidence.

Discovery commands, run on the server when access is restored:

    python3 -c "import cryptography; print(cryptography.__version__)"
    python3 -c "from cryptography.hazmat.primitives.asymmetric import slh_dsa"
    openssl version
    openssl list -signature-algorithms | grep -i slh
    pip show oqs 2>/dev/null || echo "oqs not installed"

Record actual output. Do not infer availability from documentation alone.

## 4. Provenance record

Before any KAT run, record:

| Field | Value |
|---|---|
| Provider name | CANDIDATE, NOT QUALIFIED: pqcrypto 1.0.0 (F54 record). Not installed. Not adopted. |
| Exact version | |
| Artifact path | |
| Artifact SHA-512 | |
| Source repo | |
| Commit or tag | |
| Build flags | |
| License | |
| Maintenance evidence | |
| Runtime network requirement | none required |
| Investigator | |
| Date | |

Artifact digest re-derived by a second independent tool (E2).

## 5. KAT gates

### 5.1 Vector source
- Official FIPS 205 / ACVP vectors for SLH-DSA-SHA2-256s.
- Vector set pinned by URL and SHA-512 at retrieval time.
- Vector set digest re-derived by a second tool.
- Do not use self-generated vectors as the primary KAT source.

### 5.2 Required vector classes
- Key generation from fixed seed, if the provider exposes deterministic keygen.
- Deterministic signature generation over fixed messages.
- Signature verification of valid vectors.
- Signature verification of mutated vectors.
- Context-string vectors, including empty context and the D-1 context.
- Wrong-parameter-set rejection.

### 5.3 Pass criteria
- Provider output matches official vectors byte-for-byte where the mode is
  deterministic.
- Verification accepts every valid vector.
- Verification rejects every mutated vector.
- Context mismatch rejects.
- Wrong parameter set rejects.
- Signature length is exactly 29792 bytes for every produced signature.
- Public key length is exactly 64 bytes for every generated key.

### 5.4 Independent verification path
- Preferred: a second independent implementation verifies the provider's
  signatures.
- Minimum: official vectors serve as the independent expected-output source,
  and the provider verifies its own signatures against them.
- If only one implementation exists, record that as a single-provider risk.
  The founder must explicitly accept it before anchoring.

## 6. Negative and edge gates

- Signature off by one byte, both directions -> reject.
- Public key off by one byte -> reject.
- Truncated signature -> reject.
- Extra trailing bytes -> reject.
- Wrong context string -> reject.
- Empty context when D-1 requires a context -> reject.
- Message digest 32 bytes instead of 64 -> reject.
- Message digest 128 bytes instead of 64 -> reject.
- Hedged production signing produces different signatures across runs for the
  same message and key.
- Deterministic KAT mode reproduces identical signatures across runs.
- RNG failure during hedged signing does not produce a weak or predictable
  signature. Document the provider's behaviour.

## 7. Custody and signing ceremony  [L]

Per D-23, the two private keys live on physically separate machines with
separate credentials. They are never present on the same host at the same time.

Ceremony:
1. Build the canonical checkpoint body per D-21 and the READ-closed encoding.
2. Compute checkpoint_digest = SHA-512(body). 64 bytes.
3. Transfer ONLY the digest to the ML-DSA custody machine.
4. Transfer ONLY the digest to the SLH-DSA custody machine.
5. Each machine signs the same digest with its own key and the D-1 context.
6. Each machine returns only its signature and key ID.
7. Assemble the checkpoint object. Verify both signatures locally.
8. Verify registry inclusion for both key IDs at the pinned registry size.
9. Only then consider anchoring.

Never transfer private keys. Never transfer the secret key. Never co-locate
both keys for convenience.

## 8. Runtime fail-closed behaviour

- Run a KAT self-test before the first signing operation in each process.
- Run a KAT self-test at least once per day before the daily checkpoint.
- Any self-test failure -> no signing, no anchor, log the failure, alert.
- Provider version or artifact digest changing -> re-run full gates before use.
- No silent fallback. No degraded mode. No ML-DSA-only checkpoint.
- If the SLH-DSA machine is unavailable, the checkpoint is not produced.
  Delay is acceptable. Single-family roots are permanent and unacceptable.

## 9. Anchor gate

The first anchor is blocked until ALL of the following are true:

- D-1 through D-25 ruled and recorded.
- Section 9 READ items closed with file and line evidence.
- Canonical encoder agreement proven across Python and TypeScript (D-15).
- Test vector suite G1 through G9 passing.
- ML-DSA-87 path verified.
- SLH-DSA provider provenance recorded.
- SLH-DSA KAT gates passing.
- Custody ceremony rehearsed end to end.
- Both signatures verify over the same checkpoint_digest.
- Registry root and size bound inside the signed body (D-19).
- Verifier anchor requirement implemented (D-24).
- Equivocation policy implemented (D-25).
- Founder explicitly authorizes the first anchor.

## 10. Audit evidence to retain

- Provider provenance record.
- Vector set URL and digest.
- KAT run output, redacted of any secret material.
- Negative gate output.
- Custody attestation: which machine held which key, when.
- Signing ceremony log: digest, key IDs, signature lengths, timestamps.
- Self-test results.
- Any single-provider risk acceptance, signed by the founder.

Retention: permanent. These are the evidence that the second family existed
and was verified before the first anchor.

## 11. Rejection list

Reject a candidate immediately if:
- It is a pure-Python reference implementation.
- It is LMS or XMSS.
- It lacks SLH-DSA-SHA2-256s.
- It cannot produce raw 64-byte public keys and 29792-byte signatures.
- It cannot support the D-1 context string.
- It requires network access at runtime.
- It has no published KAT evidence and no official vector compatibility.
- It is unmaintained.
- It cannot run on the custody machine.
- Its license is incompatible.

## 12. Acceptance checklist

    [ ] Candidate discovered and measured on the server
    [ ] Provenance record complete, artifact digest dual-tool verified
    [ ] Official vector set pinned and digest verified
    [ ] Keygen KAT pass
    [ ] Deterministic siggen KAT pass
    [ ] Sigver valid vectors pass
    [ ] Sigver mutated vectors reject
    [ ] Context-string gates pass
    [ ] Negative and edge gates pass
    [ ] Hedged production mode confirmed
    [ ] Deterministic KAT mode confirmed
    [ ] Runtime self-test implemented
    [ ] Fail-closed behaviour implemented
    [ ] Custody ceremony rehearsed
    [ ] Independent verification path recorded
    [ ] Single-provider risk accepted if applicable
    [ ] Founder authorization for first anchor

## 13. Ledger entry skeleton

Do not commit this until the gates pass.

    DECISION ENTRY D15x — SLH-DSA PROVIDER VERIFIED, SECOND FAMILY BUILT.
    1. Provider: <name>, version <exact>, artifact SHA-512 <digest>.
    2. Parameter set: SLH-DSA-SHA2-256s, FIPS 205, Category 5.
    3. Measured sizes: public key 64 B, signature 29792 B.
    4. KAT: official FIPS 205 / ACVP vectors, set digest <digest>, all pass.
    5. Context string: <D-1 ruling>. Production signing: hedged. KAT: deterministic.
    6. Custody: separate machines per D-23. Ceremony rehearsed.
    7. Runtime self-test: before first use and daily. Fail closed.
    8. D83 implementation status moves from OPEN to BUILT.
    9. First anchor remains gated on founder authorization.

## 14. Open questions

- Which provider will actually be available on the server? UNVERIFIED.
- Does it expose deterministic keygen for KAT? UNVERIFIED.
- Does it support both context strings and hedged signing? UNVERIFIED.
- Is a second independent implementation available for cross-verification?
  UNVERIFIED.
- What is the measured signing latency on the custody machine? UNVERIFIED.

Do not answer these from documentation. Measure them.
