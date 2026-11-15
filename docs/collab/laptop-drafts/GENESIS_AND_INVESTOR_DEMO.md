# GENESIS_AND_INVESTOR_DEMO.md

> OUT OF SCOPE 2026-11-16: deck and investor demo; not updated for the wire-format work.

Status: DRAFT. Genesis statement wording is proposed. Byte-level fields marked
READ are not yet closed. Nothing here is anchored. Nothing here is frozen.

Rulings accepted: D-1 through D-25 as recommended.
  D-7  proof depth 40
  D-22 future-timestamp tolerance 2 hours
  D-23 option B, server + laptop, laptop online 24/7

## 1. What genesis is

Genesis is the first entry of the permanent log. It fixes log identity for the
log's lifetime. A different genesis statement defines a DIFFERENT log. This is
a one-way door.

Genesis uses format_version 2. There are no v1 objects, so there is no
migration. Confirming the format now does NOT freeze the statement today; the
statement freezes at the signed tag immediately before the first anchor.

## 2. Proposed genesis statement wording

This wording is investor-safe and claim-disciplined. Edit it, but do not add a
claim the ledger cannot support.

    HARMOS receipt log, genesis.

    Format version 2. Every digest in this log is SHA-512.
    Tree semantics are RFC 6962 with HARMOS per-tree leaf domain tags.

    Every daily checkpoint carries two signatures over the same canonical
    SHA-512 checkpoint digest: ML-DSA-87 and SLH-DSA-SHA2-256s, held under
    separate custody. A checkpoint missing either signature is invalid.

    Receipts 1 through 14 are pre-genesis and permanently excluded.
    Receipt 15 is the first admitted leaf.

    A Bitcoin anchor proves a checkpoint root existed no later than a block
    height. It does not prove when a receipt was created. Bitcoin consensus
    is out of scope and is not post-quantum.

    The conservation proof is public-input, not zero-knowledge, and not
    post-quantum. It is quarantined; no receipt validity depends on it.

    A signature without an inclusion proof into an anchored checkpoint is
    not a receipt.

## 3. Genesis checkpoint fields

| Field | Value | Status |
|---|---|---|
| format_version | 2 | decided |
| hash_alg | OID 2.16.840.1.101.3.4.2.3 | decided |
| log_id | derivation from v1 | READ |
| CHECKPOINT_DOMAIN | exact bytes from v1 | READ |
| epoch_day | genesis epoch value from v1 | READ |
| prev_checkpoint_root | 64 zero bytes | decided, D-20 |
| day_root | empty-tree root, SHA-512 of empty string, DERIVED | decided, D-5 |
| day_tree_size | 0 at genesis, or 1 if the demo receipt is admitted same day | decide at freeze |
| checkpoint_root | computed | derived |
| checkpoint_tree_size | 1 | derived |
| registry_root | computed from key registrations | derived |
| registry_size | number of registered keys | derived |
| close_timestamp_utc | actual close time, inside signed body | decided, D-4 |
| ml_dsa_key_id | SHA-512 of raw ML-DSA public key | decided |
| slh_dsa_key_id | SHA-512 of raw SLH-DSA public key | decided |
| ml_dsa_alg | ML-DSA-87 | decided, D-13 |
| slh_dsa_alg | SLH-DSA-SHA2-256s | decided, D-13 |
| ml_dsa_sig | 4627 bytes | derived |
| slh_dsa_sig | 29792 bytes | derived |
| canon_spec_digest | SHA-512 of frozen WIRE_FORMAT v2 at the tag | derived, E2 |

Do not invent log_id, CHECKPOINT_DOMAIN, or epoch_day. Read them from v1.

## 4. Custody design — server + laptop, both online 24/7

Roles:
  Server (pop-os, always on)   holds the ML-DSA-87 key
  Laptop (HARMOS, online 24/7) holds the SLH-DSA key

The two private keys are never on the same host. Only the 64-byte
checkpoint_digest crosses the tunnel. Private keys never move.

Ceremony:
  1. Server builds the canonical checkpoint body.
  2. Server computes checkpoint_digest = SHA-512(body).
  3. Server signs the digest with ML-DSA-87 and context HARMOS-CHECKPOINT-v2.
  4. Server sends ONLY the digest to the laptop over WireGuard, to 10.77.0.2.
  5. Laptop signs the same digest with SLH-DSA-SHA2-256s and the same context.
  6. Laptop returns ONLY the signature and its key ID.
  7. Server verifies both signatures over the same digest.
  8. Server verifies registry inclusion for both key IDs.
  9. Only then is the checkpoint eligible for anchoring.

Laptop requirements:
  - Never sleep, never hibernate. Display off is fine.
  - WireGuard tunnel auto-starts on boot and reconnects automatically.
  - Signing service listens ONLY on the tunnel address, never on the public
    interface, never on the LAN.
  - SLH-DSA key encrypted at rest, unlocked by passphrase.
  - NTP synced. Clock skew beyond 2 hours causes rejection per D-22.
  - Audit log of every digest signed, with timestamp.

Windows power configuration, run on the laptop:

    powercfg /change standby-timeout-ac 0
    powercfg /change hibernate-timeout-ac 0
    powercfg /hibernate off

Failure behaviour:
  - Laptop unreachable -> checkpoint enters PENDING-COSIGN.
  - PENDING-COSIGN is never anchored and never shown as valid.
  - Missed days are recorded as visible gaps, not silently skipped.
  - No fallback to ML-DSA-only. Ever.

## 5. Future custody upgrade — corrected

YubiKey does NOT support SLH-DSA or ML-DSA. It supports PIV (RSA/ECC), OpenPGP,
and FIDO2. It cannot hold or sign with these keys. Do not claim otherwise.

Valid upgrade paths:
  a) Dedicated always-on mini PC as the SLH-DSA custody machine. Physically
     separate, always available, modest CPU is sufficient for one signature
     per day.
  b) An HSM that explicitly supports FIPS 205 SLH-DSA. Verify support before
     purchase.
  c) YubiKey used to UNLOCK the key store via challenge-response, deriving a
     wrapping key. This hardens access, not signing. Legitimate and useful.

Record the chosen path when adopted. Until then, option B stands.

## 6. Investor demo — the real artifact

The demo receipt is the SHA-512 digest of the ACTUAL pitch deck PDF presented
to investors. Not a sample file. Not synthetic data.

  1. Freeze the pitch deck PDF. Record its SHA-512, dual-tool verified.
  2. Admit it as receipt 15, the first admitted leaf.
  3. Build the day tree, compute day_root.
  4. Build the genesis checkpoint body, compute checkpoint_digest.
  5. Dual-sign per section 4.
  6. Anchor the checkpoint root on Bitcoin MAINNET.
  7. Wait for 6 confirmations -> SETTLED per D-14.

What to show, live:
  - The pitch deck PDF and its SHA-512 digest
  - The receipt object
  - The day-tree inclusion proof, leaf to day_root
  - The checkpoint-tree inclusion proof to checkpoint_root
  - Both signatures, with algorithm names and byte lengths
  - The Bitcoin transaction and block height
  - A block explorer link the investor can open on their own phone
  - The verification chain running end to end

Let the investor verify independently. That is the demonstration.

Cost note: one anchor batches many receipts. For the demo, one receipt is
sufficient. Mainnet fees are small but real. Testnet is NOT permanence and
must never be presented as such.

## 7. Gates before any anchor

    [ ] v1 READ items closed with file and line evidence
    [ ] WIRE_FORMAT v2 frozen at a signed tag
    [ ] canon_spec_digest dual-tool verified
    [ ] Test vectors G1-G9 passing in Python AND TypeScript
    [ ] ML-DSA-87 path verified
    [ ] SLH-DSA provider discovered, pinned, provenance recorded
    [ ] SLH-DSA KAT gates passing
    [ ] Custody ceremony rehearsed end to end
    [ ] Both signatures verify over the same digest
    [ ] registry_root and registry_size bound inside the signed body
    [ ] Verifier requires anchor check for VALID
    [ ] Equivocation policy implemented
    [ ] Incident residue closed
    [ ] Founder explicitly authorizes the first anchor

## 8. What NOT to say to investors

Forbidden, because the ledger cannot support them:
  - "zero-knowledge" or "ZK" for the conservation proof
  - "post-quantum" for the conservation proof or for BN254
  - "post-quantum Bitcoin"
  - "permanent" before a block height exists
  - (daily anchors are permitted: laptop online 24/7 per founder ruling)
  - "unbreakable", "unhackable", or any superlative without measure,
    comparator, and date
  - "YubiKey-secured post-quantum keys"

Earnable, once built and verified:
  - "post-quantum receipt loop"
  - "dual-family signatures under separate custody"
  - "Bitcoin-anchored checkpoints, independently verifiable"
  - "published wire format and test vectors"

## 9. Why this is diligence-strong

Most seed-stage projects have no published wire format, no test vectors, no
provider provenance, and no honest limits section. You will have all four.
A technical investor reads that as rigour.

The greatest risk to the round is not a missing feature. It is one overclaim
that causes a diligence engineer to discount everything else. The vocabulary
discipline is worth more than any polish.

## 10. Sequencing priority

Working receipts for investors depend on four gates, in this order:
  1. v1 READ closure -> v2 freeze
  2. SLH-DSA provider verification and KAT
  3. Custody ceremony rehearsal
  4. Genesis anchor on mainnet

Frontend polish, the shader phase, and custody hardware upgrades are all
deferrable. None of them blocks the demo. Do not spend time on them before
the four gates clear.
