> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# HARMOS backend

The verification gateway for HARMOS. Receipts are signed, anchored, and
verifiable by a stranger without an account.

USPTO #63/915,788 (provisional filed). Private repository.

---

## Status vocabulary — three values, no others

| Tag | Means |
|---|---|
| CURRENT | a passing test establishes it exists |
| IN BUILD | decided, assigned, no passing test |
| RETIRED | never on any artifact |

The same vocabulary is used in `THREAT_MODEL.md`, `docs/WIRE_FORMAT.md` and the
master ledger. Where any of them disagree, `HARMOS_MASTER_LEDGER_v1.6.md` wins.

---

## What exists

| Layer | State | Detail |
|---|---|---|
| Receipt signature | CURRENT | ML-DSA-87 (FIPS 204). Signature 4,627 B / 9,254 hex, asserted every call |
| Two-level log | CURRENT | day tree → checkpoint tree, RFC 6962 hashing, domain-separated |
| Consistency proofs | CURRENT | `lib/epoch.py`, 172 cases |
| Anchoring | CURRENT code, **no anchor exists** | OpenTimestamps → OP_RETURN. `ask_receipts` holds 0 rows, so nothing has been anchored |
| Verifier | CURRENT | Router #22, rate-limited, fail-closed |
| Conservation proof | CURRENT, **quarantined** | EZKL 23.0.5, halo2 + KZG over BN254. See the honesty section |
| Database | CURRENT | SQLite + WAL, foreign keys enforced on every connection |
| Suite | CURRENT | 1,682 passed from a bare shell (re-gated 2026-11-08) |

Everything else is IN BUILD and is listed as such in the ledger.

---

## Post-quantum posture

HARMOS is post-quantum. The receipt loop carries no discrete-logarithm
assumption at any point.

| Layer | Mechanism | Post-quantum |
|---|---|---|
| Receipt signature | ML-DSA-87, FIPS 204, NIST Category 5 | yes — ~2^128 quantum |
| Daily root signature | ML-DSA-87 | yes |
| Checkpoint hash | SHA-256 today; SHA-384 required by T33 [SUPERSEDED by D140/D162: SHA-512; code is SHA-256 = CONFLICT] | preimage 2^128; collision 2^85 today |
| Permanence | OpenTimestamps → Bitcoin OP_RETURN, hash-only | yes — no number theory |
| Transport | ML-KEM hybrid | IN BUILD |
| Conservation proof | EZKL halo2 + KZG over BN254 | no — quarantined, see below |

The conservation proof is a liveness check that carries no security claim. No
receipt's validity depends on it, and no post-quantum claim rests on it. It is
quarantined precisely so that a classical algorithm in one layer cannot weaken
another. The two layers are never merged in a claim.

What the proof is, stated plainly: it checks
`sum(amounts) - claimed_total == 0` over two inputs at scale 2^8, with public
inputs. That is verifiable computation, not zero-knowledge. The three-flow model
that would cover fees is IN BUILD. Its `check_mode` is `UNSAFE` and T32 tracks
that.

Two changes make the PQ claim strictly stronger, both tracked: SHA-384 for the
checkpoint root (T33) [SUPERSEDED by D140/D162: SHA-512], and SLH-DSA alongside ML-DSA-87 on the daily root, so
permanence rests on two independent assumption families.

Never claimed on any surface:

- that the conservation proof is post-quantum or zero-knowledge;
- that an unanchored receipt is permanent — `ask_receipts` holds 0 rows, so
  nothing has been anchored;
- "most advanced", "most secure", "first", or any ranking without a stated
  measure.

---

## Quick start
uv sync --frozen --no-dev
.venv/bin/python -m alembic upgrade head
.venv/bin/python -m uvicorn harmos.main:app --host 0.0.0.0 --port 8002


Health: `curl -f http://127.0.0.1:8002/healthz`

---

## Tests

The suite runs without any local secrets. `conftest.py` installs a fixture
signing key and the eleven `HARMOS_VERIFY_*` slots only where they are unset,
so a developer with `pqc.env` sourced is unaffected.
env -u HARMOS_PQC_PRIVATE_KEY .venv/bin/python -m pytest -q


Expect `1,682 passed` (bare shell, re-gated 2026-11-08). Coverage is unmeasured — 1,682 green tests say nothing
about which modules are untouched.

---

## Configuration

Every operational knob is a required environment slot with no default. A missing
slot fails closed at import and names itself.

`src/harmos/api/v1/verify.py` reads eleven `HARMOS_VERIFY_*` slots. Note the
ceilings: `HARMOS_VERIFY_MAX_PROOF_BYTES` rejects anything above **4 MiB**;
`HARMOS_VERIFY_MAX_ARTIFACT_BYTES` rejects above 8 MiB — and neither slot has a default: every slot fails closed at import (D69).

`circuits/kzg.srs` is 16,777,476 B and **exceeds the artifact cap by exactly
2.0×**, so the artifact route cannot currently serve the file the verifier
needs. Recorded as a defect, not fixed.

---

## Repository layout
src/harmos/
api/v1/ 26 route files, 32 /v1/ prefixes
core/ security.py (T3 boundary), llm.py
lib/ merkle.py (signing), epoch.py (RFC 6962), anchors_ots.py, planes.py
models/ 73 tables
provers/ ezkl_engine.py
services/ ask, chronicle, conclave, sentinel, synod, bazar, ...
migrations/ 0001..0012, 0014; 0013 reserved
circuits/ EZKL artifacts and the SRS
artifacts/ vk.key (tracked; its digest is the acceptance test), manifest.json
scripts/ verify_all.py, anchor_epoch.py, check_anchors.py, replicate_log.py


`lib/planes.py` is the single source of the module count: 18 planes, 14
surfaces. Never type that number in prose — read it from `plane_count()`.

---

## Provenance

- Wire format: `docs/WIRE_FORMAT.md` (normative; where it and the code disagree,
  the document wins)
- Threat model: `THREAT_MODEL.md` (30 rows, each citing a test)
- Decisions: `HARMOS_MASTER_LEDGER_v1.6.md` at the repository root
- Two-AI boundary: `docs/collab/CONTRACT.md`

---

## Licence

UNLICENSED. All rights reserved.