# WIRE_FORMAT_V2_TEST_VECTORS.md — the freeze gate

Status: SPECIFICATION of required coverage. Values are not yet generated.
Marks: [L] spec writable now   [S] values need v1 READ closure   [P] partial

Vectors prove the FORMAT, not the implementation. Freeze is blocked until every
group below passes in both languages.

## Publication format (per D-16)

- JSON, one file per case, hex-encoded inputs and outputs.
- Fixed repo path, referenced by the freeze tag.
- Every digest re-derived by two independent tools before freeze (E2).
- Re-runnable by a third party without HARMOS internals.
- Each case states: inputs, expected output, and the rule it proves.

## Fixed constants to assert

These are FIPS parameter-set facts. Verify against the chosen provider at
implementation time; do not hardcode unverified values.

| Constant | Expected |
|---|---|
| SHA-512 output | 64 bytes |
| ML-DSA-87 public key | 2592 bytes |
| ML-DSA-87 signature | 4627 bytes |
| SLH-DSA-SHA2-256s public key | 64 bytes |
| SLH-DSA-SHA2-256s signature | 29792 bytes |
| Empty tree root | SHA-512 of empty string. DERIVE, never hardcode. |

Key IDs are SHA-512 of the raw public key bytes, 64 bytes, for both algorithms.

## G1. Hash primitives  [L]

- SHA-512 of empty input
- SHA-512 of single byte 0x00
- SHA-512 of a 64-byte input
- Leaf hash under each of the three tree tags (D-3)
- Node hash
- Empty tree root
- Cross-tree substitution: same entry bytes under two different tree tags
  produce different leaf hashes (proves D-3)

## G2. Canonical encoding  [S] — needs READ items 1, 2, 3, 4

- Minimal object
- Maximal object, every optional field present
- Field-order invariance: same logical object, different construction order,
  identical bytes
- Integer boundaries: 0, 1, max for each pinned width
- Text: ASCII, multi-byte UTF-8, NFC and NFD inputs normalize identically (D-17)
- Reject: invalid UTF-8, lone surrogate, BOM present (D-17)
- Reject: unknown field (D-9)

## G3. Day tree  [P]

- Single leaf
- Two leaves
- Odd leaf count, promoted-node handling per RFC 6962
- Same receipt set in two insertion orders produces identical root (T5)
- Duplicate receipt digest rejected at admission (D-6)
- Empty day publishes the empty-tree root (D-5)
- Inclusion proofs at sizes 1, 2, 7, 1000
- Proof carries its tree size; a proof from size N presented at size M rejected
- Consistency proof for a day tree rejected — day trees are sorted-set
  commitments, consistency does not apply (D149)

## G4. Checkpoint tree  [P]

- Append-only growth across at least three sizes
- Inclusion at each size
- Consistency for every m < n pair
- epoch_day strictly ascending: duplicate rejected, descending rejected
- prev_checkpoint_root chain intact accepts; broken link rejects (D-20)
- Genesis checkpoint uses 64 zero bytes for prev_checkpoint_root (D-20)

## G5. Registry  [P]

- Registration entry for each algorithm
- Inclusion for both key IDs at the referenced registry size
- Substituted registry_root: both signatures fail (proves D-19)
- Substituted registry_size: both signatures fail (proves D-19)
- ROTATED key: checkpoint signed before rotation stays VALID (D-8)
- COMPROMISED key: past checkpoint FLAGGED, not invalidated (D-8)
- Key used outside its validity window rejected (D-8)

## G6. Dual signature  [L]

- Both valid -> VALID
- ml_dsa_sig invalid -> INVALID
- slh_dsa_sig invalid -> INVALID
- ml_dsa_sig absent -> INVALID
- slh_dsa_sig absent -> INVALID
- Both over the SAME checkpoint_digest -> VALID
- Each over a DIFFERENT digest -> INVALID
- Wrong context string -> INVALID (D-1)
- Empty context when a context is required -> INVALID (D-1)
- ml_dsa_key_id not matching the verifying key -> INVALID
- slh_dsa_key_id not matching the verifying key -> INVALID
- Signature length off by one, both directions, both algorithms -> INVALID
- Public key length wrong for the parameter set -> INVALID
- Deterministic variant used for these vectors; production is hedged (D-2)

## G7. Anchor  [P]

- Valid OTS proof resolves to a block height
- Fewer than 6 confirmations -> PENDING (D-14)
- 6 or more confirmations -> SETTLED (D-14)
- Root absent from canonical chain -> REORGED, re-anchor required (D-14)
- Calendar unavailable: anchor status UNCHANGED, retrieval-degraded flag set
  (D-14). Must not produce INVALID.
- close_timestamp_utc later than block time: not treated as proven creation
  time (D-22)

## G8. Verdict and failure modes  [L]

- Signature verifies, no anchored inclusion -> UNANCHORED, not a receipt
- Full chain verified but anchor NOT checked -> UNANCHORED, never VALID (D-24)
- Unknown format_version -> reject (D-9)
- Unknown hash_alg -> reject (D-9)
- Unknown signature algorithm -> reject (D-9)
- format_version = 1 -> reject (D-11)
- 32-byte digest in any v2 field -> reject
- Object over max size -> reject (D-7)
- Proof over max bytes -> reject (D-7)
- Proof depth over 40 -> reject (D-7; adopted max proof depth 40, LED-DRAFT:72-81)
- Tree size over max -> reject (D-7)
- close_timestamp more than 2 hours in the future -> reject (D-22; adopted value, LED-DRAFT:201-208)
- Two validly signed checkpoints for one epoch_day -> INVALID for both, keys
  flagged, event recorded (D-25)
- No verdict ever renders as "accurate" (C11)

## G9. Cross-language agreement  [L] — CI enforced

- Every vector in G1 through G8 emitted by the Python backend AND the
  TypeScript frontend, byte-identical (D-15)
- Any divergence fails the build
- Report includes both byte strings on failure, not just a pass/fail flag

## Acceptance criteria for freeze

1. Every group G1 through G9 passes.
2. Both languages agree on every vector.
3. Every digest re-derived by a second independent tool (E2).
4. A third party can re-run the suite without HARMOS internals.
5. All 25 rulings recorded with ledger D-numbers.
6. All Section 9 READ items closed with file and line evidence.

## Blocked until READ closure

G2 entirely, and the byte-level portions of G3, G4, G5, G7. The coverage
requirements above are fixed now; the values cannot be generated until the
canonical encoding, field order, integer widths, proof encodings, and anchor
payload are read from v1 on disk.

Do not invent values to fill these groups.
