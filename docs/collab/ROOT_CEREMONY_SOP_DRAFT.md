# Root key ceremony: standard operating procedure (draft)

Status: DRAFT for specialist review. Not yet run. Decision A10.

## Purpose
Create the Genesis root key and record it safely. The root signs Synod quorum keys and epoch
roots. It never signs routine operations, and it never runs on a networked machine.

## Key design
- Algorithm: SLH-DSA-SHA2-256s (FIPS 205). Hash-based, so security rests on hash functions only.
- Shares: 5 custodians, any 3 can reconstruct (3-of-5). The seed is split with Shamir secret sharing.
- Routine keys: ML-DSA-87 operational keys, signed by the root, rotated by Synod, held in KMS or HSM.
- The current development key is labelled DEV. A production build must refuse any chain rooted in DEV
  when HARMOS_ENV=prod.

## Roles
- Ceremony lead: runs the steps and keeps the log.
- Five custodians: each holds one share. Named in the ceremony record.
- Witness: an independent person who checks each step and signs the log.

## Equipment
- An air-gapped machine with no network interface, booted from read-only media.
- A verified build of the ceremony tool, with its source hash recorded.
- Shares on separate tamper-evident media, one per custodian.

## Steps
1. Verify the tool's source hash against the recorded value. Stop if it differs.
2. Generate the 96-byte SLH-DSA seed from the operating-system random source on the air-gapped machine.
3. Derive the public key. Record the public key and its fingerprint in the ceremony log.
4. Split the seed 3-of-5. Each custodian takes one share and confirms receipt in the log.
5. Erase the seed from memory and from the machine. Record the erase step.
6. Sign the first Synod quorum manifest with the root. Record the signature.
7. Verify the signature with the public key from a separate machine.
8. Store the shares in separate locations. Record each location by role, not by address.

## Recovery
Any 3 custodians can rebuild the seed on the air-gapped machine. Run a recovery drill once a year.
Record the drill in the log.

## Log
Every step is written in the ceremony log: time (ISO 8601, UTC), step number, actor, witness
initials, and result. The log holds no secret values, only digests and public keys.

## Open points for the specialist
- Confirm the share scheme and the tool.
- Confirm the storage locations and the custodian roster.
- Confirm the rotation interval for the ML-DSA-87 operational keys.
