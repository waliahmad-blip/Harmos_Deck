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
| Suite | CURRENT | 1,655 passed from a bare shell |

Everything else is IN BUILD and is listed as such in the ledger.

---

## What this backend does NOT claim

Read this before quoting anything from it.

- **The conservation proof is not post-quantum.** KZG over BN254 rests on
  discrete logarithms, which Shor breaks. `artifacts/manifest.json` records
  `post_quantum: false` and that value is correct.
- **The conservation proof is not zero-knowledge.** `circuits/settings.json`
  sets inputs and outputs to `Public`. It is verifiable computation.
- **The conservation proof covers two inputs at scale 2^8**, checking
  `sum(amounts) - claimed_total == 0`. It does not cover fees. The three-flow
  model is IN BUILD.
- **No receipt has ever been anchored.** With zero receipts there is nothing to
  anchor. Never describe an unanchored receipt as permanent.
- **Permanence comes from hash anchoring plus ML-DSA-87**, not from the proof.
  The two layers are never merged in a claim.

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


Expect `1655 passed`. Coverage is unmeasured — 1,655 green tests say nothing
about which modules are untouched.

---

## Configuration

Every operational knob is a required environment slot with no default. A missing
slot fails closed at import and names itself.

`src/harmos/api/v1/verify.py` reads eleven `HARMOS_VERIFY_*` slots. Note the
ceilings: `HARMOS_VERIFY_MAX_PROOF_BYTES` rejects anything above **4 MiB**;
`HARMOS_VERIFY_MAX_ARTIFACT_BYTES` defaults to 8 MiB.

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