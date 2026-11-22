# C3 handshake rebuild — design record

Status: DESIGN. Nothing is built. Tests are written before any code.
Tag: [Advanced Cryptography — Specialist Review Required].

## Why

The simulated handshake (conduit_service.py) put the shared secret on the wire in
plaintext. Every session it produced is treated as disclosed. Receipts from that
traffic are labelled NONE. The kill switch refuses the simulated path everywhere
until this rebuild lands.

## Source of the rulings

The rulings below come from the founder's blueprint record (advisor-approved, as
recorded in the project resume). The repository's overview and roadmap record
only a count of parked decisions. That mismatch is recorded here and is not
resolved by inventing decisions.

## Ruled design

**Flights**
- F1: version, algorithm IDs, initiator ephemeral ML-KEM-1024 public key ek_I. Cleartext.
- F2: responder ML-KEM-1024 ciphertext ct, plus AES-GCM-encrypted { responder identity,
  certificate, ML-DSA-87 signature over T2, Finished_R }.
- F3: AES-GCM-encrypted { initiator identity, certificate, ML-DSA-87 signature over T3,
  Finished_I }.

**Transcripts (chained)**
- T2 = SHA-512(T1 || F2), T3 = SHA-512(T2 || F3). Each signature covers its own transcript.

**Key schedule**
- HKDF-SHA512, two stages, EMPTY salt (founder choice).
- Info binds: HARMOS-C3-V1 NUL, purpose, direction, suite, transcript hash.
- Traffic keys are derived only after both Finished MACs verify over T_final.
  This prevents unknown-key-share attacks.

**Record protection**
- AES-256-GCM. A 4-byte direction prefix and an 8-byte counter form the nonce.
- AAD binds: session_id = th_final, direction, rekey epoch, counter, frame type, length.

**Rekey**
- Bound: min(2^24 frames, 2^32 blocks = 64 GiB, 24 hours). This keeps the GCM
  forgery bound at or below 2^-64 for the stated budget.
- Rekey is signed: ML-DSA-87 over the rekey transcript, a fresh ML-KEM exchange,
  the Finished values, and deletion of the old key.

**Membership**
- Table conduit_membership is born wide: public key as Text, SHA-512 digest as
  String(128) with a unique index. A btree index on a 2704-byte key would exceed the
  limit. Unique on (key_class, node_id). Monotonic certificate sequence.
- Identity-only registration. No static KEM key.
- Certificates are genesis-signed, context HARMOS-SIG-V2:conduit:membership.
- A conduit-plane G3 revocation bundle reuses the existing machinery.

**Responder order (F3 processing)**
decrypt -> signature -> certificate -> key class -> revocation -> registry -> Finished.
Membership is checked after the signature, so the handshake cannot be used as an
oracle for registry contents.

**Hardening**
- Strict parse before encapsulation. Duplicate fields and trailing bytes are refused.
- Cleartext version and algorithm are exact-matched before any primitive dispatch.
- Version tag in every traffic and rekey frame. Epoch regression is refused.
- Stale revocation bundle refuses handshakes. A registry database error fails closed.
- Three-way key_class match: transcript = certificate = registry row.
- PQNoise-IK identifier is reserved and refused.
- Seeds: ML-DSA 32 bytes, ML-KEM 64 bytes (d || z). Seed derivation uses Hash_DRBG
  SHA-512, seedlen 888, per the doctrine.
- Exact length assertions: ek and ct 1568, public key 2592, signature 4627,
  shared secret 32, seeds 64 and 32.

**Flip gate (all must hold before the simulated path can be removed)**
1. The C3 proof suite passes, including cross-context controls in both directions.
2. Database widening is complete (done).
3. The genesis production ceremony is complete (NOT done; the root key stays DEV).
4. ACVP known-answer tests pass (NOT done).
5. Production certificates are issued.

## Consequences, recorded so they are not lost

- Prior conduit traffic is treated as disclosed. Receipts from it stay NONE.
- Derived key IDs from the simulated path are retired.
- The old two-field wire format is refused, not converted.

## Stated security bounds (no exact work-factor theorems without specialist review)

- Session secret: 256-bit shared secret. Classical 2^256; Grover about 2^128.
- GCM tag: with the rekey budget, forgery probability is at most 2^-64.
- SHA-512 collision: 2^256 classical; about 2^171 under BHT quantum, impractical in memory.
- ML-DSA-87 and ML-KEM-1024 are NIST category 5.

## Tests (to be written first, must fail before the build)

1. The flight 1 version and algorithm mismatch is refused before dispatch.
2. A tampered F2 signature is refused.
3. A tampered F3 signature is refused.
4. A duplicated field in a flight is refused.
5. Trailing bytes after a flight are refused.
6. A signature under the wrong context (cross-context, both directions) is refused.
7. A replayed handshake is refused.
8. An epoch regression in a rekey is refused.
9. A stale revocation bundle refuses the handshake.
10. A key_class mismatch between transcript, certificate and registry is refused.
11. Exact length: a 1567-byte ek and a 1569-byte ek are each refused.
12. Keys are not derived before both Finished MACs verify (checked by ordering).

## Open, to resolve before the build

- The five parked decisions cited in the overview are not in the repository. The
  founder should confirm whether the ruled blueprint above covers them, or name
  the remaining ones.
- Specialist review of the transcript design and the rekey bound.

## Primitive inventory (C3 is classical-free)

Every primitive C3 may use. Nothing else is permitted.

| Role | Primitive | Standard | Class |
|---|---|---|---|
| Key exchange | ML-KEM-1024 | FIPS 203 | post-quantum |
| Signatures, identities, certificates | ML-DSA-87 | FIPS 204 | post-quantum |
| Key derivation | HKDF-SHA512 (empty salt) | RFC 5869 over SHA-512 | symmetric, 256-bit |
| Finished MAC | HMAC-SHA512 | FIPS 198-1 over SHA-512 | symmetric, 256-bit |
| Record protection | AES-256-GCM | FIPS 197 / SP 800-38D | symmetric, 256-bit |
| Hash | SHA-512 | FIPS 180-4 | hash, 256-bit |

**Banned inside C3 (any appearance is a defect):**
- Classical public-key algorithms: X25519, X448, Ed25519, Ed448, ECDH, ECDSA, RSA,
  finite-field Diffie-Hellman, P-256, P-384, secp256k1.
- Hybrid key exchange of any kind, for example X25519MLKEM768 or SecP*MLKEM*.
  Hybrids are permitted only at the external TLS edge (doctrine), never in C3.
- SHA-1, MD5, and SHA-256 (the Finished MAC is HMAC-SHA512 for this reason).

**The control that enforces it:** test 13 scans the C3 source for every banned name.
It fails on any occurrence.

## Evidence label (binding wording for every C3 document, code comment and test)

> Post-quantum key exchange (ML-KEM-1024, FIPS 203) and post-quantum signatures and
> identities (ML-DSA-87, FIPS 204). Symmetric record protection and key derivation
> (AES-256-GCM, HKDF-SHA512, HMAC-SHA512) at 256-bit security, quantum-resistant at
> about 128 bits under Grover's algorithm. No classical public-key algorithm and no
> hybrid component. Classical bound: 256 bits. Quantum bound: about 128 bits for the
> symmetric layer; the public-key layer is standardised post-quantum.

Forbidden wording: "entirely post-quantum", "fully post-quantum", or any sentence
that describes the symmetric layer as post-quantum.
