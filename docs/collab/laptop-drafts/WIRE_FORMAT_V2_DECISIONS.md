# WIRE_FORMAT_V2_DECISIONS.md — founder rulings required before freeze

Status: OPEN. Recommendations are advisor proposals, NOT decisions.
Each item needs a founder ruling. Record the ruling and its ledger D-number.
These are the DECIDE items from Section 9. They need no server access.
READ items remain blocked until v1 is read from disk.

RULING FORMAT: after each item write RULING: <choice> and D-Number: <assigned on commit>.

=====================================================================
D-1. SIGNATURE CONTEXT STRING  (Section 9 item 23 — CRITICAL PATH)
=====================================================================
Question: do ML-DSA-87 and SLH-DSA sign with an empty context, or a fixed
HARMOS context string?

Options:
  A. Empty / absent context (library default in most bindings)
  B. Fixed, version-pinned context, identical for both algorithms

RECOMMENDATION: B. Context = HARMOS-CHECKPOINT-v2 (ASCII, exact bytes, no
terminator, no newline). Same string for both algorithms.

Why: without a context, a signature over a 64-byte digest is not bound to
HARMOS or to format v2. Any other protocol signing the same digest bytes
produces a signature that verifies here. A context is domain separation at
the signature layer, and it is nearly free.

Risk if wrong: two conforming implementations that cannot verify each other,
or cross-protocol signature replay. Discovered after the first anchor, it is
unfixable without a new log.

Note: must be confirmed against v1 code. If v1 used an empty context this is
a change, which is safe because no v1 objects exist.

RULING: adopted by reference (D153; LED-DRAFT:15-23). Status: PREPARED (WIRE_V2_RULINGS_PREPARED.md section 1).
D-Number: not assigned (freeze criterion 5)

=====================================================================
D-2. DETERMINISTIC VS HEDGED SIGNING  (item 24 — CRITICAL PATH)
=====================================================================
Question: pure deterministic, or hedged with fresh randomness, per algorithm?

Options:
  A. Deterministic for both
  B. Hedged for both
  C. Mixed

RECOMMENDATION: B for production signing, with a stated exception: KAT and
test vectors use the deterministic variant with fixed inputs, as the FIPS
test vectors do.

Why: hedging mitigates fault and side-channel classes that pure deterministic
signing is exposed to. The construction is designed so a failed RNG degrades
toward deterministic security rather than below it. Reproducibility is still
achievable for vectors via the deterministic variant.

Risk if wrong: left to library default, two deployments differ silently, and
test vectors stop reproducing. Also a fault-attack surface on unattended
daily signing.

Must state explicitly: production = hedged, vectors = deterministic.

RULING: adopted by reference (D153; LED-DRAFT:25-35). Status: PREPARED (WIRE_V2_RULINGS_PREPARED.md section 1).
D-Number: not assigned (freeze criterion 5)

=====================================================================
D-3. PER-TREE LEAF DOMAIN SEPARATION  (item 13 — CRITICAL PATH)
=====================================================================
Question: do the day, checkpoint and registry trees share RFC 6962 leaf
prefixing, or carry distinct per-tree tags?

Options:
  A. Plain RFC 6962: leaf = HASH(0x00 || entry) for all three trees
  B. Per-tree tag: leaf = HASH(0x00 || TREE_TAG || entry)

RECOMMENDATION: B. Three fixed tags, pinned forever:
  day tree       TREE_TAG = HARMOS/DAY/v2
  checkpoint     TREE_TAG = HARMOS/CKPT/v2
  registry       TREE_TAG = HARMOS/REG/v2
(ASCII, exact bytes, no terminator.)

Why: with shared prefixing, a leaf whose bytes coincide across trees is
substitutable. A day leaf could be presented as a registry leaf. Explicit tags
make cross-tree substitution structurally impossible rather than improbable.

Consequence: this is RFC 6962 STRUCTURE with HARMOS leaf domain tags, not
plain RFC 6962 wire compatibility. D149 already states not CT-network
interoperability, so this is consistent — but the spec must say so plainly.

Risk if wrong: cross-tree forgery class, permanent once anchored.

RULING: adopted by reference (D153; LED-DRAFT:37-49). Status: PREPARED (WIRE_V2_RULINGS_PREPARED.md section 1).
D-Number: not assigned (freeze criterion 5)

=====================================================================
D-4. DAY BOUNDARY AND CLOSE AUTHORITY  (item 15)
=====================================================================
Question: which timezone defines a day, who asserts close, and is the close
timestamp signed?

RECOMMENDATION:
  - UTC. Day boundary at 00:00:00 UTC. No local timezone, no DST.
  - epoch_day = whole days since 1970-01-01 UTC.
  - The checkpoint signer asserts close.
  - The close timestamp is INSIDE the signed checkpoint body.

Why: an unsigned close time is attacker-influenced. UTC removes DST ambiguity
from a permanent commitment.

Risk if wrong: disputed day membership, or a manipulable close window.

RULING: adopted by reference (D153; LED-DRAFT:51-57). Status: PREPARED (WIRE_V2_RULINGS_PREPARED.md section 1).
D-Number: not assigned (freeze criterion 5)

=====================================================================
D-5. EMPTY-DAY POLICY  (item 16)
=====================================================================
Question: does a day with zero receipts publish a root?

Options:
  A. Skip empty days; checkpoint tree has gaps in epoch_day
  B. Publish the empty-tree root for every day

RECOMMENDATION: B. Empty day root = SHA-512 of the empty string, per RFC 6962
MTH({}). Derive it; never hardcode the literal.

Why: epoch_day stays strictly contiguous, absence becomes provable, and
consistency proofs stay simple. Cost is one checkpoint per idle day, which is
negligible.

Risk if wrong: gaps make absence unprovable and complicate every consistency
check.

RULING: adopted by reference (D153; LED-DRAFT:59-64). Status: PREPARED (WIRE_V2_RULINGS_PREPARED.md section 1).
D-Number: not assigned (freeze criterion 5)

=====================================================================
D-6. DUPLICATE RECEIPT DIGEST POLICY  (item 17)
=====================================================================
Question: reject duplicates at admission, or dedupe silently?

RECOMMENDATION: Reject at admission, with a logged error.

Why: a sorted-set commitment with duplicates is ambiguous about leaf count.
Rejecting keeps it a true set and keeps the T5 order-invariance invariant
clean. A duplicate digest also signals an upstream bug worth surfacing, not
hiding.

RULING: adopted by reference (D153; LED-DRAFT:66-70). Status: PREPARED (WIRE_V2_RULINGS_PREPARED.md section 1).
D-Number: not assigned (freeze criterion 5)

=====================================================================
D-7. SIZE AND DEPTH LIMITS  (item 5)
=====================================================================
Question: what bounds does a verifier enforce?

RECOMMENDATION (proposed numbers, founder to confirm):
  max object size        1 MiB
  max tree size          2^32 leaves
  max proof depth        64   [SUPERSEDED for this item: adopted value is 40, LED-DRAFT:72-81, D153]
  max proof bytes        64 KiB
  max signatures per checkpoint  exactly 2

Why: these are DoS bounds, not expected sizes. Depth 64 at 64 B per sibling is
4 KiB, so 64 KiB is generous headroom. 2^32 leaves is far beyond any realistic
day.

Risk if wrong: unbounded proofs are a verifier exhaustion vector.

RULING: adopted by reference (D153; LED-DRAFT:72-81). Status: PREPARED (WIRE_V2_RULINGS_PREPARED.md section 1).
D-Number: not assigned (freeze criterion 5)

=====================================================================
D-8. KEY LIFECYCLE  (item 27)
=====================================================================
Question: rotation, revocation, and whether revocation is retroactive.

RECOMMENDATION: two distinct registry states, never one.
  ROTATED     — new key registered. No effect on past checkpoints.
  COMPROMISED — past checkpoints signed by that key are FLAGGED as suspect,
                not silently invalidated.

Revocation takes effect from the registry size stated in the entry onward.
Validity windows are explicit in the registry entry.

Why: retroactive invalidation destroys history and makes permanence
meaningless. But a compromised key must not leave past checkpoints looking
clean. Flagging preserves the record and tells the truth about trust.

Risk if wrong: either history is destroyed, or compromise is concealed.

RULING: adopted by reference (D153; LED-DRAFT:83-92). Status: NEEDS (WIRE_V2_RULINGS_PREPARED.md section 1). D161 item 2 confirms the adopted option (ROTATED leaves past checkpoints VALID; COMPROMISED flags them). Open per D161 item 3: numeric status values, unit of valid_from and revoked_at, FLAGGED reporting.
D-Number: not assigned (freeze criterion 5)

=====================================================================
D-9. UNKNOWN VERSION / ALGORITHM HANDLING  (item 28)
=====================================================================
RECOMMENDATION: fail closed. Reject unknown format_version, unknown hash_alg,
unknown signature algorithm. No negotiation, no fallback, no partial accept,
no skip. Log the rejection.

RULING: adopted by reference (D153; LED-DRAFT:94-98). Status: PREPARED (WIRE_V2_RULINGS_PREPARED.md section 1).
D-Number: not assigned (freeze criterion 5)

=====================================================================
D-10. VERDICT TAXONOMY  (item 29)
=====================================================================
RECOMMENDATION: four verdicts, exactly.
  VALID       — full chain verified through an anchored checkpoint
  INVALID     — any verification step failed
  UNANCHORED  — signature verifies but no anchored inclusion. NOT a receipt.
  UNKNOWN     — required evidence unavailable

Never render any verdict as "accurate" (C11). Never report UNANCHORED as
partially valid or valid pending anchoring.

RULING: adopted by reference (D153; LED-DRAFT:100-108). Status: PREPARED (WIRE_V2_RULINGS_PREPARED.md section 1).
D-Number: not assigned (freeze criterion 5)

=====================================================================
D-11. V1 OBJECT HANDLING  (item 30)
=====================================================================
RECOMMENDATION: v2 verifiers REJECT format_version = 1 outright.

Why: zero v1 objects exist. Accepting v1 adds attack surface for zero benefit.
If a v1 object ever appears it is anomalous — reject and log.

RULING (founder, D159, 2026-11-16): RESOLVED. Zero WIRE_FORMAT v1 objects exist; v2 verifiers reject format_version = 1; no v1 verification path is built; the 14 pre_genesis_non_canon stubs are excluded from the log; the 2 canon legacy receipts are preserved as 'legacy_json_signed' and are to be re-issued as v2 (D159 item 9; not performed as of 2026-11-16, rows unchanged per F54). D140 section 7 'Version 1 must keep verifying' is WITHDRAWN (D159 item 10).
D-Number: D159

=====================================================================
D-12. GENESIS FORMAT CONFIRMATION  (item 32)
=====================================================================
RECOMMENDATION: confirm genesis is v2.

Why: ask_receipts holds zero rows and nothing is anchored. No migration path
is needed. This removes an entire dual-format surface from the product.
[SUPERSEDED IN PART by D159 item 10: "No migration path is needed" does not stand; the migration requirement stands.]

Consequence: a different genesis statement defines a different log. This is
a one-way door. Confirm explicitly.

RULING (founder, D160, 2026-11-16): RESOLVED. Genesis uses format_version 2. The existing genesis key is retained, not regenerated. receipts_at_genesis = 14 is correct and unchanged. The genesis statement, log_id and exclusion prose are published at the freeze tag, derived with SHA-512 per D140; LOG_ID_DOMAIN text is still open. The one-way door stays OPEN until the first anchor (D160 items 4-8).
D-Number: D160

=====================================================================
D-13. SIGNATURE ALGORITHM IDENTIFIERS  (item 25)
=====================================================================
RECOMMENDATION: canonical tokens are the FIPS names, exactly:
  ML-DSA-87
  SLH-DSA-SHA2-256s

OID values: DO NOT INVENT. Mark as verify-later against the NIST arc and the
chosen provider. Record the verified OID once confirmed, with its source.

Provider pins: exact version plus artifact digest, recorded before use.

RULING: adopted by reference (D153; LED-DRAFT:125-132). Status: NEEDS (WIRE_V2_RULINGS_PREPARED.md section 1).
D-Number: not assigned (freeze criterion 5)

=====================================================================
D-14. ANCHOR SETTLEMENT AND REORG POLICY  (item 22)
=====================================================================
RECOMMENDATION:
  PENDING   — fewer than 6 confirmations
  SETTLED   — 6 or more confirmations
  REORGED   — root no longer in the canonical chain; re-anchor required

Calendar availability is a SEPARATE field. A lost calendar degrades proof
retrieval; it does not change anchor status and does not invalidate the
on-chain root.

Why: conflating calendar loss with anchor loss produces false invalidation.
Six confirmations is a stated threshold, not a claim about Bitcoin security.

Bitcoin consensus remains out of scope.

RULING: adopted by reference (D153; LED-DRAFT:134-142). Status: PREPARED (WIRE_V2_RULINGS_PREPARED.md section 1).
D-Number: not assigned (freeze criterion 5)

=====================================================================
D-15. CROSS-LANGUAGE ENCODER AGREEMENT  (item 33 — CRITICAL PATH)
=====================================================================
RECOMMENDATION: mandatory, CI-enforced. A shared vector set; the Python
backend and TypeScript frontend must emit byte-identical canonical output for
every vector. A divergence fails the build.

Why: two encoders that disagree produce receipts the other side cannot verify.
This must be proven, never assumed.

RULING: adopted by reference (D153; LED-DRAFT:144-149). Status: PREPARED (WIRE_V2_RULINGS_PREPARED.md section 1).
D-Number: not assigned (freeze criterion 5)

=====================================================================
D-16. TEST VECTOR PUBLICATION FORMAT  (item 34)
=====================================================================
RECOMMENDATION: JSON, one file per case, hex-encoded inputs and outputs,
stored under a fixed repo path, referenced by the freeze tag. Every digest
re-derived by two independent tools before freeze (E2). Vectors must be
re-runnable by a third party without HARMOS internals.

RULING: adopted by reference (D153; LED-DRAFT:151-156). Status: NEEDS (WIRE_V2_RULINGS_PREPARED.md section 1).
D-Number: not assigned (freeze criterion 5)

=====================================================================
CRITICAL PATH SUMMARY
=====================================================================
D-1  context string
D-2  deterministic vs hedged
D-3  per-tree domain tags
D-15 cross-language encoder

These four, if wrong, produce implementations that disagree on bytes or accept
forgeries. None can be corrected after the first anchor. Rule on them first.

=====================================================================
STILL BLOCKED — READ items, need server access
=====================================================================
Section 9 items 1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 12, 14, 18, 19, 20, 21, 26, 31.
Canonical serialization, field order, integer encoding, object schemas,
log_id, CHECKPOINT_DOMAIN, epoch_day width, proof encodings, anchor payload,
OTS container, signature envelope, F38 reconciliation.

Do not guess these. Read them from v1 on disk.
