# HARMOS: complete roadmap, stage map and resume (2026-11-16)

Status: CLOSE-OUT RECORD. Canonical resume: `docs/collab/PQ_PROJECT_RESUME.md`.
Where this file disagrees with `HARMOS_MASTER_LEDGER_v1.6.md`, the ledger governs.
Detail files: `ARCHITECTURE_AND_DECISIONS_2026-11-16.md`, `OPEN_ITEMS_AND_RECOMMENDATIONS_2026-11-16.md`,
`ROOT_CEREMONY_SOP_DRAFT.md`, `legacy_receipts_manifest.json`, ledger appendices K, L, M.

Tiers (founder directive): **[S] Part 1 Standard agent** (engineering, docs, hygiene, CRUD, wiring).
**[A] Part 2 Advanced agent or specialist** (all cryptography, zkML, security boundaries, ceremony).

Status keys: DONE, PARTIAL, OPEN, DECIDED (decision recorded, not built), GATED, HUMAN (needs a person).

---

## 1. Purpose and constraints
Harmos is a sovereign platform for signed, auditable records and proofs. Every security boundary must be
post-quantum (FIPS 203, 204, 205; FIPS 206 once final). Billing and chat sit outside the PQ claim.
Evidence labels: MLDSA87, SHARED_SECRET_MAC, NONE, EXTERNAL_RECORDED. No secrets in the repo, logs or chat.
No AI attribution in the repo. Commits carry human authorship only.

## 2. Verified state at close (2026-11-16)

| Check | Result | Method |
|---|---|---|
| Branch | `main` only (presenter branch merged and removed) | `git branch` |
| Backend tests | 1792 passed, 3 skipped (ZK, params dir unset) | full suite on a temp SQLite DB |
| Crypto core tests | 5 passed | `packages/crypto_core/tests` |
| Presenter TTS battery | 17/17 | `harmos-presenter/battery/prove_tts.py` |
| Presenter speak route | 5/5 | `battery/prove_speak_route.py` |
| Frontend check | 214 files, 0 errors, 0 warnings; production build passes | `npm run check`, `npx vite build` |
| Live DB schema | `0015_retire_revenue_split` | read-only query |
| Live DB incident | 3 split columns dropped, 1 row (ledger M1) | snapshot in secure store |
| Working tree | Clean. `harmos-backend/status/` committed (`3a397eb`) | `git status` |
| Frontend (final) | Boot screen and audio: owner's. Other screens, components, styles: Q-DECK version. Final URL https://192.168.18.114:3001/ (port 3001, owner's process) | `harmos-frontend-v2/`, ledger U |
| Remote | Nothing pushed; origin branches unchanged | `git branch -r` |

## 3. The four phases, with every task

### Phase 1: Foundation, defects and hygiene

| # | Task | Tier | Status | Commit or note |
|---|---|---|---|---|
| 1.1 | Ask v2 receipt verifier and tests | [A] | DONE | `fed9af1` (11 tests, doctests pass) |
| 1.2 | Conduit vote and proposal signing and verification | [A] | DONE | `25053da` (16 Conduit tests) |
| 1.3 | Conduit view-change votes signed and verified (B1, P0) | [A] | OPEN | Live route `api/v1/conduit.py:830` unsigned |
| 1.4 | Classical primitives audited in auth, chronicle, signer | [A] | PARTIAL | Signer done `8d8f6f5`; chronicle clear; TOTP see 3.12 |
| 1.5 | Proxy receipts carry EXTERNAL_RECORDED (B8) | [A] | OPEN | Label defined in `receipt_v2.py`, not applied |
| 1.6 | Ban SHARED_SECRET_MAC on portable records | [A] | DECIDED | Decision 1; not yet enforced in code |
| 1.7 | Presenter in plane registry (2 tests) | [S] | DONE | `1505ed5` |
| 1.8 | Plane registry coverage | [S] | DONE | 18 planes plus surfaces, tested |
| 1.9 | Key-file naming collision (`vk.key` → `vk.pub`) | [S] | DONE | `e76ad76`, digest unchanged |
| 1.10 | Private-key content scan in CI | [S] | DONE | `tests/test_no_private_key_material.py` |
| 1.11 | Consolidate ledger and resume files (canonical resume) | [S] | DONE | `6ead833`, pointer `f410df2` |
| 1.12 | Remove AI-provider strings from code (186 lines, untriaged) | [S] | OPEN | Triage each line: real integration or removable |
| 1.13 | Ledger header and file name reconciled (v1.6 vs v1.7) (B13) | [S] | OPEN | Record a dated decision; do not rename |
| 1.14 | Ledger Current State block refreshed (B14) | [S] | OPEN | Cite appendices K to M |
| 1.15 | `.fix_backups` generator disabled, folder archived | [S] | DONE | `5ae5e97`; archive in secure snapshot |
| 1.16 | Encrypted DB backups moved to secure store | [S] | DONE | Digests in ledger K3 |
| 1.17 | Two deleted images committed as deletion | [S] | DONE | `ef2d12c` |
| 1.18 | Attribution hook (local commit-msg) | [S] | DONE | Local only, not versioned |
| 1.19 | One long-lived branch (`main`) | [S] | DONE | Fast-forward `34b59c0`; remote not touched |
| 1.20 | Auxiliary folders: `laptop-drafts/` archive (B16) | [S] | OPEN | 14 files; one resume prompt names an AI tool |
| 1.21 | Auxiliary folders: `harmos-pitch/` (B17) | [S] | OPEN | Not referenced by any workflow or infra; archive if founder confirms |
| 1.22 | `.claude/settings.local.json` ignored (B19) | [S] | OPEN | Add to `.gitignore` |
| 1.23 | `harmos-backend/status/proof_manifest.json` (B12, B20) | [S] | OPEN | Read by `proof_service`; commit or document generator |
| 1.24 | Frontend mock triage, 70 files (B18) | [S] | OPEN | Classify each; money and identity first |
| 1.25 | FFI boundary prepared | [A] | OPEN | Not started |
| 1.26 | Migration hazard: live-DB guard in env.py (B5, B21) | [S] | DONE | `2140064`; 8 guard tests |
| 1.27 | Migration hazard: per-script review (`gen_0009`, `gen_0010`, `db_check`, `replicate_log`) (B21) | [S] | OPEN | Scripts that run alembic directly need the same guard |
| 1.28 | Incident M1: 3 split columns dropped | [S] | OPEN | Recovery is task 3.1 |

### Phase 2: Screens and full-stack sync

| # | Task | Tier | Status | Note |
|---|---|---|---|---|
| 2.1 | Route and screen map | [S] | OPEN | Prerequisite for 2.2 to 2.4 |
| 2.2 | Missing screens and broken flows | [S] | OPEN | After 2.1 |
| 2.3 | Replace mock-data UI with live calls (B18) | [S] | OPEN | 70 files |
| 2.4 | Endpoint parity, orphan endpoints | [S] | OPEN | After 2.1 |
| 2.5 | Stamp and conclave closed endpoints (503) (B15) | [A] | OPEN | Keep closed until a verifier is qualified |
| 2.6 | Custodian withdrawal status (CHECK D2) | [A] | OPEN | Resume file says closed; code not confirmed |

### Phase 3: Post-quantum, unified hashing, zkML

| # | Task | Tier | Status | Note |
|---|---|---|---|---|
| 3.1 | Apply migration 0015 and 0016 to live, after backup and guard (A1) | [S] | OPEN | Founder go-ahead. Live is at 0015 today |
| 3.2 | Recover dropped split values from November backups (A4) | [S] | OPEN | Approved by the founder after the B5/B21 guard (done). Waiting for the founder's key, supplied out of band; isolated copy |
| 3.3 | Legacy checkpoint row (A2, S8) | [A] | OPEN | After 3.1 and 3.9 (B6). Tag DEV-signed until 3.13 |
| 3.4 | Reject unversioned receipt formats (A3) | [A] | OPEN | Caller check first; 30-day notice; canon rows stay verifiable |
| 3.5 | Validator key chain (A1): Genesis, Synod, validators | [A] | DONE | `bc9fd06`; 8 tests |
| 3.6 | Wire validator chain into a route at startup (B2) | [A] | OPEN | Signed manifest; fail closed when missing |
| 3.7 | DEV-key gate (A10) | [A] | DONE | `bc9fd06`; 6 tests |
| 3.8 | Key class checked where the receipt signer is built (B3) | [A] | OPEN | Approved 2026-11-17: fail-closed rule in decision 9 |
| 3.9 | Trace source of the 14 legacy signatures (B6) | [S] | OPEN | Git history of writers; record result |
| 3.10 | Ask profile stored per receipt; plane ID in binding (B7) | [A] | OPEN | Then the three remaining tamper tests apply |
| 3.11 | Conduit validity bound to chronicle epoch (B10) | [A] | OPEN | Needs 3.6 |
| 3.12 | TOTP and 2FA (B9) | [A] | DECIDED | 1Password (subscription) is the primary second factor for admin, CODEOWNERS, cloud and root accounts. Fallback: RFC 6238 TOTP in Aegis or Ente Auth. SHA-1 TOTP isolated outside PQ claim. Not built |
| 3.13 | Root key ceremony (A7, C6) | [A] + HUMAN | OPEN | SOP draft `ROOT_CEREMONY_SOP_DRAFT.md`. Specialist review, five custodians, witness. Then re-sign 3.3 |
| 3.14 | Session KDF: SHAKE256 or KMAC256 (S7) | [A] | DECIDED | No session KDF exists yet. Use this when built |
| 3.15 | ML-KEM-1024 session layer for service traffic (C1) | [A] | OPEN | Design first; then build |
| 3.16 | PQ transport for Conduit: ML-KEM-1024 + ML-DSA-87 mutual auth (B11) | [A] | OPEN | Merge with 3.15 |
| 3.17 | SLH-DSA-SHA2-256s checkpoints over chronicle (C2) | [A] | OPEN | After 3.13 |
| 3.18 | Optional Bitcoin daily 32-byte root (C3) | [S] | OPEN | Last in phase; outside core services |
| 3.19 | Conservation circuit rebuild on Plonky3, Keccak or SHA3 FRI (C5) | [A] | OPEN | Runs before 3.20. Small circuit tests the FRI pipeline |
| 3.20 | FRI zkML stack, quantized models (C4) | [A] | OPEN | After 3.19. Replaces EZKL (KZG over BN254, non-PQ) |
| 3.21 | Poseidon2 only by documented specialist exception (A9) | [A] | DECIDED | Default Keccak or SHA3 |
| 3.22 | Verdict + bazar merge, `/v2/` gateway, 90-day deprecation (A5) | [S] + [A] | OPEN | Route inventory, founder sign-off, then `Deprecation` and `Sunset` headers. Keep chronicle (Tier 0) and stamp (Tier 1) separate |
| 3.23 | Four core domains behind `/v2/` | [S] | DECIDED | Identity and PQC Vault; Ledger, Chronicle and Checkpoints; Bazar, Disputes and Verdicts; zkML Prover and Verifier |
| 3.24 | Unified crypto facade (SealEngine, VerifyEngine) | [A] | OPEN | Not started. Required before 3.20 |
| 3.25 | CODEOWNERS reviewers (A6) | [S] + founder | OPEN | Founder supplies the governance handle |
| 3.26 | Remote branch deletion (A8) | [S] + founder | OPEN | Check containment in `main`; then delete the stale ones |
| 3.27 | Production Genesis key | HUMAN | OPEN | Only through 3.13 |

### Phase 4: Experimental R&D (gated)

| # | Task | Tier | Status | Note |
|---|---|---|---|---|
| 4.1 | Kun Equation and framework R&D (C8) | [A] | GATED | Needs Phase 3 completion and founder approval. Not started |

## 4. Cross-check gaps (from the external review and my audit)

| # | Gap | Tier | Status | Maps to |
|---|---|---|---|---|
| X1 | View-change votes unsigned on live route | [A] | OPEN, P0 | 1.3 |
| X2 | Validator chain not wired | [A] | OPEN | 3.6 |
| X3 | Key-class check missing on receipt signer | [A] | OPEN | 3.8 |
| X4 | `HARMOS_KEY_CLASS` deployment setting | [S] | OPEN | Set `PROD` in production config; check `harmos-infra` |
| X5 | Migration hazard in other scripts | [S] | OPEN | 1.27 |
| X6 | 14 legacy signatures, unknown origin | [S] | OPEN | 3.9 |
| X7 | Ask binding lacks plane, label, epoch | [A] | OPEN | 3.10 |
| X8 | Proxy label not applied | [A] | OPEN | 1.5 |
| X9 | TOTP on SHA-1 | [A] | DECIDED | 3.12 |
| X10 | Conduit epoch is the view number | [A] | OPEN | 3.11 |
| X11 | Conduit transport unauthenticated | [A] | OPEN | 3.16 |
| X12 | Untracked production input | [S] | OPEN | 1.23 |
| X13 | Ledger version disagreement | [S] | OPEN | 1.13 |
| X14 | Ledger current state stale | [S] | OPEN | 1.14 |
| X15 | Stamp and conclave closed | [A] | OPEN | 2.5 |
| X16 | `laptop-drafts/` archive | [S] | OPEN | 1.20 |
| X17 | `harmos-pitch/` unused | [S] | OPEN | 1.21 |
| X18 | Frontend mock patterns | [S] | OPEN | 1.24 |
| X19 | `.claude/settings.local.json` | [S] | OPEN | 1.22 |
| X20 | `status/` untracked | [S] | OPEN | 1.23 |
| X21 | Live DB guard for other scripts | [S] | OPEN | 1.27 |
| CHECK D1 | Does the live conduit route build the consensus engine? | [A] | OPEN | If yes, X1 is live now |
| CHECK D2 | Is custodian withdrawal closed? | [A] | OPEN | 2.6 |
| CHECK D3 | Do test fixtures contain the 14 legacy sources? | [S] | OPEN | 3.9 |
| CHECK D4 | Do external SDKs depend on `vk.key` by name? | [S] | OPEN | Rename changes a served path |

## 5. Execution waves (dependency order)

| Wave | Tasks | Gate before starting |
|---|---|---|
| **1. Safety and P0** | 1.3 (X1), 1.5 and 3.10 (X7, X8), 3.8 and X4 (X3, X4) | Founder reviews this roadmap |
| **2. Forensics and hygiene** | 3.9 (X6), 3.2 (recovery, isolated), 1.20 to 1.23, 1.13, 1.14, 1.27 | Wave 1 merged and tested |
| **3. Live database and deprecation** | 3.1 (after guard, on a verified backup), 3.3, 3.4, 3.6, 3.11 | Founder sign-off; backup verified; 3.9 complete |
| **4. Consolidation, ceremony and PQ** | 3.22, 2.1 to 2.4, 3.13, 3.17, 3.15, 3.16, 3.19, 3.20, 3.18, 4.1 | Wave 3 complete; ceremony scheduled |

## 6. Decisions that stand (founder)
1. Shared-secret signatures banned, internal and external.
2. Signed PQ checkpoints are the canonical timestamp; Bitcoin optional.
3. zkML: FRI with Keccak or SHA3 by default; Poseidon2 only by documented specialist exception.
4. Merge verdict with bazar, and stamp with chronicle; four core domains behind `/v2/`.
5. Two-tier root: SLH-DSA root, 3-of-5, offline; ML-DSA-87 operational keys in KMS or HSM.
6. `pk.key` outside the repo; checksum recorded; path via `HARMOS_ZK_PARAMS_DIR`.
7. 2FA: 1Password (subscription) primary for admin, CODEOWNERS, cloud and root accounts; RFC 6238 TOTP fallback in Aegis or Ente Auth. No hardware keys.
8. Commits carry human authorship only.
9. Unset `HARMOS_KEY_CLASS` (approved by the founder, 2026-11-17): fail closed. DEV is the default only when `HARMOS_ENV` is `dev`, `local` or `test`, or when `PYTEST_CURRENT_TEST` is set. If both `HARMOS_KEY_CLASS` and `HARMOS_ENV` are unset, or the environment is unknown, startup fails before any socket is bound. The key's `HARMOS-KEYID-V2` class must match the declared class in both directions.

Founder inputs outstanding: governance handle (3.25); November backup key (3.2), supplied out of band. The review's wave order (section 5) is approved as of 2026-11-17 (see section 13).

## 7. Known risks at close
1. Live DB at 0015 with one row's split values lost (M1). Recovery depends on 3.2.
2. Conduit view-change votes unsigned on the live route (X1, P0).
3. Validator chain not wired; Conduit has no runtime key registry (X2).
4. 14 legacy receipts have unknown origin; labelled NONE; do not verify as ML-DSA-87 (X6).
5. Ask rows do not store their profile; verifier pins it in code (X7).
6. Stamp and conclave return 503 by design (X15).
7. Migration 0016 is written and tested but not applied.

## 8. How to resume (any machine)
```bash
cd "<repo root>"
git status --short && git log --oneline -5 && git branch          # expect main only
cd harmos-backend
set -a; . ~/.config/harmos/pqc.env; set +a                         # sourced, never printed
USE_SQLITE=true SQLITE_PATH=/tmp/resume_probe.db ALLOW_PLAN_SELF_SELECT=1 \
  .venv/bin/python -I -m pytest tests/ -q -p no:warnings -p no:cacheprovider | tail -1   # expect 1792 passed, 3 skipped
cd .. && harmos-backend/.venv/bin/python -I -m pytest packages/crypto_core/tests -q -p no:warnings -p no:cacheprovider | tail -1   # expect 5 passed
cd harmos-presenter && .venv/bin/python -I battery/prove_tts.py | tail -1                # expect 17/17
cd ../harmos-frontend-v2 && npm run check | grep COMPLETED                              # expect 0 errors
cd .. && python3 -c "import sqlite3;c=sqlite3.connect('file:harmos.db?mode=ro',uri=True);print(c.execute('select version_num from alembic_version').fetchone())"
# expect ('0015_retire_revenue_split',) until the founder approves 3.1
```
Environment variable names only: `HARMOS_PQC_PRIVATE_KEY` (signing seed, never printed), `HARMOS_ZK_PARAMS_DIR`,
`HARMOS_KEY_CLASS`, `HARMOS_ALLOW_LIVE_DB`, `HARMOS_LIVE_DB_CONFIRM`, `HARMOS_ALLOW_DESTRUCTIVE`, `HARMOS_FIX_BACKUP_DIR`.
Service: `harmos-gateway.service`. Do not restart without permission.

## 9. Commit trail (newest first)
`f410df2` canonical resume pointer · `2118c6e` roadmap · `2140064` live-DB guard · `7087a07` open items ·
`6ae5bed` phase record · `41a74b7` migration 0016 · `bc9fd06` validator chain and DEV gate · `a79078b` cross-verification ·
`34b59c0` architecture and legacy manifest · `04f2d70` ZK parameters · `e76ad76` vk.pub and key scan · `1505ed5` registry ·
`8d8f6f5` frozen core fail-closed · `fed9af1` Ask verifier · `25053da` Conduit signing · `6ead833` canonical resume ·
`ef2d12c` image deletion · `5ae5e97` backup generator

## 10. Close-out
- Committed on `main`. Nothing pushed. Remote branches unchanged.
- Live database unchanged since the incident snapshot.
- No new code is started. Next work starts at Wave 1 after founder review.


## 11. Late cross-check additions (2026-11-16, after the close-out)

Checked against the repository and `origin` on the same day. Nothing below has been changed.

| # | Finding | Evidence | Tier | Status | Recommendation |
|---|---|---|---|---|---|
| L1 | **RESOLVED (ledger O1–O2).** Monorepo is canonical; Q-DECK frontend merged into `harmos-frontend-qdeck/` with history. Earlier finding: `main` and `origin/main` have unrelated histories | `git merge-base` returns nothing. Local has 383 commits origin lacks. Origin has 47 commits we lack, touching 146 files (+36,651 / −1,247). | [S] + FOUNDER | OPEN, governance P0 | Do not push or force-push. Keep both lineages intact (the existing bundle covers local refs). Decide the canonical lineage. If merging, use `--allow-unrelated-histories` on a reconciliation branch, resolve conflicts, and run the full suites before merging to `main`. |
| L2 | Origin carries frontend and Bazar work not in our tree (Ticker Exchange restyle, curtain/arch, Ask screens, API hostname fix) | Origin commits `64b6fce`, `8bb0090`, `20571a8`, `5a51655`, `406aebc` | [S] | OPEN | Compare `harmos-frontend-v2` against origin's frontend before any Phase 2 work. Phase 2 must start from the canonical lineage (L1). |
| L3 | Origin tree contains no private-key headers and no key-like file names | `git grep` for PEM headers and `git ls-tree` for `.key`, `.pem`, `.env` on `origin/main` | [S] | DONE (check recorded) | Repeat this scan before any merge (L1). |
| L4 | SDK compatibility after the Ask, Conduit, key rename and ZK changes | SDKs call `/v1/studio`, `/v1/receipts`, `/v1/fleet`, `/v1/billing`, `/v1/synod`, `/v1/machina`, `/v1/conclave`, `/v1/auth`, `/v1/waitlist`, `/v1/stamp`. None reference `vk.key`. | [S] | OPEN | Run SDK tests against the current backend. Confirm the `receipts` verify responses still have the same shape. |
| L5 | Stray SQLite sidecar copies in the secure store | `live-after-accidental-migration-20261116T173925Z.db-shm` and `.db-wal` (created by opening the snapshot) | [S] | OPEN | Delete both sidecar copies. Keep the main snapshot file and its checksum. |
| L6 | Secure-store manifest is missing two entries | `MANIFEST.txt` has pk.key and the two DB backups only. The live-after snapshot and the git bundle manifest are not listed. | [S] | OPEN | Add entries with size, BLAKE3 and SHA-256. Digests only. |
| L7 | Superseded resume file still reads as current | `docs/collab/RESUME_2026-11-16_ARCHITECTURE.md` | [S] | OPEN | Add a "superseded by" banner pointing to this roadmap. |
| L8 | The migration guard blocks read-only alembic commands on the live file | `env.py` runs the guard at import, so `alembic current` and `alembic history` are refused against live | [S] | OPEN | Allow read-only commands against live. Only upgrade and downgrade need the confirmations. |
| L9 | Infra does not set the new environment variables | `harmos-infra` and `.github` have no `HARMOS_KEY_CLASS` or `HARMOS_ZK_PARAMS_DIR` | [S] | OPEN | Add both to the production configuration, with values decided by the founder. Ties to X4. |
| L10 | Local `main` is not published anywhere | Nothing pushed. Origin is unchanged. | FOUNDER | OPEN | Decision follows L1. |

### Order for L1 to L10
1. L1 (founder decision on the canonical lineage). Blocks any push and any merge.
2. L3 repeated, then L2 (compare frontends). Blocks Phase 2.
3. L4, L5, L6, L7, L8, L9 in one reviewed batch after L1.


### Update: L1 resolved (2026-11-16, ledger appendix O)
- Monorepo `main` is canonical. Q-DECK frontend merged into `harmos-frontend-qdeck/` (155 files, history kept).
- Open: component reconciliation of same-name files (BootSequence, SovereignChamber, App, api.ts), reviewed one by one.
- Open: publishing. Nothing is pushed. Choice of origin branch needs founder decision.


## 12. Frontend status (2026-11-16, final)

| Item | Status | Where |
|---|---|---|
| Boot screen | Owner's final version, kept | `components/BootSequence.svelte` (restored to pre-session version) |
| Audio (toggle, state, libraries) | Owner's final version, kept | `components/AudioToggle.svelte`, `lib/cockpit.svelte.ts`, `package.json` |
| All other screens, components, styles | Q-DECK version, transferred | `src/` (113 files) |
| App shell, entry, local-only files | Owner's, kept | `App.svelte`, `main.ts`, `routes/TreesView.svelte`, `styles/palette.css`, `lib/voice_wav.ts` |
| Q-DECK docs | Copied | `harmos-frontend-v2/docs/qdeck/` |
| Parallel `/qdeck/` copy | Removed | — |
| Q-DECK folder | Removed from disk; in history and snapshot | commit `5204b89^` |
| Check and build | 214 files, 0 errors, 0 warnings; build passes | — |
| Open | Screen logic is Q-DECK's; any merge with the owner's boot and audio work is a later decision | ledger appendix U |


---

## 13. Founder answers: complete record (checked against the history)

Every answer below was given by the founder in the conversation. Where the record has no answer, the row says so.

| # | Question | Founder's answer | Where it is recorded | Status now |
|---|---|---|---|---|
| 1 | Decisions 1–16 (Phase B authorisation) | Approved as written (shared-secret ban, PQ checkpoints, FRI zkML, merges, two-tier root, pk.key outside repo, `.fix_backups` disabled, DB backups out of repo, `vk.pub`, images, human-only commits, one resume, one branch, auxiliary folders, P1–P3 order) | Architecture §2; §6 of this file | Done or in progress, as §6 and §4 show |
| 2 | Adopted recommendations A1–A11 | Proceed. The review's adjustments are part of the adopted position | Architecture §3 | Items in §4 |
| 3 | Lineage: which codebase is canonical | Monorepo `main`. Merge the Q-DECK frontend into it, nothing discarded | Ledger O | Done |
| 4 | Frontend | Your boot screen and audio are final. Every other screen, component and style is Q-DECK's | Ledger U; §12 | Done |
| 5 | Q-DECK folder | Delete it, so it does not confuse | Ledger U3; §12 | Done. In history and snapshot |
| 6 | Final frontend URL | Port 3001, `https://192.168.18.114:3001/`. Do not change the port | README; HANDOFF; ledger X | Recorded |
| 7 | 2FA | 1Password (subscription) as the primary second factor for admin, CODEOWNERS, cloud and root accounts. TOTP fallback in Aegis or Ente Auth. No hardware keys | §6 decision 7 | Decided. Not built |
| 8 | B5 and B21 (live-DB guard) | Approved. Done in `2140064` | §4; ledger L | Done |
| 9 | A4 (recover dropped split values) | Approved after the B5/B21 guard. The key is supplied out of band, never pasted or committed | §3.2 | Waiting for the key |
| 10 | Keep the live DB at `0015` until told otherwise | Implied by "do not touch live until guard"; no go-ahead to apply 0016 | §3.1 | Not applied |
| 11 | Governance handle for CODEOWNERS | Direction: a dedicated governance handle, separate from personal accounts. **No handle name is in the record** | §3.25 | Open: name needed |
| 12 | Unset `HARMOS_KEY_CLASS` rule | Approved 2026-11-17: fail-closed. DEV only when `HARMOS_ENV` is dev, local or test, or `PYTEST_CURRENT_TEST` is set. Both unset: fail startup | §6 item 9 | Decided |
| 13 | Wave order from the external review | Approved as-is 2026-11-17. First two Wave 1 PRs: B5+B21, then B1 | §5 | Decided |
| 14 | Push to origin, and to which branch | Approved 2026-11-17: push to `origin/monorepo-2026-11-17` after a full-history scan. `origin/main` untouched. **Scan result: BLOCKED.** A `.env` with real key names is in the history of `main` (commits `b7227b9`, removed in `6566adb`) and already on `origin/master`. Push is held until the history is rewritten and the credentials are rotated | §2, ledger AC | Decided. Push blocked |
| 15 | Delete stale remote branches | Approved as-is 2026-11-17. Done: bundle verified (sha512 in the snapshot folder). Both branches checked with `merge-base --is-ancestor`, both contained in `main`, then `origin/stage0-foundation` and `origin/stage1-real-pqc` deleted. Remaining remote branches: `baseline-v2`, `main`, `master`, `p0-close-escrow-routes` | §3.26, ledger AC | Done |
| 16 | Write freeze and 30-day read sunset | Approved 2026-11-17 with label rule: writes of unversioned receipts rejected once the caller audit is done. During the 30 days, the 14 legacy rows return `verified: false` with `LEGACY_V1_UNVERIFIED` or `NONE`, never MLDSA87. The 2 canonical v2 receipts stay verified. | §3.4 | Decided. Caller audit pending |

Item 11 (governance handle name) is the only item without an answer. Items 12–16 were answered 2026-11-17 and are recorded above.


---
> **2026-11-17 update:** `packages/crypto_core` was deleted by founder ruling. References above are historical. See `docs/adr/ADR-2026-11-17-crypto-core-deletion.md` (archive tag `archive/crypto_core-final`). Production crypto doctrine: `harmos.lib` single tree.
