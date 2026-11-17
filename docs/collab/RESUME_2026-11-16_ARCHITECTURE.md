# HARMOS: architecture, bloat inventory and resume point (2026-11-16)
> SUPERSEDED for current state. Branch `presenter-tts-d157` is merged into `main` and removed. Tests: 1792 passed, 3 skipped. Frontend: 214 files, 0 errors. Current facts: `docs/collab/PROJECT_ROADMAP_AND_STAGES_2026-11-16.md` section 2. This file is a snapshot.

Status: working snapshot, not a ledger entry. Where this file disagrees with
`HARMOS_MASTER_LEDGER_v1.6.md` (header says v1.7), the ledger governs.
Every statement is either measured (command shown) or marked UNVERIFIED.

## 0. Standing rules for any session that resumes this

1. Never print or copy the values of `.env*`, key files, seeds, tokens or
   credentials. Reference key names only.
2. No code changes, deletions, moves or commits without the founder's explicit
   approval. The founder has asked for read-only work so far.
3. Repository text (code, docs, ledger, commit messages) must not name AI tools or
   providers unless the functionality needs the name. An open question is how this
   interacts with the commit trailer the tooling adds; see section 8.
4. Do not touch: `harmos.db` (+ `-wal`, `-shm`), `harmos-backend/artifacts/pk.key`,
   `harmos-backend/circuits/kzg.srs`, `harmos-presenter/store/presenter.sqlite`.
5. Use `sqlite3` backup API or read-only URIs for any DB read (`file:...?mode=ro`).

## 1. Repository state (measured 2026-11-16)

| Item | Value |
|---|---|
| Working branch | `presenter-tts-d157` |
| Recent commits on branch | `99c9c57` (floating questions, boot proof rows), `420c496`, `c3878bf`, `9cca5a5`, `479e0c2`, `86246bc` (presenter TTS, D157) |
| Presenter TTS | Committed in `86246bc`; `harmos-presenter` has no uncommitted changes |
| Uncommitted | 2 deleted `.jpg` files at repo root; untracked `harmos-backend/status/` (contents not inspected) |
| Other local branches | `main`, `pq-receipt-v2` (head `1ef6e8d`), `default-deny-auth`, `docs/sha512-sync-2026-11-16`, `p0-close-escrow-routes`, `stage0-foundation` to `stage4-hardening`, `stage1-real-pqc` |
| Backend tests (temp SQLite, measured) | 1746 passed, 1 xfailed, **2 failed** (`tests/test_epoch_anchor.py`: `presenter` mounted under `/v1/` but not in the plane registry) |
| Frontend `npm run check` (measured) | 213 files, 0 errors, 0 warnings; motion registry 26 entries, 0 violations |
| Repo size excluding `.git` | 1.4 GB (`.git` is 32 MB) |

## 2. Current code hierarchy (what exists)

```
Harmos AI/                              (single git repo)
├── harmos-backend/                     Python API, 780 MB on disk, ~93k tracked lines in src
│   ├── src/harmos/
│   │   ├── api/v1/                     27 router modules (see section 3)
│   │   ├── services/                   ~33 service modules (ask_*, bazar_*, chronicle, conclave, conduit,
│   │   │                               custodian, fee_engine, oracle, proof, proxy, sentinel, stamp,
│   │   │                               synod, trees, verdict, zk_router, ...)
│   │   ├── lib/                        anchors_ots, epoch, merkle (PQCSigner), planes (registry),
│   │   │                               receipt, receipt_v2
│   │   ├── provers/                    ezkl_engine.py (KZG/BN254, labelled non-PQ)
│   │   ├── models/ schemas/ core/ middleware/
│   │   ├── config.py database.py deps.py default_deny.py main.py
│   ├── tests/                          36 tracked files (incl. redteam/, ask/)
│   ├── scripts/                        30 tracked files (ledger_fix_*, verify_*, build_conservation_circuit*)
│   ├── migrations/                     alembic, head 0012 per older notes (UNVERIFIED on current branch)
│   ├── circuits/, artifacts/           proving/verifying artefacts (see section 4)
│   └── THREAT_MODEL.md, docs/AUDIT.md
├── packages/
│   └── crypto_core/                    Python signer, merkle, receipt, manifest, citadel, zkml,
│                                       accelerated_prover (frozen; NOT imported by backend src)
├── harmos-frontend-v2/                 Svelte + TypeScript, 51k lines in src (137 tracked files)
│   ├── src/components/ src/routes/ src/lib/ src/styles/ App.svelte main.ts
│   └── (phase*.enc / phase*.tar.gz archives in root, see section 4)
├── harmos-presenter/                   Voice and text assistant, 14.8k tracked lines
│   ├── answer/ api/ battery/ config/ corpus/ eval/ ops/ retrieve/ router/ scripts/ store/ voice/
│   └── .venv (465 MB, ignored)
├── harmos-sdk/ (TypeScript, 6 files)   harmos-sdk-python/ (4 files)
├── harmos-infra/ (6 files)             harmos-pitch/ (5 files, no code lines)
├── docs/                               98 tracked files; collab/, DECISIONS/, DOSSIERS/, red-team/, history/
├── HARMOS_MASTER_LEDGER_v1.6.md        296 KB ledger (header: v1.7, revised 2026-11-13)
├── harmos.db (+ WAL/SHM)               live database, untracked, do not touch
└── backups/, .fix_backups/             old snapshots (section 4)
```

### 2.1 Product planes (18, registered in `harmos-backend/src/harmos/lib/planes.py`)

agora, ask, bazar, chronicle, citadel, conclave, conduit, custodian, genesis,
herald, machina, oracle, proxy, sentinel, stamp, studio, synod, verdict.

### 2.2 Mounted but not planes

agent, auth, billing, fleet, mcp, presenter, proof, router, trees, verify,
waitlist, websocket. `presenter` is the one causing the two failing tests.

### 2.3 Cryptographic surface (what the code actually does)

| Location | Primitive | Status |
|---|---|---|
| `harmos-backend/src/harmos/lib/merkle.py` `PQCSigner` | ML-DSA-87 (4627 B sig, 2592 B pk) | The single real signer per THREAT_MODEL T2 |
| `lib/receipt_v2.py` | Domain-separated v2 receipts with evidence labels | Ask verifier does not accept them (defect D1) |
| `services/conduit_service.py:1180` | **Fake signer**: `_sign_hash` = SHA-256(private key + digest), labelled ML-DSA-87; `_verify_signature` raises NotImplementedError | **P0.** `_sign_hash` is called at lines 1199, 1259, 1308 |
| `packages/crypto_core/signer.py` | Ed25519 (lines 14, 42, 105); HMAC-SHA3-512 fallback (66–71) | Not imported by `src/`; guarded by `test_nothing_imports_packages`. Dead in shipped app but still in the repo |
| `api/v1/auth.py:229–234` | TOTP via HMAC-SHA1 (RFC 4226) | Classify as non-PQ interactive 2FA; never sign records |
| `services/chronicle_service.py` | `hmac.compare_digest` only | Not a cryptographic primitive (clear) |
| `provers/ezkl_engine.py`, `circuits/` | EZKL, KZG over BN254 | Non-PQ; labelled not post-quantum (decision 20) |
| `packages/crypto_core/zkml.py`, `accelerated_prover.py` | zkML helpers | UNVERIFIED whether reachable |

Guard gap: `tests/test_no_simulated_pq.py` checks a fixed list of forbidden strings.
It does not catch the conduit fake, so it passes. Threat-model claim T2 ("no
simulated signature in the tree") is false for conduit.

### 2.4 Receipts (measured, read-only)

- `execution_receipts`: 16 rows. All share one top-level JSON shape
  (`action, agent_id, conclave_verdict, cryptographic_attestation, manifest_hash,
  merkle_root, nonce, receipt_id, timestamp`). `cryptographic_attestation` holds only
  `public_key` and `signature`. No version, algorithm ID or evidence label in any row.
- Also present (not inspected): `ask_receipts`, `proxy_receipts`.

## 3. Current API surface, plane by plane (file to plane)

| Plane / module | Router file | Notes |
|---|---|---|
| agora | `api/v1/agora.py` | service `agora_service.py` |
| ask | `api/v1/ask.py` | `ask_pipeline`, `ask_evidence`, `ask_repair`, `ask_verdict`. Verifier defect D1 |
| bazar | `api/v1/bazar.py` | 10+ `bazar_*` services (court, deals, flags, reputation, trust, synod) |
| chronicle | `api/v1/chronicle.py` | `chronicle_service.py`, plus `anchors_ots` |
| citadel | `api/v1/citadel.py` | `citadel_service.py`; `pqc_verify_signature` at line 490 |
| conclave | `api/v1/conclave.py` | Closed (refuses) until rebuilt with party keys |
| conduit | `api/v1/conduit.py` | **P0** fake signer and stub verifier |
| custodian | `api/v1/custodian.py` | Closed |
| genesis | `api/v1/genesis.py` | Dev key only |
| herald | `api/v1/herald.py` | `herald_service.py` |
| machina | `api/v1/machina.py` | Conservation circuit lives here (EZKL) |
| oracle | `api/v1/oracle.py` | `oracle_service.py`, `oracle_semantic.py` |
| proxy | `api/v1/proxy.py` | Receipts lack EXTERNAL_RECORDED label (defect D5) |
| sentinel | `api/v1/sentinel.py` | `sentinel_service.py` |
| stamp | `api/v1/stamp.py` | Closed |
| studio | `api/v1/studio.py` | |
| synod | `api/v1/synod.py` | `synod_service.py` |
| verdict | `api/v1/verdict.py` | `verdict_service.py` |
| (edge) | `auth, billing, fleet, mcp, proof, router, trees, verify, waitlist, websocket, presenter, agent` | `api/v1/router.py` includes all |

Routers were listed from file names; per-route coverage was not measured here.

## 4. Bloat and cache inventory (measured; NOTHING deleted)

### 4.1 Large, ignored, do not delete without decision

| Path | Size | Tracked | Ignored | Class |
|---|---|---|---|---|
| `harmos-backend/artifacts/pk.key` | **529 MB** | no | yes | EZKL proving key. Key file: never mark for deletion; founder decision on location |
| `harmos-presenter/.venv/` | 466 MB | no | yes | Virtualenv; rebuildable from lock |
| `harmos-backend/.venv/` | 217 MB | no | yes | Virtualenv; rebuildable (note: also the serving interpreter for `harmos-gateway.service`) |
| `harmos-backend/circuits/kzg.srs` | 17 MB | no | yes | SRS. Ledger says downloaded by pinned SHA-256; keep |
| `harmos-frontend-v2/node_modules/` | 62 MB | no | yes | Rebuildable from lock |
| `harmos-presenter/store/presenter.sqlite` | 6.4 MB | no | yes | Runtime store; do not delete |
| `harmos.db` (+ WAL, SHM) | 2.3 MB | no | yes | Live database. Do not touch |

### 4.2 Old snapshots and archives (candidates after founder approval)

| Path | Size | Note |
|---|---|---|
| `harmos.db.bak-pre-purge-20261112-002205.enc` | 2.1 MB | Encrypted DB backup (pre-purge) |
| `harmos.db.bak-20261111-221914.enc` | 2.0 MB | Encrypted DB backup |
| `backups/pre-cleanup-20261012.tar.gz` | 2.4 MB | Old cleanup snapshot |
| `backups/` (phase3-pre … phase6-pre-be, phase18, phase19) | ~0.9 MB total | Per-phase copies; superseded by git history |
| `.fix_backups/` | 316 KB, 39 entries | Patch backups |
| `harmos-frontend-v2/phase10–14 .enc/.tar.gz` (10 files) | ~0.3 MB | Packaged phase snapshots |
| `harmos-frontend-v2/.bazar-backup-20261101_164334/` | ~32 KB | Dated backup folder |
| `harmos-backend/phase14m.enc`, `.tar.gz` | 4 KB | Phase snapshot |

Totals: archives and backup-named items about 7.4 MB. `.bak` files on disk: 20
(`*.bak`, `*.bak_*`, `*.bak-*`), all ignored and untracked. Examples:
`harmos-backend/src/harmos/lib/.merkle.py.p0_01.bak` (144 KB, inside `src/`),
`harmos-frontend-v2/src/lib/api.ts.bak-paren` (100 KB, inside `src/`),
`harmos-frontend-v2/src/components/BootSequence.svelte.bak-stage{1,2,3}`.
The `.bak` copies inside `src/` should be deleted once the git history is confirmed.

### 4.3 Caches (safe to clear once tests are not running)

| Path | Size | Note |
|---|---|---|
| `__pycache__/` (all) | 470 dirs, roughly 10 MB | Rebuilt on next import |
| `harmos-backend/.pytest_cache/`, `.ruff_cache/` | ~0.3 MB | |
| `harmos-frontend-v2/dist/` | 3.9 MB | Build output |
| `*.pyc` | included above | |

### 4.4 Logs

79 `*.log` files, 316 KB total (locations under `docs/collab/audit-2026-11-15/` and `harmos-backend/`).
Some are audit evidence. Keep the audit logs; review the rest.

### 4.5 Tracked-file hygiene

- `git ls-files` shows no tracked `.bak`, `.enc`, `.tar.gz`, `.log`, `.sqlite` or `.db` files. Good.
- Tracked public verifying key `harmos-backend/artifacts/vk.key` (260 KB) matches the
  `*.key` ignore rule's name pattern. It is tracked because it was force-added. Founder
  to confirm it is public, then either allowlist it explicitly or rename it.
- Secret-looking tracked file list: only `.env.example` and `vk.key`.

### 4.6 Cleanup manifest (proposed; nothing run)

Phase 1 (safe after founder approval): delete `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`,
`harmos-frontend-v2/dist/`, and the 20 `.bak*` files on disk (after confirming
git history has them). Keep `harmos.db*`, `pk.key`, `kzg.srs`, `presenter.sqlite`, all `.venv`.

Phase 2 (after founder decision): retire `.fix_backups/`, `backups/`,
`harmos-frontend-v2/phase*` archives, and the two `.enc` DB backups (move, do not delete,
until a verified restore check is done). Retire `docs/SESSION-RESUME.md` (superseded).

Phase 3 (after the ledger is consolidated): merge the three overlapping resume files.

## 5. Open defects (ordered by risk; file:line where measured)

| # | Severity | Defect | Location | Status |
|---|---|---|---|---|
| D0 | **P0** | Conduit fake signature SHA-256(private key + digest), labelled ML-DSA-87 | `services/conduit_service.py:1180`, called at 1199, 1259, 1308 | Live; not fixed |
| D0b | **P0** | Conduit voter verify raises NotImplementedError | `conduit_service.py:1184` | Fails closed; not fixed |
| D1 | P0 | Ask verifier rejects v2 receipts (expects 32-byte hex digest) | `services/ask_pipeline.py` ~1363–1420; `api/v1/ask.py:539` | Open; positive test written (xfail) on `pq-receipt-v2` |
| D2 | P1 | Proxy receipts lack EXTERNAL_RECORDED label | `services/proxy_service.py` | Label defined; not applied |
| D3 | P1 | Guard test misses conduit fake signer | `tests/test_no_simulated_pq.py` | Open |
| D4 | P1 | Presenter not in plane registry (2 failing tests) | `lib/planes.py`, `api/v1/router.py:59` | Open |
| D5 | P1 | Closed endpoints: stamp, conclave, custodian | `api/v1/stamp.py`, `conclave.py`, `custodian.py` | Refuse requests until rebuilt |
| D6 | P2 | Dead classical code in frozen core (Ed25519, HMAC-SHA3 fallback) | `packages/crypto_core/signer.py` | Not reachable from `src/`; delete |
| D7 | P2 | TOTP uses HMAC-SHA1 | `api/v1/auth.py:229–234` | Classify; not signing |
| D8 | P2 | Public verifying key name collides with secret-file rule | `harmos-backend/artifacts/vk.key` | Founder to confirm |
| D9 | P2 | Ledger version drift (file v1.6, header v1.7) and stale test counts | `HARMOS_MASTER_LEDGER_v1.6.md` | Open |
| D10 | P2 | Three overlapping resume files | `docs/SESSION-RESUME.md`, `docs/collab/PQ_PROJECT_RESUME.md`, `docs/collab/HANDOFF.md` | Open |
| D11 | P3 | Threat-model claims T2 and T4 not enforced | `harmos-backend/THREAT_MODEL.md` | Open |

## 6. Proposed target structure (recommendation, not decided)

```
harmos/
├── crates/harmos-crypto-rs/     Rust core: ML-DSA-87, ML-KEM-1024, SLH-DSA-SHA2-256s,
│                                SHA-512, SHAKE256; zeroize; mlock; single SealEngine/VerifyEngine
│                                facade. PyO3 binding for Python; wasm-bindgen for TypeScript.
├── packages/crypto_core_py/     PyO3 wrapper only (no primitive code)
├── harmos-backend/
│   └── planes/tier0..tier3/     acyclic plane dependency graph (see 6.1)
│   └── edge/                    auth, proof, router, trees, verify, mcp, fleet, agent, presenter(TTS allowlist)
├── crates/harmos-prover-fri/    Plonky3 / SP1 / RISC Zero worker, Keccak/SHA3 FRI only
├── ledger/                      DECISIONS.cbor signed by genesis key + generated LEDGER.md
├── harmos-frontend-v2/          unchanged layout; verifier via WASM
└── docs/                        one resume file, generated from ledger + git state
```

### 6.1 Plane dependency graph (proposed)

```
Tier 3: synod, verdict, bazar, agora, studio, herald
Tier 2: machina, proxy, oracle, ask, sentinel
Tier 1: custodian, conclave, conduit, stamp
Tier 0: genesis, citadel, chronicle
```

Rule: a plane may depend only on lower tiers. Cross-plane state passes only as signed
envelopes. Consolidation candidates (founder decision): verdict+bazar court, stamp+chronicle.

### 6.2 Envelope (proposed)

Deterministic CBOR (RFC 8949), fixed integer keys: magic, env_version, alg_id
(0x0101 ML-DSA-87, 0x0102 SLH-DSA-SHA2-256s), plane_id, obj_type, evidence_label,
key_id (HARMOS-KEYID-V2, 32 bytes), epoch, seq_nonce, payload SHA-512, payload or
content URI, signature. SignPolicy and VerifyPolicy(epoch) kept separate.

### 6.3 Hash and signature choices (recommended)

- Signatures: ML-DSA-87 (records), SLH-DSA-SHA2-256s (checkpoints, genesis).
- KEM: ML-KEM-1024 internal; hybrid X25519MLKEM768 only at the edge.
- Digests: SHA-512 for structure; SHAKE256 for KDF and key IDs. SHA-256 only for Bitcoin.
- BLAKE3: reject on any security or commitment boundary.
- zkML: Plonky3 or SP1/RISC Zero, Keccak/SHA3 FRI. Reject EZKL/KZG and Halo2/IPA for PQ claims.
- Standards status (per advisor review, UNVERIFIED by me): FN-DSA (FIPS 206) and HQC not final as of 2026-11-16.

## 7. Next actions (queued, each needs founder approval)

1. Fix conduit P0: delete `_sign_hash`; fail closed on `_verify_signature` until real ML-DSA-87 verify; tamper tests.
2. Make `test_no_simulated_pq` behavioural (catch any signer that does not call `PQCSigner`).
3. Delete `packages/crypto_core/signer.py` Ed25519 and HMAC fallback; fail closed at startup if PQC binding is missing.
4. Register `presenter` (or exclude it) so the two plane tests pass.
5. Ask verifier fix, with tests over the 16 receipt shapes.
6. Apply cleanup phases 1–3 (section 4.6).
7. Consolidate the ledger and resume files (D9, D10).

## 8. Founder decisions still open

1. SHARED_SECRET_MAC: internal IPC only, or banned everywhere.
2. Bitcoin anchoring: mirror only, or SLH-DSA checkpoints primary.
3. zkML: Keccak/SHA3 FRI only, or allow Poseidon2 later.
4. Merge overlapping planes (verdict/bazar, stamp/chronicle)?
5. v1 receipt sunset cutoff (16 rows).
6. Genesis key custody: single HSM key, or 3-of-5 Shamir split.
7. Location and need for `pk.key` (529 MB) and `kzg.srs`.
8. Confirm `vk.key` is public; resolve the ignore-rule collision.
9. Commit trailer policy: the tooling adds an attribution trailer to commits, which conflicts
   with the no-AI-reference rule. Decide before any new commit.
10. Whether `harmos-backend/status/` and the two deleted `.jpg` files should be kept or committed.

## 9. How to resume (any machine)

```bash
cd "<repo root>"
git status --short
git log --oneline -5
git branch --show-current          # expect presenter-tts-d157
cd harmos-backend
set -a; . ~/.config/harmos/pqc.env; set +a      # sourced, never printed
USE_SQLITE=true SQLITE_PATH=/tmp/resume_probe.db ALLOW_PLAN_SELF_SELECT=1 \
  .venv/bin/python -I -m pytest tests/ -q -p no:warnings -p no:cacheprovider | tail -3
# expect: 2 failed (plane registry), 1746 passed, 1 xfailed
cd ../harmos-frontend-v2 && npm run check | tail -2
```

Environment variable names only (values are never recorded here): `HARMOS_PQC_PRIVATE_KEY`,
`ALLOW_PLAN_SELF_SELECT`, `USE_SQLITE`, `SQLITE_PATH`. Gateway service unit name:
`harmos-gateway.service` (do not restart without permission).

## 10. Sources

- Measurements: this session, read-only (`du`, `git ls-files`, `git check-ignore`,
  `git grep`, read-only SQLite URI, pytest on a temp DB, `npm run check`).
- Review input: external architecture review (2026-11-16). Its standards claims are marked
  UNVERIFIED here unless I measured them.
- Ledger: `HARMOS_MASTER_LEDGER_v1.6.md` (governs where it disagrees).

## 11. Addendum: cross-check and cleanup log (2026-11-16, later the same day)

This addendum supersedes section 4's "nothing deleted" status. Sections 1–10 are unchanged
except where noted below.

### 11.1 Cross-check: items the first pass missed, and their status

| Item | Size | Status | Reason |
|---|---|---|---|
| `oracle_rag.sqlite` | 32 KB | KEEP (live) | `config.py` `ORACLE_RAG_STORE` points at it |
| `harmos-system-prompt.md` | 32 KB | KEEP | Cited by ledger, handoff, roadmap |
| `Modelfile.aegis`, `Modelfile.harmos` | 11 KB, 4 KB | KEEP | Cited by tracked docs |
| `THEME_CONTRACT.md`, `STATE.yaml`, `PHASE-0-DECISIONS.md`, `PARAMETERS.md`, `PROJECT_MANIFEST.md`, `README.md`, `README-SETUP.md`, `DROP-1-README.md` | 7–15 KB each | KEEP | Tracked project documents |
| `run_gateway.py`, `package.json` (root) | <1 KB | KEEP | Tracked; not reviewed in depth |
| `.stignore`, `.gitattributes`, `.github/` | small | KEEP | Tracked configuration |
| `.claude/settings.local.json` | 3 KB | KEEP, do not publish | Local tool settings; may hold permission rules |
| `harmos-pitch/` | 1.6 MB, 5 files | KEEP, not reviewed | Pitch material; founder to decide |
| `harmos-infra/` | 52 KB, 6 files | KEEP, not reviewed | Infrastructure definitions |
| `docs/collab/laptop-drafts/` | duplicates | REVIEW | Duplicate resume prompt also at `docs/collab/`; founder to decide |
| `docs/collab/audit-2026-11-15/` | logs and theme files | KEEP | Audit evidence |
| `harmos-backend/status/proof_manifest.json` | 1.5 KB, untracked | KEEP | Read by `services/proof_service.py` and written by `scripts/build_proof_manifest.py`; not removed |
| `harmos-frontend-v2/docs/blueprint/README-SETUP.md` | small | KEEP | It is a how-to that creates backup folders; not a file deletion |
| Two deleted `.jpg` files | tracked in baseline commit | LEFT AS IS | Deleted in the working tree by someone else; restoring or committing needs your decision |
| `.fix_backups/` | 316 KB, 39 entries | **KEEP, open incident** | Ledger D107 and F40: "regenerated, unexplained, OPEN". Deleting it would destroy evidence of an open issue |
| `harmos.db.bak-*.enc` (two encrypted DB backups) | 2.1 MB each | KEEP | Recovery points for the live DB; founder decision |
| `harmos.db`, `harmos.db-wal`, `harmos.db-shm` | 2.3 MB, 0, 32 KB | KEEP | Live DB |
| `harmos-backend/artifacts/pk.key` | 529 MB | KEEP | Proving key; founder decision on location |
| `harmos-backend/circuits/kzg.srs` | 17 MB | KEEP | SRS; ledger says pinned by SHA-256 |
| `harmos-presenter/store/presenter.sqlite` | 6.4 MB | KEEP | Runtime store |
| `.venv` folders, `harmos-frontend-v2/node_modules` | 466 MB, 217 MB, 62 MB | KEEP | Rebuildable, but in active use; removal not requested |
| `harmos-frontend-v2/dist/` | 3.9 MB | KEEP | Build output; netlify.toml and the preview rely on it |

### 11.2 Deleted in this pass (archived first, then removed)

Archive (outside the repo, verified before deletion):
- `/home/harmos/harmos-archive-20261116/removed-untracked-20261116.tar.gz` (7.3 MB, 53 entries)
- `.sha256` and `.list.txt` alongside it

What was removed (all untracked, checked with `git ls-files --error-unmatch`):
- 20 `*.bak*` files, including copies inside `harmos-backend/src/` and `harmos-frontend-v2/src/`
- 14 phase archives: `harmos-frontend-v2/phase10–14` (`.enc` and `.tar.gz`, plus `phase13b`) and `harmos-backend/phase14m` (`.enc` and `.tar.gz`)
- `backups/` tree (`pre-cleanup-20261012.tar.gz`, `phase3-pre` through `phase19` directories)

Caches removed: every `__pycache__`, `.pytest_cache` and `.ruff_cache` directory, excluding `.venv`, `node_modules` and `.fix_backups`. Count after: 0.

Verification: `git status --short` shows only the two pre-existing deletions, the untracked `harmos-backend/status/`, and this resume file. No tracked file changed.

Restoring a removed file: extract the archive (`tar -xzf ... -C "<repo root>"`), or extract a single entry listed in `removed-untracked-20261116.list.txt`.

### 11.3 Items still open (need a founder decision)

1. `.fix_backups/` (D107 / F40). Keep as evidence, or investigate what regenerates it and then archive it.
2. The two encrypted DB backups. Keep as recovery points, or move them to a secured offline store.
3. `pk.key` (529 MB). Keep in place, or move to a secured location with a documented path.
4. `docs/collab/laptop-drafts/` duplicates.
5. `harmos-pitch/` and `harmos-infra/`: not reviewed. Confirm whether these are in use.
6. The two deleted `.jpg` files.
7. Commit policy for `.claude/settings.local.json`, `harmos-backend/status/`, and this file.

### 11.4 Corrections to earlier sections

- Section 4.1 and 4.2 sizes and statuses are still accurate for the items that remain. The archive items in 4.2 are removed as described in 11.2.
- Section 4.3 cache sizes are superseded: caches are removed.
- Section 4.6 "phase 1" and "phase 2" plans are partly executed (caches, the `.bak` copies, phase archives and `backups/`). `.fix_backups/` and the DB backups are not executed (11.3).

## 12. Correction and Phase B log (2026-11-16, final pass)

### 12.1 Correction to section 11
Section 11.1 says the two encrypted DB backups were kept. That was wrong. My earlier cleanup
pattern (`*.bak-*`) matched them, and they were removed from the repo. They were restored
from the verified archive and are now in `/home/harmos/harmos-secure-store/` (see ledger K3).

### 12.2 Phase B actions completed
- Safety snapshot: `/home/harmos/harmos-snapshot-20261116/` (git bundle of all refs, verified; `.fix_backups` archive; this file; checksums).
- Generator fixed: `harmos-backend/scripts/apply_fixes.py` writes backups to `HARMOS_FIX_BACKUP_DIR` (default outside the repo). Repo `.fix_backups/` removed after archiving.
- Proving key moved out of the repo (ledger K2). Consequence: 3 conservation ZK tests skip locally.
- Encrypted DB backups restored to the secure store (ledger K3).
- Nine merged local branches deleted; `main` and `presenter-tts-d157` remain.
- Commit-msg hook strips tool attribution lines (`.git/hooks/commit-msg`, local only).
- `PQ_PROJECT_RESUME.md` marked canonical; `SESSION-RESUME.md` archived.
- Two deleted `.jpg` files committed as deletions (no references).
- Ledger appended (Appendix K). No earlier ledger text edited.

### 12.3 Verification
Backend suite after changes: 1743 passed, 3 skipped, 1 xfailed, 2 failed. The 2 failures are the known plane-registry tests (`presenter`). The 3 skips are the conservation ZK tests (pk.key absent, see above). No new failures.

### 12.4 Not done, and why
| Item | Why not done |
|---|---|
| Conduit fake signature (P0) | Real verification needs a validator public-key source. No registry exists. Design decision needed; also a security-boundary change |
| Ask verifier (P0) | Needs a choice of digest scheme first (ledger/resume: "pick one digest scheme") |
| Remove classical fallback in `packages/crypto_core/signer.py` | Security boundary; the directive assigns it to specialist review. Dead code today (not imported by `src/`) |
| Rename `vk.key` to `.pub` | About 20 references across code, scripts, tests; changes a served artifact path. Needs its own commit with the test run |
| Shared-secret ban; ML-KEM session establishment | New cryptographic design. Specialist review |
| Receipt cutoff (16 rows) | Founder decision 19 ("does anyone rely on them?") is still open; rejecting unversioned receipts could break callers |
| Root key ceremony (3-of-5) | Human ceremony; cannot be done in code |
| Domain consolidation and /v2/ gateway | Large refactor; needs its own plan |
| Remote branch deletion | Outward-facing; not done without confirmation |

### 12.5 Open decisions from this pass
1. Proving key access for the ZK tests: symlink back into `artifacts/`, or an environment variable.
2. Validator public-key source for Conduit (Genesis or Synod certificates, or a fixed registry).
3. Which specialist reviews the Item 16 fixes, given the tier rule.
4. Delete the remote stale branches on origin, or keep them.


---
> **2026-11-17 update:** `packages/crypto_core` was deleted by founder ruling. References above are historical. See `docs/adr/ADR-2026-11-17-crypto-core-deletion.md` (archive tag `archive/crypto_core-final`). Production crypto doctrine: `harmos.lib` single tree.
