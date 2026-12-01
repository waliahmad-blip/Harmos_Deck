# HARMOS — Root Ceremony Custodians

**Custodian:** Wali Ahmad (sole)
**Scheme:** 1-of-1 — any one copy reconstructs the root
**Copies:** 3 (this server, offline laptop, free cloud)
**Witness:** none
**Rotation:** annual, 1 January, Pakistan Standard Time (UTC+5)
**Air-gapped machine:** the offline laptop

---

## Why 1-of-1

Solo founder. The root must be reconstructable by Wali alone, and by no one
else. 1-of-1 means exactly that: one person, one share, no collusion possible
because there is no second person.

The risk with 1-of-1 is **loss**, not forgery. Three physical copies in three
locations answer it: lose two, still have one.

3-of-5 is the end state if the team grows. The ceremony can be re-run and the
root rotated. It is not the launch requirement.

---

## The three copies

| # | Location | Medium | Access |
|---|---|---|---|
| 1 | This server | `~/.config/harmos/root_shares/share_1_of_3.json` | root only, mode 0600 |
| 2 | Offline laptop | USB or the laptop's disk, never networked | physical |
| 3 | Free cloud | encrypted archive, password held only by Wali | account credentials |

Each copy alone reconstructs the seed. No combination needed.

**Copy 1 is on a networked machine.** That is a deliberate trade: the server
is where the gateway runs, and a copy there means the root is available
without fetching a USB. The file is mode 0600 and the seed is hex-encoded.
The risk is a root-level compromise of the server; the offline laptop and the
cloud copy survive it.

---

## The ceremony

Run on the **offline laptop**, never on a networked machine.

    python scripts/root_ceremony.py \
        --threshold 1 --shares 3 \
        --witness "" \
        --apply

The tool checks the air gap first. If any network interface is up, it refuses.

**Step 1 will fail on this server** — the server has a network interface. That
is correct. The ceremony runs on the laptop.

---

## Annual rotation — 1 January, PKT

Every 1 January, Pakistan Standard Time (UTC+5):

1. Reconstruct the current root from any one copy
2. Sign the new year's Synod quorum keys
3. Generate a new seed
4. Write three new copies
5. Destroy the three old copies
6. Record the rotation in the ceremony log

**The log records UTC.** 1 January 09:00 PKT is 31 December 04:00 UTC — the
log will show the previous UTC day. That is correct, not a bug.

---

## Recovery drill — same day

After rotation, reconstruct from copy 2 (the offline laptop) and verify the
public key matches the log. If it does not, the copy is corrupt and copy 3
must be checked before the old copies are destroyed.

---

## What is NOT here

- **No five custodians.** Solo.
- **No witness.** Self-attested, with the ceremony log as the record.
- **No 3-of-5.** That is the end state if the team grows; the ceremony can be
  re-run and the root rotated.

---

## The forcing function

`HARMOS_ENV=prod` on the production gateway makes a DEV-rooted chain refuse
to start. Until the ceremony runs, the genesis root is a session seed labelled
DEV. Setting `HARMOS_ENV=prod` before the ceremony blocks launch — which is
the point.

Set it **after** the ceremony, not before.
