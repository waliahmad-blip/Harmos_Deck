# LEDGER_ENTRIES_DRAFT.md — decisions committed to the master ledger

Status: DRAFT. These are the 25 accepted rulings plus the ZK-program
commitments and build-time/runtime scope clarification. Number the D-entries
sequentially from the next free D-number in HARMOS_MASTER_LEDGER_v1.6.md
after D151. Confirm the next free number before committing.

STATUS 2026-11-16: this draft is subordinate to HARMOS_MASTER_LEDGER_v1.6.md. The ledger is at D163. D-11 is recorded as D159 and D-12 as D160, both RESOLVED. Every other entry here keeps its PREPARED or NEEDS status as marked in WIRE_V2_RULINGS_PREPARED.md.

Format: one DECISION ENTRY per ruling, plus a single FINDING entry that
bundles the ZK-program commitments and the scope clarification.

=====================================================================
D-1 through D-25 — the wire format decisions
=====================================================================

DECISION ENTRY D<next> — SIGNATURE CONTEXT STRING (D-1)
1. Ruling: Non-empty, fixed context string used by both ML-DSA-87 and
   SLH-DSA-SHA2-256s.
2. Value: HARMOS-CHECKPOINT-v2 (ASCII, exact bytes, no terminator).
3. Rationale: Without a context, a signature over a 64-byte digest is not
   bound to HARMOS or to format v2. Any other protocol signing the same
   digest bytes produces a signature that verifies here.
4. Consequence: An empty context is permanently forbidden.
5. v2 specification reference: section 3 / section 4.

DECISION ENTRY D<next> — DETERMINISTIC VS HEDGED SIGNING (D-2)
1. Ruling: Hedged signing in production, deterministic signing for KAT and
   test vectors.
2. Both algorithms follow this rule independently.
3. Rationale: Hedging mitigates fault and side-channel classes that pure
   deterministic signing is exposed to. The construction degrades toward
   deterministic security when RNG fails. Reproducibility is preserved for
   vectors via the deterministic variant.
4. Test vectors MUST use the deterministic variant with fixed inputs.
5. The production vs KAT choice is stated and recorded, not left to the
   library default.

DECISION ENTRY D<next> — PER-TREE LEAF DOMAIN SEPARATION (D-3)
1. Ruling: Distinct per-tree tags on every leaf, not plain RFC 6962.
2. Tags, pinned forever:
     day tree     TREE_TAG = HARMOS/DAY/v2
     checkpoint   TREE_TAG = HARMOS/CKPT/v2
     registry     TREE_TAG = HARMOS/REG/v2
   ASCII, exact bytes, no terminator.
3. Rationale: Without per-tree tags, a leaf whose bytes coincide across
   trees is substitutable. A day leaf could be presented as a registry leaf.
4. Consequence: v2 uses RFC 6962 STRUCTURE with HARMOS leaf domain tags,
   not plain RFC 6962 wire compatibility. This is consistent with D149
   (not CT-network interoperability).
5. Cross-tree substitution is structurally impossible.

DECISION ENTRY D<next> — DAY BOUNDARY AND CLOSE AUTHORITY (D-4)
1. Ruling: Day boundary is 00:00:00 UTC. epoch_day is whole days since
   1970-01-01 UTC.
2. The checkpoint signer asserts close. The close timestamp is inside the
   signed checkpoint body.
3. Rationale: An unsigned close time is attacker-influenced. UTC removes
   daylight-saving ambiguity from a permanent commitment.

DECISION ENTRY D<next> — EMPTY-DAY POLICY (D-5)
1. Ruling: Every day publishes a root. Empty days publish the empty-tree
   root = SHA-512 of empty string, derived per RFC 6962 MTH({}).
2. The empty root is derived, never hardcoded.
3. Rationale: epoch_day stays contiguous, absence is provable, and
   consistency proofs stay simple. Cost is one checkpoint per idle day.

DECISION ENTRY D<next> — DUPLICATE RECEIPT DIGEST POLICY (D-6)
1. Ruling: Reject duplicate receipt digests at admission, log the error.
2. Rationale: A sorted-set commitment with duplicates is ambiguous about
   leaf count. Rejecting keeps the T5 order-invariance invariant clean and
   surfaces upstream bugs.

DECISION ENTRY D<next> — SIZE AND DEPTH LIMITS (D-7)
1. Ruling:
     max object size       1 MiB
     max tree size         2^32 leaves
     max proof depth       40
     max proof bytes       64 KiB
     signatures per checkpoint   exactly 2
2. Rationale: DoS bounds, not expected sizes. Depth 40 is consistent with
   2^32 leaves. 64 KiB is generous headroom.
3. Verifiers reject anything above these bounds.

DECISION ENTRY D<next> — KEY LIFECYCLE (D-8) — NEEDS (adopted option confirmed by D161 item 2; D161 item 3 open)
1. Ruling: Two distinct registry states, never one.
     ROTATED     — past checkpoints signed by that key remain VALID.
     COMPROMISED — past checkpoints signed by that key are FLAGGED as
                   suspect, never silently invalidated.
2. Revocation takes effect from the registry size stated in the entry.
   Validity windows are explicit in the entry.
3. Rationale: Retroactive invalidation destroys history and makes
   permanence meaningless. A compromised key must not leave past
   checkpoints looking clean.

DECISION ENTRY D<next> — UNKNOWN VERSION / ALGORITHM HANDLING (D-9)
1. Ruling: Fail closed. Reject unknown format_version, unknown hash_alg,
   unknown signature algorithm.
2. No negotiation, no fallback, no partial accept, no skip. Log the
   rejection.

DECISION ENTRY D<next> — VERDICT TAXONOMY (D-10)
1. Ruling: Four verdicts, exactly.
     VALID       — full chain verified through an anchored checkpoint.
     INVALID     — any verification step failed.
     UNANCHORED  — signature verifies but no anchored inclusion. Not a
                   receipt.
     UNKNOWN     — required evidence unavailable.
2. Never render any verdict as "accurate" per C11. Never report UNANCHORED
   as partially valid or valid pending anchoring.

DECISION ENTRY D159 — V1 OBJECT HANDLING (D-11) — RESOLVED 2026-11-16; superseded by ledger D159
1. Ruling: v2 verifiers REJECT format_version = 1 outright.
2. Rationale: Zero v1 objects exist. Accepting v1 adds attack surface for
   zero benefit.

DECISION ENTRY D160 — GENESIS FORMAT CONFIRMATION (D-12) — RESOLVED 2026-11-16; superseded by ledger D160
1. Ruling: Genesis uses format_version 2.
2. Receipts 1 through 14 are pre-genesis and permanently excluded.
   Receipt 15 is the first admitted leaf.
3. No migration path exists or is needed. [SUPERSEDED by D159 item 10: the migration requirement stands.]
4. Consequence: A different genesis statement defines a different log. This
   is a one-way door.
5. The genesis STATEMENT wording is not yet frozen; it freezes at the
   signed tag immediately before the first anchor.

DECISION ENTRY D<next> — SIGNATURE ALGORITHM IDENTIFIERS (D-13)
1. Ruling: Canonical tokens are the FIPS names, exactly.
     ML-DSA-87
     SLH-DSA-SHA2-256s
2. OID values are NOT invented here. They are recorded once verified
   against the NIST arc and the chosen provider, with the verified OID and
   its source.
3. Provider pins: exact version plus artifact digest, recorded before use.

DECISION ENTRY D<next> — ANCHOR SETTLEMENT AND REORG POLICY (D-14)
1. Ruling:
     PENDING   — fewer than 6 confirmations.
     SETTLED   — 6 or more confirmations.
     REORGED   — root no longer in the canonical chain; re-anchor required.
2. Calendar availability is a SEPARATE field. Calendar loss degrades proof
   retrieval; it does not change anchor status and does not invalidate the
   on-chain root.
3. Bitcoin consensus remains out of scope.

DECISION ENTRY D<next> — CROSS-LANGUAGE ENCODER AGREEMENT (D-15)
1. Ruling: Mandatory, CI-enforced. The Python backend and TypeScript
   frontend emit byte-identical canonical output for every vector.
2. A divergence fails the build.
3. Rationale: Two encoders that disagree produce receipts the other side
   cannot verify. This is proven, never assumed.

DECISION ENTRY D<next> — TEST VECTOR PUBLICATION FORMAT (D-16)
1. Ruling: JSON, one file per case, hex-encoded inputs and outputs, stored
   under a fixed repo path, referenced by the freeze tag.
2. Every digest is re-derived by a second independent tool before freeze
   (E2).
3. Vectors must be re-runnable by a third party without HARMOS internals.

DECISION ENTRY D<next> — TEXT ENCODING AND NORMALIZATION (D-17)
1. Ruling: UTF-8, no BOM. Unicode NFC normalization.
2. Reject invalid UTF-8, lone surrogates, and overlong encodings. No
   silent replacement.
3. Applies to every string field including context strings and domain tags.
4. Rationale: Two encoders normalizing differently produce different digests
   for the same logical text.

DECISION ENTRY D<next> — SIGNATURE ENVELOPE (D-18)
1. Ruling: Signatures are DETACHED from the canonical body. The body is
   serialized and digested without any signature field present.
2. The transmitted object carries body then signatures in fixed order:
   ml_dsa_sig first, slh_dsa_sig second.
3. Rationale: Embedding signatures inside the digested thing is circular.
   Detached with a fixed order removes the ambiguity.

DECISION ENTRY D<next> — REGISTRY ROOT AUTHENTICATION (D-19)
1. Ruling: registry_root AND registry_size are fields INSIDE the signed
   checkpoint body.
2. Both signatures therefore cover them. A substituted registry root breaks
   both signatures.
3. Rationale: Without this, an attacker supplies their own registry root
   containing their own keys, valid inclusion proofs, and signatures made
   with their own private keys. Everything verifies. The dual-signature
   requirement provides no protection at all. This is the authentication
   bypass fix.

DECISION ENTRY D<next> — CHECKPOINT CHAIN LINKAGE (D-20)
1. Ruling: prev_checkpoint_root is a field in the signed body.
2. Genesis checkpoint uses 64 zero bytes for prev_checkpoint_root.
3. Rationale: A hash chain across checkpoints gives explicit rollback and
   fork detection at the object level, independent of tree proof
   verification. Cost: 64 bytes per checkpoint.

DECISION ENTRY D<next> — CHECKPOINT BODY FIELD SET (D-21, PARTIAL)
1. Ruling: The signed checkpoint body contains at minimum:
     format_version, hash_alg, log_id, epoch_day, day_root, day_tree_size,
     checkpoint_root, checkpoint_tree_size, prev_checkpoint_root,
     registry_root, registry_size, close_timestamp_utc, ml_dsa_key_id,
     slh_dsa_key_id, ml_dsa_alg, slh_dsa_alg.
2. Field order and byte encoding are READ items, not decided here.
3. This ruling fixes WHAT is present, not HOW it is serialized.

DECISION ENTRY D<next> — CLOCK SKEW AND FUTURE TIMESTAMPS (D-22)
1. Ruling: Reject a close timestamp more than 2 HOURS in the future
   relative to verifier local time.
2. Within 2 hours, accept but record the skew.
3. Never allow a timestamp beyond the anchored block time to be treated as
   proven creation time.
4. Rationale: An unbounded future timestamp lets a signer pre-date
   commitments. Two hours is generous for NTP-level skew on a daily cadence.

DECISION ENTRY D<next> — KEY CUSTODY DESIGN (D-23)
1. Ruling: Server (pop-os) holds ML-DSA-87; laptop (HARMOS) holds
   SLH-DSA-SHA2-256s. Laptop online 24/7 per founder ruling.
2. The two private keys are never on the same host. Only the 64-byte
   checkpoint_digest crosses the tunnel.
3. Laptop unreachable -> checkpoint enters PENDING-COSIGN state.
   PENDING-COSIGN is never anchored and never shown as valid.
4. Missed days are recorded as visible gaps, not silently skipped.
5. No fallback to ML-DSA-only. Ever.
6. Future upgrade path: dedicated always-on box or HSM supporting FIPS
   205. YubiKey cannot hold SLH-DSA/ML-DSA; it may only be used to unlock
   the key store via challenge-response. That is access hardening, not
   signing custody.

DECISION ENTRY D<next> — VERIFIER TRUST ANCHOR (D-24)
1. Ruling: A verifier MUST verify the Bitcoin anchor before reporting
   VALID. Tree consistency alone is insufficient.
2. anchor verified + full chain -> VALID
   chain verifies, no anchor check -> UNANCHORED (maximum verdict)
3. Consequence: Offline verification caps at UNANCHORED. This is stated
   plainly.
4. Rationale: The Bitcoin anchor is the only external trust anchor in the
   system.

DECISION ENTRY D<next> — SIGNER EQUIVOCATION POLICY (D-25)
1. Ruling: Two distinct checkpoint roots for the same epoch_day, both
   validly signed by the same keys, are treated as a compromise indicator.
2. Verdict INVALID for both checkpoints.
3. Both signing keys flagged.
4. Event recorded with both roots and both signatures.
5. Never silently pick one.

=====================================================================
FINDING ENTRY — ZK build program and scope clarification
=====================================================================

FINDING F<next> — ZK BUILD PROGRAM AND BUILD-TIME SCOPE

1. ZK BUILD COMMITMENT
   The conservation/balance proof will be rebuilt as a genuine
   zero-knowledge proof. F22 (public-input, not zero-knowledge) remains the
   accurate description of the CURRENT artifact until the ZK gates close.
   On gate closure the claim flips to zero-knowledge, verified. This is a
   build commitment, not a claim change.

2. zkML INFERENCE PROOF
   ORACLE risk inference will be proven in zero knowledge: private
   features, public verdict, public model commitment. Distinct from the
   balance proof.

3. SRS PROVENANCE MUST BE ATTESTED
   srs_provenance_id "unattested" blocks any soundness claim on the KZG
   proof. A verified ceremony or verified perpetual powers-of-tau with
   published provenance is required before the proof is presented as sound.

4. FIELD OVERFLOW IN BALANCE CIRCUITS
   Summing balances in the BN254 scalar field can wrap. Without per-balance
   bit-width range constraints and a bound on input count, a prover can
   fabricate a balancing set.

5. SCALE
   Current circuit is scale 2^8, two-input. Not representative of systemic
   solvency. Scale and input count must rise before the central-bank claim
   is demonstrated.

6. PRIMITIVE BUILD STATUS UNMEASURED
   PUF binding, DBA risk, Verdict Court, and Escrow are claimed as held
   primitives. Build status for each is recorded as:
   BUILT / PARTIAL / DESIGNED / PLANNED.

7. PQ-ZK TRACK
   D150 KUN-PQ/FRI with SHA-512 is the post-quantum zero-knowledge track.
   Near-term ZK is halo2/KZG, classical-secure only. Both tracks are
   recorded; neither is described as post-quantum until its own gates close.

8. BUILD-TIME VS RUNTIME DEPENDENCIES
   The vendor independence claim governs runtime only. OpenRouter is used for BUILD ONLY. Build-time tooling
   (OpenRouter for development, EZKL for circuit compilation, cloud credits
   for training, Claude for code generation) is not a runtime dependency
   and does not reduce the independence claim. Runtime dependencies are
   recorded separately.

=====================================================================
CRITICAL PATH SUMMARY
=====================================================================

The following items, if wrong, are unfixable after the first anchor:
  D-1   context string
  D-2   deterministic vs hedged
  D-3   per-tree domain tags
  D-15  cross-language encoder
  D-19  registry root authentication
  D-24  verifier trust anchor

These six are now decided. The remaining open items are the 18 Section 9
READ items, which require reading v1 from disk.

=====================================================================
STILL BLOCKED — READ items
=====================================================================

Section 9 items 1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 12, 14, 18, 19, 20, 21,
26, 31. Canonical serialization, field order, integer encoding, object
schemas, log_id, CHECKPOINT_DOMAIN, epoch_day width, proof encodings,
anchor payload, OTS container, signature envelope, F38 reconciliation.

Do not guess these. Read them from v1 on disk.
