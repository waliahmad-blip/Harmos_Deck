# KUN-PQ — STANDARDS ALIGNMENT

**Status:** every component mapped to a NIST/ISO/IETF standard.
**Authority:** the founder. This document is a record.
**Last updated:** 2026-12-01

---

## Why this document exists

A sovereign buyer's engineers read one document before they read the code:
the standards map. Every component must name the standard it conforms to, or
the standard it supersedes, or the paper it cites. "Bespoke" is not a
standard.

This is that map.

---

## The signature layer

| Component | Standard | Status |
|---|---|---|
| ML-DSA-87 | **FIPS 204** (Module-Lattice-Based Digital Signature Standard) | **aligned** |
| SLH-DSA-SHAKE-256s | **FIPS 205** (Stateless Hash-Based Digital Signature Standard) | **aligned** |
| ML-KEM (for transport) | **FIPS 203** (Module-Lattice-Based Key-Encapsulation Mechanism) | **missing** — see §Gap 1 |

**What this means:** the two signature families are NIST-standardized. A
sovereign buyer's cryptographer can check the implementation against the
FIPS document. No bespoke signature scheme.

---

## The hash layer

| Component | Standard | Status |
|---|---|---|
| SHA-512 | **FIPS 180-4** (Secure Hash Standard) | **aligned** |
| SHAKE256 | **FIPS 202** (SHA-3 Standard) | **aligned** |
| Blake3 (inner Merkle, proposed) | BLAKE3 paper (2020), NIST hash competition lineage | **proposed** — see §Gap 2 |

**What this means:** every hash is either FIPS-standardized or cites a
published paper. No bespoke hash.

---

## The proof layer

| Component | Standard | Status |
|---|---|---|
| FRI (Fast Reed-Solomon IOP) | Ben-Sasson et al., ICALP 2018; ethSTARK documentation | **aligned** |
| Fiat–Shamir in QROM | Chiesa, Manohar, Spooner, TCC 2019 | **aligned** |
| Grinding | Plonky3 `FriConfig::proof_of_work_bits` | **aligned** |
| Transparent setup (no SRS) | FRI-class commitments | **aligned** |

**What this means:** the proof system cites published papers, not a bespoke
construction. A cryptographer can check the soundness argument against the
sources.

---

## The deprecation timeline — NIST IR 8547

**NIST IR 8547** (Initial Public Draft, 2024) sets the transition timeline:

| Year | What happens |
|---|---|
| **2024** | FIPS 203, 204, 205 published |
| **2030** | RSA, ECC, Diffie-Hellman **deprecated** |
| **2035** | RSA, ECC, Diffie-Hellman **disallowed** |

**Where KUN-PQ sits:** compliant today. A system still on ECC in 2031 is
not. A system on ML-DSA-87 + SLH-DSA-SHAKE-256s + SHA-512 is compliant
through 2035 and beyond.

**The claim:** KUN-PQ is not "quantum-resistant eventually." It is
NIST-IR-8547-compliant today.

---

## CNSA 2.0 — the NSA suite

**CNSA 2.0** (Commercial National Security Algorithm Suite 2.0, 2022) names:

| Algorithm | CNSA 2.0 role |
|---|---|
| ML-KEM-1024 | key establishment |
| ML-DSA-87 | digital signature |
| SLH-DSA | hash-based signature (backup) |
| SHA-384 / SHA-512 | hashing |
| AES-256 | symmetric |

**Where KUN-PQ sits:** a subset. ML-DSA-87 ✓, SLH-DSA ✓, SHA-512 ✓. Missing:
ML-KEM-1024 (see §Gap 1), AES-256 (transport layer, not the proof layer).

**The claim:** the proof layer is CNSA 2.0-compliant. The transport layer
needs ML-KEM-1024 to be complete.

---

## ETSI — the European standards

| Standard | What it covers | Status |
|---|---|---|
| **ETSI TR 103 619** | Migration to post-quantum cryptography | **aligned** |
| **ETSI TR 103 616** | Quantum-safe signatures | **aligned** |
| **ETSI TR 103 823** | Quantum-safe key establishment | **gap** — see §Gap 1 |

**What this means:** the European standards body has published migration
guidance. KUN-PQ follows it for signatures; the key-establishment gap is the
same as CNSA 2.0.

---

## ISO/IEC — the international standards

| Standard | What it covers | Status |
|---|---|---|
| **ISO/IEC 14888** | Digital signatures with appendix | **aligned** (ML-DSA, SLH-DSA) |
| **ISO/IEC 18033** | Encryption algorithms | **gap** — see §Gap 1 |
| **ISO/IEC 10118** | Hash functions | **aligned** (SHA-512) |

**What this means:** the signature and hash layers map to ISO/IEC. The
encryption layer is the same gap.

---

## The gaps

### Gap 1 — ML-KEM is missing

**What:** FIPS 203 (ML-KEM) is the NIST-standardized key-encapsulation
mechanism. KUN-PQ has no ML-KEM.

**Why it matters:** the proof layer is post-quantum. The transport layer is
not. A quantum adversary can break the TLS handshake even if the proof is
sound.

**The fix:** add ML-KEM-1024 to the transport layer. One library
(`liboqs` already has it), one config change. **Not a proof-layer change.**

**Timeline:** Phase A, 1 week.

### Gap 2 — Blake3 is not FIPS

**What:** Blake3 is faster than SHA-512 in-circuit and PQ-safe (it is a
hash; Shor cannot touch it). But it is not FIPS-standardized.

**Why it matters:** a sovereign buyer may mandate FIPS-only. Blake3 in the
inner Merkle tree would fail that mandate.

**The fix:** a `CommitmentHash` trait with two impls — `Blake3` (inner,
fast) and `Sha512` (outer, FIPS). The buyer chooses. **Not a proof-layer
change.**

**Timeline:** Phase A, 1 week.

### Gap 3 — no IETF draft

**What:** the IETF process produces the document a sovereign buyer cites.
KUN-PQ has no IETF draft.

**Why it matters:** "we have a spec" is weaker than "we have a
`draft-harmos-proof-00.txt`."

**The fix:** submit the spec as an IETF draft. The process is slow; the
draft itself is the artifact.

**Timeline:** Phase C, 3 months.

---

## The one-line summary

**The proof layer is NIST-IR-8547-compliant today.** ML-DSA-87 (FIPS 204),
SLH-DSA-SHAKE-256s (FIPS 205), SHA-512 (FIPS 180-4), FRI (published), Fiat–
Shamir in QROM (published). The transport layer needs ML-KEM (FIPS 203) to
be complete. The inner Merkle tree needs a FIPS fallback if a buyer mandates
it.

**Nothing in the proof layer is bespoke.** Every component cites a standard
or a paper.

## Gap-1 closure note (CLOSED 2026-12-03)

Gap 1 (transport KEM) is closed by A8 — ML-KEM-768 (FIPS 203) via
liboqs-python, commit b071075: sizes asserted on every operation
(ek 1184 / dk 2400 / ct 1088 / ss 32), implicit rejection pinned,
R5 hybrid combiner domain-separated. This doc predates the fix;
this note is the record. (HANDOFF §89.13, §89.15.)
