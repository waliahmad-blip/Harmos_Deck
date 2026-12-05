# F1 — Genesis Root Ceremony Design (K5 preparation — DRAFT)

**Status:** DRAFT for founder review. Founder-held; nothing here executes
without his sign-off.

## 1. What exists today (the provisional root)

- Algorithm: SLH-DSA-SHAKE-256s (FIPS 205), hash-based, Shor-immune.
- Shares: 3-of-5 Shamir over a 96-byte OS-random seed.
- Custody: generated on a networked host; `airgap_forced: true` is honest
  about being provisional.
- Witness: none yet.
- The ceremony log and shares live in ~/.config/harmos/ (root_ceremony_log.json,
  root_shares/).

## 2. The target state

| Property | Provisional (today) | Ceremony (target) |
|---|---|---|
| Generation host | networked workstation | air-gapped laptop, freshly wiped OS |
| Entropy | OS random | OS random + dice/roulette entropy mix, recorded |
| Shares | 3-of-5, on-disk | 3-of-5, one per custodian, printed + USB, sealed envelopes |
| Custodians | named in the doc | 5 humans, geographically distributed, identity-verified |
| Witness | none | a witnessed ceremony log: photos, hashes, signatures |
| Verification | none | each share re-derives the root on the air-gapped machine before sealing |
| Destruction | n/a | the working seed wiped with verification after share creation |

## 3. The ceremony protocol (order is the contract)

1. **Prepare** — air-gapped laptop: fresh OS install, no NIC drivers
   loaded, verified Harmos build transferred by USB with a recorded
   SHA-512.
2. **Entropy** — generate the 96-byte seed from OS CSPRNG; additionally
   roll physical dice for 32 bytes and XOR them in; record both sources
   in the log.
3. **Derive** — the root keypair derives on the air-gapped machine; the
   public key is displayed and transcribed by two custodians
   independently.
4. **Share** — Shamir-split 3-of-5; each share written to printed paper
   (QR + hex) and one USB stick; each custodian verifies their share
   reconstructs (on the air-gapped machine) before sealing.
5. **Witness** — the ceremony log records: date, location, custodian
   names, the public key, each share's fingerprint, and is signed
   (ML-DSA-87) by the freshly minted root itself. Photographs of the
   sealing are hashed into the log.
6. **Destroy** — the working seed and any temp files are wiped; the wipe
   is verified by reading back the sectors.
7. **Rotate** — the production gateway's pinned genesis pubkey is updated
   to the ceremony root via a final superseding revocation bundle signed
   by BOTH the old provisional root and the new ceremony root (the
   supersede chain proves continuity).

## 4. Recovery drill (mandatory before declaring done)

A rehearsal with the REAL shares: destroy the on-host root state, pick 3
of 5 custodians at random, reconstruct, verify the public key matches the
witnessed transcription, re-seal. The drill is logged the same way.

## 5. What this design does NOT solve

- Physical security of the custodian envelopes (policy, not technology).
- Custodian collusion below the 3-of-5 threshold (by design — that IS
  the threshold).
- Availability: if 3 of 5 shares are lost, the root is unrecoverable.
  The drill doubles as a loss-resilience test.

## 6. Open questions for the founder

1. Custodian identities — the five names.
2. Geography — how distributed must the envelopes be?
3. Timing — the ceremony is end-of-project per the handoff; does the
   audit (K5) need it done first, or does the provisional root suffice
   for the engagement with the ceremony as a tracked follow-up?
