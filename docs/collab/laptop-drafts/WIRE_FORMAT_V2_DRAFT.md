# HARMOS Wire Format v2 — DRAFT, NOT FROZEN

> STATUS 2026-11-13: Draft. Inputs D140 (SHA-512), D149 (RFC 6962), D150 (KUN-PQ FRI SHA-512), D151 (dual signature) are decided. Section 9 lists what must be closed before freeze. Nothing here is normative until the freeze tag.
> STATUS 2026-11-16: SHA-512 for every HARMOS digest re-confirmed by D162; KUN-PQ inner hash SHA-512 (D140 item 10 closed). D-11 RESOLVED (D159), D-12 RESOLVED (D160). The current code still computes SHA-256 for some HARMOS digests: CONFLICT, conforming change pending D163 item 4. Nothing here is normative until the freeze tag.

| | |
|---|---|
| Specification version | 2 (applies to format_version = 2) |
| Status | DRAFT. Not frozen. Freezes at a signed tag before the first checkpoint anchor. |
| Supersedes | v1 for all new objects. v1 remains normative for any format_version = 1 object. [D159 items 6-7: zero v1 objects exist; v2 verifiers reject format_version = 1. Sentence retained as written.] |
| Precondition | D83 implementation (SLH-DSA provider verified) gates the first anchor. |

## 0. What changed from v1

| Item | v1 | v2 |
|---|---|---|
| Object digest | SHA-256, 32 B | SHA-512, 64 B (D140) |
| hash_alg OID | 2.16.840.1.101.3.4.2.1 | 2.16.840.1.101.3.4.2.3 |
| Key ID | SHA-256 fingerprint | SHA-512 of raw public key, 64 B |
| Checkpoint signature | ML-DSA-87 only | ML-DSA-87 AND SLH-DSA-SHA2-256s, both required (D151) |
| Tree semantics | RFC 6962 | RFC 6962, unchanged (D149) |
| PQ collision bound | ~2^85.3 | ~2^170.7 (BHT 2^(n/3), n=512) |

Measured consequence: ask_receipts holds zero rows and nothing is anchored. There are no v1 objects in existence. Genesis can therefore be v2 with no dual-format migration path. Founder to confirm.
[SUPERSEDED IN PART by D159 item 10 (migration requirement stands) and D160 item 4 (genesis format_version 2, RESOLVED).]

## 1. Hash agility

- HASH(x) = SHA-512(x). Output 64 B.
- HASH() = SHA-512 of the empty string. Do not hardcode the literal in this document or in code. Derive it, and re-derive by a second independent tool before freeze (E2).
- RFC 6962 domain separation, unchanged:
  - leaf: HASH(0x00 || entry)
  - node: HASH(0x01 || left || right)
- Every digest field in a v2 object is 64 B. A narrower digest anywhere in the object is a format violation.
- Exception, stated explicitly: SLH-DSA-SHA2-256s uses SHA-256 internally as its FIPS 205 parameter set. That is algorithm-internal, not a HARMOS object digest, and does not violate D140 (D151 section 2). [Approved in principle 2026-11-16, Appendix J. UNVERIFIED: the FIPS 205 list of internal hashes for the SHA2 sets at the 192 and 256 levels, which may include SHA-512; to be checked against FIPS 205 before this clause is final.]

## 2. The three trees

| Tree | Leaf | Ordering | Proof types |
|---|---|---|---|
| Day | receipt digest, 64 B | sorted ascending by digest | inclusion only |
| Checkpoint | (epoch_day, day_root) | strictly ascending epoch_day, append-only | inclusion + consistency |
| Registry | key registration entry | append-only | inclusion + consistency |

The day tree is a sorted-set commitment, not an append-only log. Insertion order cannot change the root — this is T5, status TESTED. Two consequences, both binding:

1. day_root is published once, at day close, finalized. No mid-day publication.
2. Consistency proofs do not apply to day trees. RFC 9162 consistency assumes append-only growth; sorted-set insertion violates that premise. Any verifier offering day-tree consistency is wrong.

Checkpoint and registry trees are append-only. For every published pair of sizes m < n, a consistency proof per RFC 9162 section 2.1.4.2 must verify.

## 3. Checkpoint object, v2 — required fields

Authoritative from D151 section 4.

| Field | Type | Rule |
|---|---|---|
| format_version | u32 | = 2 |
| hash_alg | token | OID 2.16.840.1.101.3.4.2.3 |
| checkpoint_digest | bytes64 | SHA-512 of the canonical checkpoint body |
| ml_dsa_sig | bytes4627 | ML-DSA-87 over checkpoint_digest |
| ml_dsa_key_id | bytes64 | SHA-512 of raw ML-DSA public key |
| slh_dsa_sig | bytes29792 | SLH-DSA-SHA2-256s over checkpoint_digest |
| slh_dsa_key_id | bytes64 | SHA-512 of raw SLH-DSA public key |
| registry_ref | object | registry root + inclusion proof for both keys |

Both signatures cover the same checkpoint_digest. Not two different digests, not one over the other signature.

## 4. Dual signature rules

- Both required. A checkpoint missing either signature is invalid. Not degraded, not partial, not pending second family.
- Separate keys, separate custody. Compromise of one custody path must not yield both.
- Verifier order is fail-closed: either signature failing rejects the whole checkpoint.
- Provider: native FIPS 205, pinned by exact version and artifact digest, KAT vectors passing before use, provenance recorded. LMS/XMSS rejected — stateful key-state reuse is a forgery risk. Pure-Python reference implementations rejected for production.
- No anchor until both families verify. Zero anchors exist today, so the delay costs nothing. Single-family roots would be permanent.

## 5. Verification chain, v2

Ordered. Any step failing rejects.

1. Recompute the receipt digest; confirm 64 B.
2. Verify day-tree inclusion proof to day_root.
3. Verify checkpoint-tree inclusion proof to checkpoint_root.
4. Recompute checkpoint_digest from the canonical body; confirm it matches.
5. Verify ML-DSA-87 over checkpoint_digest.
6. Verify SLH-DSA-SHA2-256s over checkpoint_digest.
7. Verify registry inclusion for both key IDs at the referenced registry size.
8. Verify the Bitcoin anchor proof to block height. [NEEDS founder, G-4(a): this step does not state what the anchor commits to. D-19 alone does not close the registry-root bypass.]

Carried forward from v1 section 9: a signature without an inclusion proof into an anchored checkpoint is not a receipt. Never report it as valid, partially valid, or valid pending anchoring.

## 6. Genesis

Unchanged and fixed for the log lifetime: log_id, the genesis statement, CHECKPOINT_DOMAIN. [NEEDS, G-2: whether CHECKPOINT_DOMAIN survives in v2; D-3 prepares per-tree tags HARMOS/CKPT/v2. log_id: LOG_ID_DOMAIN text still open per D160 item 7.]

- Receipts 1-14 are pre-genesis, permanently excluded, and cannot be inserted behind genesis.
- Receipt 15 is the first admitted leaf.
- A different genesis statement defines a different log.
- Tree hashing rules and digest construction are fixed per format_version already used.

## 7. Limits and forbidden claims

- Bitcoin consensus is out of scope. ECDSA/secp256k1 is Shor-breakable. The anchor proves the root existed no later than a block height; it does not make Bitcoin post-quantum.
- A block height bounds when the root existed, never when a receipt was created.
- The conservation proof is quarantined. No receipt validity depends on it. It is public-input, not zero-knowledge (F22), and not post-quantum (BN254). post_quantum: false governs its description. srs_provenance_id is unattested and must be reported verbatim.
- Earnable claim once SHA-512 and SLH-DSA are built: post-quantum receipt loop. Never post-quantum conservation proof until KUN-PQ/FRI replaces BN254.
- No superlative without measure, comparator, date (C19).

## 8. Freeze procedure

1. Section 9 closed, every item read from disk or decided, and evidenced.
2. Section 10 test vectors generated and passing.
3. canon_spec_digest = SHA-512 of the frozen file, re-derived by two independent tools (E2).
4. Signed tag. This file cannot contain its own digest.
5. After freeze, any byte change — including editorial — requires a new format_version or a separate errata document.

## 9. OPEN — must be closed before freeze

None of these may be guessed. Each is a wire-level decision that, once anchored, is permanent.

Source key:
- READ — value exists in v1 on disk; read it, do not invent it
- DECIDE — no prior value; requires a founder ruling recorded in the ledger
- RECONCILE — conflicts with an existing record; resolve against the ledger

Freeze is blocked until every row is closed and evidenced.

### A. Encoding foundation

| # | Item | Source | Why it must be pinned |
|---|---|---|---|
| 1 | Canonical serialization format of receipt and checkpoint body | READ | CBOR vs TLV vs other changes every digest. Nothing downstream is stable until this is fixed. |
| 2 | Exact field order, presence rules, optionality, unknown-field handling | READ | Byte-exact determinism. Two encoders must emit identical bytes. |
| 3 | Integer encoding: width, signedness, endianness, variable-length rules | READ | Implied by canonical is not sufficient. |
| 4 | Text encoding and normalization for any string field | READ / DECIDE | UTF-8 vs normalized forms change digests. |
| 5 | Limits: max object size, max tree size, max proof depth, max proof bytes | DECIDE | Verifier DoS bounds. Unbounded proofs are an attack surface. |

### B. Object schemas

| # | Item | Source | Why it must be pinned |
|---|---|---|---|
| 6 | Receipt v2 object — complete field list and types | READ + DECIDE | Only checkpoint fields are specified so far. The receipt object is undefined. |
| 7 | Receipt digest construction — inputs, order, domain tag | READ | The digest is the leaf. Its construction is the format. |
| 8 | Checkpoint body v2 — the exact pre-signature bytes | READ + DECIDE | checkpoint_digest is SHA-512 of this body. Body undefined means digest undefined. |
| 9 | Day-close / epoch metadata accompanying day_root | READ + DECIDE | What is published at day close, and what of it is signed. |
| 10 | Registry entry schema — key registration record | READ + DECIDE | Both key IDs must resolve to a registered entry with an inclusion proof. |

### C. Identity, domain separation, time

| # | Item | Source | Why it must be pinned |
|---|---|---|---|
| 11 | log_id derivation | READ | Log identity. Fixed for the log lifetime. |
| 12 | CHECKPOINT_DOMAIN exact bytes | READ | Fixed for the log lifetime. |
| 13 | Per-tree domain separation: day vs checkpoint vs registry | READ / DECIDE | RFC 6962 gives 0x00/0x01 only. Without per-tree tags a day leaf may be replayable as a registry leaf. Cross-tree substitution is a real forgery class. |
| 14 | epoch_day encoding, width, and epoch origin | READ | Checkpoint leaf encoding depends on it. |
| 15 | Day boundary: timezone, who asserts close, whether the close timestamp is inside the signed body | DECIDE | An unsigned close time is attacker-influenced. |
| 16 | Empty-day policy and the empty-tree root value | DECIDE | Whether a day with zero receipts publishes a root, and how checkpoint continuity is maintained. Derive the empty root, never hardcode it. |
| 17 | Duplicate receipt digest policy within a day tree | DECIDE | Sorted-set commitment plus duplicates changes leaf count and root. Reject or dedupe — pick one. |

### D. Proofs and anchoring

| # | Item | Source | Why it must be pinned |
|---|---|---|---|
| 18 | Inclusion proof wire encoding | READ | Verifier interop across implementations. |
| 19 | Consistency proof wire encoding — checkpoint and registry only | READ | Day trees are sorted-set commitments; consistency does not apply to them. |
| 20 | Anchor payload: OP_RETURN byte layout and size | READ | Only the daily root is on-chain. The payload layout is permanent. |
| 21 | OTS proof container format | READ | Anchor verification depends on it. |
| 22 | Calendar policy, reorg threshold, and behaviour on calendar loss or deep reorg | DECIDE | A lost calendar voids the retrieval path, not the on-chain root. State the threshold and the verdict. |

### E. Signatures and keys

| # | Item | Source | Why it must be pinned |
|---|---|---|---|
| 23 | Signature context string — present or absent, and its exact bytes, for both ML-DSA-87 and SLH-DSA | READ / DECIDE | FIPS 204 and 205 both accept an optional context. Unpinned means two conforming implementations that cannot verify each other. Discovered after anchoring, it is unfixable. |
| 24 | Deterministic vs hedged signing — one choice per algorithm | DECIDE | Both are permitted by the standards. Must be stated, not left to the library default. |
| 25 | Signature algorithm identifiers / OIDs and provider pins | DECIDE | hash_alg alone is not algorithm agility. Both signature schemes need identifiers and pinned providers. |
| 26 | Signature envelope: detached vs embedded, and ordering of the two signatures in the wire object | READ / DECIDE | Affects canonical bytes and therefore checkpoint_digest. |
| 27 | Key lifecycle: rotation, revocation, validity windows, and whether revocation is retroactive | DECIDE | Determines whether a checkpoint signed before revocation stays valid. Must not be ambiguous. |

### F. Verifier behaviour

| # | Item | Source | Why it must be pinned |
|---|---|---|---|
| 28 | Handling of unknown format_version, unknown hash_alg, unknown signature algorithm | DECIDE | Fail closed. Never skip, never guess, never partially accept. |
| 29 | Verdict taxonomy: invalid / unanchored / unknown | DECIDE | Must distinguish these. Never render a verdict as accurate (C11). A signature without anchored inclusion is not a receipt. |
| 30 | Handling of a format_version = 1 object if one ever appears | DECIDE | None exist today. Decide reject vs accept before that assumption is relied upon. |

### G. Reconciliation and confirmation

| # | Item | Source | Why it must be pinned |
|---|---|---|---|
| 31 | F38 fingerprint-width defect | RECONCILE | v2 fixes key ID width at 64 B. The existing code defect is separate and must be reconciled against the ledger, not silently closed. |
| 32 | Genesis v2 confirmation | DECIDE | Zero receipts and zero anchors exist, so genesis can be v2 with no migration. Founder must confirm; a different genesis statement defines a different log. |
| 33 | Cross-language canonical encoder agreement: Python backend and TypeScript frontend | DECIDE + TEST | Both must emit byte-identical output. Requires a shared vector set, not an assumption. |
| 34 | Test vector publication format and dual-tool re-derivation | DECIDE | Every digest claim closes only when re-derived by a second independent tool (E2). Vectors must be publishable and re-runnable. |

### Critical path

Items 1, 7, 13, 23, 24, 33 block freeze hardest. Each one, if wrong, produces implementations that disagree on bytes or accept forgeries — and none can be corrected after the first anchor.

### Read commands — run when server access is restored

    cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend/docs"
    sed -n '1,140p' WIRE_FORMAT.md
    grep -nE "canonical|serial|CBOR|TLV|field order|u32|u64|bytes32|bytes64|endian|domain|context|deterministic|hedged" WIRE_FORMAT.md
    grep -n "CHECKPOINT_DOMAIN|log_id|epoch_day|OP_RETURN|calendar|reorg" WIRE_FORMAT.md
    grep -n "genesis|format_version|hash_alg" WIRE_FORMAT.md

Record each closed item with its source: file and line for READ, ledger decision number for DECIDE, ledger reconciliation for RECONCILE. An item closed without evidence is not closed.

## 10. Test vectors required before freeze

- Empty-tree root, derived by two tools.
- Single-leaf and two-leaf trees, both domain separators exercised.
- Day tree: same receipt set in two insertion orders produces identical root (T5).
- Checkpoint tree: inclusion at three sizes; consistency for every m < n pair.
- Dual signature: both valid accepts; each one invalid rejects; one absent rejects.
- Negative: 32-byte digest in any v2 field rejects.
- Negative: signature without anchored inclusion is not a receipt.
- Cross-language: Python and TypeScript encoders emit identical bytes for every vector.
