# WIRE_FORMAT_V2_DECISIONS_ADDENDUM.md — gaps found on cross-check

Status: OPEN. 7 additional rulings. Recommendations are proposals, not decisions.
Marks: [L] writable on laptop now   [S] needs server access   [P] partial

=====================================================================
D-17. TEXT ENCODING AND NORMALIZATION  [L]  (Section 9 item 4)
=====================================================================
Missed entirely in the first decisions file.

RECOMMENDATION: UTF-8, no BOM. Unicode NFC normalization. Reject invalid
UTF-8, lone surrogates, and overlong encodings. No silent replacement.
Applies to every string field including context strings and domain tags.

Why: two encoders normalizing differently produce different digests for the
same logical text. Rejection beats replacement, which hides corruption.

RULING: adopted by reference (D153; LED-DRAFT:158-164). Status: PREPARED (WIRE_V2_RULINGS_PREPARED.md section 1).
D-Number: not assigned (freeze criterion 5)

=====================================================================
D-18. SIGNATURE ENVELOPE  [L]  (Section 9 item 26)
=====================================================================
Missed. Affects canonical bytes and therefore checkpoint_digest.

Questions: are the two signatures detached from the signed body or embedded
in the transmitted object? In what order do they appear?

RECOMMENDATION: signatures are DETACHED from the canonical body. The body is
serialized and digested without any signature field present. The transmitted
object carries body then signatures, in fixed order: ml_dsa_sig first,
slh_dsa_sig second.

Why: embedding signatures inside the thing being digested is circular.
Detached with a fixed order removes the ambiguity entirely.

RULING: adopted by reference (D153; LED-DRAFT:166-172). Status: PREPARED (WIRE_V2_RULINGS_PREPARED.md section 1).
D-Number: not assigned (freeze criterion 5)

=====================================================================
D-19. REGISTRY ROOT AUTHENTICATION  [L]  *** CRITICAL PATH ***
=====================================================================
SECURITY GAP not covered by the draft or the first decisions file.

Problem: registry_ref supplies a registry root and inclusion proofs for both
key IDs. If that root is not authenticated, an attacker supplies their OWN
registry root containing their OWN keys, valid inclusion proofs against it,
and signatures made with their own private keys. Everything verifies. The
dual-signature requirement provides no protection at all.

RECOMMENDATION: the registry root AND the registry size are fields INSIDE the
signed checkpoint body. Both signatures therefore cover them. A substituted
registry root breaks both signatures.

Alternative rejected: a separate signature on the registry root. Adds a third
key and a third custody path for no gain over binding it into the existing
signed body.

Consequence: checkpoint body must contain registry_root and registry_size.
This interacts with D-21.

Risk if wrong: complete authentication bypass. Permanent once anchored.

RULING: adopted by reference (D153; LED-DRAFT:174-183). Status: PREPARED (WIRE_V2_RULINGS_PREPARED.md section 1). Does not close the registry-root bypass alone (G-4 NEEDS founder ruling).
D-Number: not assigned (freeze criterion 5)

=====================================================================
D-20. CHECKPOINT CHAIN LINKAGE  [L]
=====================================================================
Not previously covered.

Question: does each checkpoint commit to the previous checkpoint root, in
addition to the append-only tree?

RECOMMENDATION: yes. prev_checkpoint_root is a field in the signed body.
Genesis checkpoint uses 64 zero bytes.

Why: tree consistency proves append-only growth, but a hash chain across
checkpoints gives explicit rollback and fork detection at the object level,
independent of tree proof verification. Cheap: 64 bytes per checkpoint.

RULING: adopted by reference (D153; LED-DRAFT:185-190). Status: PREPARED (WIRE_V2_RULINGS_PREPARED.md section 1).
D-Number: not assigned (freeze criterion 5)

=====================================================================
D-21. CHECKPOINT BODY FIELD SET  [P]  (Section 9 items 8, 9)
=====================================================================
Partially decidable now. v1 field order and encoding still need READ, but the
v2 FIELD SET is a founder decision because v2 adds fields v1 never had.

RECOMMENDATION: the signed checkpoint body contains at minimum:
  format_version
  hash_alg
  log_id
  epoch_day
  day_root
  day_tree_size
  checkpoint_root
  checkpoint_tree_size
  prev_checkpoint_root        (D-20)
  registry_root               (D-19)
  registry_size               (D-19)
  close_timestamp_utc         (D-4, inside the signed body)
  ml_dsa_key_id
  slh_dsa_key_id
  ml_dsa_alg                  (token, D-13)
  slh_dsa_alg                 (token, D-13)

Order and byte encoding remain READ items. This ruling fixes WHAT is present,
not HOW it is serialized.

RULING: adopted by reference (D153; LED-DRAFT:192-199). Status: NEEDS (WIRE_V2_RULINGS_PREPARED.md section 1).
D-Number: not assigned (freeze criterion 5)

=====================================================================
D-22. CLOCK SKEW AND FUTURE TIMESTAMPS  [L]
=====================================================================
Not previously covered.

Question: what does a verifier do when close_timestamp_utc is ahead of its
own clock?

RECOMMENDATION: reject a close timestamp more than 24 hours in the future
relative to verifier local time. Within 24 hours, accept but record the skew.
[SUPERSEDED for this item: adopted value is 2 hours, LED-DRAFT:201-208, D153. Text above retained.]
Never allow a timestamp beyond the anchored block time to be treated as
proven creation time.

Why: an unbounded future timestamp lets a signer pre-date commitments.
A stated tolerance keeps honest clock drift from causing false rejection.

Note: block height remains the only bound on when the root existed. The close
timestamp is an assertion by the signer, not proof of time.

RULING: adopted by reference (D153; LED-DRAFT:201-208). Status: PREPARED (WIRE_V2_RULINGS_PREPARED.md section 1).
D-Number: not assigned (freeze criterion 5)

=====================================================================
D-23. KEY CUSTODY MINIMUM  [L]
=====================================================================
D151 requires separate custody but does not define the minimum.

[SUPERSEDED for this item by adopted option B: ML-DSA-87 key on the server, SLH-DSA-SHA2-256s key on the laptop, LED-DRAFT:210-222, D153. Text below retained.]
RECOMMENDATION: the ML-DSA-87 and SLH-DSA private keys must reside on
physically separate machines, with separate access credentials, and must
never be present on the same host at the same time. Signing is a two-party
operation over the same checkpoint_digest.

Why: two keys on one host is one custody path with extra steps. A single host
compromise would yield both families and void the entire two-family premise.

Operational consequence: the daily checkpoint requires coordination between
two machines. This is a real cost. Accept it or state a weaker minimum
explicitly — do not leave it undefined.

RULING: adopted by reference (D153; LED-DRAFT:210-222). Status: PREPARED (WIRE_V2_RULINGS_PREPARED.md section 1).
D-Number: not assigned (freeze criterion 5)

=====================================================================
UPDATED CRITICAL PATH
=====================================================================
D-1  context string
D-2  deterministic vs hedged
D-3  per-tree domain tags
D-15 cross-language encoder
D-19 registry root authentication    <-- NEW, authentication bypass if wrong

Rule on these five first. All are laptop-decidable. None needs the server.

=====================================================================
FILE INVENTORY — REMAINING WORK
=====================================================================
DONE, saved and verified on laptop:
  1. WIRE_FORMAT_V2_DRAFT.md              218 lines, all markers present
  2. REMOTE_ACCESS_FIX.md                 416 lines, all markers present
  3. C21_ACCEPTANCE_CHECKLIST.md          written
  4. WIRE_FORMAT_V2_DECISIONS.md          16 rulings, written
  5. WIRE_FORMAT_V2_DECISIONS_ADDENDUM.md this file, 7 more rulings

REMAINING, WRITABLE ON LAPTOP NOW  [L]  — 6 files
  6. WIRE_FORMAT_V2_TEST_VECTORS.md       vector spec; follows D-1..D-23
  7. D83_PROVIDER_KAT_PLAN.md             provider requirements + KAT gates
  8. FRONTEND_POLISH_TASK.md              Svelte 5 task card, ready for Claude
  9. INCIDENT_RESIDUE_CHECKLIST.md        launch blockers, no server needed
 10. LEDGER_ENTRIES_DRAFT.md              D152+ written from your rulings
 11. RESUME_BLOCK.md                      state snapshot for re-briefing

REMAINING, SERVER REQUIRED  [S]  — 4 items
 12. Section 9 READ closure               18 items, needs v1 on disk
 13. F46 finding, final counts            needs the rebuild
 14. D152 seat routing, final counts      needs the rebuild
 15. Any product code                     needs C21 lifted

PARTIAL  [P]  — 1 item
 16. Receipt v2 field set                 v2 additions decidable now,
                                          v1 base needs READ

TOTAL REMAINING: 6 laptop files, 4 server items, 1 partial.

=====================================================================
RULING TALLY
=====================================================================
First decisions file:  D-1  through D-16   = 16 rulings
This addendum:         D-17 through D-23   =  7 rulings
TOTAL AWAITING RULING:                       23 rulings

Of these, 22 are fully laptop-decidable. Only D-21 is partial.
None requires server access to rule on.

=====================================================================
ADDENDUM 2 — two further gaps found on self-cross-check
=====================================================================

=====================================================================
D-24. VERIFIER TRUST ANCHOR  [L]  *** CRITICAL PATH ***
=====================================================================
Not covered anywhere in the draft, decisions, or first addendum.

Problem: tree consistency proofs prove append-only growth relative to a root
the verifier already trusts. They do NOT establish that the root is the real
one. A malicious server can present a forked history that is internally
consistent, with valid consistency proofs, and a verifier that only checks
consistency will accept it.

RECOMMENDATION: a verifier MUST verify the Bitcoin anchor before reporting
VALID. Tree consistency alone is insufficient.

  anchor verified + full chain      -> VALID
  chain verifies, no anchor check   -> UNANCHORED (maximum possible verdict)

Consequence: offline verification caps at UNANCHORED. State this plainly.
The Bitcoin anchor is the only external trust anchor in the system.

Risk if wrong: silent acceptance of a forked history. The entire permanence
claim becomes unverifiable in practice.

RULING: adopted by reference (D153; LED-DRAFT:224-232). Status: PREPARED (WIRE_V2_RULINGS_PREPARED.md section 1).
D-Number: not assigned (freeze criterion 5)

=====================================================================
D-25. SIGNER EQUIVOCATION POLICY  [L]
=====================================================================
Not previously covered.

Question: two distinct checkpoint roots exist for the same epoch_day, both
validly signed by the same keys. What does a verifier do?

RECOMMENDATION: treat as a compromise indicator.
  - verdict INVALID for both checkpoints
  - flag both signing keys
  - record the event with both roots and both signatures
  - never silently pick one

Why: an equivocating signer is not a recoverable error. Choosing one conceals
the compromise and lets the attacker profit from whichever branch a given
verifier happened to see.

Detection: compare the presented checkpoint against the anchored root for that
epoch_day. Depends on D-24.

RULING: adopted by reference (D153; LED-DRAFT:234-240). Status: PREPARED (WIRE_V2_RULINGS_PREPARED.md section 1).
D-Number: not assigned (freeze criterion 5)

=====================================================================
CORRECTED TALLY — supersedes the tally above
=====================================================================
First decisions file:  D-1  through D-16   = 16
Addendum 1:            D-17 through D-23   =  7
Addendum 2:            D-24 through D-25   =  2
TOTAL AWAITING RULING:                       25

CRITICAL PATH, updated — rule on these six first:
  D-1  context string
  D-2  deterministic vs hedged
  D-3  per-tree domain tags
  D-15 cross-language encoder
  D-19 registry root authentication
  D-24 verifier trust anchor

All 25 are laptop-decidable. D-21 remains partial pending v1 READ.
