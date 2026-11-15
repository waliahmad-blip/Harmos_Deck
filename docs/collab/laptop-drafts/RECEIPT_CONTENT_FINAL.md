# RECEIPT_CONTENT_FINAL.md — Receipt 15, Genesis Day

Status: DECK IS FINAL. NO DECK EDITS. Receipt text ready for freeze.
Document claim status: UNTESTED.
Nothing hashed. Nothing anchored.

Provisional confirmed from slide 1: 63/915,788
Rulings in force: D-1 through D-25. D-7 depth 40. D-22 tolerance 2h.
D-23 option B, server + laptop, laptop online 24/7.

=====================================================================
## 0. FREEZE ORDER — deck is final
=====================================================================
The deck is final. Do not edit it. Do not rename it. Do not re-save it.
Do not re-export it after hashing. Any byte change changes the digest.

1. Take the exact final file:
   HARMOS_Anchor_Pitch_Deck.pdf
2. Compute SHA-512 of that exact file.
3. Re-derive the digest with a second independent tool (E2).
4. Freeze the receipt text below. Fill every placeholder.
5. Close the gates in section 8.
6. Dual-sign, then anchor.

If the PDF is altered after hashing, the receipt is invalid. A new digest
requires a new receipt.

=====================================================================
## 1. RECEIPT TEXT — exact, to be frozen
=====================================================================

HARMOS.AI
Post-Quantum Trust Infrastructure for Autonomous Agents & Global Trade

HARMOS INC. / ANCHOR LEDGER
DON'T TRUST US – VERIFY US LIVE

USPTO Provisional #63/915,788

RECEIPT 15 · GENESIS DAY
Issuer: HARMOS Inc.
Founder: Wali Ahmad

DOCUMENT CLAIM STATUS: UNTESTED
Not independently verified. Not a security claim.

ARTIFACT
HARMOS_Anchor_Pitch_Deck.pdf
SHA-512: [128 hex characters, computed at freeze]

WHAT THIS RECEIPT PROVES
This receipt anchors the HARMOS seed pitch deck. It proves the document
existed no later than the Bitcoin block height shown below.

It does not attest to the truth of any claim inside the document.
The document's claims are UNTESTED. Anchoring is existence proof,
not endorsement and not validation.

"Post-quantum" refers to the HARMOS signature families. Bitcoin consensus
is not post-quantum.

PROOF
Day root:              [128 hex]
Checkpoint root:       [128 hex]
Checkpoint digest:     [128 hex]
ML-DSA-87 signature:   4627 bytes
SLH-DSA-SHA2-256s sig: 29792 bytes
ML-DSA key ID:         [128 hex]
SLH-DSA key ID:        [128 hex]
Registry root:         [128 hex]
Registry size:         [integer]
Bitcoin transaction:   [txid]
Block height:          [integer]
Confirmations:         [integer]
Anchor status:         [PENDING | SETTLED | REORGED]
Receipt verdict:       [VALID | INVALID | UNANCHORED | UNKNOWN]

VERIFY IT YOURSELF
1. Hash the PDF with SHA-512. Compare to the digest above.
2. Verify the day-tree inclusion proof to the day root.
3. Verify the checkpoint-tree inclusion proof to the checkpoint root.
4. Verify both signatures over the same checkpoint digest.
5. Verify registry inclusion for both key IDs at the stated registry size.
6. Open the Bitcoin transaction in any block explorer.
7. Verify the OpenTimestamps proof against a Bitcoin node.

No account. No permission. No HARMOS server required.

DEDICATION

To my wife and co-founder, Noorish Sabah — for her counsel, her labour,
and her trust when trust was scarce.

To my mother — I love you, and I miss you. Until we meet again in the
next life.

To the Muslim world: this was built among you, and it is for you. Built in
Pakistan, offered in the hope that it serves your knowledge, your dignity,
and your standing among nations.

إلى زوجتي وشريكتي في التأسيس، نوريش صباح: على مشورتكِ وجهدكِ وثقتكِ حين كانت الثقة عزيزة.

إلى أمي: أحبك وأشتاق إليك. إلى أن نلتقي في الحياة الآخرة.

إلى العالم الإسلامي: هذا العمل لكم. بُني في باكستان، ويُقدَّم إليكم رجاءَ أن يخدم علمكم وكرامتكم ومكانتكم بين الأمم.

=====================================================================
## 2. DEDICATION AUTHENTICATION — required
=====================================================================
The dedication is not decoration. If it sits outside the signed body,
anyone can replace it and both signatures still verify.

REQUIRED: the dedication is a field in the receipt object, and the receipt
digest covers it. Chain of authentication:

  dedication text
    -> inside receipt object
    -> receipt digest (SHA-512)
    -> day tree leaf
    -> day_root
    -> inside checkpoint body
    -> checkpoint_digest
    -> ML-DSA-87 AND SLH-DSA-SHA2-256s
    -> Bitcoin anchor

Field name: dedication
Type: UTF-8 string, NFC normalized, no BOM
Both language blocks in one field, English first, Arabic second.
Any alteration breaks the receipt digest and both signatures.

=====================================================================
## 3. CHARACTER AND ENCODING RULES — digest-bearing
=====================================================================
Per D-17. These are not cosmetic. Every one changes the digest.

- UTF-8, NO BOM. A BOM adds three bytes and changes everything.
- Unicode NFC normalization. Arabic diacritics must be composed, not
  decomposed. NFD and NFC produce different bytes for the same text.
- The dash in "DON'T TRUST US – VERIFY US LIVE" is an EN DASH (U+2013),
  matching slide 1. Not a hyphen, not an em dash.
- The apostrophe in DON'T is a STRAIGHT APOSTROPHE (U+0027). Not U+2019.
- The middot in "RECEIPT 15 · GENESIS DAY" is U+00B7.
- The em dash in the dedication is U+2014.
- Disable smart quotes and auto-formatting in whatever editor touches this
  text. Word processors silently substitute punctuation.
- Line endings: LF only. CRLF changes the digest.
- No trailing whitespace. No trailing blank lines beyond one final LF.

Freeze the exact bytes. Verify with a hex dump of the first and last 32
bytes before hashing.

=====================================================================
## 4. OPENTIMESTAMPS CONFIGURATION — verified
=====================================================================
Default calendars named by opentimestamps.org: Alice, Bob, Finney,
Catallaxy. Four named.

Client stamping endpoints, from the official client README:
  https://a.pool.opentimestamps.org
  https://b.pool.opentimestamps.org
  https://a.pool.eternitywall.com

Underlying calendars observed in verify output:
  https://alice.btc.calendar.opentimestamps.org
  https://bob.btc.calendar.opentimestamps.org
  https://finney.calendar.eternitywall.com

Catallaxy is named on the site; its URL was not verified. Do not guess it.

MINIMUM: the client requires at least TWO calendars to reply within five
seconds, or the timestamp is not created. Use all three endpoints.

WHAT GETS STAMPED: a file containing the canonical checkpoint root bytes.
Not the PDF. The PDF is already committed inside the day tree. Stamp the
checkpoint root, which commits to everything beneath it.

COMMANDS, run on the server:
  ots stamp checkpoint-root.bin
  ots info checkpoint-root.bin.ots
  ots upgrade checkpoint-root.bin.ots
  ots verify checkpoint-root.bin.ots

ALWAYS UPGRADE AND ARCHIVE. An upgraded proof is self-contained:
verification no longer depends on any calendar being reachable. Archive
the .ots file alongside the receipt, permanently.

VERIFICATION REQUIRES A BITCOIN NODE. A pruned node is sufficient. The
server already runs one at tip.

SOVEREIGNTY UPGRADE: run your own calendar with otsd. Public calendars are
free third parties. Your own removes that dependency and matches the
sovereignty claim. Public calendars remain a fallback.

COST: public calendars pay the Bitcoin fee for you. Your own calendar pays
it. One anchor batches every receipt of that day.

TIMING: confirmation takes hours, not minutes. Anchor at least one day
before any investor meeting.

=====================================================================
## 5. SHA-256-INTERNAL EXCEPTION CLAUSE — add to v2 section 1
=====================================================================
Two components use SHA-256 internally. Neither violates D140.
[STATUS 2026-11-16: item 1 approved in principle (Appendix J); the FIPS 205 internal-hash list is UNVERIFIED. Item 2 (OpenTimestamps) is G-1, NEEDS a founder ruling on the anchored value; this clause does not adopt it. Clause not yet added to WIRE_FORMAT v2.]

1. SLH-DSA-SHA2-256s uses SHA-256 as its FIPS 205 parameter set.
   Already recorded in D151 section 2.
2. OpenTimestamps uses SHA-256 internally for its commitment operations
   and file digest. Visible as "File sha256 hash:" in ots info.

Proposed clause for WIRE_FORMAT v2 section 1:

  D140 governs HARMOS object digests. Cryptographic components whose
  standardized parameter sets mandate SHA-256 internally are exempt:
  SLH-DSA-SHA2-256s (FIPS 205) and OpenTimestamps commitment operations.
  These are algorithm-internal, not HARMOS object digests. Every HARMOS
  object digest, key ID, tree node, and checkpoint digest remains SHA-512.

Without this clause your own audit will flag both as D140 violations.

=====================================================================
## 6. DISPLAY STATE MACHINE
=====================================================================
Document claim status is UNTESTED until independent evidence closes it.
Anchoring does not change that status.

Before anchor:
  Receipt verdict: UNANCHORED
  Anchor status: none
  Block height: not shown
  The word "permanent" MUST NOT appear.

Anchor submitted, fewer than 6 confirmations:
  Receipt verdict: UNANCHORED
  Anchor status: PENDING
  Block height: shown, labelled pending
  "permanent" MUST NOT appear.

6 or more confirmations, full chain verified, anchor checked:
  Receipt verdict: VALID
  Anchor status: SETTLED
  Block height: shown
  Existence claim permitted, bounded by block height.
  Document claim status remains UNTESTED.

Root leaves canonical chain:
  Receipt verdict: INVALID
  Anchor status: REORGED
  Re-anchor required.

Calendar unreachable but root on-chain:
  Anchor status UNCHANGED. Retrieval-degraded flag set.
  Must NOT render as INVALID. Per D-14.

Full chain verifies but anchor NOT checked:
  Receipt verdict: UNANCHORED. Never VALID. Per D-24.

Both signatures must verify. One missing or invalid -> INVALID. Per D151.

=====================================================================
## 7. FORBIDDEN STRINGS GATE — receipt text only
=====================================================================
The receipt itself must not contain:

  zero-knowledge / ZK applied to the conservation proof
  post-quantum applied to Bitcoin or to BN254
  permanent, before a block height exists
  unbounded permanence terms
  accurate, as a verdict
  unbreakable / unhackable
  any superlative without measure, comparator, date
  YubiKey-secured post-quantum keys

The deck is final and is not edited by this file. The receipt explicitly
states it does not attest to the truth of the deck's claims. That
separation is what keeps the receipt honest.

=====================================================================
## 8. FREEZE PROCEDURE AND GATES
=====================================================================
  [ ] Deck is final. No edits. Exact file hashed.
  [ ] PDF SHA-512 computed and re-derived by a second tool
  [ ] Receipt text frozen, every placeholder filled
  [ ] UNTESTED claim status present
  [ ] Encoding verified: UTF-8 no BOM, NFC, LF, exact punctuation
  [ ] Dedication inside the signed receipt object
  [ ] v1 READ items closed with file and line evidence
  [ ] WIRE_FORMAT v2 frozen at a signed tag
  [ ] SHA-256-internal exception clause added to v2 section 1
  [ ] Test vectors G1-G9 passing, Python AND TypeScript
  [ ] ML-DSA-87 path verified
  [ ] SLH-DSA provider pinned, provenance recorded, KAT passing
  [ ] Custody ceremony rehearsed, both machines online
  [ ] Both signatures over the same checkpoint digest
  [ ] registry_root and registry_size inside the signed body
  [ ] Verifier requires anchor check for VALID
  [ ] Equivocation policy implemented
  [ ] Incident residue closed
  [ ] Founder authorizes the first anchor
  [ ] ots stamp submitted to at least two calendars
  [ ] ots upgrade run, .ots archived
  [ ] 6 confirmations reached before any demo

=====================================================================
## 9. INVESTOR DEMO SEQUENCE
=====================================================================
Have on screen:
  - The PDF, and its SHA-512 computed live in front of them
  - The receipt, with every proof field populated
  - The UNTESTED claim status, visible
  - The day-tree inclusion proof, leaf to day_root
  - The checkpoint-tree inclusion proof to checkpoint_root
  - Both signatures, with algorithm names and byte lengths
  - The Bitcoin transaction in a public explorer, on THEIR phone
  - The verification chain running end to end

Let them hash the file themselves. Let them open the explorer themselves.
That is the demonstration.

Say: "This proves the document existed at this block height. It does not
prove the claims inside it. Those are untested."

Say "post-quantum receipt loop", not "post-quantum Bitcoin".
Say "anchored existence", not "permanent truth".

=====================================================================
## 10. OPEN CONFIRMATIONS — resolve before freeze
=====================================================================
  [ ] Arabic spelling of her name: نوريش صباح — confirm she is happy
      with it.
  [ ] "الحياة الآخرة" (the hereafter) vs "الحياة القادمة" (the next life).
      Currently the former.
  [ ] Visibility: PUBLIC or MEETING-ONLY. If public, the dedication is
      public forever. Confirm both Noorish and you are content with that.
  [ ] Genesis day_tree_size: 1 if the deck alone, more if you batch the
      frozen spec and a declaration. One anchor covers all of them.

=====================================================================
## 11. WHAT THIS RECEIPT IS
=====================================================================
A Bitcoin-anchored, independently verifiable record that a specific
document existed at a specific point in Bitcoin's history, signed under
two independent cryptographic assumption families held in separate
custody, carrying a dedication authenticated by those same signatures.

Professional because every claim is bounded.
Personal because the dedication is inside the proof, not beside it.
Honest because the document's claims are marked UNTESTED.
