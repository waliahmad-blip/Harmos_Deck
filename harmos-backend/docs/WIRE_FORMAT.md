# HARMOS Wire Format

> STATUS 2026-11-13: This is specification version 1, normative for existing
> `format_version = 1` objects. D140 requires SHA-512 for every digest in a new
> HARMOS object. D95 resolves tree semantics to RFC 6962 for all three trees
> (D149). Version 2 is pending D83 and the SHA-512 format freeze. Do not
> implement new receipts from this v1 document.
> STATUS 2026-11-16: v1 text retained as written. D159: zero v1 objects exist. D161 supersedes §6.3 for v2. Ledger governs.

| | |
|---|---|
| Document | `harmos-backend/docs/WIRE_FORMAT.md` |
| Specification version | 1 (applies to `format_version` = 1) |
| Status | DRAFT v1. Not frozen. v2 pending D83/SHA-512 freeze; freezes at a signed tag before the first checkpoint root is anchored. |
| Date | 2026-11-04 |
| Log state at date | Zero receipts. Zero anchored checkpoints. Nothing published. |

This document is normative. Where it disagrees with any implementation, the document governs and the implementation is defective. The key words MUST, MUST NOT, REQUIRED, SHOULD, SHOULD NOT and MAY are used as described in RFC 2119 and RFC 8174.

The Status column in the field tables uses two values. CURRENT means the measured system establishes that the element exists. IN BUILD means this document defines the element and the implementation does not yet contain it. Every IN BUILD element MUST exist in the implementation before the freeze tag. Any element in the implementation that this document does not define MUST be removed or added here before the freeze tag.

---

## 1. Scope and non-goals

### 1.1 Scope

This document defines:

- the canonical byte encoding of every object HARMOS signs, hashes, anchors or verifies;
- the construction of the day tree, the checkpoint tree and the registry tree;
- the binding between a receipt and a Bitcoin anchor;
- the verification algorithm and its failure conditions, including the exact error text;
- the test vectors that two independent implementations must reproduce.

### 1.2 Non-goals

The following are out of scope. This document makes no claim about them.

- **Bitcoin consensus.** The verifier obtains Bitcoin block headers from a source it chooses. This document does not define how that source is trusted, how reorganisations resolve, or how the future security of Bitcoin evolves.
- **TSA policy.** RFC 3161 timestamps, qualified timestamps under eIDAS, and the legal effect of any timestamp are out of scope. No field in format version 1 carries a TSA token.
- **Custody.** How private keys are generated, stored, backed up or operated is out of scope. That covers cloud KMS, local seed and hardware modules. The registry records a custody label. It does not specify custody.
- **Privacy of content.** The content a receipt attests to is out of scope: its schema, storage, transport, retention and confidentiality. This document defines only how a receipt commits to content (`content_hash`). Confidentiality of content in transit and at rest is not provided by anything in this document.
- **Transport and APIs.** HTTP endpoints, JSON views and file layouts are out of scope, except for the rule in §3.6.
- **Semantics of `receipt_type` values.** The only exception is the reserved value in §4.4.
- **Legal admissibility** of any object defined here.

### 1.3 Cryptographic layers and their quantum status

| Layer | Mechanism | Post-quantum | Justification |
|---|---|---|---|
| Receipt signature | ML-DSA-87, FIPS 204 | Yes | ML-DSA is standardised by NIST as a post-quantum signature scheme. ML-DSA-87 is the parameter set for NIST security category 5. Its security rests on the presumed hardness of Module-LWE and Module-SIS against quantum adversaries. That hardness is presumed, not proven. |
| Conservation proof | halo2 with KZG commitments over BN254, via EZKL | **No** | KZG over BN254 rests on discrete-logarithm and pairing assumptions. Shor's algorithm breaks these. An adversary with a cryptographically relevant quantum computer can produce a conservation proof that verifies for a false statement. Soundness also depends on at least one honest contributor to the trusted-setup ceremony that produced the reference string. HARMOS did not run that ceremony. The manifest records `post_quantum: false`, and that value is correct. |
| Merkle trees, digests, domain separation | SHA-256 | Not claimed | This document makes no post-quantum claim for this layer. |
| Anchor | OpenTimestamps into Bitcoin | Not claimed | This document makes no post-quantum claim for this layer. Bitcoin consensus is out of scope (§1.2). |

No other component, object or property defined in this document may be described as post-quantum.

---

## 2. Terminology

| Term | Definition |
|---|---|
| **signed body** | The canonical byte encoding of the fields in §4.2. These are exactly the bytes passed to ML-DSA-87 as the message. |
| **sealed receipt** | The signed body together with its 4,627-byte signature. |
| **receipt digest** | The SHA-256 digest of the sealed receipt under `RECEIPT_DOMAIN` (§5.2). |
| **receipt** | A sealed receipt that has a verified inclusion path into a day tree, whose day root has a verified inclusion path into a checkpoint tree, whose checkpoint root is anchored (§9). A sealed receipt that lacks any of these is not a receipt. |
| **receipt bundle** | The transport object that carries a sealed receipt, its signature envelope, its inclusion bundle, its anchor and the reserved cosignature slot (§4.5). |
| **leaf** | An element of a Merkle tree, identified by a zero-based index within a tree of stated size. A day-tree leaf is a receipt digest. A checkpoint-tree leaf is the pair (`epoch_day`, `day_root`). A registry-tree leaf is a registry entry. |
| **day tree** | The RFC 6962-structured Merkle tree over the receipt digests of one UTC day, sorted ascending (§5.3). Its root is the **day root**. |
| **checkpoint tree** | The RFC 6962-structured Merkle tree whose leaves are day roots bound to their day numbers, in strictly ascending `epoch_day` order (§5.4). Its root is the **checkpoint root**. |
| **checkpoint position** | The zero-based index of a day's leaf in the checkpoint tree. Written `p`. |
| **log** | The append-only sequence of checkpoint trees identified by one `log_id`, together with all their day trees. |
| **genesis statement** | The object that fixes the log's origin and from which `log_id` is derived (§5.6). |
| **registry** | The append-only RFC 6962-structured Merkle tree of registry entries that records which public keys may sign receipts, over which checkpoint positions (§6). |
| **registry head** | The pair (`tree_size`, `root`) of the registry at one size. |
| **anchor** | An OpenTimestamps proof that commits a checkpoint root to a Bitcoin block header (§9, step 22). An anchor that has only calendar (pending) attestations is not an anchor. |
| **proof descriptor** | The four-field structure that names the conservation proof system and pins its verification key and reference string (§7). |
| **issuer** | The party that creates and signs receipts, identified by `issuer_id`. |
| **verifier** | Any implementation of §9. |

---

## 3. Canonical encoding

### 3.1 Principles

1. Every object has exactly one valid encoding. Two implementations encoding the same field values MUST produce identical bytes.
2. Fields appear in the fixed order given in this document's tables. There are no field names, tags or separators in the encoding.
3. Every field is required. There are no optional fields. Where a value may be absent in meaning, this document defines a sentinel value.
4. Integers are unsigned, fixed-width and big-endian. There are no floating-point values anywhere. There are no booleans. Enumerations are unsigned integers with defined values.
5. Every non-integer field is length-prefixed.
6. Text is ASCII, which is a subset of UTF-8. No Unicode normalisation is performed by any party. Format version 1 permits no non-ASCII text, so no normalisation question can arise.
7. A decoder consumes exactly the bytes of the object. Bytes remaining after the last field are an error (`E_TRAILING_BYTES`), not padding.
8. A decoder rejects every deviation. That includes a length that disagrees with a fixed length, a byte outside a permitted set, an undefined enumeration value, an unsupported version and trailing bytes. A decoder MUST NOT repair, truncate, skip or ignore anything.

### 3.2 Types

| Type | Encoding | Constraints |
|---|---|---|
| `u8` | 1 byte | — |
| `u16` | 2 bytes, big-endian | — |
| `u32` | 4 bytes, big-endian | — |
| `u64` | 8 bytes, big-endian | — |
| `bytes32` | `u32` length, then the bytes | Length MUST equal 32. |
| `bytes(N)` | `u32` length, then the bytes | Length MUST equal N. |
| `bytes(≤M)` | `u32` length, then the bytes | Length MUST be in 0..M. |
| `token(≤M)` | `u32` length, then the bytes | Length MUST be in 1..M. Every byte MUST be in 0x21–0x7E. |
| `text(≤M)` | `u32` length, then the bytes | Length MUST be in 0..M. Every byte MUST be in 0x20–0x7E. |
| `list<T>(≤M)` | `u32` count, then `count` encodings of T | Count MUST be in 0..M. |
| struct | The concatenation of its fields in table order | No prefix of its own unless the containing table gives one. |

Fixed-length byte fields carry a length prefix even though the length is fixed. The decoder checks that the prefix equals the required length. Any other value is `E_FIELD_LENGTH`.

### 3.3 Hash preimages

Hash preimages are not canonical-encoded objects. Each preimage is defined explicitly in §5 as a concatenation of raw constants, fixed-width integers and canonical encodings. In this document, `||` denotes byte concatenation. `u32(x)` and `u64(x)` denote the big-endian encodings of x. Domain constants are raw ASCII bytes terminated by a single 0x00 byte, with no length prefix.

### 3.4 Domain constants

| Name | Bytes | Status |
|---|---|---|
| `RECEIPT_DOMAIN` | `harmos/receipt/v1` followed by 0x00 | IN BUILD |
| `CONTENT_DOMAIN` | `harmos/content/v1` followed by 0x00 | IN BUILD |
| `CHECKPOINT_DOMAIN` | `harmos/epoch/checkpoint/v1` followed by 0x00 | CURRENT |
| `REGISTRY_LEAF_DOMAIN` | `harmos/registry/leaf/v1` followed by 0x00 | IN BUILD |
| `LOG_ID_DOMAIN` | `harmos/log-id/v1` followed by 0x00 | IN BUILD |
| Day-tree leaf prefix | the single byte 0x00 | CURRENT |
| Tree interior-node prefix | the single byte 0x01 | CURRENT |

`CHECKPOINT_DOMAIN` is 27 bytes:

```
68 61 72 6d 6f 73 2f 65 70 6f 63 68 2f 63 68 65 63 6b 70 6f 69 6e 74 2f 76 31 00
```

### 3.5 Example in full: the `none` proof descriptor

The proof descriptor sentinel (§7.3) has these field values: `proof_system_id` = `none`, `vk_sha256` = 32 zero bytes, `srs_sha256` = 32 zero bytes, `srs_provenance_id` = `none`. Its canonical encoding is exactly 88 bytes:

```
00000004 6e6f6e65                                                                  proof_system_id   token, length 4, "none"
00000020 0000000000000000000000000000000000000000000000000000000000000000          vk_sha256         bytes32, length 32
00000020 0000000000000000000000000000000000000000000000000000000000000000          srs_sha256        bytes32, length 32
00000004 6e6f6e65                                                                  srs_provenance_id token, length 4, "none"
```

The same 88 bytes as one contiguous hex string:

```
000000046e6f6e65000000200000000000000000000000000000000000000000000000000000000000000000000000200000000000000000000000000000000000000000000000000000000000000000000000046e6f6e65
```

Further encoding examples:

| Value | Type | Canonical bytes (hex) |
|---|---|---|
| `format_version` = 1 | `u16` | `0001` |
| `receipt_id` = 15 | `u64` | `000000000000000f` |
| `sig_ctx` = `harmos/receipt-sig/v1` | `token(≤255)` | `00000015 6861726d6f732f726563656970742d7369672f7631` |
| signature length prefix, 4,627 | `u32` | `00001213` |
| public key length prefix, 2,592 | `u32` | `00000a20` |

### 3.6 Non-canonical views

An implementation MAY expose a non-canonical view of any object, for example JSON with hex-encoded byte fields. Such a view has no normative standing. If an implementation accepts such a view as input, it MUST reject any key that does not appear in the corresponding table of this document (`E_UNKNOWN_FIELD`). It MUST reject any missing key (`E_PARSE_TRUNCATED`). It MUST convert the view to canonical bytes and then verify only the canonical bytes. Signatures and digests are never computed over a non-canonical view.

The only text transport for canonical bytes is lowercase hexadecimal. Under that transport a signature is 9,254 hex characters and a public key is 5,184 hex characters. A verifier MUST reject uppercase hex characters, whitespace and odd-length input before decoding.

---

## 4. Receipt object

### 4.1 Structure

A receipt bundle consists of six parts in this order:

1. the signed body, carried as `bytes(≤65536)`;
2. the signature, carried as `bytes(4627)`;
3. the signature envelope (§8);
4. the inclusion bundle (§4.3);
5. the anchor, carried as `bytes(≤65536)`;
6. the cosignature list (§4.5).

Only the signed body is covered by the signature. The signed body and the signature together are covered by the receipt digest. Nothing else in the bundle is covered by either. The inclusion bundle is authenticated by recomputing Merkle roots. Those roots are authenticated by the anchor.

The inclusion fields cannot be signed. Their values depend on the receipt digest, which depends on the signature. Signing them would be circular. They are therefore listed separately below.

### 4.2 Signed body

| # | Name | Type | Encoding | Required | Status | Why |
|---|---|---|---|---|---|---|
| 1 | `format_version` | `u16` | big-endian; value 1 | Yes | IN BUILD | Selects the decoding rules. An unknown value is refused, not guessed. |
| 2 | `canon_spec_digest` | `bytes32` | SHA-256 of this file at the freeze tag (§11.4) | Yes | IN BUILD | Binds the receipt to the exact text of the rules it was produced under. |
| 3 | `log_id` | `bytes32` | §5.6 | Yes | IN BUILD | Prevents a receipt from one log being presented as part of another. |
| 4 | `receipt_id` | `u64` | big-endian; ≥ 15 | Yes | CURRENT | Stable identifier of the receipt. It is separate from leaf index forever. |
| 5 | `receipt_type` | `token(≤64)` | ASCII | Yes | IN BUILD | Tells the relying party what kind of statement the content is. One value is reserved (§4.4). |
| 6 | `issuer_id` | `token(≤255)` | ASCII | Yes | IN BUILD | Names the issuer, and scopes the `prev_receipt_hash` chain. |
| 7 | `signed_at` | `u64` | Unix time in seconds, UTC, no leap seconds | Yes | IN BUILD | The issuer's signed claim of signing time. It also determines `epoch_day`. It is not trusted time. The anchor gives the upper bound. |
| 8 | `salt` | `bytes32` | 32 bytes from a cryptographically secure generator | Yes | IN BUILD | Makes the receipt digest and `content_hash` resistant to dictionary attacks on low-entropy content. MUST be unique across the log. |
| 9 | `content_hash` | `bytes32` | §5.1 | Yes | IN BUILD | Commits to the attested content without disclosing it. It has its own domain prefix. |
| 10 | `hash_alg` | `token(≤64)` | OID in dotted decimal; `2.16.840.1.101.3.4.2.1` (SHA-256) | Yes | IN BUILD | Names the hash for every digest in this object, so that a future version can change it explicitly. |
| 11 | `prev_receipt_hash` | `bytes32` | receipt digest of this issuer's previous receipt, or 32 zero bytes | Yes | IN BUILD | Proxy-plane chain. Records issuance order, which leaf order (sorted by digest) does not record. |
| 12 | `sig_alg` | `token(≤64)` | OID in dotted decimal; `2.16.840.1.101.3.4.3.19` (ML-DSA-87) | Yes | IN BUILD (the algorithm is CURRENT; the OID field is IN BUILD) | Binds the algorithm into the signed bytes, which prevents algorithm substitution. |
| 13 | `sig_ctx` | `token(≤255)` | ASCII; `harmos/receipt-sig/v1` | Yes | IN BUILD | The FIPS 204 context string. It separates HARMOS receipt signatures from any other use of the same key. |
| 14 | `key_id` | `bytes32` | SHA-256 of the raw 2,592-byte public key, with no prefix | Yes | IN BUILD | Names the signing key in the registry. |
| 15 | `registry_ref.tree_size` | `u64` | big-endian; ≥ 1 | Yes | IN BUILD | The size of the registry state under which the issuer claims the key was registered. |
| 16 | `registry_ref.root` | `bytes32` | registry tree root at that size (§6.4) | Yes | IN BUILD | Lets a future verifier prove the key's registration without trusting the present. |
| 17 | `proof_descriptor.proof_system_id` | `token(≤64)` | §7 | Yes | IN BUILD | Names the conservation proof system, or `none`. |
| 18 | `proof_descriptor.vk_sha256` | `bytes32` | §7 | Yes | IN BUILD (the vk sha256 pin exists in the manifest) | Pins the verification key. |
| 19 | `proof_descriptor.srs_sha256` | `bytes32` | §7 | Yes | IN BUILD | Pins the structured reference string. |
| 20 | `proof_descriptor.srs_provenance_id` | `token(≤255)` | §7 | Yes | IN BUILD | Names the ceremony output the reference string is claimed to derive from. |

Constraints on the signed body:

- The encoded signed body MUST NOT exceed 65,536 bytes.
- `receipt_id` MUST be unique across the log.
- `salt` MUST be unique across the log.
- For the first receipt of each `issuer_id` after genesis, `prev_receipt_hash` is 32 zero bytes. Receipts 1 to 14 are outside the log, and the chain does not reference them. A verifier MUST NOT draw any conclusion about pre-genesis receipts from a zero `prev_receipt_hash`.

### 4.3 Inclusion bundle

| # | Name | Type | Encoding | Required | Status | Why |
|---|---|---|---|---|---|---|
| 1 | `receipt_id` | `u64` | big-endian | Yes | CURRENT | The proof states its receipt ID. It MUST equal the signed `receipt_id`. |
| 2 | `epoch_day` | `u64` | `floor(signed_at / 86400)` | Yes | CURRENT | Names the day tree, and is bound into the checkpoint leaf. |
| 3 | `day_leaf_index` | `u64` | zero-based position in the sorted day tree | Yes | CURRENT | The proof states its leaf index. |
| 4 | `day_tree_size` | `u64` | number of leaves in the day tree; ≥ 1 | Yes | CURRENT | The proof states its tree size. |
| 5 | `day_path` | `list<bytes32>(≤64)` | RFC 6962 audit path, leaf to root | Yes | CURRENT | Proves inclusion of the receipt digest in `day_root`. |
| 6 | `day_root` | `bytes32` | §5.3 | Yes | CURRENT | The root the day path must reproduce. |
| 7 | `checkpoint_leaf_index` | `u64` | checkpoint position `p` | Yes | IN BUILD | Days with no receipts have no checkpoint leaf, so `p` cannot be derived from `epoch_day`. It must be stated. |
| 8 | `log_tree_size` | `u64` | number of leaves in the checkpoint tree; ≥ 1 | Yes | CURRENT | States the checkpoint tree size. |
| 9 | `checkpoint_path` | `list<bytes32>(≤64)` | RFC 6962 audit path, leaf to root | Yes | CURRENT | Proves inclusion of (`epoch_day`, `day_root`) in `checkpoint_root`. |
| 10 | `checkpoint_root` | `bytes32` | §5.4 | Yes | CURRENT | The value that is anchored. |

### 4.4 Reserved `receipt_type` value

The value `harmos.registry_head` is reserved for registry-head receipts (§6.5). Every other `receipt_type` value is an issuer-defined token. A verifier does not interpret any value except the reserved one.

### 4.5 Anchor and cosignatures

| # | Name | Type | Encoding | Required | Status | Why |
|---|---|---|---|---|---|---|
| 1 | `anchor` | `bytes(≤65536)` | serialized OpenTimestamps detached timestamp (§9, step 22); length 0 means absent | Yes | CURRENT (the OTS anchoring path exists) | Binds `checkpoint_root` to a Bitcoin block header. |
| 2 | `cosignatures` | `list<cosignature>(≤16)` | see below | Yes | IN BUILD | Reserved slot for witness cosignatures on the checkpoint. The policy is undefined (§13). |

A cosignature is a struct of three fields:

- `witness_key_id`: `bytes32`
- `witness_sig_alg`: `token(≤64)`
- `witness_signature`: `bytes(≤8192)`

In format version 1, a verifier MUST parse cosignatures under the canonical rules. A verifier MUST NOT treat them as contributing to any verdict. If cosignatures are present, the verifier MUST report them as unverified.

---

## 5. Leaf and tree construction

### 5.1 Content hash

```
content_hash = SHA-256( CONTENT_DOMAIN || salt || u32(len(content)) || content )
```

`content` is the attested content as bytes. Its format is out of scope (§1.2). The salt is the same 32 bytes as the signed-body `salt` field. Without the content and the salt, `content_hash` reveals nothing that a dictionary attack can test.

### 5.2 Receipt digest

```
receipt_digest = SHA-256( RECEIPT_DOMAIN || u32(len(signed_body)) || signed_body || u32(4627) || signature )
```

The receipt digest covers the signature. So the log commits to the exact signature bytes, and an anchored receipt proves that this signature existed no later than the anchoring block.

ML-DSA signing as used here is randomised (hedged). One signed body therefore admits many valid signatures, and each yields a different receipt digest. The uniqueness of `receipt_id` (§4.2) is what prevents the same body from being logged twice.

### 5.3 Day tree (level 1)

1. The day tree for UTC day `d` contains the receipt digests of exactly those receipts with `floor(signed_at / 86400) = d`. It contains no others.
2. The digests are sorted in ascending unsigned bytewise order. Two equal digests in one day tree are forbidden.
3. Leaf hash: `SHA-256( 0x00 || receipt_digest )`. The leaf input is the 32-byte receipt digest, not the receipt.
4. Interior node: `SHA-256( 0x01 || left || right )`.
5. The tree shape is the RFC 6962 Merkle Tree Hash. For n > 1 leaves, the split point k is the largest power of two strictly less than n. For n = 1, the root is the leaf hash.
6. `day_leaf_index` is the zero-based position of the receipt's digest after sorting.
7. A day tree is built once, after day `d` has ended in UTC. A day with no receipts has no day tree and no checkpoint leaf.
8. An issuer MUST NOT sign a receipt whose `signed_at` falls in a day whose day tree has been built.

### 5.4 Checkpoint tree (level 2)

1. Checkpoint leaves are ordered by strictly ascending `epoch_day`. Two leaves with the same `epoch_day` are forbidden.
2. Checkpoint leaf hash:
   ```
   SHA-256( CHECKPOINT_DOMAIN || u64(epoch_day) || day_root )
   ```
   The preimage is 27 + 8 + 32 = 67 bytes.
3. Interior node: `SHA-256( 0x01 || left || right )`.
4. The tree shape is the RFC 6962 Merkle Tree Hash, as in §5.3 item 5.
5. The checkpoint tree is append-only. A checkpoint tree of size n+1 MUST contain the checkpoint tree of size n as its prefix. RFC 6962 consistency proofs demonstrate this between any two published sizes.
6. The checkpoint root is the value anchored into Bitcoin through OpenTimestamps.

### 5.5 Why the two levels are different families

A day-tree leaf hash has the preimage prefix 0x00 followed by 32 bytes. A checkpoint leaf hash has the preimage prefix `CHECKPOINT_DOMAIN`, whose first byte is 0x68, followed by the day number. An interior node has the prefix 0x01. No preimage of one kind can be read as a preimage of another kind. This has four consequences:

- A day root cannot be presented as a checkpoint root. For a one-day log, the checkpoint root is the checkpoint leaf hash of that day, not the day root.
- A day-tree audit path cannot be presented as a checkpoint-tree audit path, and the reverse is also true.
- A day root cannot be relabelled with a different day number. The day number is inside the hash.
- A receipt digest cannot be presented as a day root at the checkpoint level.

Without this separation, a party holding a proof at one level could construct a statement that verifies at the other level.

### 5.6 Log origin and `log_id`

The genesis statement is a canonical-encoded struct:

| # | Name | Type | Status | Why |
|---|---|---|---|---|
| 1 | `format_version` | `u16` | IN BUILD | Encoding rules for this statement. |
| 2 | `log_name` | `token(≤255)` | IN BUILD | Human identifier. |
| 3 | `first_receipt_id` | `u64` | IN BUILD | Value 15. The first receipt admitted to the log. |
| 4 | `excluded_first` | `u64` | IN BUILD | Value 1. |
| 5 | `excluded_last` | `u64` | IN BUILD | Value 14. |
| 6 | `exclusion_statement_sha256` | `bytes32` | IN BUILD | SHA-256 of the published prose statement explaining the fourteen excluded receipts. |
| 7 | `genesis_registry_tree_size` | `u64` | IN BUILD | Size of the registry at genesis. ≥ 1. |
| 8 | `genesis_registry_root` | `bytes32` | IN BUILD | Registry root at that size. |
| 9 | `canon_spec_digest` | `bytes32` | IN BUILD | As in §4.2. |

```
log_id = SHA-256( LOG_ID_DOMAIN || canonical(genesis_statement) )
```

Receipt 15 is the first receipt admitted to the log, the log's leaf 1 by issuance ordinal. Its position within the genesis day tree is determined by sort order, like any other leaf. Receipts with `receipt_id` 1 to 14 are pre-genesis. They are excluded from the log permanently and cannot be inserted behind genesis. The tree hashing rules make such an insertion detectable, and the verifier rejects them by `receipt_id` (§9, step 6). The genesis statement cannot be changed after `log_id` is first used. A different genesis statement defines a different log.

---

## 6. Registry object

### 6.1 Registry entry

| # | Name | Type | Encoding | Required | Status | Why |
|---|---|---|---|---|---|---|
| 1 | `registry_format` | `u16` | value 1 | Yes | IN BUILD | Encoding rules for the entry. |
| 2 | `key_id` | `bytes32` | SHA-256 of the raw public key | Yes | IN BUILD | Join key from the receipt. |
| 3 | `sig_alg` | `token(≤64)` | OID in dotted decimal | Yes | IN BUILD | Algorithm the key belongs to. |
| 4 | `pubkey_hex` | `bytes(2592)` | Raw public key bytes in canonical form. Lowercase hex (5,184 characters) only in text transport (§3.6). | Yes | IN BUILD | The key material itself, so verification needs no other source. |
| 5 | `valid_from_tree_size` | `u64` | checkpoint position | Yes | IN BUILD | First checkpoint position at which this key may sign. |
| 6 | `custody` | `token(≤255)` | ASCII label, for example `aws-kms` or `local-seed` | Yes | IN BUILD | Records custody for audit. Not interpreted by verifiers. |
| 7 | `status` | `u8` | 1 = ACTIVE, 2 = REVOKED | Yes | IN BUILD | Lifecycle state. |
| 8 | `revoked_at_tree_size` | `u64` | checkpoint position; `0xFFFFFFFFFFFFFFFF` when ACTIVE | Yes | IN BUILD | First checkpoint position at which the key is no longer valid. |
| 9 | `reason` | `text(≤1024)` | ASCII; empty when ACTIVE, non-empty when REVOKED | Yes | IN BUILD | Why the key was revoked, for example retired, superseded or compromised. |

### 6.2 Registry rules

1. The first entry for a `key_id` MUST have `status` = ACTIVE.
2. Every later entry for the same `key_id` MUST have `status` = REVOKED. It MUST carry the same `sig_alg`, `pubkey_hex` and `valid_from_tree_size` as the first entry.
3. Across successive REVOKED entries for one `key_id`, `revoked_at_tree_size` MUST be non-increasing. A later entry may move a revocation earlier, for example when a compromise is discovered to predate the first revocation. It may never move a revocation later.
4. An ACTIVE entry after a REVOKED entry for the same `key_id` is forbidden.
5. The governing entry for a `key_id` in a registry state is the last entry for that `key_id` in that state.
6. `key_id` MUST equal SHA-256(`pubkey_hex`).

Violation of any rule is `E_REGISTRY_MALFORMED`.

### 6.3 Revocation semantics
[SUPERSEDED for v2 by D161 item 2; v1 text retained]

A key is valid for a receipt at checkpoint position `p` if and only if both of these hold under the governing entry:

```
valid_from_tree_size ≤ p
p < revoked_at_tree_size
```

Revocation is expressed in checkpoint positions, never in wall-clock time. The verifier needs no trusted clock to decide revocation. A revocation with `revoked_at_tree_size` = r invalidates every receipt at position r or later, including receipts signed before the revocation was published. This is the intended behaviour for compromise. Granularity is one day, because a checkpoint position is one day.

### 6.4 Registry tree

```
registry leaf hash = SHA-256( REGISTRY_LEAF_DOMAIN || canonical(entry) )
interior node      = SHA-256( 0x01 || left || right )
```

The tree shape is the RFC 6962 Merkle Tree Hash. The registry tree is a third family, separated from the day and checkpoint trees by `REGISTRY_LEAF_DOMAIN`. It is append-only.

### 6.5 Anchoring of registry heads

A registry head (N, R) is anchored when one of these holds:

- it equals (`genesis_registry_tree_size`, `genesis_registry_root`) of the genesis statement; or
- it is the content of a receipt with `receipt_type` = `harmos.registry_head` that verifies VALID under §9.

The content of a registry-head receipt is exactly `u64(N) || R` as raw bytes. That is 40 bytes, with no length prefix. Its `content_hash` is computed under §5.1. The signed body of a registry-head receipt MUST carry a `registry_ref.tree_size` strictly less than N. Recursive verification of registry heads therefore terminates at genesis.

---

## 7. Proof descriptor

### 7.1 Structure

| # | Name | Type | Meaning |
|---|---|---|---|
| 1 | `proof_system_id` | `token(≤64)` | Identifier of the proof system and statement. |
| 2 | `vk_sha256` | `bytes32` | SHA-256 of the exact verification key file bytes. |
| 3 | `srs_sha256` | `bytes32` | SHA-256 of the exact structured reference string file bytes. |
| 4 | `srs_provenance_id` | `token(≤255)` | Identifier of the ceremony output the reference string derives from. |

### 7.2 Permitted values in format version 1

| `proof_system_id` | Meaning | Post-quantum |
|---|---|---|
| `none` | No conservation proof accompanies this receipt. | Not applicable |
| `ezkl-halo2-kzg-bn254` | An EZKL-compiled halo2 circuit with KZG commitments over BN254. The proven statement is `sum − claimed == 0` with values in fixed point at scale 2^8. The verification key is pinned by `vk_sha256`. | **No.** The manifest records `post_quantum: false`. See §1.3. |

`srs_provenance_id` permitted values in format version 1:

- `none`: only with `proof_system_id` = `none`.
- `unattested`: the reference string is a public ceremony output, downloaded and pinned by `srs_sha256`. HARMOS ran no ceremony. The ceremony and transcript entry it derives from have not been established. A verifier MUST report this value verbatim.

No other value is defined (§13).

### 7.3 Sentinel

A receipt with no conservation proof carries:

- `proof_system_id` = `none`
- `vk_sha256` = 32 zero bytes
- `srs_sha256` = 32 zero bytes
- `srs_provenance_id` = `none`

Its canonical encoding is given in full in §3.5. Every receipt therefore has one canonical shape, whether or not it carries a proof. Any other combination involving `none` is `E_PROOF_DESCRIPTOR`.

### 7.4 What the descriptor does not do

The proof descriptor pins the proof system, the verification key and the reference string. It does not commit to the proof bytes or to the proof's public inputs. A conservation proof is bound to a receipt only if the proof and its public inputs are part of the content committed by `content_hash` (§13). Verifying a receipt (§9) does not verify a conservation proof. A VALID receipt verdict says nothing about conservation.

Verifying a conservation proof requires the proof, its public inputs, the verification key matching `vk_sha256`, and the reference string matching `srs_sha256`. The soundness of that verification inherits the trusted-setup assumption stated in §1.3. Under a quantum adversary, it has no soundness at all.

---

## 8. Signature envelope

### 8.1 Envelope fields

| # | Name | Type | Status | Signed | Rule |
|---|---|---|---|---|---|
| 1 | `alg_name` | `token(≤64)` | CURRENT | No | MUST be `ML-DSA-87` when `sig_alg` is `2.16.840.1.101.3.4.3.19`. |
| 2 | `public_key` | `bytes(2592)` | CURRENT | No | MUST satisfy SHA-256(`public_key`) = `key_id`. MUST equal `pubkey_hex` of the governing registry entry. |
| 3 | `fingerprint` | `bytes32` | CURRENT | No | MUST equal `key_id`. In text transport it is 64 lowercase hex characters. |
| 4 | `created_at` | `u64` | CURRENT | No | Unix seconds. Informational only. |

### 8.2 What is signed and what is not

The signature is computed as:

```
signature = ML-DSA-87.Sign( sk, M = signed_body, ctx = sig_ctx )
```

This is pure ML-DSA as defined in FIPS 204, with the context string as defined there. It is not HashML-DSA. Hedged (randomised) signing and signing from an externally computed message representative μ produce signatures that verify identically, and both are permitted. A signer that cannot apply the non-empty context `sig_ctx` produces signatures that fail verification under this specification.

The following are not signed:

- every envelope field;
- every inclusion-bundle field;
- the anchor;
- the cosignatures.

The envelope fields are a convenience for locating and checking the key. The verifier MUST check each envelope field against signed or registered values (§9). It MUST NOT display any envelope field as a signed statement. In particular, `created_at` is not signed and has no evidential weight. The only signed time is `signed_at`.

---

## 9. Verification algorithm

### 9.1 Inputs

- **The receipt bundle**, as canonical bytes.
- **The genesis statement** for the expected log.
- **The pinned `canon_spec_digest`** for each `format_version` the verifier supports.
- **A registry snapshot**: the ordered list of all registry entries from index 0 to R−1, where R ≥ `registry_ref.tree_size`. If R is greater than `registry_ref.tree_size`, the snapshot comes with the registry-head receipt bundle and content that anchor (R, root of the snapshot).
- **A Bitcoin block-header source** chosen by the verifier (§1.2).
- **`min_confirmations`**: an integer of at least 6. A value below 6 is a configuration error (`E_CONFIG`). It is not a verdict.

### 9.2 Rules

- Steps are executed in the order given.
- Verification stops at the first failing step. The verdict is the error assigned to that step.
- Every step is fail-closed. No step has a warning outcome. No failure is downgraded, postponed or retried with relaxed parameters.
- Two conforming verifiers given the same inputs produce the same verdict line (§12).

### 9.3 Steps

1. Decode the bundle under §3 and §4. Failure: `E_PARSE_TRUNCATED`, `E_TRAILING_BYTES`, `E_FIELD_LENGTH`, `E_FIELD_CHARSET` or `E_ENUM_UNKNOWN`.
2. If `format_version` is not supported by this verifier: `E_VERSION_UNKNOWN`. The verifier MUST NOT attempt decoding under any other version.
3. If `canon_spec_digest` does not equal the pinned value for this `format_version`: `E_SPEC_DIGEST`.
4. If SHA-256(`LOG_ID_DOMAIN` || canonical(genesis statement)) does not equal the genesis statement's expected `log_id`: `E_GENESIS_MISMATCH`.
5. If `log_id` in the signed body does not equal that value: `E_LOG_ID`.
6. If `receipt_id` < `first_receipt_id` (15): `E_PRE_GENESIS`.
7. If `hash_alg` is not `2.16.840.1.101.3.4.2.1`: `E_HASH_ALG`.
8. Check the algorithm:
   - If `sig_alg` is not `2.16.840.1.101.3.4.3.19`: `E_SIG_ALG`.
   - If `alg_name` is not `ML-DSA-87`: `E_SIG_ALG_NAME`.
9. If `sig_ctx` is not `harmos/receipt-sig/v1`: `E_SIG_CTX`.
10. Check lengths:
    - If the signature is not exactly 4,627 bytes: `E_SIG_LENGTH`.
    - If `public_key` is not exactly 2,592 bytes: `E_PUBKEY_LENGTH`.
    - Any other length is rejected. No truncation or padding is attempted.
11. Check the key binding:
    - If SHA-256(`public_key`) does not equal `key_id`: `E_KEY_ID_MISMATCH`.
    - If `fingerprint` does not equal `key_id`: `E_FINGERPRINT_MISMATCH`.
12. Verify the signature with ML-DSA-87.Verify(`public_key`, M = signed body bytes exactly as carried, ctx = `sig_ctx`). If it does not verify: `E_SIG_INVALID`.
13. Recompute `receipt_digest` from the canonical signed-body bytes and the signature (§5.2). Compute the day leaf hash (§5.3).
14. If the inclusion-bundle `receipt_id` does not equal the signed `receipt_id`: `E_RECEIPT_ID_MISMATCH`.
15. If `epoch_day` does not equal `floor(signed_at / 86400)`: `E_DAY_MISMATCH`.
16. Check the proof descriptor against §7.2 and §7.3. Failure: `E_PROOF_DESCRIPTOR`.
17. Check the registry snapshot:
    - Check the snapshot under §6.2. Failure: `E_REGISTRY_MALFORMED`.
    - Recompute the registry root over the first `registry_ref.tree_size` entries. If it does not equal `registry_ref.root`: `E_REGISTRY_ROOT_MISMATCH`.
    - Recompute the root over all R entries. If (R, that root) is not anchored under §6.5: `E_REGISTRY_UNANCHORED`. Anchoring is established by recursively applying this algorithm to the registry-head receipt bundle, or by equality with the genesis registry head.
18. Check that `key_id` was registered at or below `registry_ref.tree_size`:
    - Within the first `registry_ref.tree_size` entries there must be an entry for `key_id`. If there is none: `E_KEY_NOT_REGISTERED`.
    - If that entry's `pubkey_hex` does not equal `public_key`: `E_KEY_PUBKEY_MISMATCH`.
19. Check that the key was not revoked before this leaf. Let `p` = `checkpoint_leaf_index`. Using the governing entry for `key_id` in the full snapshot of size R:
    - If `p` < `valid_from_tree_size`: `E_KEY_NOT_YET_VALID`.
    - If `p` ≥ `revoked_at_tree_size`: `E_KEY_REVOKED`.
20. Verify the day inclusion:
    - If `day_leaf_index` ≥ `day_tree_size`: `E_INDEX_RANGE`.
    - Verify the inclusion of the day leaf hash at `day_leaf_index` in a tree of `day_tree_size` using `day_path`, with the algorithm of RFC 9162 §2.1.3.2 and the hashing of §5.3. If the computed root does not equal `day_root`, or the path length is inconsistent with the index and size: `E_INCLUSION_DAY`.
21. Verify the checkpoint inclusion:
    - Compute the checkpoint leaf hash from `epoch_day` and `day_root` (§5.4).
    - If `checkpoint_leaf_index` ≥ `log_tree_size`: `E_INDEX_RANGE`.
    - Verify the inclusion at `checkpoint_leaf_index` in a tree of `log_tree_size` using `checkpoint_path`, with the hashing of §5.4. If the computed root does not equal `checkpoint_root`, or the path is inconsistent: `E_INCLUSION_CHECKPOINT`.
22. Verify the anchor:
    - If the `anchor` length is 0: `E_ANCHOR_ABSENT`.
    - Parse `anchor` as an OpenTimestamps detached timestamp whose file-hash operation is SHA-256 and whose file digest is exactly `checkpoint_root`. If it does not parse, or the digest is not `checkpoint_root`: `E_ANCHOR_INVALID`.
    - Collect the Bitcoin block-header attestations. If there are none, even when pending calendar attestations are present: `E_ANCHOR_PENDING`.
    - For each Bitcoin attestation, execute the timestamp operations from `checkpoint_root` and compare the result with the merkle root of the block header at the attested height, as given by the verifier's header source, under the OpenTimestamps Bitcoin attestation rules. If no attestation matches: `E_ANCHOR_INVALID`.
    - Take the earliest matching block. If its confirmations, computed as tip height − block height + 1, are below `min_confirmations`: `E_ANCHOR_UNCONFIRMED`.
23. All steps have passed. Emit the VALID verdict line (§12.2).

### 9.4 Normative consequences

- **A signature without an inclusion proof into an anchored checkpoint is not a receipt.** A verifier MUST NOT report such an object as a receipt, as partially valid, or as valid pending anchoring.
- **When the anchor is absent, pending, invalid or under-confirmed, the verifier refuses.** It does not warn. The verdict is INVALID with the error from step 22. No configuration option may convert such a refusal into a warning or a pass.
- **No proof is valid unless it states the receipt ID, the leaf index and the tree size.** Steps 14, 20 and 21 enforce this at both levels. The VALID verdict line states all three.
- **Freshness of revocation.** A VALID verdict holds with respect to the registry snapshot of size R that was consulted, and the verdict line states R. A revocation appended after R is not reflected. A verifier SHOULD obtain the newest anchored registry head available to it.
- **Time.** `signed_at` is the issuer's claim. The anchor establishes only that the sealed receipt existed no later than the anchoring block. Nothing in this algorithm establishes a lower bound on time.

### 9.5 Log audit (full replica)

These checks apply to a party holding all sealed receipts and trees. They are not part of single-receipt verification. Each check runs over the full replica, and the first failure is reported.

1. Every day tree recomputes from its sorted receipt digests to its day root. Failure: `E_INCLUSION_DAY`.
2. Every receipt in day tree `d` has `floor(signed_at / 86400) = d`. Failure: `E_DAY_MISMATCH`.
3. No two receipts share a `receipt_id` (`E_RECEIPT_ID_REUSE`). No two receipts share a `salt` (`E_SALT_REUSE`). No two leaves of one day tree share a digest (`E_DUPLICATE_LEAF`).
4. Checkpoint leaves are in strictly ascending `epoch_day`. Failure: `E_CHECKPOINT_ORDER`.
5. For every pair of published checkpoint sizes m < n, the RFC 6962 consistency proof verifies under RFC 9162 §2.1.4.2 with the hashing of §5.4. Failure: `E_CONSISTENCY`.
6. For each `issuer_id`:
   - receipts ordered by `prev_receipt_hash` form a single chain from the zero sentinel (`E_CHAIN_BREAK`);
   - no two receipts name the same predecessor (`E_CHAIN_FORK`).
7. No receipt has `receipt_id` in 1..14. Failure: `E_PRE_GENESIS`.

---

## 10. Test vectors

### 10.1 Rules

- No vector in this table contains an invented value.
- Hex given below is derived solely from the encoding rules of this document.
- Every value that depends on a key, a signature, a hash computation or an anchor is VECTOR-PENDING until the named command emits it and a second implementation reproduces it.
- The vector generator `scripts/emit_vectors.py` is IN BUILD and does not exist at the date of this document. It MUST NOT use the production signing key. It MUST use a test `log_id` derived from a genesis statement whose `log_name` is `harmos-test-vectors`.
- Positive vectors that require a Bitcoin anchor cannot be produced against mainnet before the first anchor. They MUST be produced against a regtest chain, with the header source recorded alongside the vector.

### 10.2 Vectors

| ID | Description | Canonical bytes (hex) | Expected digest | Expected verdict |
|---|---|---|---|---|
| TV-01 | `none` proof descriptor (§3.5) | `000000046e6f6e65000000200000000000000000000000000000000000000000000000000000000000000000000000200000000000000000000000000000000000000000000000000000000000000000000000046e6f6e65` | VECTOR-PENDING: SHA-256 of these 88 bytes, produced by `xxd -r -p tv01.hex \| sha256sum` | Decodes; descriptor accepted by step 16 |
| TV-02 | `CHECKPOINT_DOMAIN` constant | `6861726d6f732f65706f63682f636865636b706f696e742f763100` | VECTOR-PENDING: `printf 'harmos/epoch/checkpoint/v1\0' \| sha256sum` | Constant, 27 bytes |
| TV-03 | `sig_ctx` encoding | `000000156861726d6f732f726563656970742d7369672f7631` | Not applicable | Decodes as `token`, length 21 |
| TV-04 | `receipt_id` = 15 as `u64` | `000000000000000f` | Not applicable | Accepted by step 6 |
| TV-05 | Checkpoint leaf hash for `epoch_day` = 0 and `day_root` = 32 zero bytes | VECTOR-PENDING: `scripts/emit_vectors.py --id TV-05` | VECTOR-PENDING | Confirms the §5.4 preimage layout against the implementation |
| TV-06 | Day tree of one receipt: day root equals the leaf hash | VECTOR-PENDING: `scripts/emit_vectors.py --id TV-06` | VECTOR-PENDING | VALID inclusion with an empty path |
| TV-07 | Day tree of five receipts, sorted; inclusion of index 4 | VECTOR-PENDING: `scripts/emit_vectors.py --id TV-07` | VECTOR-PENDING | VALID inclusion |
| TV-08 | Complete receipt bundle with `proof_system_id` = `none`, regtest anchor at 6 confirmations | VECTOR-PENDING: `scripts/emit_vectors.py --id TV-08` | VECTOR-PENDING | VALID |
| TV-09 | TV-08 with `proof_system_id` = `ezkl-halo2-kzg-bn254` and `srs_provenance_id` = `unattested` | VECTOR-PENDING: `scripts/emit_vectors.py --id TV-09` | VECTOR-PENDING | VALID; the verdict line reports `unattested` |
| TV-10 | TV-08 with the signature truncated to 4,626 bytes | VECTOR-PENDING: `scripts/emit_vectors.py --id TV-10` | Not applicable | INVALID `E_SIG_LENGTH` |
| TV-11 | TV-08 with one byte of the signed body flipped | VECTOR-PENDING: `scripts/emit_vectors.py --id TV-11` | Not applicable | INVALID `E_SIG_INVALID` |
| TV-12 | TV-08 with one byte appended after the cosignature list | VECTOR-PENDING: `scripts/emit_vectors.py --id TV-12` | Not applicable | INVALID `E_TRAILING_BYTES` |
| TV-13 | TV-08 with `format_version` = 2 | VECTOR-PENDING: `scripts/emit_vectors.py --id TV-13` | Not applicable | INVALID `E_VERSION_UNKNOWN` |
| TV-14 | Correctly signed body with `receipt_id` = 14 | VECTOR-PENDING: `scripts/emit_vectors.py --id TV-14` | Not applicable | INVALID `E_PRE_GENESIS` |
| TV-15 | Signature made with an empty context string | VECTOR-PENDING: `scripts/emit_vectors.py --id TV-15` | Not applicable | INVALID `E_SIG_INVALID` |
| TV-16 | TV-08 with `day_leaf_index` changed to a neighbouring index | VECTOR-PENDING: `scripts/emit_vectors.py --id TV-16` | Not applicable | INVALID `E_INCLUSION_DAY` |
| TV-17 | TV-08 with `epoch_day` and `signed_at` both shifted by one day, path unchanged | VECTOR-PENDING: `scripts/emit_vectors.py --id TV-17` | Not applicable | INVALID `E_INCLUSION_CHECKPOINT` |
| TV-18 | Day-tree audit path supplied as `checkpoint_path` | VECTOR-PENDING: `scripts/emit_vectors.py --id TV-18` | Not applicable | INVALID `E_INCLUSION_CHECKPOINT` |
| TV-19 | TV-08 with an empty `anchor` | VECTOR-PENDING: `scripts/emit_vectors.py --id TV-19` | Not applicable | INVALID `E_ANCHOR_ABSENT` |
| TV-20 | TV-08 with an anchor carrying only pending calendar attestations | VECTOR-PENDING: `scripts/emit_vectors.py --id TV-20` | Not applicable | INVALID `E_ANCHOR_PENDING` |
| TV-21 | TV-08 verified at 5 confirmations | VECTOR-PENDING: `scripts/emit_vectors.py --id TV-21` | Not applicable | INVALID `E_ANCHOR_UNCONFIRMED` |
| TV-22 | TV-08 with the key revoked at `revoked_at_tree_size` = `p` | VECTOR-PENDING: `scripts/emit_vectors.py --id TV-22` | Not applicable | INVALID `E_KEY_REVOKED` |
| TV-23 | Registry snapshot containing ACTIVE after REVOKED for one key | VECTOR-PENDING: `scripts/emit_vectors.py --id TV-23` | Not applicable | INVALID `E_REGISTRY_MALFORMED` |
| TV-24 | Proof descriptor with `proof_system_id` = `none` and a non-zero `vk_sha256` | VECTOR-PENDING: `scripts/emit_vectors.py --id TV-24` | Not applicable | INVALID `E_PROOF_DESCRIPTOR` |
| TV-25 | Consistency proof between checkpoint sizes 1 and 3 | VECTOR-PENDING: `scripts/emit_vectors.py --id TV-25` | VECTOR-PENDING | Consistency verifies |

The freeze tag MUST NOT be created while any of TV-05 to TV-25 is VECTOR-PENDING.

---

## 11. Versioning and agility

### 11.1 Format version

`format_version` fixes all of the following for the receipts that carry it:

- the field set and the field order;
- the permitted values of `hash_alg`, `sig_alg`, `sig_ctx`, `proof_system_id` and `srs_provenance_id`;
- the domain constants;
- the verification algorithm.

A verifier MUST refuse a `format_version` it does not implement (`E_VERSION_UNKNOWN`). It MUST NOT guess, fall back to an earlier version, or decode the parts it recognises.

### 11.2 Signature algorithm agility

The set of permitted `sig_alg` values is fixed per `format_version`. Format version 1 permits only `2.16.840.1.101.3.4.3.19` (ML-DSA-87). A new signature scheme requires a new `format_version` that lists its OID, its signature and key lengths, and its context rule. Receipts of different format versions MAY coexist in one day tree, because the leaf hash covers the signed body and the signed body begins with `format_version`. A key is bound to one `sig_alg` through its registry entry. A verifier MUST NOT accept a signature from a key under any algorithm other than the one registered.

A future verifier that no longer trusts ML-DSA-87 can still establish from the anchor that the sealed receipt existed no later than the anchoring block. It cannot establish authorship from the signature alone.

### 11.3 What cannot change within a log

The genesis statement, `log_id` and `CHECKPOINT_DOMAIN` are fixed for the lifetime of a log. The same holds for the day-tree, checkpoint-tree and registry-tree hashing rules, and for the receipt-digest construction of every `format_version` already used in the log. The log origin cannot be rewritten. Changing any of these requires a new log with a new genesis statement. That statement SHOULD reference the final anchored checkpoint root of the previous log. The break between the two logs is permanent and visible.

### 11.4 `canon_spec_digest`

`canon_spec_digest` for format version 1 is the SHA-256 of the exact bytes of this file at the freeze tag. The value is published with the genesis statement. This file cannot contain its own digest. After the freeze tag, any byte change to this file, including editorial changes, produces a different digest. Such a change therefore requires a new `format_version`, or a separately published errata document that leaves this file unchanged.

---

## 12. Errors

### 12.1 Error output

On failure, a verifier emits exactly one line:

```
INVALID <CODE>: <text>
```

`<CODE>` and `<text>` are as tabulated below, byte for byte. No values are interpolated into the text. A verifier MAY emit diagnostic detail on subsequent lines. Those lines are not part of the verdict and are not compared between implementations.

| Code | Step | Exact text |
|---|---|---|
| `E_CONFIG` | inputs | `verifier configuration is invalid` |
| `E_PARSE_TRUNCATED` | 1 | `input ended before the structure was complete` |
| `E_TRAILING_BYTES` | 1 | `input contains bytes after the end of the structure` |
| `E_FIELD_LENGTH` | 1 | `a field has a length this specification does not permit` |
| `E_FIELD_CHARSET` | 1 | `a text field contains a byte outside the permitted set` |
| `E_ENUM_UNKNOWN` | 1 | `an enumerated field has a value this specification does not define` |
| `E_UNKNOWN_FIELD` | §3.6 | `the input contains a field this specification does not define` |
| `E_VERSION_UNKNOWN` | 2 | `format_version is not supported by this verifier` |
| `E_SPEC_DIGEST` | 3 | `canon_spec_digest does not match the specification for this format_version` |
| `E_GENESIS_MISMATCH` | 4 | `the genesis statement does not hash to the expected log_id` |
| `E_LOG_ID` | 5 | `log_id does not identify the expected log` |
| `E_PRE_GENESIS` | 6, audit | `receipt_id precedes the log origin` |
| `E_HASH_ALG` | 7 | `hash_alg is not permitted for this format_version` |
| `E_SIG_ALG` | 8 | `sig_alg is not permitted for this format_version` |
| `E_SIG_ALG_NAME` | 8 | `envelope algorithm name does not match sig_alg` |
| `E_SIG_CTX` | 9 | `sig_ctx is not the context string for this format_version` |
| `E_SIG_LENGTH` | 10 | `signature is not 4627 bytes` |
| `E_PUBKEY_LENGTH` | 10 | `public key is not 2592 bytes` |
| `E_KEY_ID_MISMATCH` | 11 | `public key does not hash to key_id` |
| `E_FINGERPRINT_MISMATCH` | 11 | `envelope fingerprint does not equal key_id` |
| `E_SIG_INVALID` | 12 | `signature does not verify` |
| `E_RECEIPT_ID_MISMATCH` | 14 | `inclusion proof receipt_id does not equal the signed receipt_id` |
| `E_DAY_MISMATCH` | 15, audit | `epoch_day does not equal the day of signed_at` |
| `E_PROOF_DESCRIPTOR` | 16 | `proof_descriptor is malformed or names an unknown value` |
| `E_REGISTRY_MALFORMED` | 17 | `registry entries violate the registry rules` |
| `E_REGISTRY_ROOT_MISMATCH` | 17 | `registry snapshot does not reproduce registry_ref.root` |
| `E_REGISTRY_UNANCHORED` | 17 | `registry state is neither the genesis registry nor an anchored registry head` |
| `E_KEY_NOT_REGISTERED` | 18 | `key_id is not registered at or below registry_ref.tree_size` |
| `E_KEY_PUBKEY_MISMATCH` | 18 | `public key differs from the registered public key` |
| `E_KEY_NOT_YET_VALID` | 19 | `key was not valid at this checkpoint position` |
| `E_KEY_REVOKED` | 19 | `key was revoked at or before this checkpoint position` |
| `E_INDEX_RANGE` | 20, 21 | `a leaf index is not less than its tree size` |
| `E_INCLUSION_DAY` | 20, audit | `inclusion path does not reproduce day_root` |
| `E_INCLUSION_CHECKPOINT` | 21 | `inclusion path does not reproduce checkpoint_root` |
| `E_ANCHOR_ABSENT` | 22 | `no anchor is present; this is not a receipt` |
| `E_ANCHOR_INVALID` | 22 | `anchor does not commit checkpoint_root to a Bitcoin block header` |
| `E_ANCHOR_PENDING` | 22 | `anchor has no Bitcoin attestation; this is not a receipt` |
| `E_ANCHOR_UNCONFIRMED` | 22 | `anchoring block has fewer confirmations than required` |
| `E_RECEIPT_ID_REUSE` | audit | `two receipts share a receipt_id` |
| `E_SALT_REUSE` | audit | `two receipts share a salt` |
| `E_DUPLICATE_LEAF` | audit | `a day tree contains a duplicate receipt digest` |
| `E_CHECKPOINT_ORDER` | audit | `checkpoint leaves are not in strictly ascending epoch_day` |
| `E_CONSISTENCY` | audit | `consistency proof does not reproduce both checkpoint roots` |
| `E_CHAIN_BREAK` | audit | `prev_receipt_hash chain is broken` |
| `E_CHAIN_FORK` | audit | `two receipts name the same predecessor` |

### 12.2 Success output

On success, a verifier emits exactly one line. The fields appear in this order, separated by single spaces. Integers are in decimal and byte values in lowercase hex.

```
VALID receipt_id=<u64> day_leaf_index=<u64> day_tree_size=<u64> epoch_day=<u64> checkpoint_leaf_index=<u64> log_tree_size=<u64> block_height=<u64> block_hash=<hex> confirmations=<u64> registry_tree_size=<u64> proof_system_id=<token> srs_provenance_id=<token> cosignatures_unverified=<u32>
```

A verifier MUST NOT emit any other success form, any qualifier such as "pending" or "partial", or any success line when any step has failed.

---

## 13. Open items

This document does not yet fix the following. Each item is either a blocker for the freeze tag or a stated limitation of format version 1.

1. **SRS provenance.** `srs_provenance_id` has no defined source. HARMOS did not run a ceremony. The ceremony and transcript entry from which the downloaded reference string derives have not been established and published. The distribution location of the EZKL reference strings has changed at least once. Until provenance is established, the only permitted value with a KZG proof is `unattested`. Receipts issued with `unattested` remain so permanently once anchored.
2. **Reference string a verifier must obtain.** Verifying a conservation proof currently requires a 16.7 MB reference string, pinned by `srs_sha256`. This document does not define where a verifier obtains it, how it is mirrored, or whether a verifier could operate from the verification key alone. Receipt verification (§9) does not require it.
3. **Binding of proof to receipt.** The proof descriptor does not commit to proof bytes or public inputs (§7.4). Whether these are mandated as part of content, or added as a field in a later format version, is not decided.
4. **Witness cosignatures on the checkpoint.** The slot is reserved (§4.5). The witness protocol, the witness registry, the signed checkpoint statement and the acceptance policy are undefined. Format version 1 has no operator signature over the checkpoint. A checkpoint's authenticity rests on its anchor alone.
5. **Implementation conformance of byte layouts.** Several layouts defined here must be confirmed against the implementation by TV-05 to TV-08 before the freeze tag:
   - the `u64` encoding of `epoch_day` in the checkpoint leaf preimage;
   - the use of `0x01` interior nodes in the checkpoint tree;
   - the OpenTimestamps file digest being exactly `checkpoint_root`;
   - the receipt-digest preimage including the signature;
   - the assignment of receipts to days by `signed_at`.

   Where the implementation differs, the implementation is changed. This document governs.
6. **Schema reconciliation.** The Status column is derived from measured facts, not from inspection of the implementation's schema. It MUST be reconciled field by field before the freeze tag.
7. **Registry anchoring.** The registry-head receipt mechanism (§6.5) is not implemented. Until it is, the only anchored registry state is the genesis registry, and no key can be registered after genesis.
8. **Revocation granularity.** Revocation is per checkpoint position, so it applies to a whole day. A key compromised partway through a day can be revoked only for that whole day or from the next day onward.
9. **Genesis statement.** The genesis statement, the prose explanation of the fourteen excluded receipts, and `log_id` have not been produced or published.
10. **`canon_spec_digest` value.** It is computed at the freeze tag and not before.
11. **Vector generator.** `scripts/emit_vectors.py` does not exist. Second-implementation agreement on TV-05 to TV-25 is a freeze blocker.
12. **Checkpoint publication.** This document does not define where checkpoints and consistency proofs are published, or how a verifier obtains the newest anchored checkpoint and registry head.
13. **Long-term evidence.** This document does not define renewal of evidence for when SHA-256 or ML-DSA-87 can no longer be relied on. Changing `hash_alg` or any tree hashing rule requires a new log (§11.3).