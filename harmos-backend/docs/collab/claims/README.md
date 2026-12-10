# Session claims (M5)

Mechanism M5, founder-approved 2026-12-10. Purpose: let more than one AI
session work on the tree without silently overwriting each other.

## Rule

Before writing, a session declares the paths it intends to modify in
`docs/collab/claims/<session>.json`:
{
"session": "k6b1-integrity",
"started_utc": "2026-12-10T12:00:00Z",
"paths": ["src/harmos/lib/kun/batched.py", "..."],
"note": "free text"
}

Every landing block's preflight then runs:
python dev/kun/integrity_harness.py --claims docs/collab/claims/<session>.json

and **aborts** if any dirty path is not in the claim file. This replaces
*inferred* ownership ("I did not create this, so someone else did") with
*declared* ownership, which is the only version that actually works when two
sessions run at once.

## Scope

* A claim covers **modified** paths. Untracked new files are not claimed.
* A claim is released by deleting the file, or by setting `"released": true`.
* Claims do not replace `git status` — they annotate it.

## Current claims

See the JSON files in this directory. The K6-B1 landing block declares the
K6-B1 patch set; this session declares only documentation and the harness.
