# HARMOS: project roadmap, stage map and close-out (2026-11-16)

Status: CLOSE-OUT RECORD. Canonical resume: `docs/collab/PQ_PROJECT_RESUME.md`.
Where this file disagrees with `HARMOS_MASTER_LEDGER_v1.6.md`, the ledger governs.
Detail: `ARCHITECTURE_AND_DECISIONS_2026-11-16.md` (sections 7–10),
`OPEN_ITEMS_AND_RECOMMENDATIONS_2026-11-16.md`, ledger appendices K–M.

## 1. Purpose
Harmos is a sovereign platform for signed, auditable records and proofs. Every security
boundary must be post-quantum (NIST FIPS 203, 204, 205, with FIPS 206 once final). Billing
and chat sit outside the post-quantum claim. Each claim carries an evidence label: MLDSA87,
SHARED_SECRET_MAC, NONE, or EXTERNAL_RECORDED.

## 2. Verified state at close (2026-11-16)
| Item | Value | How verified |
|---|---|---|
| Branch | `main` only, at `2140064` | `git branch` |
| Backend tests | 1792 passed, 3 skipped (ZK, no params dir set) | full suite on a temp SQLite DB |
| Crypto core tests | 5 passed | `packages/crypto_core/tests` |
| Presenter TTS battery | 17/17 PASS | `harmos-presenter/battery/prove_tts.py` |
| Frontend check | 213 files, 0 errors | `npm run check` |
| Live DB schema | `0015_retire_revenue_split` | read-only query |
| Working tree | `harmos-backend/status/` untracked, deliberately left | `git status` |

## 3. Roadmap (the founder's four phases)

| Phase | Goal | Status | Next step |
|---|---|---|---|
| 1 Foundation and defects | Fix defects, hygiene, remove stubs | **Mostly done** | Frontend mock triage (B18); ledger header reconciliation (B13, B14) |
| 2 Screens and full-stack sync | Live screens, endpoint parity | **Not started** | Route and screen map, then replace mocks |
| 3 Post-quantum and zkML | Key chain, PQ signing, FRI proofs, ceremony | **Partly done** | See stage map section 4 |
| 4 Experimental R&D | Gated research | **Gated, not started** | Founder approval and the Phase 3 gate only |

## 4. Stage map (where each item stands)

### Completed
| Stage | Commit | Result |
|---|---|---|
| Conduit vote signing and verification | `25053da` | Real ML-DSA-87 signing, fail-closed verification, negative tests |
| Ask verifier | `fed9af1` | Verifies over the signed v2 message; tamper tests |
| Frozen crypto core fails closed | `8d8f6f5` | No classical signing or verification |
| Presenter in plane registry | `1505ed5` | Both registry tests pass |
| `vk.pub` rename and key scan | `e76ad76` | Digest unchanged; CI scan for private key material |
| ZK key location | `04f2d70` | `HARMOS_ZK_PARAMS_DIR`; CI fails when missing |
| Validator key chain | `bc9fd06` | Genesis, then Synod quorum, then validators; 8 tests |
| DEV-key gate | `bc9fd06` | DEV root refused in production; 6 tests |
| Migration 0016 (not applied to live) | `41a74b7` | Legacy checkpoint table, tested on scratch DB |
| Live-database guard | `2140064` | Live path needs two confirmations; destructive upgrades need an override |
| Presenter merged to main | `34b59c0` | Fast-forward; branch removed |
| Attribution hook, fix-backup generator, key and backup relocation | `5ae5e97`, `6ead833` | Local hygiene |

### Not done (owners and recommendations in `OPEN_ITEMS…` file)
| Stage | Owner | Recommendation |
|---|---|---|
| Apply migrations 0016 (and confirm 0015) on live | FOUNDER | Verified backup first; apply 0016 only |
| Legacy checkpoint row | AGENT, after the above | One row: manifest hash, counts (2 and 14), signer fingerprint |
| Reject unversioned receipts | FOUNDER, then AGENT | Run the caller check first; 30-day notice; keep the 2 canon rows verifiable |
| Recover dropped split values (incident M1) | FOUNDER (key), AGENT | Isolated copy of the November backups; record the result either way |
| Conduit view-change votes (B1, P0) | AGENT, specialist review | Same ML-DSA-87 check, with its own FIPS 204 context and chronicle epoch |
| Wire validator chain into a route (B2) | AGENT | Load from a signed manifest at startup; fail closed if missing |
| Key-class check on the receipt signer (B3) and `HARMOS_KEY_CLASS` (B4) | FOUNDER, AGENT | Decide the unset-variable rule (see section 5) |
| Ask profile and plane binding (B7) | AGENT, specialist review | Store the profile; add plane ID to the binding |
| Proxy `EXTERNAL_RECORDED` (B8) | AGENT | Apply at issuance; store profile; test |
| TOTP off SHA-1 (B9) | Decided, not built | FIDO2 primary; RFC 6238 TOTP fallback; SHA-1 isolated |
| Trace the 14 legacy signatures (B6) | AGENT | Trace writers in git history; record result |
| Verdict + bazar merge and `/v2/` gateway (A5) | AGENT, then FOUNDER | Route inventory, sign-off, 90-day deprecation headers |
| CODEOWNERS reviewers (A6) | FOUNDER | Create the governance handle; then uncomment rules |
| Root key ceremony (A7) | HUMAN | Specialist reviews SOP; five custodians and a witness |
| Remote branch deletion (A8) | FOUNDER | Check containment in `main`; delete only the stale ones |
| Frontend mock triage (B18) and Phase 2 | AGENT | Classify 70 files; start with money and identity screens |
| SLH-DSA checkpoints (C2), ML-KEM transport (C1, B11) | AGENT, specialist | After the ceremony |
| Conservation circuit on Plonky3 (C5), then FRI zkML (C4) | specialist | Small circuit first, then quantized models |
| Optional Bitcoin daily root (C3) | AGENT | Last; outside core services |
| Phase 4 (C8) | FOUNDER | Gated |

## 5. Decisions that stand (founder)
1. Shared-secret signatures banned, internal and external.
2. Signed PQ checkpoints are the canonical timestamp; Bitcoin optional.
3. zkML: FRI with Keccak or SHA3 by default; Poseidon2 only with a documented exception.
4. Merge verdict with bazar, and stamp with chronicle; four core domains behind `/v2/`.
5. Two-tier root key: SLH-DSA root, 3-of-5, offline; ML-DSA-87 operational keys in KMS or HSM.
6. `pk.key` stays out of the repo; checksum recorded; path through `HARMOS_ZK_PARAMS_DIR`.
7. 2FA: FIDO2 hardware keys primary (two YubiKey 5 series); RFC 6238 TOTP fallback (Aegis or Ente Auth); password manager is 1Password.
8. Commits carry human authorship only.

Open founder input (blocking, not questions to re-ask):
- The CODEOWNERS governance handle (A6).
- The November backup key, supplied out of band (A4).
- Unset-variable rule for `HARMOS_KEY_CLASS` (B3/B4). Recommendation: fail in production only; DEV default elsewhere.

## 6. Known risks at close
1. **Live database at 0015 with split columns dropped (incident M1).** One row's split values are not in the repo. Recovery depends on A4.
2. **Conduit view-change votes unsigned on the live route (B1).** Highest-priority open defect. Consensus can be disrupted by forged view changes until B1 ships.
3. **Validator chain not yet wired.** Conduit has no runtime key registry.
4. **14 legacy receipts have unknown origin (B6).** They are labelled NONE and do not verify as ML-DSA-87.
5. **Ask rows do not store their profile.** The verifier pins it in code.
6. **Stamp and conclave endpoints return 503.** Intentional until a verifier is qualified.

## 7. How to resume (any machine)
```bash
cd "<repo root>"
git status --short && git log --oneline -5 && git branch
cd harmos-backend
set -a; . ~/.config/harmos/pqc.env; set +a      # sourced, never printed
USE_SQLITE=true SQLITE_PATH=/tmp/resume_probe.db ALLOW_PLAN_SELF_SELECT=1 \
  .venv/bin/python -I -m pytest tests/ -q -p no:warnings -p no:cacheprovider | tail -1
# expect: 1792 passed, 3 skipped
cd ../packages/.. && harmos-backend/.venv/bin/python -I -m pytest packages/crypto_core/tests -q -p no:warnings -p no:cacheprovider | tail -1   # expect 5 passed
cd harmos-presenter && .venv/bin/python -I battery/prove_tts.py | tail -1    # expect 17/17
python3 -c "import sqlite3;c=sqlite3.connect('file:../harmos.db?mode=ro',uri=True);print(c.execute('select version_num from alembic_version').fetchone())"
# expect 0015_retire_revenue_split (do not change without the founder's go-ahead)
```
Environment variable names only: `HARMOS_PQC_PRIVATE_KEY` (signing seed, never printed), `HARMOS_ZK_PARAMS_DIR`, `HARMOS_KEY_CLASS`, `HARMOS_ALLOW_LIVE_DB`, `HARMOS_LIVE_DB_CONFIRM`, `HARMOS_ALLOW_DESTRUCTIVE`, `HARMOS_FIX_BACKUP_DIR`.
Service: `harmos-gateway.service` (do not restart without permission).

## 8. Close-out
- Work is committed on `main` (`2140064` and earlier, see section 4).
- Nothing is pushed. Remote branches are unchanged.
- The live database is unchanged since the incident snapshot.
- Remaining work is listed in section 4 with owners.
