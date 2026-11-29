# ROOT CEREMONY — CUSTODIAN ROSTER + STORAGE

**Status:** TEMPLATE — awaiting founder fill-in
**Authority:** ROOT_CEREMONY_SOP_DRAFT.md
**Blocks:** Root ceremony execution (founder-only, end of project)
**Last updated:** 2026-11-29

---

## The 5 custodians (3-of-5 Shamir)

Any 3 reconstruct the root seed. 2 can be lost. 3 must collude to compromise.

| # | Name | Role | Contact | City/Country | Share receipt signed |
|---|---|---|---|---|---|
| 1 | _________________ | _________________ | _________________ | _________________ | [ ] |
| 2 | _________________ | _________________ | _________________ | _________________ | [ ] |
| 3 | _________________ | _________________ | _________________ | _________________ | [ ] |
| 4 | _________________ | _________________ | _________________ | _________________ | [ ] |
| 5 | _________________ | _________________ | _________________ | _________________ | [ ] |

**Witness (not a custodian):** Noorish Sabah (co-founder) — confirmed.

**Ceremony lead:** _________________ (runs the steps, keeps the log)

---

## Geographic distribution

Custodians must be in **separate physical locations**. No two in the same
building. Ideally separate cities.

| # | City | Country | Distance from #1 |
|---|---|---|---|
| 1 | _________________ | _________________ | — |
| 2 | _________________ | _________________ | _________________ |
| 3 | _________________ | _________________ | _________________ |
| 4 | _________________ | _________________ | _________________ |
| 5 | _________________ | _________________ | _________________ |

---

## Storage locations (by role, not address)

Each share goes to a separate physical location. Record by role, not
address (addresses change; roles don't).

| # | Location type | Role | Tamper-evident media |
|---|---|---|---|
| 1 | Home safe | Custodian 1 | Sealed envelope, signed across seal |
| 2 | Office safe | Custodian 2 | Sealed envelope, signed across seal |
| 3 | Bank deposit box | Custodian 3 | Sealed envelope, signed across seal |
| 4 | Trusted family member (different city) | Custodian 4 | Sealed envelope, signed across seal |
| 5 | Second property | Custodian 5 | Sealed envelope, signed across seal |

**Bank deposit box:** Meezan Bank (Islamic finance alignment) — confirmed.
Requires: CNIC, proof of address, minimum balance (~PKR 25,000–50,000),
annual fee (~PKR 5,000–15,000).

**Backup bank:** HBL (largest, most branches).

---

## Air-gapped machine

**Recommended:** Dedicated laptop with no network hardware.

**Alternative:** Founder's laptop, network disabled, boot from read-only USB.

**Checklist before ceremony:**
- [ ] WiFi disabled
- [ ] Bluetooth disabled
- [ ] Ethernet unplugged
- [ ] `ip link show up` shows only `lo`
- [ ] Boot from read-only USB (Ubuntu Live or similar)
- [ ] Ceremony tool source hash verified against recorded value
- [ ] Ceremony tool built from verified source

---

## Ceremony log

Every step written in the log: time (ISO 8601, UTC), step number, actor,
witness initials, result. No secret values, only digests and public keys.

**Log location:** `~/.config/harmos/root_ceremony_log.json` (chmod 600)

**Log backup:** separate location from shares.

---

## Recovery drill

Any 3 custodians can rebuild the seed on the air-gapped machine.
Run a recovery drill **once a year**. Record the drill in the log.

**Drill checklist:**
- [ ] 3 custodians present
- [ ] Air-gapped machine ready
- [ ] Shares retrieved from 3 locations
- [ ] Seed reconstructed
- [ ] Public key matches ceremony log
- [ ] Drill recorded in log

---

## ML-DSA-87 operational key rotation

**Interval:** 90 days (quarterly), 30-day overlap for graceful rotation.

**What rotates:** the signing key (ML-DSA-87), not the digest (SHA-512).

**SHA-512 stays.** Every seal still uses SHA-512. New key signs new
events. Old events verify under old key. Revocation list tracks which
keys are valid when. Zero disturbance to existing seals.

**Rotation procedure:**
1. Generate new ML-DSA-87 keypair
2. Sign new key with root (SLH-DSA-SHAKE-256s)
3. Add new key to revocation list (valid from now)
4. Old key: valid until +30 days, then revoked
5. Re-issue delegations from new key
6. Verify every existing seal still verifies

---

## Sign-off

**Founder:** ___________________________  **Date:** ___________

- [ ] 5 custodians named
- [ ] Geographic distribution confirmed
- [ ] Storage locations confirmed
- [ ] Air-gapped machine ready
- [ ] Witness confirmed (Noorish Sabah)
- [ ] Ceremony lead named
- [ ] Recovery drill scheduled (annual)
- [ ] ML-DSA-87 rotation interval: 90 days (recommended)

**Notes:**
