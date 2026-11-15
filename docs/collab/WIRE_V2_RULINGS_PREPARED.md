# WIRE_V2_RULINGS_PREPARED.md — wire-format v2 rulings prepared for the founder

Prepared 2026-11-15. Status: PREPARED EVIDENCE. This file is not a ruling, not a ledger entry and not normative.
UPDATE 2026-11-16: D-11 RESOLVED (D159) and D-12 RESOLVED (D160) by founder ruling. Where sections 1, 3, 4 or 5 say NEEDS for items 30 or 32, or for D-11 or D-12, the update supersedes them. Counts now: D-rulings PREPARED 19, NEEDS 4 (D-8, D-13, D-16, D-21), RESOLVED 2 (D-11, D-12). Section 9: NEEDS 12. D-8: the adopted option is confirmed by D161 item 2; its remaining NEEDS are unchanged. Canon signatures measured in F54 (Appendix J). SHA-512 governs every HARMOS digest (D140, D162); the report's SHA-256 references describe the current code, which is a CONFLICT pending D163 item 4. Everything else is unchanged.
The founder rules. This file lays the on-disk evidence next to each question.
Delegation followed: "Prepare every ruling you can decide from evidence, with the evidence quoted. Mark the rest with exactly what they need."

Abbreviations. `V1` = `harmos-backend/docs/WIRE_FORMAT.md`. `DEC` = `docs/collab/laptop-drafts/WIRE_FORMAT_V2_DECISIONS.md`. `ADD` = `.../WIRE_FORMAT_V2_DECISIONS_ADDENDUM.md`. `DRAFT` = `.../WIRE_FORMAT_V2_DRAFT.md`. `TV` = `.../WIRE_FORMAT_V2_TEST_VECTORS.md`. `GEN` = `.../GENESIS_AND_INVESTOR_DEMO.md`. `LED` = `HARMOS_MASTER_LEDGER_v1.6.md`. `LED-DRAFT` = `.../LEDGER_ENTRIES_DRAFT.md`. `RCF` = `.../RECEIPT_CONTENT_FINAL.md`. `KATPLAN` = `.../D83_PROVIDER_KAT_PLAN.md`. (`...` = `docs/collab/laptop-drafts/`.) `epoch.py`, `merkle.py`, `anchors_ots.py` are under `harmos-backend/src/harmos/lib/`.

---

## 0. Read this first

### 0.1 Status vocabulary

- PREPARED: an option is selected and on-disk evidence supports it (ledger adoption, v1 spec, v1 code, or a measurement I ran). "Residual" lines list what stays open without changing the selected option.
- NEEDS: evidence does not fix the choice or the bytes. The line says exactly what is needed.
- READ-CLOSED (Section 9 only): a pure READ item whose v1 value, or its absence, is quoted with file:line.
- For standards (FIPS 204, FIPS 205, RFC 6962, RFC 9162, RFC 8949 CBOR) I quote only what repo files quote. Anything else is marked "external fact, verify against the standard".

### 0.2 What the ledger already records

`LED:3360-3364`, D153, verbatim:

```
DECISION ENTRY D153 — WIRE FORMAT V2 RULINGS ADOPTED BY REFERENCE
1. The 25 wire-format rulings in docs/collab/laptop-drafts/LEDGER_ENTRIES_DRAFT.md are adopted.
2. The critical path items are D-1, D-2, D-3, D-15, D-19, and D-24 inside that draft.
3. The 18 READ items remain blocked until read from v1 on disk.
4. No guess is permitted for READ items.
```

Consequences for this file:

1. The founder has already adopted D-1..D-25 by reference. The `RULING:` and `D-Number:` fields in DEC and ADD are still blank (`docs/collab/PROJECT_STATUS_AUDIT.md` records "0 of 25 have RULING or D-Number filled"), and LED-DRAFT still uses `D<next>` placeholders. So adoption exists, per-ruling D-numbers do not.
2. Three adopted values differ from the DEC/ADD recommendations. LED-DRAFT and GEN carry the adopted values:
   - D-7 proof depth: DEC:157-166 says 64; LED-DRAFT:72-81 says 40; GEN:6-9 says "D-7  proof depth 40".
   - D-22 skew: ADD:123 says 24 hours; LED-DRAFT:201-208 says "2 HOURS"; GEN:8 says "2 hours". TV:128 still says "more than 24h in the future" (stale).
   - D-23 custody: ADD:142-148 says physically separate machines; LED-DRAFT:210-222 and GEN:9, 75-93 fix it as server (ML-DSA-87) plus laptop (SLH-DSA), "laptop online 24/7".
3. "18 READ items" in D153 §3 is the count of items still blocked in DEC:318 (1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 12, 14, 18, 19, 20, 21, 26, 31). I read all of them below.

### 0.3 Findings the founder should see before any ruling

1. D-19 as adopted does not close the authentication bypass by itself. See G-4. The drafted verification chain passes for an attacker who supplies their own registry root, their own keys and a body bound to the genuine anchored `checkpoint_root`. Two things are missing: what the anchor commits to, and what the verifier trusts as the genuine registry. v1 had the second mechanism (V1 §6.5); the v2 draft dropped it.
2. A 64-byte root cannot be an OpenTimestamps file digest in the installed library (measured, G-1). Items 20 and 21 have no v2 value.
3. D-5 (publish an empty-day root) reverses v1 in both document and code (V1:285; `epoch.py:16-17`; `scripts/anchor_epoch.py:13` exits 0 on "empty epoch").
4. `epoch_day` has three different representations in v1 (V1 u64 days-since-1970; `epoch.py:585` 4-byte; `scripts/anchor_epoch.py:88-92` YYYYMMDD integer). D-4 fixes the origin; the width is not decided.
5. D-11/D-12 ("zero v1 objects exist") conflicts with ledger text that says 16 receipts exist in the main log, 2 of them canon, and that "Version 1 must keep verifying" (`LED:21-22`, `LED:3103-3105`). The count is marked UNVERIFIED in the ledger. A measurement is needed (Section 7).
6. D-8 (compromised key: past checkpoints flagged, not invalidated) reverses V1 §6.3 and ledger runbook 28.1. D-10 allows four verdicts only, so "FLAGGED" has no home.
7. D-23 "missed days are recorded as visible gaps" (LED-DRAFT:217) and D-5 "epoch_day stays strictly contiguous" (DEC:127-129) pull in different directions. See G-3.
8. The v2 draft does not carry forward several v1 elements (receipt-level signature policy, error table and verdict line, canon_spec_digest, cosignature slot, proof descriptor). See G-5, G-6.

### 0.4 Measurements I ran for this file (read-only, no secrets)

| # | What | Result |
|---|---|---|
| M1 | `.venv/bin/python -I`: ML-DSA-87 `sign(b"x")` twice with the same key, key built from an all-zero throwaway seed (not any HARMOS key) | cryptography 50.0.2; two signatures both 4627 bytes; `identical_twice False`; `sign(m, b"HARMOS-CHECKPOINT-v2")` accepted, 4627 bytes |
| M2 | Same venv: `from cryptography.hazmat.primitives.asymmetric import slh_dsa` | `ImportError: cannot import name 'slh_dsa'` |
| M3 | `.venv/.../cryptography/hazmat/bindings/_rust/openssl/mldsa.pyi` and `.../asymmetric/mldsa.py:148,154` | `sign(self, data, context=None)` and `sign_mu(mu)`; no deterministic or `rnd` parameter |
| M4 | `.venv`: `opentimestamps` 0.5.0, `CryptOp.SUBCLS_BY_TAG` | file-hash ops: `sha1` (20 B), `ripemd160` (20 B), `sha256` (32 B). No SHA-512 |
| M5 | `python3 -I` `bytes.hex()` and `len()` on the proposed constants | listed in D-1 and D-3 below |

---

## 1. Rulings D-1 .. D-25

Order follows DEC then ADD. "Adopted" = recorded in D153 by reference to LED-DRAFT (line range given). Critical-path items (D153 §2, ADD:270-278) are marked CRITICAL.

### D-1 SIGNATURE CONTEXT STRING — CRITICAL — PREPARED

Source: DEC:11-36 (Section 9 item 23). Adopted: LED-DRAFT:15-23.

Question (DEC:13-14): "do ML-DSA-87 and SLH-DSA sign with an empty context, or a fixed HARMOS context string?"
Options: A. empty/absent context. B. fixed, version-pinned context, identical for both algorithms.

PREPARED RULING: B. Context = `HARMOS-CHECKPOINT-v2`, ASCII, no terminator, same string for both algorithms (as adopted).

Evidence:
- v1 already forbids empty context for receipts. V1:205: "`sig_ctx` ... `token(≤255)` | ASCII; `harmos/receipt-sig/v1` ... The FIPS 204 context string. It separates HARMOS receipt signatures from any other use of the same key." V1:457: "A signer that cannot apply the non-empty context `sig_ctx` produces signatures that fail verification under this specification." V1:590 TV-15: "Signature made with an empty context string" expected "INVALID `E_SIG_INVALID`".
- v1 code uses contexts. `merkle.py:296-299`: "ML-DSA context strings bind signatures to a purpose. A receipt-body signature can never be replayed as an anchor and vice versa." `ANCHOR_CONTEXT = b"harmos/anchor/v1"`; `merkle.py:1770` signs the batch root under it. `merkle.py:279` `MAX_CONTEXT_BYTES = 255`. One path signs with no context: `merkle.py:1646` `signer.sign(manifest_payload_bytes(manifest))`, default `context=None` at `merkle.py:1942`.
- v1 has no checkpoint signature at all, so D-1 changes nothing that exists. V1:714: "Format version 1 has no operator signature over the checkpoint." The DEC:32-34 check ("must be confirmed against v1 code") is therefore closed: v1 receipt spec uses a non-empty context; there is no v1 checkpoint-signature context to change.
- Length: 20 bytes, within the 255-byte limit the repo states (`merkle.py:279`, V1:205).
- M1 shows the installed ML-DSA-87 binding accepts this context.

Byte consequence (derived, M5): signature message M = the 64-byte `checkpoint_digest`; ctx = 20 bytes `4841524d4f532d434845434b504f494e542d7632`. D-21's field list has no `sig_ctx` field (v1 carried `sig_ctx` in the signed body, V1:205), so in v2 the context is a spec constant implied by `format_version`. If the founder wants it carried and checked as in v1 (E_SIG_CTX, V1:500), that is an added body field and must be ruled.

Residual (does not change the ruling):
- SLH-DSA context support is untested: no SLH-DSA provider exists in the venv (M2). KATPLAN:44-50 and :137 make context handling an eligibility test and a KAT class.
- "FIPS 204 and 205 both accept an optional context" is the draft's statement (DRAFT:172); the 255-byte bound for FIPS 205 is external fact, verify against the standard.

### D-2 DETERMINISTIC VS HEDGED SIGNING — CRITICAL — PREPARED

Source: DEC:39-64 (item 24). Adopted: LED-DRAFT:25-35.

Question (DEC:41): "pure deterministic, or hedged with fresh randomness, per algorithm?"
Options: A deterministic both. B hedged both. C mixed.

PREPARED RULING: B for production, deterministic variant for KAT and vectors only (as adopted: "Hedged signing in production, deterministic signing for KAT and test vectors", LED-DRAFT:26-27).

Evidence:
- v1 spec and code already assume hedged ML-DSA. V1:275: "ML-DSA signing as used here is randomised (hedged). One signed body therefore admits many valid signatures". V1:457: "Hedged (randomised) signing and signing from an externally computed message representative μ produce signatures that verify identically, and both are permitted." `lib/receipt.py:103`: "Signing is randomized — two receipts over identical fields carry different, equally valid signatures".
- Measured M1: the installed binding is hedged by default (two signatures over the same message differ) and M3 shows no way to request the deterministic variant through `sign()`.
- `harmos-backend/tests/test_pq_kats.py:9-11`: "sigGen vectors are omitted: ACVP stores the 4,896-byte expanded private key, which cannot be reduced to the 32-byte seed this library requires." So no deterministic signer KAT exists today.

Byte consequence: signature bytes are not reproducible in production; `checkpoint_digest` is unaffected because D-18 excludes signatures from the digested body. In v1 the receipt digest covers the signature (V1:270-275), so hedging made one body admit many digests; whether the v2 receipt digest still covers the signature is open (Section 9 item 7).

Residual: NEEDS for the deterministic-vector path (TV G6 "Deterministic variant used for these vectors", TV:102): either a provider that exposes the deterministic variant for ML-DSA-87 and SLH-DSA-SHA2-256s, or official vectors used verify-only (KATPLAN:150-155). Measurement: re-run M1/M3 against any candidate provider, and KATPLAN:93-99 discovery commands for SLH-DSA. Whether FIPS 204/205 define the deterministic variant as the vectors need is external fact, verify against the standard.

### D-3 PER-TREE LEAF DOMAIN SEPARATION — CRITICAL — PREPARED (with G-2)

Source: DEC:67-93 (item 13). Adopted: LED-DRAFT:37-49.

Question (DEC:69-70): "do the day, checkpoint and registry trees share RFC 6962 leaf prefixing, or carry distinct per-tree tags?"
Options: A plain RFC 6962 leaf = HASH(0x00 || entry). B leaf = HASH(0x00 || TREE_TAG || entry).

PREPARED RULING: B with tags `HARMOS/DAY/v2`, `HARMOS/CKPT/v2`, `HARMOS/REG/v2` (ASCII, no terminator), as adopted.

Evidence:
- v1 already separates the three families, by different means. V1:303-310 (§5.5): "No preimage of one kind can be read as a preimage of another kind." Day leaf V1:281 `SHA-256( 0x00 || receipt_digest )` (`epoch.py:198`). Checkpoint leaf V1:292-295 `SHA-256( CHECKPOINT_DOMAIN || u64(epoch_day) || day_root )`, no 0x00 prefix. Registry leaf V1:377 `SHA-256( REGISTRY_LEAF_DOMAIN || canonical(entry) )`. `epoch.py:62-67` comment: "Both levels of the log use the same 0x00/0x01 structure, so a checkpoint leaf and a receipt leaf would otherwise be the same kind of object."
- D149 (`LED:3292-3293`): "WIRE_FORMAT v2 keeps RFC 6962 leaf/node domain separation, inclusion proofs and consistency proofs (RFC 9162 §2.1.4.2), and moves every digest to SHA-512." D149 §1 (`LED:3286`): "This is not CT-network interoperability." So per-tree tags are consistent with D149; they change the leaf preimages.
- Tags are prefix-free (derived, M5): `HARMOS/DAY/v2` (13 B, `4841524d4f532f4441592f7632`), `HARMOS/CKPT/v2` (14 B, `4841524d4f532f434b50542f7632`), `HARMOS/REG/v2` (13 B, `4841524d4f532f5245472f7632`). They first differ at byte 7 (D, C, R), so no tag is a prefix of another and the leaf preimage parses unambiguously without terminators. v1 constants carry a NUL terminator (V1:117, 123-127); D-3 says none. Say which.

Byte consequence: day leaf preimage = `00 || 4841524d4f532f4441592f7632 || receipt_digest(64)` = 78 bytes. Checkpoint and registry leaf preimages are `00 || tag || entry`, where `entry` encoding is not fixed (G-2). Interior nodes stay `01 || left || right` (V1:296, `epoch.py:202`). Every digest is SHA-512 (D140), so each leaf and node hash is 64 bytes.

Observation (not a ruling): the empty-tree root (D-5) has no tag, so the empty day root and an empty registry root would be equal bytes. Neither appears as a leaf of the other tree, so I see no substitution path, but TV G1 should include the case.

Residual: G-2 (relation to `CHECKPOINT_DOMAIN`, `REGISTRY_LEAF_DOMAIN`, entry encodings) needs a ruling before the checkpoint and registry leaf bytes exist.

### D-4 DAY BOUNDARY AND CLOSE AUTHORITY — PREPARED

Source: DEC:96-113 (item 15). Adopted: LED-DRAFT:51-57.

Question (DEC:98-99): "which timezone defines a day, who asserts close, and is the close timestamp signed?"
PREPARED RULING: UTC, 00:00:00 UTC boundary; `epoch_day` = whole days since 1970-01-01 UTC; the checkpoint signer asserts close; close timestamp inside the signed body.

Evidence:
- v1 day assignment is UTC from `signed_at`. V1:199: "`signed_at` | `u64` | Unix time in seconds, UTC, no leap seconds". V1:226: "`epoch_day` ... `floor(signed_at / 86400)`". V1:279: "The day tree for UTC day `d` contains the receipt digests of exactly those receipts with `floor(signed_at / 86400) = d`." `merkle.py:1360-1368` `day_from_wall_clock` returns `int(now) // SECONDS_PER_DAY`; `merkle.py:280` `SECONDS_PER_DAY = 86400`.
- v1 builds the day tree after UTC day end (V1:285 item 7) and has no signer-asserted close (V1:714). The signed close timestamp is new in v2.

Byte consequence: a new signed field `close_timestamp_utc` (D-21). V1's time type is `u64` Unix seconds (V1:199); the type of `close_timestamp_utc` is not stated in any source.
Residual: conflicting `epoch_day` representations in v1 (item 14): `scripts/anchor_epoch.py:88-92` uses `int(yesterday.strftime("%Y%m%d"))`, i.e. 20261114-style, not days since 1970. D-4 supersedes that for v2; the live anchoring script differs and is not part of this file's scope. NEEDS: type and precision of `close_timestamp_utc` (see item 8).

### D-5 EMPTY-DAY POLICY — PREPARED (reverses v1)

Source: DEC:116-135 (item 16). Adopted: LED-DRAFT:59-64.

Question (DEC:118): "does a day with zero receipts publish a root?"
Options: A skip empty days. B publish the empty-tree root every day.
PREPARED RULING: B; empty root derived as the hash of the empty string per RFC 6962 MTH({}), never hardcoded; second-tool re-derivation (E2, `docs/collab/QUALITY_GATE.md:27`: "the digest is re-derived by a second tool").

Evidence of what changes (v1 says the opposite in doc and code):
- V1:285: "A day with no receipts has no day tree and no checkpoint leaf." V1:231: "Days with no receipts have no checkpoint leaf, so `p` cannot be derived from `epoch_day`. It must be stated."
- `epoch.py:16-18`: "An epoch with no receipts deliberately has no root. Raising is the honest behaviour: committing an empty epoch would anchor nothing while looking as though it anchored something." `epoch.py:314`: `raise EmptyEpochError("epoch contains 0 receipts and has no root")`.
- `scripts/anchor_epoch.py:13`: exit code 0 for "anchored, or nothing to anchor this day (empty epoch / dry-run)"; ledger `LED:209` records `state=empty_epoch` in the 2026-11-08 run.
- v1's stated reason for no empty root ("looking as though it anchored something") is not addressed in DEC. The founder should see that the v1 concern is real for any UI that shows a block height for an empty day; RCF:221-258 display state machine does not cover it.
- `merkle.py:301` defines a different empty root (`EMPTY_ROOT = SHA-256(DOMAIN_EMPTY)` with `DOMAIN_EMPTY = b"harmos/merkle/empty/v1\x00"`, `merkle.py:289`) from the batch module. That is not RFC 6962's empty root. Two Merkle code paths exist in v1 (`merkle.py` and `epoch.py`).

Byte consequence: one checkpoint-tree leaf per UTC day, contiguous; `day_root` of an empty day = SHA-512 of the empty string (64 B). `checkpoint_leaf_index` becomes derivable from `epoch_day` and the genesis day, though v1 states it explicitly (V1:231).
Residual: G-3 (interaction with D-23 gaps). GEN:58-59 lists the genesis `day_root` as "empty-tree root ... decided, D-5" while GEN:134-137 admits the deck as receipt 15 on the genesis day; both cannot hold if they are the same day. GEN:59 itself says "day_tree_size | 0 at genesis, or 1 if the demo receipt is admitted same day | decide at freeze".

### D-6 DUPLICATE RECEIPT DIGEST POLICY — PREPARED

Source: DEC:138-150 (item 17). Adopted: LED-DRAFT:66-70.
Question (DEC:140): "reject duplicates at admission, or dedupe silently?"
PREPARED RULING: reject at admission with a logged error.
Evidence: V1:280: "Two equal digests in one day tree are forbidden." V1:552 `E_DUPLICATE_LEAF`: "a day tree contains a duplicate receipt digest". `epoch.py:163-166`: "Duplicates raise unless allow_duplicates is True, because two receipts sharing a digest means something upstream is broken and an anchor should refuse rather than silently absorb it." `epoch.py:183-188` raises `DuplicateDigestError`. T5 (order invariance) is TESTED: `harmos-backend/THREAT_MODEL.md:17`.
Byte consequence: none on the wire; the day tree is a strict set, so leaf count equals receipt count.
Residual: `epoch.py` takes `allow_duplicates` as a parameter; v2 should have no such switch (D-6 says reject). Whether the receipt digest still covers a hedged signature (item 7) decides whether duplicates are even constructible.

### D-7 SIZE AND DEPTH LIMITS — PREPARED (as recorded; note the arithmetic)

Source: DEC:153-171 (item 5). Adopted: LED-DRAFT:72-81.
Question (DEC:155): "what bounds does a verifier enforce?"
PREPARED RULING as adopted: max object size 1 MiB; max tree size 2^32 leaves; max proof depth 40; max proof bytes 64 KiB; signatures per checkpoint exactly 2.
Evidence: v1 bounds are V1:216 ("The encoded signed body MUST NOT exceed 65,536 bytes."), V1:229 and :233 `list<bytes32>(≤64)`, V1:244 anchor `bytes(≤65536)`. LED-DRAFT:79-80: "Depth 40 is consistent with 2^32 leaves."
Derived arithmetic (not from the standard): an audit path in an RFC 6962-shaped tree of at most 2^32 leaves has at most 32 siblings, so a cap of 40 admits 8 more than a conforming tree can produce. At v2 widths one sibling is `u32` length + 64 bytes = 68 bytes (V1:105-106 pattern with N=64), so depth 40 is 2,720 bytes, well under 64 KiB. Two signatures total 4,627 + 29,792 = 34,419 bytes, under 1 MiB.
Byte consequence: list-count caps in the proof encodings (items 18, 19) become ≤40 instead of v1's ≤64.
Residual: TV:127-128 test "Proof depth over max" with no number; TV must name 40. If the founder prefers a cap equal to what 2^32 permits, 32 is the derived figure; 40 is what is recorded.

### D-8 KEY LIFECYCLE — NEEDS

Source: DEC:174-193 (item 27). Adopted: LED-DRAFT:83-92.
Question (DEC:176): "rotation, revocation, and whether revocation is retroactive."
Adopted option: two states. ROTATED: past checkpoints remain VALID. COMPROMISED: past checkpoints FLAGGED, "never silently invalidated"; revocation "takes effect from the registry size stated in the entry".

Why NEEDS: the adopted text conflicts with three v1 records and leaves two byte-level items open.
- V1:372 (§6.3): "A revocation with `revoked_at_tree_size` = r invalidates every receipt at position r or later, including receipts signed before the revocation was published. This is the intended behaviour for compromise." Ledger runbook `LED:1631`: "every receipt at or after this position fails E_KEY_REVOKED"; `LED:1636-1637`: "revocation is expressed in CHECKPOINT POSITIONS, never in wall time (WIRE_FORMAT §6.3)". D-8 reverses this. A later ledger entry (D153) governs by recency, but nothing amends 28.1.
- V1 status enum is `u8` "1 = ACTIVE, 2 = REVOKED" (V1:348); D-8 names ROTATED and COMPROMISED. Numeric values are not assigned anywhere.
- Unit: V1 uses checkpoint positions (V1:346, 349, 372). D-8 says "registry size". With D-19 each checkpoint body carries `registry_size`, so "effective for checkpoints whose `registry_size` is at least N" is coherent, but it is a different unit from v1 and no source states it.
- D-10 allows four verdicts exactly (VALID, INVALID, UNANCHORED, UNKNOWN), so a flagged-but-VALID checkpoint has no representation. A flag attached to a verdict (not a fifth verdict) is the smallest change; this is my observation, not a source statement.

NEEDS (founder): (1) confirm D-8 supersedes V1:372 and `LED` 28.1; (2) numeric values for status (ACTIVE, ROTATED, COMPROMISED, and whether REVOKED remains); (3) unit of `valid_from` and `revoked_at` (checkpoint position or registry size); (4) how FLAGGED is reported alongside D-10 verdicts.
Byte consequence: registry entry schema (item 10) changes at `status`, `valid_from_*`, `revoked_at_*`, `reason`.

### D-9 UNKNOWN VERSION / ALGORITHM HANDLING — PREPARED

Source: DEC:196-203 (item 28). Adopted: LED-DRAFT:94-98. (No `Question:` line in source; heading used.)
PREPARED RULING: fail closed on unknown `format_version`, `hash_alg`, signature algorithm; no negotiation or fallback; log the rejection.
Evidence: V1:617: "A verifier MUST refuse a `format_version` it does not implement (`E_VERSION_UNKNOWN`). It MUST NOT guess, fall back to an earlier version, or decode the parts it recognises." V1:95: "A decoder MUST NOT repair, truncate, skip or ignore anything." V1:496-499 steps 7-8 (`E_HASH_ALG`, `E_SIG_ALG`). V1:166 `E_UNKNOWN_FIELD` for unknown keys in a non-canonical view.
Byte consequence: none beyond requiring a closed set of permitted values per `format_version` (V1:611-613).
Residual: v2 has no error-code table (G-6). TV:119-121 vectors depend on it.

### D-10 VERDICT TAXONOMY — PREPARED (reverses v1 shape)

Source: DEC:206-218 (item 29). Adopted: LED-DRAFT:100-108. (No `Question:` line.)
PREPARED RULING: four verdicts exactly, VALID, INVALID, UNANCHORED, UNKNOWN; never "accurate" (C11); UNANCHORED is never partial validity.
Evidence:
- v1 had two outcomes. V1:541: "When the anchor is absent, pending, invalid or under-confirmed, the verifier refuses. It does not warn. The verdict is INVALID with the error from step 22." V1:703: "A verifier MUST NOT emit any other success form, any qualifier such as 'pending' or 'partial'". D-10 turns the V1 step-22 failures into UNANCHORED; this is a deliberate change.
- Display mapping already drafted in RCF:221-258: before anchor and under 6 confirmations: verdict UNANCHORED, anchor PENDING; 6+ confirmations with full chain and anchor checked: VALID, SETTLED; root leaves canonical chain: INVALID, REORGED; calendar unreachable but on-chain: status unchanged, "Must NOT render as INVALID".
- C11 is `LED:1527`; name collision: ASK also issues four verdicts and uses UNKNOWN (`LED:1467`, `LED:1469-1470`: "UNKNOWN is expected to be the largest bucket"). Wire-format UNKNOWN ("required evidence unavailable") is a different object and needs a distinct surface label.
Byte consequence: none in the object; affects the verifier output line (V1:699-701 `VALID ...` line format) and the error table (G-6).
Residual: RCF:221-258 is a draft, not a ledger record; confirm it as the mapping. UNKNOWN has no mapped trigger in RCF.

### D-11 V1 OBJECT HANDLING — NEEDS

Source: DEC:221-229 (item 30). Adopted: LED-DRAFT:110-113. (No `Question:` line.)
Adopted: v2 verifiers reject `format_version = 1`; rationale "Zero v1 objects exist."
Why NEEDS: records disagree on whether v1 objects exist or must keep verifying.
- For: V1 header V1:15 "Log state at date | Zero receipts. Zero anchored checkpoints. Nothing published." DRAFT:23 "ask_receipts holds zero rows and nothing is anchored". `LED:207`: "ask_receipts 0, epoch_anchors 0, anchor_proofs 0". `harmos-backend/README.md:30`: "`ask_receipts` holds 0 rows".
- Against: `LED:21-22`: "Main log 16 receipts (14 pre-genesis non-canon, 2 canon) — count UNVERIFIED, re-measure before presenting." D140 §7, `LED:3103-3105`: "MIGRATION IS REQUIRED, NOT AN ALTERNATIVE. Sixteen receipts exist, fourteen pre_genesis_non_canon and two canon. Version 1 must keep verifying. Coexistence is Option A's migration mechanism, not a competing choice." Migration `0008_genesis_epoch.py` adds `execution_receipts.canon_status`.
- `ask_receipts` (ASK) and the main-log receipt table (`execution_receipts`) are different tables, so both statements can be true. Whether the 2 canon receipts are `format_version = 1` objects in the V1 sense is not recorded. V1:196 defines `receipt_id` "≥ 15"; those could be ids 15-16.
NEEDS: (1) the measurement in Section 7 (count and `canon_status` of `execution_receipts`, ids of canon rows, whether any has an ML-DSA signature and a key fingerprint); (2) a founder statement on the fate of the 2 canon receipts if present (re-issue under v2, or excluded like receipts 1-14, which needs an amended exclusion statement, V1:323). D140 §7 must be amended or withdrawn explicitly; GEN:134-137 admits the deck as receipt 15, which collides with an existing canon receipt 15 if one exists.

### D-12 GENESIS FORMAT CONFIRMATION — NEEDS

Source: DEC:232-243 (item 32). Adopted: LED-DRAFT:115-123. (No `Question:` line.)
Adopted: genesis uses `format_version` 2; receipts 1-14 pre-genesis; receipt 15 first admitted leaf; "A different genesis statement defines a different log. This is a one-way door."
Evidence for: `LED:3106-3107` (D140 §8): "THE WINDOW: zero anchors today. Free now; a new log after the first anchored root." V1:332: "A different genesis statement defines a different log." Ledger 28.3, `LED:1668-1670`: "THE ONE-WAY DOOR: after `log_id` is first used, the genesis statement cannot change."
Why NEEDS: same unresolved measurement as D-11 (existing canon receipts, and `genesis_epoch` rows from migration 0008: columns `fingerprint String(16)`, `receipts_at_genesis`). V1:726 (§13 item 9): "The genesis statement, the prose explanation of the fourteen excluded receipts, and `log_id` have not been produced or published." So the v1 genesis does not exist yet, which supports confirming v2.
NEEDS: D-11 measurement; founder confirmation after it. Byte consequence: v2 genesis statement fields (V1:314-326) re-expressed with SHA-512 widths; `log_id = SHA-512(LOG_ID_DOMAIN || canonical(genesis))` is the D140 consequence, with the domain text a drafting choice.

### D-13 SIGNATURE ALGORITHM IDENTIFIERS — NEEDS

Source: DEC:246-258 (item 25). Adopted: LED-DRAFT:125-132. (No `Question:` line.)
Adopted: canonical tokens `ML-DSA-87`, `SLH-DSA-SHA2-256s`; OIDs "NOT invented here", recorded when verified against the NIST arc and the chosen provider; provider pins = exact version plus artifact digest.
Evidence in repo:
- v1 uses an OID in the signed field and a name in the unsigned envelope. V1:204: "`sig_alg` | `token(≤64)` | OID in dotted decimal; `2.16.840.1.101.3.4.3.19` (ML-DSA-87)". V1:444: "`alg_name` ... MUST be `ML-DSA-87` when `sig_alg` is `2.16.840.1.101.3.4.3.19`." `docs/CBOM.json:58` records the same ML-DSA-87 OID.
- `docs/CBOM.json:185` records `"oid": "2.16.840.1.101.3.4.3.20"` for SLH-DSA-SHA2-256s. This is a repo claim only; no standard text is quoted. External fact, verify against the NIST registry before use. A reviewer's unverified recollection is that the position `.3.20` may belong to a different SLH-DSA parameter set; it is not evidence and is the reason to verify.
- D151 §4 (`LED:3326`) uses an OID for `hash_alg` ("token OID 2.16.840.1.101.3.4.2.3"). D-21 uses FIPS-name tokens for `ml_dsa_alg` and `slh_dsa_alg`. So v2 mixes conventions (OID for hash, name for signature).
NEEDS: (1) ruling whether the signed algorithm field carries the name (D-13) or the OID (v1 pattern), or both; (2) the SLH-DSA-SHA2-256s OID verified against the NIST registry (external fact, verify against the standard) and recorded with its source; (3) provider name, exact version and artifact SHA-512 (KATPLAN:103-122), none of which exist (M2).

### D-14 ANCHOR SETTLEMENT AND REORG POLICY — PREPARED

Source: DEC:261-278 (item 22). Adopted: LED-DRAFT:134-142. (No `Question:` line.)
PREPARED RULING: PENDING under 6 confirmations; SETTLED at 6 or more; REORGED if the root leaves the canonical chain (re-anchor required); calendar availability is a separate field and never changes anchor status.
Evidence: V1:479: "`min_confirmations`: an integer of at least 6. A value below 6 is a configuration error". V1:535: confirmations "computed as tip height − block height + 1". V1:39: v1 does not define "how reorganisations resolve". Ledger D140 §5 (`LED:3097`): "The calendar remains a convenience, never a trust anchor (D133)." V1:533: pending-only calendar attestations are not an anchor (`E_ANCHOR_PENDING`).
Code differs from the spec: `anchors_ots.py:610-623` sets `complete=True` when the attested block height is at or below the node tip (one confirmation); there is no confirmation count. `scripts/anchor_epoch.py:17-21` never sets completion.
Byte consequence: none in the checkpoint object; affects verifier output and the OTS handling (G-1).
Residual: how REORGED is detected needs a header source and a rule (external to the object); name collision "PENDING" with OTS pending attestation (V1:77, `anchors_ots.py:582`) and with PENDING-COSIGN (D-23).

### D-15 CROSS-LANGUAGE ENCODER AGREEMENT — CRITICAL — PREPARED (scope residual)

Source: DEC:281-291 (item 33). Adopted: LED-DRAFT:144-149. (No `Question:` line.)
PREPARED RULING: mandatory and CI-enforced; shared vector set; Python and TypeScript emit byte-identical canonical output; divergence fails the build.
Evidence of current state (none of it satisfies D-15 yet):
- V1:569: "The vector generator `scripts/emit_vectors.py` is IN BUILD and does not exist". `find` confirms no `emit_vectors*` file; the only vector file is `harmos-backend/tests/vectors/mldsa87_kat.json`.
- The TypeScript side verifies Merkle paths only, over SHA-256. `harmos-frontend-v2/src/lib/verifyProof.ts:4-6`: "The browser cannot verify ML-DSA-87 ... so signature validity is reported by the backend; only the Merkle path is re-computed here, with WebCrypto." `:14` `const DIGEST_BYTES = 32;`, `:104` `subtle.digest('SHA-256', data)`. No canonical encoder exists in TypeScript.
Residual: TV:135-136 requires "Every vector in G1 through G8 emitted by the Python backend AND the TypeScript frontend". G6 (signatures) and G7 (OTS, block headers) cannot be emitted by the current TypeScript code. NEEDS founder scoping: G9 applies to canonical encoders and hash/tree vectors only, or the frontend gains signature verification. Whether WebCrypto exposes SHA-512 is external fact, verify.

### D-16 TEST VECTOR PUBLICATION FORMAT — NEEDS (path only)

Source: DEC:294-302 (item 34). Adopted: LED-DRAFT:151-156. (No `Question:` line.)
PREPARED part: JSON, one file per case, hex inputs and outputs, referenced by the freeze tag, every digest re-derived by two independent tools (E2: `QUALITY_GATE.md:27` "`sha256sum` vs Python `hashlib`"), re-runnable without HARMOS internals.
NEEDS: "stored under a fixed repo path" gives no path. Existing vector home is `harmos-backend/tests/vectors/` (holds `mldsa87_kat.json`). The path must be named and pinned at the freeze tag. V1 precedent: TV table with ID, canonical bytes, expected digest, expected verdict (V1:574-600); V1:568 "Every value ... is VECTOR-PENDING until the named command emits it and a second implementation reproduces it."

### D-17 TEXT ENCODING AND NORMALIZATION — PREPARED (residual on charset)

Source: ADD:7-19 (item 4). Adopted: LED-DRAFT:158-164. (No `Question:` line.)
PREPARED RULING: UTF-8, no BOM, NFC; reject invalid UTF-8, lone surrogates, overlong encodings; no silent replacement; applies to every string field including context strings and domain tags.
Evidence: V1:93: "Text is ASCII, which is a subset of UTF-8. No Unicode normalisation is performed by any party. Format version 1 permits no non-ASCII text, so no normalisation question can arise." Charsets: V1:108 `token`: bytes 0x21-0x7E; V1:109 `text`: bytes 0x20-0x7E. RCF:132-151 applies NFC, LF only, no BOM to the receipt text before hashing.
Byte consequence: for ASCII-only fields NFC is the identity, so D-17 changes no byte unless v2 widens `token` or `text`. Non-ASCII appears only in attested content, which v1 hashes as opaque bytes (V1:262 `content_hash`, content out of scope V1:42).
Residual: NEEDS a one-line statement whether v2 keeps V1:108-109 charsets (then D-17 applies to content preparation, as in RCF) or relaxes them (then D-17 governs fields). The normalisation rule for content lives outside the wire format and RCF:132-151 is the only place it is written.

### D-18 SIGNATURE ENVELOPE — PREPARED

Source: ADD:22-38 (item 26). Adopted: LED-DRAFT:166-172.
Question (ADD:25-26): "are the two signatures detached from the signed body or embedded in the transmitted object? In what order do they appear?"
PREPARED RULING: detached; the body is serialized and digested without signature fields; transmitted object carries body, then `ml_dsa_sig`, then `slh_dsa_sig`.
Evidence: V1:64 "signed body ... exactly the bytes passed to ML-DSA-87 as the message." V1:185: "Only the signed body is covered by the signature." V1:454 `ML-DSA-87.Sign( sk, M = signed_body, ctx = sig_ctx )`. D151 §4 (`LED:3328-3331`) lists `ml_dsa_sig` before `slh_dsa_sig`. D-21 puts `ml_dsa_key_id`, `slh_dsa_key_id` and algorithm tokens inside the body.
Byte consequence: `checkpoint_digest` = SHA-512(canonical body without any signature). The `checkpoint_digest` field in the D151 object (`LED:3327`) cannot be inside the body it digests; it is a redundant field verifiers recompute (DRAFT:82 step 4). V1 §8 "signature envelope" (unsigned convenience fields `alg_name`, `public_key`, `fingerprint`, `created_at`, V1:444-447) is a different thing and has no v2 counterpart in D-18; say whether it is kept.

### D-19 REGISTRY ROOT AUTHENTICATION — CRITICAL — PREPARED (does not close the bypass alone; see G-4)

Source: ADD:41-65 (additional to DRAFT). Adopted: LED-DRAFT:174-183.
Question: ADD:46-49 describes the attack (own registry root, own keys, "Everything verifies").
PREPARED RULING: `registry_root` and `registry_size` are fields inside the signed checkpoint body; no separate signature.
Evidence: v1 already signs the registry reference. V1:207-208 (signed-body rows 15, 16): "`registry_ref.tree_size` ... The size of the registry state under which the issuer claims the key was registered." "`registry_ref.root` ... Lets a future verifier prove the key's registration without trusting the present."
Why the adopted ruling is necessary but not sufficient, from the drafted chain (reasoning, not a test): an attacker who generates their own registry and keys can build a body with their own `registry_root`, sign it with their keys, and bind it to the genuine public `day_root`, `checkpoint_root` and inclusion paths. Steps 1-7 of DRAFT:79-85 pass against the attacker's own roots. Step 8 passes if the anchor commits to `checkpoint_root` (V1:532, 299) because `checkpoint_root` does not cover the body. D-19 only stops a party without the keys from swapping the registry root. What stops the attacker is a pinned trust root for the registry (V1 §6.5: genesis registry head or an anchored registry-head receipt, V1:383-390, error `E_REGISTRY_UNANCHORED` V1:516) or an anchor that commits to `checkpoint_digest`. Neither is in the v2 draft.
Byte consequence: body fields `registry_root` (64 B) and `registry_size` (width not stated; v1 `u64`, V1:207).
NEEDS (new ruling, G-4): (a) what value the Bitcoin anchor commits to; (b) how a verifier establishes the genuine registry (carry V1 §6.5 forward with SHA-512 widths, or replace). Add a negative vector to TV G5: "attacker registry plus genuine anchored checkpoint_root".

### D-20 CHECKPOINT CHAIN LINKAGE — PREPARED

Source: ADD:68-83. Adopted: LED-DRAFT:185-190.
Question (ADD:72-73): "does each checkpoint commit to the previous checkpoint root, in addition to the append-only tree?"
PREPARED RULING: yes; `prev_checkpoint_root` is a signed-body field; genesis uses 64 zero bytes.
Evidence: v1 has the pattern for issuer chains, not checkpoints: V1:203 `prev_receipt_hash` "receipt digest of this issuer's previous receipt, or 32 zero bytes". V1:298 the checkpoint tree is append-only with consistency proofs. v1 has no checkpoint body (V1:714). Genesis zero sentinel at 64 B is the D140 widening of V1's 32-zero-byte sentinel.
Byte consequence: +64 bytes per checkpoint body; first checkpoint body carries 64 zero bytes. Which "previous checkpoint root" a body carries (root of the tree before this day's leaf is appended, since the tree root includes this day) is not stated; NEEDS a sentence in the spec, and TV G4 (TV:74-75) needs it fixed to be reproducible.

### D-21 CHECKPOINT BODY FIELD SET — NEEDS

Source: ADD:86-113 (items 8, 9), marked [P] in source. Adopted: LED-DRAFT:192-199.
Adopted field set "at minimum": `format_version`, `hash_alg`, `log_id`, `epoch_day`, `day_root`, `day_tree_size`, `checkpoint_root`, `checkpoint_tree_size`, `prev_checkpoint_root`, `registry_root`, `registry_size`, `close_timestamp_utc`, `ml_dsa_key_id`, `slh_dsa_key_id`, `ml_dsa_alg`, `slh_dsa_alg`. LED-DRAFT:198-199: "This ruling fixes WHAT is present, not HOW it is serialized."
Why NEEDS: "at minimum" is not a closed field set, and a frozen body needs an exact list, order, types and widths. v1 has no checkpoint body to read (V1:714). The only v1 sources are the receipt body table (V1:191-212) and conventions (V1:89-113). Items to settle: whether `canon_spec_digest` is in the body (v1 binds it, V1:194; GEN:71 lists it as a genesis field); `close_timestamp_utc` type; `registry_size` and tree-size widths; whether a `sig_ctx` field is carried (D-1); whether `checkpoint_digest` is listed in the transmitted object (D151 §4 lists it).
Byte consequence: this ruling is the checkpoint body. `format_version` is `u32` in D151 (`LED:3325`) but `u16` in V1:193; D151 governs v2.

### D-22 CLOCK SKEW AND FUTURE TIMESTAMPS — PREPARED (2 hours as recorded)

Source: ADD:116-135. Adopted: LED-DRAFT:201-208.
Question (ADD:120-121): "what does a verifier do when close_timestamp_utc is ahead of its own clock?"
PREPARED RULING as adopted: reject a close timestamp more than 2 hours in the future relative to verifier local time; within 2 hours accept and record the skew; never treat a timestamp beyond the anchored block time as proven creation time. (ADD:123 proposed 24 hours; adopted value is 2.)
Evidence: GEN:101 "Clock skew beyond 2 hours causes rejection per D-22." V1:544: "Time. `signed_at` is the issuer's claim. The anchor establishes only that the sealed receipt existed no later than the anchoring block." V1:372: v1 "needs no trusted clock to decide revocation"; D-22 is the first rule that depends on the verifier's clock.
Byte consequence: none on the wire.
Residual: TV:128 still says 24h; update to 2h. LED-DRAFT:207-208 "Two hours is generous for NTP-level skew on a daily cadence" is an unmeasured statement. The verdict for a rejected timestamp (INVALID or UNKNOWN) is not stated.

### D-23 KEY CUSTODY — PREPARED (option B as recorded)

Source: ADD:138-155. Adopted: LED-DRAFT:210-222; ceremony GEN:75-114.
PREPARED RULING as adopted: ML-DSA-87 key on the server, SLH-DSA-SHA2-256s key on the laptop (laptop online 24/7 per founder); keys never on the same host; only the 64-byte `checkpoint_digest` crosses the tunnel; laptop unreachable means PENDING-COSIGN, never anchored; no ML-DSA-only fallback; YubiKey cannot hold either key (GEN:118-119).
Evidence: D151 §1 (`LED:3310-3313`): "Separate keys, separate custody. A checkpoint is invalid unless both verify." V1:41: custody is out of scope of the wire format. The host facts (which machine holds which key, tunnel address 10.77.0.2, GEN:91) are founder statements; nothing in the repo can show them.
Byte consequence: none. The registry records a custody label per key (V1:347 `custody`).
Residual: D-5 requires a dual-signed checkpoint every UTC day; PENDING-COSIGN days are a visible gap. That conflicts with "contiguous" (G-3). GEN:104-108 power settings and G-3 are operational. The YubiKey statement is external fact, verify against vendor documentation.

### D-24 VERIFIER TRUST ANCHOR — CRITICAL — PREPARED (see G-4 for what is anchored)

Source: ADD:213-236. Adopted: LED-DRAFT:224-232.
Question (ADD:216-221): tree consistency proves growth relative to a trusted root, not that the root is real.
PREPARED RULING: a verifier MUST verify the Bitcoin anchor before reporting VALID; chain verified without an anchor check is UNANCHORED, the maximum verdict.
Evidence: v1 already refuses without anchor. V1:540: "A signature without an inclusion proof into an anchored checkpoint is not a receipt." V1:541 as D-10. V1:39: the verifier "obtains Bitcoin block headers from a source it chooses". RCF:254-255: "Full chain verifies but anchor NOT checked: Receipt verdict: UNANCHORED. Never VALID. Per D-24."
Byte consequence: none in the object. Clarification for the spec: the cap applies when the anchor check is not performed. A verifier holding an upgraded `.ots` proof plus block headers can perform it without a network, so "offline verification caps at UNANCHORED" (LED-DRAFT:229) is true only without a header source.
Residual: G-4(a), what the anchor commits to, decides what "verify the anchor" proves about the body.

### D-25 SIGNER EQUIVOCATION POLICY — PREPARED

Source: ADD:239-260. Adopted: LED-DRAFT:234-240.
Question (ADD:243-244): "two distinct checkpoint roots exist for the same epoch_day, both validly signed by the same keys. What does a verifier do?"
PREPARED RULING: compromise indicator; INVALID for both; flag both keys; record both roots and both signatures; never pick silently.
Evidence: V1:290 "Two leaves with the same `epoch_day` are forbidden." V1:553 `E_CHECKPOINT_ORDER`. Detection depends on D-24 (ADD:256-257). Local storage cannot hold the second root today: `models/anchors.py:74` `UniqueConstraint("epoch_day")` on `epoch_anchors`; `scripts/anchor_epoch.py:17` exit 4 "already anchored -- this epoch_day already has a row". The event record needs its own table.
Byte consequence: none in the object.
Consequence to state: under this rule, anyone able to produce a second validly signed root for a day also turns the genuinely anchored checkpoint INVALID. That is the adopted behaviour; the founder should confirm it is intended.

---

## 2. Gaps not covered by D-1..D-25 or Section 9

| Id | Gap | What it needs |
|---|---|---|
| G-1 | Anchor construction for a 64-byte root. V1:532: "whose file-hash operation is SHA-256 and whose file digest is exactly `checkpoint_root`". `anchors_ots.py:64-65` `ROOT_HEX_LEN = 64`, `ROOT_BYTES = 32`; `anchors_ots.py:430` `DetachedTimestampFile(OpSHA256(), timestamp)`. M4: installed OTS file-hash ops are sha1, ripemd160, sha256 only. RCF:173 plans "a file containing the canonical checkpoint root bytes", i.e. the OTS digest would be SHA-256 of those 64 bytes (RCF:201-214 proposes an exemption clause for OTS SHA-256). | Founder ruling on the anchored value: (a) SHA-256 of the 64-byte value, with the exemption clause accepted into the spec (D140 §5 `LED:3095-3097` already accepts Bitcoin's internal SHA-256); or (b) another construction. External fact, verify: which file-hash ops the OpenTimestamps format permits (`ots info` output, RCF:207). |
| G-2 | D-3 vs `CHECKPOINT_DOMAIN`. DRAFT:92 says `CHECKPOINT_DOMAIN` is "Unchanged and fixed for the log lifetime" (V1:627 says the same of the v1 log). D-3 replaces the checkpoint leaf preimage with `HARMOS/CKPT/v2`. Also open: tag terminator (D-3 none, v1 NUL), the `entry` byte encoding for checkpoint and registry leaves, and whether the 0x00 leaf prefix is added to the checkpoint leaf (v1 had none, V1:292-295). | Ruling: does `CHECKPOINT_DOMAIN` survive in v2, and exact leaf preimages for the three trees. Then TV G1 vectors. |
| G-3 | D-5 contiguity vs D-23 gaps (LED-DRAFT:217 "Missed days are recorded as visible gaps, not silently skipped") and GEN:58-59 genesis day. | Ruling: when a day cannot be dual-signed, is its leaf appended and marked, or is the day absent from the checkpoint tree? |
| G-4 | D-19/D-24 completeness. (a) What the anchor commits to: v1 `checkpoint_root` (V1:299 item 6, :532); DRAFT:86 step 8 says only "the Bitcoin anchor proof to block height". The body fields from D-4, D-19, D-20 are covered by `checkpoint_digest`, not by `checkpoint_root`. (b) Registry trust root: V1 §6.5 mechanism absent from DRAFT §5. | Founder rulings on (a) and (b); negative vector in TV G5. |
| G-5 | Receipt-level signature policy in v2. DRAFT:12-23 and D151 specify dual signatures on checkpoints only; V1 receipts carry one ML-DSA-87 signature (V1:204, 444). | Founder statement: v2 receipts stay ML-DSA-87 only, or also carry SLH-DSA (29,792 B per receipt). Needed for Section 9 items 6 and 7. |
| G-6 | v1 elements the v2 draft does not mention: error-code table and exact verdict lines (V1:635-703), `canon_spec_digest` binding (V1:194), cosignature slot (V1:246-253), proof descriptor (V1:394-434), `prev_receipt_hash` (V1:203), registry-head receipts (V1:383-390), log audit (V1:546-558). | Founder: keep, change or drop each; v2 error table needed for TV G8. |
| G-7 | Document drift to correct before any freeze: TV:128 (24h, now 2h); DEC:157-166 depth 64 vs adopted 40; DEC/ADD "RULING:" blanks; DRAFT:9 "v1 remains normative for any format_version = 1 object" vs D-11; LED "Current State" block not replaced (`LED:3731-3733`); LED-DRAFT D-numbers. | Editorial, after founder rulings. |

---

## 3. Section 9 items 1-34

Tag in brackets is the DRAFT tag. "READ" = what v1 holds on disk. All V1 quotes are from `harmos-backend/docs/WIRE_FORMAT.md`.

### A. Encoding foundation

1. Canonical serialization [READ] — READ-CLOSED.
 V1:88-95 (§3.1): "Every object has exactly one valid encoding." "Fields appear in the fixed order given in this document's tables. There are no field names, tags or separators in the encoding." Not CBOR and not TLV: the only matches for CBOR in the repo outside the draft are incidental (`mldsa87_kat.json`, `uv.lock`). Code differs from the spec: `merkle.py:748-756` `canonical_json_bytes` (sorted keys, compact separators, ASCII) is used for manifests and batches. V1:17 governs: "Where it disagrees with any implementation, the document governs and the implementation is defective."
 Carry-forward note: D-15 needs the V1 binary rules implemented in TypeScript; no TypeScript encoder exists.

2. Field order, presence, optionality, unknown fields [READ] — READ-CLOSED.
 V1:89 fixed table order; V1:90: "Every field is required. There are no optional fields."; V1:94: "Bytes remaining after the last field are an error (`E_TRAILING_BYTES`), not padding."; V1:95; V1:166: "it MUST reject any key that does not appear in the corresponding table of this document (`E_UNKNOWN_FIELD`)". D-9 extends this to v2.

3. Integer encoding [READ] — READ-CLOSED.
 V1:91: "Integers are unsigned, fixed-width and big-endian. There are no floating-point values anywhere. There are no booleans." Types V1:99-111: `u8`, `u16`, `u32`, `u64`; `bytes(N)` is a `u32` length then bytes, length must equal N (V1:105-106); V1:113: "Fixed-length byte fields carry a length prefix even though the length is fixed." D151 §4 uses `u32` for `format_version` (`LED:3325`), v1 uses `u16` (V1:193); D151 governs v2.

4. Text encoding and normalization [READ/DECIDE] — PREPARED.
 READ: V1:93 and charsets V1:108-109 (D-17). DECIDE: D-17.

5. Limits [DECIDE] — PREPARED. D-7. v1 limits V1:216, 229, 233, 244.

### B. Object schemas

6. Receipt v2 object [READ+DECIDE] — NEEDS.
 READ: V1:191-212 lists 20 signed-body fields: `format_version` u16, `canon_spec_digest` bytes32, `log_id` bytes32, `receipt_id` u64, `receipt_type` token(≤64), `issuer_id` token(≤255), `signed_at` u64, `salt` bytes32, `content_hash` bytes32, `hash_alg` token(≤64), `prev_receipt_hash` bytes32, `sig_alg` token(≤64), `sig_ctx` token(≤255), `key_id` bytes32, `registry_ref.tree_size` u64, `registry_ref.root` bytes32, and the four `proof_descriptor` fields. Status column in V1 marks most as IN BUILD (V1:19: "IN BUILD means this document defines the element and the implementation does not yet contain it").
 DECIDE: D140 widens digest fields to 64 B (`LED:3079-3080`, "every digest in a HARMOS object moves to SHA-512"; `LED:3099-3102` names fixed `bytes32` fields and the 88-byte sentinel). Not decided by any D-ruling: receipt signature policy (G-5), disposition of `sig_ctx` (D-1), `proof_descriptor` widths (`vk_sha256` and `srs_sha256` pin file hashes, which D140 §6 implies move to SHA-512 but does not say).
 NEEDS: G-5 statement; then the field list.

7. Receipt digest construction [READ] — READ-CLOSED.
 V1:267-271: `receipt_digest = SHA-256( RECEIPT_DOMAIN || u32(len(signed_body)) || signed_body || u32(4627) || signature )`; V1:123 `RECEIPT_DOMAIN` is `harmos/receipt/v1` followed by 0x00, status IN BUILD. V1:273: "The receipt digest covers the signature." Code differs: `merkle.py:290` `DOMAIN_RECEIPT = b"harmos/receipt/canonical/v1\x00"` and `merkle.py:798` use a different domain string and a canonical-JSON body. V1:17 governs.
 Carry-forward note: v2 text of the domain and the SHA-512 widening are drafting items; the `signature` term depends on G-5.

8. Checkpoint body v2 [READ+DECIDE] — NEEDS.
 READ: none exists. V1:714: "Format version 1 has no operator signature over the checkpoint. A checkpoint's authenticity rests on its anchor alone." V1:292-295 defines only the checkpoint leaf. DECIDE: D-21 (field set "at minimum"), D-18 (detached), D-20, D-19, D-4.
 NEEDS: exact list, order, types, widths (see D-21).

9. Day-close / epoch metadata [READ+DECIDE] — PREPARED.
 READ: nothing is signed at day close in v1; V1:285 item 7 (day tree built once after UTC day end); `scripts/anchor_epoch.py:7`: "--epoch-day defaults to yesterday in UTC; today's epoch is not sealed." DB-only metadata in `models/anchors.py:83-91` (`merkle_root`, `root_domain`, `receipt_count`, `leaf_set_digest`) is not wire format. DECIDE: D-4 (signed close timestamp), D-21 (what is in the body), D-5.

10. Registry entry schema [READ+DECIDE] — NEEDS.
 READ: V1:340-350, nine fields: `registry_format` u16, `key_id` bytes32, `sig_alg` token(≤64), `pubkey_hex` bytes(2592), `valid_from_tree_size` u64, `custody` token(≤255), `status` u8 (1 ACTIVE, 2 REVOKED), `revoked_at_tree_size` u64 (`0xFFFFFFFFFFFFFFFF` when ACTIVE), `reason` text(≤1024). Rules V1:354-361.
 DECIDE: D151 (`key_id` 64 B SHA-512 of raw key), D-13 (algorithm id), D-8 (status). SLH-DSA public key is 64 bytes (DRAFT constants, TV:27; KATPLAN:29 "Verify against provider"), ML-DSA-87 2,592 (`merkle.py:272`), so `pubkey` needs a per-algorithm length rule.
 NEEDS: D-8 items (1)-(4); per-algorithm key length rule.

### C. Identity, domain separation, time

11. `log_id` derivation [READ] — READ-CLOSED.
 V1:329: `log_id = SHA-256( LOG_ID_DOMAIN || canonical(genesis_statement) )`; `LOG_ID_DOMAIN` is `harmos/log-id/v1` + 0x00 (V1:127, IN BUILD); genesis statement fields V1:316-326. Ledger 28.3, `LED:1666`: "log_id = SHA-256(LOG_ID_DOMAIN ‖ canonical(genesis)) | reproducible". No value exists: V1:726 "have not been produced or published". v2 consequence (D140): SHA-512 and 64-byte widths.

12. `CHECKPOINT_DOMAIN` exact bytes [READ] — NEEDS.
 READ: V1:125, 131-135: 27 bytes `68 61 72 6d 6f 73 2f 65 70 6f 63 68 2f 63 68 65 63 6b 70 6f 69 6e 74 2f 76 31 00` (`harmos/epoch/checkpoint/v1` + 0x00). `epoch.py:67`: `CHECKPOINT_DOMAIN: bytes = b"harmos/epoch/checkpoint/v1\x00"`. Doc and code agree (27 bytes, M5). TV-02 hex (V1:577) decodes to the same 27 bytes.
 NEEDS: G-2. The READ part is closed; whether v2 keeps this constant is the open ruling.

13. Per-tree domain separation [READ/DECIDE] — PREPARED. READ: V1:281, 292-295, 377 and §5.5. DECIDE: D-3.

14. `epoch_day` encoding, width, origin [READ] — NEEDS.
 READ, three records:
 - Spec: V1:226 `u64`, "`floor(signed_at / 86400)`"; V1:293-295 `u64(epoch_day)`, "The preimage is 27 + 8 + 32 = 67 bytes."
 - Code: `epoch.py:585` `epoch_day.to_bytes(4, "big")`, so the preimage is 27 + 4 + 32 = 63 bytes; `merkle.py:1428` `epoch_day.to_bytes(8, "big")` in `_batch_root`; `models/anchors.py:84` `epoch_day` `Integer`.
 - Script: `scripts/anchor_epoch.py:88-92` YYYYMMDD integer.
 V1:715-717 (§13 item 5) already flags: "the `u64` encoding of `epoch_day` in the checkpoint leaf preimage" must be confirmed against the implementation. Origin per D-4: 1970-01-01 UTC.
 NEEDS: width ruling for v2 (V1 says u64; code says 4 bytes; D-4 fixes origin only), and which representation the anchoring pipeline uses (YYYYMMDD vs days since 1970).

15. Day boundary [DECIDE] — PREPARED. D-4.

16. Empty-day policy [DECIDE] — PREPARED. D-5 (reverses V1:285, `epoch.py:16-18`). Empty root value: derive; do not record here.

17. Duplicate digest policy [DECIDE] — PREPARED. D-6.

### D. Proofs and anchoring

18. Inclusion proof wire encoding [READ] — READ-CLOSED.
 V1:223-234 (§4.3): `receipt_id` u64, `epoch_day` u64, `day_leaf_index` u64, `day_tree_size` u64, `day_path` `list<bytes32>(≤64)`, `day_root` bytes32, `checkpoint_leaf_index` u64, `log_tree_size` u64, `checkpoint_path` `list<bytes32>(≤64)`, `checkpoint_root` bytes32. V1:229: "RFC 6962 audit path, leaf to root". Algorithm V1:525 "RFC 9162 §2.1.3.2". V1:542: "No proof is valid unless it states the receipt ID, the leaf index and the tree size." v2: `bytes32` becomes `bytes64`, caps per D-7 (40).

19. Consistency proof wire encoding [READ] — NEEDS.
 READ: v1 defines no wire encoding for consistency proofs. It cites only the algorithm: V1:298 and V1:554 (`E_CONSISTENCY`, RFC 9162 §2.1.4.2) and vector TV-25 (V1:600). Code: `epoch.py:483` `consistency_path` and `:509` `verify_consistency` handle lists of hex strings. V1:729 (§13 item 12): the document does not say where proofs are published.
 NEEDS: a v2 encoding. Evidence-based starting point (a proposal, not a source value): same pattern as inclusion paths, old size, new size, `list<bytes64>(≤40)`. Day trees get none (D149, DRAFT:45-47).

20. Anchor payload OP_RETURN byte layout and size [READ] — NEEDS.
 READ: v1 defines no HARMOS OP_RETURN layout. `harmos-backend/THREAT_MODEL.md:38` (T26): "The daily root is, via an OpenTimestamps OP_RETURN transaction"; `docs/ZK_AND_PQC_ARCHITECTURE.md:141`: "the **epoch Merkle root** ... is embedded in a Bitcoin transaction output as an **`OP_RETURN`**. Bitcoin records the root and nothing else."; `anchor_epoch.py` only submits to two OTS calendars (`anchors_ots.py:66` `MIN_CALENDARS = 2`). The calendar, not HARMOS, builds the on-chain transaction.
 NEEDS: G-1.

21. OTS proof container format [READ] — NEEDS.
 READ: V1:244 `anchor` is `bytes(≤65536)`, "serialized OpenTimestamps detached timestamp"; V1:532 file-hash op SHA-256, digest exactly `checkpoint_root`; `anchors_ots.py:429-431` `DetachedTimestampFile(OpSHA256(), timestamp).serialize(context)`; bare timestamp note `anchors_ots.py:80-83`; `models/anchors.py` `proof_format String(24)`.
 NEEDS: G-1 (v1 digest is 32 B; v2 root is 64 B; M4).

22. Calendar policy, reorg threshold [DECIDE] — PREPARED. D-14. v1 evidence: two-calendar minimum `anchors_ots.py:66`, V1:479.

### E. Signatures and keys

23. Signature context string [READ/DECIDE] — PREPARED. D-1. READ: V1:205, 457, 500; `merkle.py:296-299, 1646, 1770, 1942`.

24. Deterministic vs hedged [DECIDE] — PREPARED. D-2.

25. Algorithm identifiers / OIDs / provider pins [DECIDE] — NEEDS. D-13.

26. Signature envelope [READ/DECIDE] — PREPARED. D-18. READ: V1:185, 444-447, 449-466.

27. Key lifecycle [DECIDE] — NEEDS. D-8.

### F. Verifier behaviour

28. Unknown version/algorithm [DECIDE] — PREPARED. D-9.

29. Verdict taxonomy [DECIDE] — PREPARED. D-10.

30. Handling of a v1 object [DECIDE] — NEEDS. D-11 (conflicting ledger records, measurement).

### G. Reconciliation and confirmation

31. F38 fingerprint-width defect [RECONCILE] — PREPARED (reconciliation recorded; F38 stays OPEN).
 Record A, ledger F38, `LED:238`: "KeyFingerprint rejects any fingerprint that is not 16 lowercase hex characters, while an ML-DSA-87 public key hashes to 64 hex. ... A fingerprint representation narrower than the hash it names. ... lib/merkle.py KeyFingerprint | none | OPEN". `LED:2018`: "F38 stays OPEN and is tracked separately". `LED:54` top blocker 3.
 Record B, code: `merkle.py:278` `FINGERPRINT_HEX_LEN: typing.Final = 16`; `merkle.py:320` `FINGERPRINT_PATTERN = re.compile(r"[0-9a-f]{16}")`; `merkle.py:613-632` "First 16 hex characters of SHA-256 over the domain-tagged public key", `hashlib.sha256(DOMAIN_FINGERPRINT + raw)`; migration `0008_genesis_epoch.py` `fingerprint String(16)`.
 Record C, spec: V1:206 `key_id` bytes32 "SHA-256 of the raw 2,592-byte public key, with no prefix"; V1:446 `fingerprint` "MUST equal `key_id`".
 Record D, v2: D151 §4 (`LED:3329`): "ml_dsa_key_id: bytes64, SHA-512 of raw ML-DSA public key".
 Reconciliation: v2 key ID is fixed by D151 and does not depend on the code fix. The code does not match V1 either (16 hex, domain-prefixed, vs 64 hex, unprefixed). F38 is a T3 defect (`merkle.py`) and remains OPEN until a founder-approved fix; nothing in this file closes it.

32. Genesis v2 confirmation [DECIDE] — NEEDS. D-12.

33. Cross-language encoder agreement [DECIDE+TEST] — NEEDS. D-15 ruling prepared; TEST not started (no vector generator, no TS encoder).

34. Test vector publication format [DECIDE] — NEEDS. D-16 (path).

---

## 4. Summary table

Section 9 items:

| Item | Status | Evidence pointer |
|---|---|---|
| 1 Canonical serialization | READ-CLOSED | V1:88-95; merkle.py:748-756 (differs) |
| 2 Field order, presence | READ-CLOSED | V1:89-95, 166 |
| 3 Integer encoding | READ-CLOSED | V1:91, 99-113; LED:3325 |
| 4 Text encoding | PREPARED | V1:93, 108-109; D-17 |
| 5 Limits | PREPARED | D-7; V1:216, 229, 233, 244 |
| 6 Receipt v2 object | NEEDS | V1:191-212; G-5 |
| 7 Receipt digest | READ-CLOSED | V1:267-275; merkle.py:290 (differs) |
| 8 Checkpoint body | NEEDS | V1:714; D-21 |
| 9 Day-close metadata | PREPARED | V1:285; D-4, D-21; anchor_epoch.py:7 |
| 10 Registry entry | NEEDS | V1:340-361; D-8, D-13 |
| 11 `log_id` | READ-CLOSED | V1:329, 726; LED:1666 |
| 12 `CHECKPOINT_DOMAIN` | NEEDS | V1:131-135; epoch.py:67; G-2 |
| 13 Per-tree separation | PREPARED | D-3; V1:281, 292-295, 377 |
| 14 `epoch_day` width | NEEDS | V1:226, 293-295; epoch.py:585; anchor_epoch.py:88-92 |
| 15 Day boundary | PREPARED | D-4; V1:226, 279 |
| 16 Empty-day policy | PREPARED | D-5; V1:285; epoch.py:16-18 |
| 17 Duplicate policy | PREPARED | D-6; V1:280; epoch.py:163-166 |
| 18 Inclusion proof encoding | READ-CLOSED | V1:223-234 |
| 19 Consistency proof encoding | NEEDS | absent in V1 (V1:298, 554, 729) |
| 20 Anchor payload | NEEDS | no HARMOS layout; G-1; M4 |
| 21 OTS container | NEEDS | V1:244, 532; anchors_ots.py:429-431; G-1 |
| 22 Calendar and reorg policy | PREPARED | D-14; V1:479, 535 |
| 23 Signature context | PREPARED | D-1; V1:205, 457; merkle.py:296-299 |
| 24 Deterministic vs hedged | PREPARED | D-2; V1:275, 457; M1, M3 |
| 25 Algorithm ids, OIDs, pins | NEEDS | D-13; V1:204; CBOM.json:185 (unverified) |
| 26 Signature envelope | PREPARED | D-18; V1:185, 444-466 |
| 27 Key lifecycle | NEEDS | D-8; V1:348, 372; LED:1631 |
| 28 Unknown version/algorithm | PREPARED | D-9; V1:617 |
| 29 Verdict taxonomy | PREPARED | D-10; V1:541; RCF:221-258 |
| 30 v1 object handling | NEEDS | D-11; LED:21-22, 3103-3105 |
| 31 F38 reconciliation | PREPARED | LED:238; merkle.py:278, 320, 613-632; V1:206; LED:3329 |
| 32 Genesis v2 confirmation | NEEDS | D-12; LED:21-22, 3106; V1:726 |
| 33 Cross-language agreement | NEEDS | D-15; verifyProof.ts:4-6, 14, 104; V1:569 |
| 34 Vector publication | NEEDS | D-16 (path); tests/vectors/ |

Counts, Section 9 (34 items): READ-CLOSED 6, PREPARED 14, NEEDS 14.
All 19 items with a READ component (11 pure READ, 8 READ+DECIDE or READ/DECIDE) had the v1 value, or its absence, read and quoted above. Items 12, 14, 19, 20, 21 are NEEDS because the read produced a conflict or an absence, not because the read is unfinished.

D-rulings (25): PREPARED 19, NEEDS 6.

| D | Status | NEEDS, exactly |
|---|---|---|
| D-1 CRITICAL | PREPARED | residual: SLH-DSA provider context support (KAT) |
| D-2 CRITICAL | PREPARED | residual: provider exposing deterministic mode for KAT |
| D-3 CRITICAL | PREPARED | residual: G-2 |
| D-4 | PREPARED | type of `close_timestamp_utc` (item 8) |
| D-5 | PREPARED | G-3 |
| D-6 | PREPARED | none |
| D-7 | PREPARED | TV to name depth 40 |
| D-8 | NEEDS | supersede V1:372 and LED 28.1; status values; unit; FLAGGED reporting |
| D-9 | PREPARED | v2 error table (G-6) |
| D-10 | PREPARED | confirm RCF:221-258 mapping; UNKNOWN trigger; label vs ASK UNKNOWN |
| D-11 | NEEDS | Section 7 measurement; fate of 2 canon receipts; amend D140 §7 |
| D-12 | NEEDS | same measurement; confirmation |
| D-13 | NEEDS | verified SLH-DSA OID (external); name-or-OID rule; provider pins |
| D-14 | PREPARED | REORGED detection rule |
| D-15 CRITICAL | PREPARED | scope of G9 for signatures and anchors; vector suite |
| D-16 | NEEDS | fixed repo path |
| D-17 | PREPARED | whether v2 keeps ASCII charsets |
| D-18 | PREPARED | whether V1 §8 envelope fields survive |
| D-19 CRITICAL | PREPARED | G-4 rulings (bypass not closed by D-19 alone) |
| D-20 | PREPARED | which root `prev_checkpoint_root` holds |
| D-21 | NEEDS | exhaustive field list, order, types, widths |
| D-22 | PREPARED | update TV:128; verdict for rejected timestamp |
| D-23 | PREPARED | G-3 |
| D-24 CRITICAL | PREPARED | G-4(a) |
| D-25 | PREPARED | confirm intended effect on the anchored checkpoint; event table |

The six critical-path rulings (D-1, D-2, D-3, D-15, D-19, D-24) all have a prepared option. None of the six is free of residual work: D-3 needs G-2, D-19 and D-24 need G-4, D-15 needs scope and a suite, D-1 and D-2 need provider KAT.

---

## 5. Freeze acceptance criteria (`TV:140-147`, verbatim) and status

```
## Acceptance criteria for freeze

1. Every group G1 through G9 passes.
2. Both languages agree on every vector.
3. Every digest re-derived by a second independent tool (E2).
4. A third party can re-run the suite without HARMOS internals.
5. All 25 rulings recorded with ledger D-numbers.
6. All Section 9 READ items closed with file and line evidence.
```

| # | Met? | Why |
|---|---|---|
| 1 | NOT MET | TV:3: "Values are not yet generated." No `emit_vectors.py`; V1:602: "The freeze tag MUST NOT be created while any of TV-05 to TV-25 is VECTOR-PENDING." G2 and the byte-level parts of G3-G5, G7 are blocked on items 12, 14, 19-21 and 8 |
| 2 | NOT MET | No TypeScript canonical encoder; `verifyProof.ts` verifies SHA-256 Merkle paths only |
| 3 | NOT MET | No v2 digest has been derived. E2 is defined at `QUALITY_GATE.md:27`. The empty-tree root and `canon_spec_digest` are derived at freeze |
| 4 | NOT MET | No published suite |
| 5 | PARTIAL | D153 adopts all 25 by reference (`LED:3361`); no per-ruling D-numbers; RULING fields blank; six rulings have NEEDS above (D-8, D-11, D-12, D-13, D-16, D-21) |
| 6 | NOT MET until recorded | This file supplies file:line evidence for the READ parts of all READ items, but nothing is recorded in the ledger, and items 12, 14, 19, 20, 21 are unresolved after reading |

Other freeze gates in the drafts that are not met: no SLH-DSA provider (M2; `KATPLAN:251-267` checklist unticked), `GEN:163-176` gate list unticked, DRAFT §8 steps 2-4 not started.

---

## 6. Evidence index (files read for this document)

`docs/collab/laptop-drafts/`: WIRE_FORMAT_V2_DECISIONS.md, _ADDENDUM.md, _DRAFT.md, _TEST_VECTORS.md, GENESIS_AND_INVESTOR_DEMO.md, LEDGER_ENTRIES_DRAFT.md, RECEIPT_CONTENT_FINAL.md, D83_PROVIDER_KAT_PLAN.md. `harmos-backend/docs/WIRE_FORMAT.md` (read in full). `HARMOS_MASTER_LEDGER_v1.6.md` (D83, D95, D98, D140, D149-D151, D153, F38, 28.1, 28.3, Current State). `harmos-backend/src/harmos/lib/epoch.py`, `anchors_ots.py`, `receipt.py`, `models/anchors.py`. `merkle.py` (T3): grep for constants and function names and the cited lines only (278-301, 613-632, 748-756, 1360-1368, 1415-1445, 1573-1590, 1646, 1770, 1936-1956).

Line-number basis: every `merkle.py` and `epoch.py` line number in this file is at git HEAD `8df0c1c` (checked with `git show HEAD:<path>`). While this file was written, other sessions had uncommitted edits in the working tree (`git diff --stat`: `merkle.py` +40 lines, with a 19-line insertion near line 246 that shifts later lines; `epoch.py` +14 lines near line 567, adding `log_inclusion_path`; also `api/v1/router.py`, `config.py`, `ask_pipeline.py`, and new `api/v1/trees.py`, `services/trees_service.py`). I did not read those edits beyond the `merkle.py` and `epoch.py` diffs. The `merkle.py` diff replaces the two swallowing handlers `_record` and `_record_time` with a raised `TelemetryError`; nothing in it changes a value cited here. If those files are committed before the freeze, re-check the cited lines. Ledger line numbers are for the working-tree file; entries up to line 3603 are committed, F49/F50 (line 3604 onward) are uncommitted. `harmos-backend/scripts/anchor_epoch.py` (docstring, lines 88-104), `migrations/versions/0008_genesis_epoch.py`, `tests/test_pq_kats.py` (header), `harmos-frontend-v2/src/lib/verifyProof.ts` (header and hash calls), `docs/CBOM.json` (OID lines), `harmos-backend/THREAT_MODEL.md` (T5, T26, T33), `docs/collab/QUALITY_GATE.md`, `docs/collab/PROJECT_STATUS_AUDIT.md`. No `.env` file was opened and no environment value was printed.

## 7. Commands the founder (or an authorized session) runs to close the NEEDS that are measurements

These are named, not run (C22: the founder executes). None changes state.

1. Existing receipts and canon status (D-11, D-12, item 30, 32). The table and column come from migration `0008_genesis_epoch.py`; the database path is not stated here:
   `sqlite3 <harmos db> "select canon_status, count(*), min(id), max(id) from execution_receipts group by 1;"`
   and `"select * from genesis_epoch;"`. Record: count per `canon_status`, which receipt ids are canon, whether any has a non-empty `key_fingerprint` and a full `pqc_signature_hex`. (Column names `canon_status`, `key_fingerprint`, `pqc_signature_hex` are quoted from migration 0008; the primary-key column name is unverified.)
2. SLH-DSA provider discovery (D-1, D-2, D-13, item 24, 25): the five commands at `KATPLAN:93-99`, run on the server.
3. Deterministic mode for ML-DSA-87 (D-2): re-run M1 against any candidate provider and record whether a deterministic or fixed-randomness parameter exists.
4. OpenTimestamps accepted file-hash ops (G-1): `ots info` output (RCF:207) and the format specification; M4 covers the installed Python library only.
5. SLH-DSA-SHA2-256s OID (D-13): the NIST registry entry; record the value and its source.
6. Empty-tree root (D-5): derive on the server with two tools (`sha512sum` on empty input and Python `hashlib`) at freeze time; do not hardcode it in the spec.
