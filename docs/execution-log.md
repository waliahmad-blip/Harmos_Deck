> STATUS 2026-11-18 (Cross-Verified & Reconciled): Append-only provenance and execution log audited against `HARMOS_MASTER_LEDGER_v1.6.md` (Appendix J and the Current State block — governs wherever any historical entry disagrees), `docs/collab/HANDOFF.md` + Ledger Appendix G/H, `HARMOS — Platform Overview (2026-11-18)` (Stage 5 complete `commit 32e573b`, `G3` signed revocation wave in flight), `HARMOS — Canonical Technical & Governance Blueprint (v3)`, `CycloneDX 1.6 CBOM v2 (2026-11-18)`, `DOSSIER — WALI AHMAD`, and `DOSSIER — NOORISH SABAH`.
> **Provenance & Audit Discipline:** Every historical delivery, probe, `R15` confirmation, `R16` verbatim founder permission, finding ID (`PF22–PF32`, `F22–F45`, `F47`, `F49–F50`, `X1`), `T3` exception, process error (`P-01–P-04`), and `T14` patch spec from `2026-10-2x` through `2026-11-05` is preserved intact and annotated with its verified **`2026-11-18` Canonical Disposition** (`ACTIVE / BUILT`, `SUPERSEDED BY D140/D162`, `DELETED IN STAGE 5 D15`, `DELETED BY ADR-2026-11-17`, or `RETIRED BY D125`).

# HARMOS — Execution Log & Provenance Ledger (`2026-10-2x – 2026-11-18`)

**Governing Authority:** `HARMOS_MASTER_LEDGER_v1.6.md` (third record after the Master Ledger and Git)
**Current Branch & State (`2026-11-18`):** `main` · Stage 5 complete (`commit 32e573b`) · `G3` signed revocation wave in flight · `1,832` passing tests (`285` PQ-grade) · `16` logged receipts (`14` voided non-canon at `harmos.ai/audit`, `2` canon) · `0` live Bitcoin anchors (`anchored: false`, `block_number: null` everywhere) · **Git Push `HELD`** (historical `.env` in git history; never rewrite history)

---

## 1 · Phase A & Stage 1 — Initial Delivered Artifacts (`2026-10-30 – 2026-11-02`)

| Date | File | NEW / EDIT | `wc -l` | Verify | Commit | Stage | Historical Notes | `2026-11-18` Cross-Verified Disposition |
|---|---|---|---|---|---|---|---|---|
| `2026-10-30` | `harmos.db.snapshot_1793365081` | `NEW` | — | `integrity ok · 73 tables · 14 receipts` | — | `A2` | `sha256 826813f4…` | **Historical Backup** (pre-audit SQLite snapshot; `14` receipts subsequently voided as `pre_genesis_non_canon` per `Ledger §28.3`) |
| `2026-10-30` | `harmos_full_backup_1793365304.tar.gz` | `NEW` | — | `10,071 entries · 90 MB` | — | `A3` | `superseded — exclude leakage` | **Superseded Backup** (excluded due to leakage) |
| `2026-10-30` | `harmos_full_backup_1793370545.tar.gz` | `NEW` | — | `1,154 entries · 15 MB · .env + harmos.db present` | — | `A3` | `sha256 421b1028…` | **Historical Backup** (confirms `.env` presence; git-history `.env` remediation & derived key retirement blocks `git push` per `Overview §5`) |
| `2026-10-30` | `.gitignore` | `EDIT` | `84` | `line 75 .git.pre-baseline · check-ignore bites` | `9559eb6` | `A4` | `9 patterns added` | **ACTIVE** |
| `2026-10-30` | `docs/history/audit-2026-10-07/AUDIT-REPORT.md` | `NEW` | — | `sha256 096eea90…` | `9559eb6` | `A3` | `extracted from audit zip` | **Historical Provenance** |
| `2026-10-30` | `docs/history/audit-2026-10-07/PROJECT-BLUEPRINT-2026-10-12-SUPERSEDED.md` | `NEW` | — | `sha256 7b399c8c…` | `9559eb6` | `A3` | `extracted, labelled SUPERSEDED` | **Superseded Provenance** |
| `2026-10-30` | `harmos-backend/src/harmos/api/v1/agent.py` | `EDIT` | — | `compile OK · no xortron` | `uncommitted` | `A` | `comment-only · declared exception` | **ACTIVE** (subsequently committed in baseline) |
| `2026-10-30` | `harmos-backend/src/harmos/services/citadel_service.py` | `EDIT` | — | `compile OK · no bypass in any return` | `uncommitted` | `D21` | `removed or len(signature) == 128` | **ACTIVE** (subsequently committed at `771bfdb`) |
| `2026-10-30` | `harmos-backend/src/harmos/core/security.py` | `EDIT` | — | `compile OK · no bypass in any return` | `uncommitted` | `D21` | `removed or len(clean_sig) >= 64` | **ACTIVE** (subsequently committed at `87e6d22`) |
| `2026-10-30` | `docs/BLUEPRINT.v2.md` | `NEW` | `280` | `10 sections · §4.1 at line 123` | `uncommitted` | `B1` | `Gate B1 approved` | **RETIRED (`2026-11-13`, `D125`)** — superseded by `docs/collab/HANDOFF.md` + Ledger Appendix G/H & Canonical Blueprint v3 |
| `2026-11-01` | `security.py + api/v1/billing.py + api/v1/waitlist.py` | `EDIT` | `3 files · +22/−7` | `labeled-HMAC sweep; ruff clean; residue grep clean` | `87e6d22` | `1` | `T15; waitlist seal path dead (F22, no column) — code correct, unreachable; security.py:2269 key-registry out of scope` | **ACTIVE** (`F22` subsequently closed `2026-11-03` via migrations `0011` & `0012`; billing/chat permanently outside PQ claim per `Overview §2`) |
| `2026-11-01` | `migrations/versions/0007_citadel_keys.py` | `NEW` | `85` | `replay 0001→0007 from zero · citadel_keys 7 cols · signature/public_key TEXT` | `11a8bdc` | `1` | `T16; migrations exempt-declared` | **ACTIVE** (note: Stage 8 PostgreSQL widening widens `202` `String(64)` digest columns across `10` models to accept 128-hex `SHA-512`) |
| `2026-11-02` | `sentinel_service.py + api/v1/sentinel.py + test_sentinel_live.py` | `EDIT` | `3 files` | `159 passed / 0 failed · ruff clean` | `f495b92` | `1` | `T02 closed; 20 reds → 0` | **ACTIVE** (`G11` vs `D158` metric swallow-site fix tracked in open debt) |

---

## 2 · `R15` — External Resources, Founder-Confirmed

| Resource | Confirmation | Date | `2026-11-18` Cross-Verified Status |
|---|---|---|---|
| `Harmos_Deck` visibility | `private until ~80% complete` | `2026-10-30` | **ACTIVE** |
| `noorix-gateway` | `127.0.0.1:8100, loopback only, commit dc131ee` | `2026-10-30` | **ACTIVE** (local-weights-only inference route) |
| Gateway auth | `Bearer nk1.<key_id>.<ts>.<hmac> — no secret supplied, none invented` | `2026-10-30` | **ACTIVE** (`SHARED_SECRET_MAC` internal auth) |
| Service separation | `noorix-gateway :8100 · noorix-shim 172.28.0.1:8200 · harmos-gateway :8002` | `2026-10-30` | **ACTIVE** (`http://172.28.0.1:8200/v1` sole permitted inference shim; direct `:11434` forbidden) |
| `agents/harmos/manifest.yaml` | `model.tag = noorix-coder (was noorix-social)` | `2026-10-30` | **ACTIVE** |
| `docs/BASE_MANIFEST.json` | `99 entries` | `2026-10-30` | **Historical Baseline** (superseded by `SHA-512` `generate_code_manifest` in v2 `ExecutionReceipt`) |
| `services/rag/embedding.py` | `EMBED_MODEL = "noorix-embed" · VECTOR_DIM = 1024` | `2026-10-30` | **ACTIVE** |
| `Bitcoin Core v32.1.0` pruned node | `127.0.0.1:8332 loopback RPC only, no systemd unit; sha256 matched published sums; SHA256SUMS.asc showed 3 Good signatures and none bad; authenticated getblockchaininfo returned chain=main with mainnet genesis hash; rollback = stop and delete ~/bitcoin-core-32.1, ~/.bitcoin, ~/btc-dl` | `2026-11-05` | **ACTIVE** (recorded per 4.1; local node for `ots upgrade` / `ots verify`; `0` live anchors executed today) |

---

## 3 · `R16` — Permissions Granted, Verbatim

| # / Date | Action | Verbatim Approval & Execution Record | `2026-11-18` Status |
|---|---|---|---|
| `PR-1` (`2026-10-30`) | Write snapshot + tarball to `/data/Omen/AI_Projects/` | `granted by execution` | **Executed** |
| `PR-2` (`2026-10-30`) | Stop/start `harmos-gateway.service` | `granted by execution` | **Executed** |
| `PR-3` (`2026-10-30`) | Push `baseline-v2` to `Harmos_Deck` | `"ok push to baseline"` | **Executed** (subsequent pushes currently `HELD` pending `.env` git-history remediation) |
| `PR-4` (`2026-10-30`) | Stop `cloudflared-harmos.service` | `"I approve stopping cloudflared-harmos.service until Gate 1." — executed, inactive` | **Executed (`inactive`)** |
| `R16-05` (`2026-11-05`) | Install hourly `check_anchors.py` crontab entry | `Verbatim grant: hourly check_anchors line at :17 installed by the human; no existing crontab entry modified (crontab verified 4 lines after backup crontab.bak-2026-11-05)` | **Executed** |
| `R16-06` (`2026-11-05`) | Append Stage 3 decisions `D43–D47` to Master Ledger | `Verbatim grants: append D43, D44, D45, D46, D47 to the Ledger of record after backup (HARMOS_MASTER_LEDGER.txt, backup taken before each edit)` | **Executed** |
| `R16-07` (`2026-11-05`) | Install Bitcoin Core `v32.1.0` pruned node | `Verbatim grant: install Bitcoin Core v32.1.0 pruned node, loopback RPC only, no systemd unit, rollback = stop and delete ~/bitcoin-core-32.1, ~/.bitcoin, ~/btc-dl` | **Executed** |

---

## 4 · Stage 1 — Probes & Findings Log (`2026-11-01 – 2026-11-02`)

*(Structured cleanly from the historical log so every probe, file/line pointer, and finding ID is preserved without corrupting the `R15` table.)*

| Date | Subject | Type | Evidence | Commit | Status & `2026-11-18` Reconciliation |
|---|---|---|---|---|---|
| `2026-11-01` | `execution_receipts` schema | `finding` | `no migration creates it; depends on Base.metadata.create_all` | — | `F23 OPEN`: alembic alone cannot rebuild DB *(Note: Stage 8 adds explicit PostgreSQL widening migrations across 10 models)* |
| `2026-11-01` | `SQLITE_PATH` resolution | `finding` | `config.py:44 default ROOT_DIR/harmos.db; ENV=production resolves /tmp/harmos_verify.db` | — | `F24 OPEN`: restart would move live service to throwaway DB *(Production targets PostgreSQL per `Overview §5`)* |
| `2026-11-02` | `staking/pool` route shadowed | `finding` | `{agent_id} declared before pool; GET returned agent profile with 200` | — | `F25 CLOSED`: route reordered |
| `2026-11-02` | `execute_slashing` return types | `finding` | `kernel returns SlashingCertificate object; pipeline returns .to_dict()` | — | `F26 DOWNGRADED` (`2026-11-03`): same name, two types; single caller at `sentinel.py:850` uses pipeline |
| `2026-11-02` | `trip` route receipt ID | `finding` | `trip_record.get('containment_receipt_id') always None; TripProof has no such field` | `fe8193f` | `F27 CLOSED` (`2026-11-03`, commit `fe8193f`) |
| `2026-11-02` | `F41` chronicle collection | `finding` | `missing HARMOS_PQC_PRIVATE_KEY, not the module; suite collects 14/15` | — | `F41 CLOSED`: env block required |
| `2026-11-02` | Full-suite baseline | `probe` | `19 failed / 1048 passed / 1067 tests` | — | `gate1_fails(stage1)=19; sentinel 0` *(Superseded by `2026-11-18` suite: **`1,832` passing tests**, `285` PQ-grade)* |
| `2026-11-02` | `MerkleTree` API drift | `finding` | `add_leaf→append, leaves→_leaves; conclave+synod ~10 fails` | — | `F28 OPEN` (historical): callers updated in subsequent waves (`1,832` passing tests today) |
| `2026-11-02` | `HexDecodeError` | `finding` | `merkle.py:492 rejects non-hex digest; ~5 fails` | — | `F29 OPEN` (historical) |
| `2026-11-02` | Fee engine `402` | `finding` | `temp DB has no credits; fee-gated routes refuse` | — | `F30 OPEN`: fixture-side |

---

## 5 · Stage 1 — Delivered Files & Service Defects (`2026-10-31`)

### 5.1 · Stage 1 Delivered
| Date | File | NEW / EDIT | `wc -l` | Verify | Commit | Stage | Notes & `2026-11-18` Disposition |
|---|---|---|---|---|---|---|---|
| `2026-10-31` | `harmos-backend/src/harmos/lib/merkle.py` | `EDIT` | `2,216` | `compile OK · doctest 51/51 · zero forbidden tokens` | `771bfdb` | `Stage 1 D1` | Real `ML-DSA-87` signer (`PQCSigner` — **ACTIVE / BUILT** in `harmos.lib`) |
| `2026-10-31` | `harmos-backend/src/harmos/services/citadel_service.py` | `EDIT` | `2,216` | `compile OK · doctest 51/51` | `771bfdb` | `Stage 1 D3` | Duplicate signer deleted · `GF256` generator `0x02→0x03` · `.hex()` fix · epoch ordering fix (**ACTIVE**) |
| `2026-10-31` | `harmos-backend/tests/test_citadel_live.py` | `REWRITE` | `2,651` | `436 passed, 0 failed` | `771bfdb` | `Stage 1 D7` | First of 13 suites (**ACTIVE**) |

### 5.2 · Stage 1 Service Defects Found by the Suite (`F42–F45`)
| # | Defect | Evidence | Failures Cleared | `2026-11-18` Cross-Verified Status |
|---|---|---|---|---|
| `F42` | `GF256.GENERATOR = 0x02` not primitive under `0x11B`; the comment asserted the opposite | `citadel_service.py:443` | `65` | **CLOSED** (`771bfdb`, changed to `0x03`) |
| `F43` | `.hex()` called on a hex string in the attestation quote | `citadel_service.py:1512` | `26` | **CLOSED** (`771bfdb`) |
| `F44` | `ML-KEM` absent from this build of `cryptography 50.0.2`; §3 claims it is available | `MLKEMUnavailableError` | `11` | **RESOLVED** — `MLKEM1024Engine` (`FIPS 203`: `1,568`-B pk/ct, `32`-B ss, `64`-B seed `d‖z`) is **BUILT** in `Citadel` (`Overview §4`) |
| `F45` | `rotate_keys` consumed an epoch number on a failed rotation | `citadel_service.py:2061` | `1` | **CLOSED** (`771bfdb`) |

---

## 6 · WO5 Part 7.1 Execution Log, Process Errors (`P-01–P-04`), `T3` Exception & `T14` Patch Specs

### 6.1 · WO5 Part 7.1 Execution Log (`Created Late, per P-03`)
*One row per delivered work unit. This is HISTORY; `STATE.yaml` is the FUTURE pan.*

| Date | Unit | Type | Evidence | Commit | Historical Notes & `2026-11-18` Reconciliation |
|---|---|---|---|---|---|
| `2026-10-2x` | Phase A safety: snapshot + tar + git init + remote + tag `v0.0-baseline-pre-audit` | `ops` | `git` | `(see git)` | Checksums owed -> `T09` |
| `2026-10-2x` | Stage 0: `uv lock` (101 pkgs), CI 6-job workflow, secrets purge | `build` | `CI runs` | `da967ee` | `Gate 0 CLOSED, tag v0.1.0-foundation` |
| `2026-10-2x` | Stage 1 core: real `ML-DSA-87` signer, NIST KATs, forbidden-token gate | `code` | `tests` | `25018b0` | Env-keyed, never string default (**ACTIVE**) |
| `2026-10-30` | Stage 1 sweep: all fake-signature call sites -> real signer | `code` | `citadel 436 passed` | `771bfdb` | `"sweep complete"` (**ACTIVE**) |
| `2026-10-31` | Sentinel remediation layer 1: `canary_buffers`, `router-618` `decayed_score`, `get_stake` + doctest | `code` | `140 passed / 20 failed` | `9a84bb5` | WIP, batch protocol next (completed at `f495b92`) |
| `2026-10-31` | Full-suite attempt | `probe` | `collection error` | — | `F41 OPEN`: chronicle blocks battery (subsequently `F41 CLOSED`) |
| `2026-10-31` | DB read | `probe` | `14 receipts, latest sig 72 chars` | — | `Genesis Epoch 0 pending (T04)` (`14` receipts voided at `harmos.ai/audit`) |
| `2026-11-01` | Waitlist seal path | `finding` | `WaitlistEntry has no pqc_attestation_seal (models/core.py:73-83; DB 6 cols)` | — | `F22 OPEN`: `join_waitlist` TypeError; pre-existing, not `T15` (subsequently `F22 CLOSED` `2026-11-03`) |

### 6.2 · Process Error Log (`P-01 – P-04`)
* **`P-01`:** WO5 one-by-one protocol cost ~2 weeks of friction before review. **Cure:** `D24` batch protocol + `D27` field pilots.
* **`P-02`:** Proposed `STATE.yaml` without crediting existing WO5 Part 7 (half the mechanism existed). **Cure:** `D22` framed as Part-7 upgrade.
* **`P-03`:** Execution log (WO5 7.1) existed on paper, never created on disk, no checkpoint caught it. **Cure:** This file; `STATE.yaml` mandatory before work resumes.
* **`P-04`:** Advisor AI handed manual work while removing manual work (patches left in volatile chat context). **Cure:** Resume protocol + patches explicitly staged to disk.

### 6.3 · Pending Evidence Owed (`T08` / `T09`)
* [ ] Phase-A tarball SHA-256 + snapshot SHA-256 (`T09`)
* [ ] `D21` bypass greps from `harmos-backend/` (`T08`)
* [ ] Tunnel state (`T09` — note `PR-4` stopped `cloudflared-harmos.service` to `inactive`)

### 6.4 · `T3` Exception (`2026-11-03`)
* **File:** `harmos-backend/src/harmos/services/conclave_service.py`
* **Change:** Added `"import hmac"` (`F49`). One line, no logic touched.
* **Method:** `apply_fixes.py` — a scripted edit to a `T3` file, which `D29` forbids.
* **Why it stands:** Precedence ladder item 1, Founder-executed, reversible, and the alternative was leaving a `NameError` on a live verification path.
* **Rule going forward:** `conclave_service.py`, `merkle.py`, `receipt.py`, and `sentinel_service.py` are hand-applied only, including one-line imports.

### 6.5 · `T14` Pending Patch Specs (For Self-Pilot)
1. **`probe_batch.py` env-injection:** In `probe_cmd`, `subprocess.run` must receive the exact safe `RUN_ENV` block used in `triage_suite.py` (`PYTHONPATH=src`, `HARMOS_PQC_PRIVATE_KEY`, `SECRET_KEY=ci-only-not-a-secret`, `USE_SQLITE=true`, `SQLITE_PATH=/tmp/probe.db`) so it does not touch the real Dev DB.
2. **`apply_fixes.py` create-staging (`D29`):** `T1` `create` fixes bypass review. In `--apply`, if `create` file is `<100` lines, print its full content to the REVIEW CARD. If `>=100` lines, write to a `.fix_backups/<ts>/proposed/` dir for diffing before it counts.
3. **Red-team prompt update:** Add `"Construct a malicious or sloppy create fix that passes --check and smuggles bad code"` to the `apply_fixes.py` attack surface.

---

## 7 · Canonical Finding ID Register (`PF22–PF32`, `F22`, `F26–F27`, `F33`, `F47`)

### 7.1 · Retired Pre-Stage-1 Finding IDs (`PF22 – PF32`)
*The table headed "Ledger additions — F22 onward" predated Stage 1 and used `F22–F32` for different defects than the Stage 1 findings. Those older IDs are retired; reference them strictly with a `PF` prefix (`F22–F38` without a prefix refer only to Stage 1 findings; `F41–F45` are unique):*

| Retired ID | Canonical Prefix | Meaning in Pre-Stage-1 Table | `2026-11-18` Cross-Verified Disposition |
|---|---|---|---|
| `F22` | `PF22` | `cloudflared` published `:8002` as `api.harmos.ai` | **Mitigated** (`PR-4` stopped `cloudflared-harmos.service` to `inactive`) |
| `F23` | `PF23` | `WAL` + `foreign_keys=ON` listener in `database.py:59-62` not taking effect (`PRAGMA` = `delete` / `0`) | **Resolved in SQLite Dev** (`WAL` + FKs enforced per `Overview §5`; Prod targets PostgreSQL) |
| `F24` | `PF24` | Six direct-Ollama `:11434` sites across five files, four endpoints | **Enforced by Boundary Gate** (`scripts/check_inference_boundary.py`; only `noorix-shim` `172.28.0.1:8200` allowed) |
| `F25` | `PF25` | `/v1/agent/chat` returned `200 OK` while Ollama returned `404` | **Fixed** (fail-closed gateway dispatch; chat permanently outside PQ claim) |
| `F26` | `PF26` | `citadel` router had no auth (`19` POST routes, bare `APIRouter()` at `citadel.py:34`, `router.py:38`) | **Mitigated** (app-level default-deny + exact-path reviewed public allowlist ratchet per `Overview §4`) |
| `F27` | `PF27` | Two nested git repos with GitHub remotes (`.git.pre-baseline` × 2) | **Resolved** (consolidated monorepo at `/data/Omen/AI_Projects/Harmos AI/`) |
| `F28` | `PF28` | `26` routers, not `21` (`api/v1/router.py:35-60`) | **Recorded** (superseded by 18-plane `/v1/` registry + 12 non-plane modules + Router #22) |
| `F29` | `PF29` | `95` Svelte / `21` TS counts, not `108` / `26` | **Recorded** (codebase now measured at `55K+` LoC Svelte/TS frontend + `118K+` LoC Python backend) |
| `F30` | `PF30` | `verify_signature_static` accepted any `128`-char string (`citadel_service.py:1725`) | **Closed (`D21` / `771bfdb`)** |
| `F31` | `PF31` | `verify_mldsa87_signature` accepted any `64+`-char string (`security.py`) | **Closed (`D21` / `87e6d22`)** |
| `F32` | `PF32` | `merkle.py` verifier was a prefix check (`merkle.py:75`) | **Closed (`Stage 1` / `771bfdb`)** |

### 7.2 · `F22` Restated & Closed (`2026-11-03`)
* **`F22 RESTATED (2026-11-03)`:** The initial `F22` note (`join_waitlist` raises `TypeError`; no `pqc_attestation_seal` column) was not reproducible (`WaitlistCandidateRecord` declared the field; `_persist_waitlist_to_db` passed only the 6 `WaitlistEntry` columns). The real defect was that `WAITLIST_CANDIDATES_DB` was a module-level dict written at line `245` and never rehydrated (`waitlist_entries` was write-only, so `/waitlist/ticket/verify` returned `404` after any service restart).
* **`F22 CLOSED (2026-11-03)`:** Closed via two migrations and startup hydration:
  1. `0011_waitlist_persistence` — added the 9 unpersisted fields (`priority_score`, `referral_code`, `referred_by`, `referral_count`, `pqc_attestation_seal`, `assigned_batch`, `invited_at`, `onboarding_token`, `enterprise_survey`).
  2. `0012_waitlist_created_epoch` — kept `created_at` as `REAL` so ISO round-tripping would not truncate microseconds and break MAC verification.
  3. `hydrate_waitlist_from_db` — restores the in-memory index at startup without clobbering live referral counters. Verified end-to-end: joined ticket `HRM-468FA402`, restarted the service, and `POST /waitlist/ticket/HRM-468FA402/verify-signature` returned `is_valid: true`. *(Cross-verified: waitlist MACs are `SHARED_SECRET_MAC` / `G33` `MAC→ML-DSA` tracked in open debt.)*

### 7.3 · `F26` / `F27` / `F33` & `F47` Status (`2026-11-03`)
* **`F26` DOWNGRADED (`2026-11-03`):** `kernel.execute_slashing` (`sentinel_service.py:2784`) returns `SlashingCertificate`; `pipeline.execute_slashing` (`3154`) returns `.to_dict()`. Sole caller `sentinel.py:850` uses the pipeline; rename/split deferred to future cleanup.
* **`F27` CLOSED (`commit fe8193f`, `2026-11-03`):** `TripProof` carries `proof_id`, never `containment_receipt_id`. `_record_containment_action` no longer fabricates `"rcpt_cnt_<token>"` — stores `receipt_id` as given (`None` when absent) plus separate `proof_id` from signed `TripProof`.
* **`F33` OPEN (Documented Only, `commit fb93460`, `2026-11-03`):** `sign()` pairs with `verify_message()`; `sign_payload()` pairs with `verify_signature_static()`. Calling `verify_signature()` on `sign()` output fails silently rather than loudly; all call sites fixed in `fb93460`.
* **`F47` CLOSED (`2026-11-03` — Subsequently Superseded by Stage 5 `D15`):** Installed `torch 2.15.0+cu132`, `onnx 1.23.2`, `ezkl 23.0.5` (`venv 5.5 GB`, `uv sync --frozen --extra dev`, `ruff check src/` clean, `EZKL.available` verified). **Cross-Verified `2026-11-18` Disposition:** The entire `EZKL/BN254` ZK stack was **deleted in Stage 5 (`commit 32e573b`, `D15`, archived at `archive/d15-ezkl-final`)** and replaced by `ML-DSA-87` signed recomputation (`POST /v1/verify/conservation`).

---

## 8 · Stage 2 & Stage 3 — Delivered Records (`2026-11-04 – 2026-11-05`)

| Date | File / Target | Type | `wc -l` | Verify | Commit | Stage | Historical Notes & `2026-11-18` Cross-Verified Disposition |
|---|---|---|---|---|---|---|---|
| `2026-11-04` | `src/harmos/config.py` + `src/harmos/services/ask_pipeline.py` (`GW1–GW5`) | `EDIT` | `147 / 3,081` (`+51/−2`) | `py_compile OK, ruff All checks passed, token scan clean` | `55fc970` | `Stage 2` | Three config slots with no defaults; gateway leg ordered first; `_generate_gateway` added; non-Anthropic leg no longer falls through to OpenAI; fail-closed refusal (**ACTIVE**) |
| `2026-11-04` | `src/harmos/provers/ezkl_engine.py` | `EDIT` | `746` (`+729/−26`) | `py_compile OK, ruff clean, token scan clean, test_conservation_zk.py 3 passed` | `8e70fac` | `Stage 2` | Manifest-pinned `vk`/`SRS` digests; 11-state taxonomy; `F50` (`balanced` requires `verified AND residual == "0"`) — **DELETED IN STAGE 5 (`32e573b`, `D15`, `archive/d15-ezkl-final`)** |
| `2026-11-04` | `scripts/build_conservation_circuit.py` (`BC1`) | `NEW` | `588` (`+589`) | `py_compile OK, ruff clean, token scan clean, --check vk_sha256 6756b823...96fd1dc0` | `fb4057c` | `Stage 2` | Measured `onnx→compiled` non-determinism (`0984a464` vs `609f4ecf`), `compiled→vk` byte-stable; scale-`2^8` circuit — **DELETED IN STAGE 5 (`32e573b`, `D15`)** |
| `2026-11-04` | `src/harmos/api/v1/verify.py` + `provers/__init__.py` + `tests/test_verify_router.py` | `NEW` | `2,884 / 1 / 2,302` (`+5,187`) | `py_compile OK, ruff clean, token scan clean, pytest 181 passed / 1 failed` | `5bb044b` | `Stage 2` | Router #22 initial build; 11 named config slots fail-closed; `BATCH_ID_RE` rejects `".."`; `OPEN X1` rate-limit test issue (**Refactored in Stage 5 `32e573b` to `POST /v1/verify/conservation`**) |
| `2026-11-04` | `harmos-backend/tests/test_verify_router.py` | `EDIT` | `2,303` | `py_compile OK, ruff clean, pytest 182 passed` | `5e271e9` | `Stage 2` | **`X1` CLOSED** as test-construction defect (`slowapi` `key_style="url"` keys bucket on request path; `verify.py` untouched) |
| `2026-11-04` | `harmos-backend/src/harmos/main.py` | `EDIT` | `153` | `py_compile OK; collection 1259 tests, 0 errors; pytest 185 passed` | `fbe36a0` | `Stage 2` | Router #22 mounted at line `119` per `EDIT(28)`/`D32`; 11 `HARMOS_VERIFY_*` slots provisioned to `pqc.env` (**ACTIVE**) |
| `2026-11-04` | `src/harmos/api/v1/verify.py` + `tests/test_verify_router.py` | `EDIT` | `2,883 / 2,328` | `pytest 183 passed` | `064683f` | `Stage 2` | **`T20` CLOSED**: `@limiter.shared_limit(scope="verify-proof"/"verify-artifact")` at lines `1996`/`2061`; asserts `429` across distinct batch IDs; `D33` item 2 corrected |
| `2026-11-05` | `src/harmos/lib/epoch.py` | `NEW` | `400` | `py_compile OK, ruff clean, token scan 0, 153-position round-trip sweep clean, tampered path rejected` | `f283d5f` | `Stage 3` | Initial `RFC-6962` epoch root; fixed `root_from_path` reverse descent bug via `reversed(directions)` — **UPGRADED (`D140`/`D162`) to `64-byte SHA-512` odd-node-promotion Merkle trees** |
| `2026-11-05` | `src/harmos/lib/anchors_ots.py` | `NEW` | `615` | `py_compile OK, ruff clean, token scan 0, 9 spec tests passed` | `f283d5f` | `Stage 3` | OTS submit to `>=2` calendars; `RemoteCalendar.submit(digest)` raw bytes fix; `BytesSerializationContext.getbytes()` fix (**ACTIVE** `EXTERNAL_RECORDED` adapter; `0` live anchors today) |
| `2026-11-05` | `migrations/versions/0014_anchors_proofs.py` | `NEW` | `85` | `applied, schema verified, downgrade + re-upgrade repeatable` | `f283d5f` | `Stage 3` | `epoch_anchors` + `anchor_proofs`, 3 indexes; `DEVIATION` recorded (`HARMOS_DB_PATH` invented slot name; tables additive and empty) |
| `2026-11-05` | `scripts/anchor_epoch.py` | `NEW` | `573` | `included in 159 passed` | `9895db9` | `Stage 3` | Daily cron entrypoint (`exit 0/1/2/3/4/5`); stores `submission.proof` against `accepted[0].url` (**ACTIVE**; gated on 5 anchor pre-flight checks) |
| `2026-11-05` | `scripts/check_anchors.py` | `NEW` | `323` | `py_compile OK, ruff clean, token scan 0, included in 159 passed` | `9895db9` | `Stage 3` | `26h` unanchored alarm, hourly, `exit 3` on stale (`D46`); fixed SQLAlchemy Row leak & dead `if False` redaction branch (**ACTIVE**) |
| `2026-11-05` | `src/harmos/services/sentinel_service.py` | `EDIT` | `3,318` | `py_compile OK, ruff clean, token scan 0` | `9895db9` | `Stage 3` | Added pure I/O-free `classify_stale_epochs` (`HIGH` at threshold, `CRITICAL` past `2×`) (**ACTIVE**) |
| `2026-11-05` | `harmos-backend/tests/test_epoch_anchor.py` | `NEW` | `1,599` | `159 passed` | `60ec293` | `Stage 3` | Epoch + anchors suite; retired off-list `tests/test_anchors_ots.py`; fixed 4 fixture defects (`normalise_digest`, dict `attestations`, `str` `PendingAttestation`, integer `epoch_day`) (**ACTIVE**) |
| `2026-11-05` | `(process, no file)` | `D27 PILOT` | `n/a` | `first file edit reached in 6 commands (baseline ~30, target <=8)` | `n/a` | `Stage 3` | Re-sync probes, staged/unstaged probe, `epoch.py` battery, path diagnosis, config-block locate, then `code -n src/harmos/lib/epoch.py` |

---

## 9 · Post-Stage-3 Canonical Progression (`Stages 4–5` & `G3` Wave · Verified `2026-11-18`)

To keep this provenance log synchronized with `HARMOS — Platform Overview (2026-11-18)` and `HARMOS_MASTER_LEDGER_v1.6.md`:

| Stage / Wave | Canonical Deliverable & Commit | Measured Verification (`2026-11-18`) |
|---|---|---|
| **Stage 4 (`DONE`)** | `ADR-2026-11-17`: Deleted `packages/crypto_core` (`archive/crypto_core-final`) and consolidated all production cryptography into the single governed tree `harmos.lib` (`mldsa`, `mlkem`, `merkle`, `receipt`, `revocation`) | **BUILT** — enforced by `151`-test import-boundary gate and machine-checked PQ boundary ratchet |
| **Stage 5 (`DONE`)** | `commit 32e573b` (`D15`): Deleted the entire sub-PQ `EZKL/BN254` ZK stack (`archive/d15-ezkl-final`) and replaced it with `ML-DSA-87` signed recomputation (`INT64_EXACT_QUANTIZED_1E8`, `SHA-512` Merkle leaf inclusion, 6 gates) at **Router #22 (`POST /v1/verify/conservation`)** | **BUILT** — `31` known-answer self-tests passing; `zero_knowledge: false`, `completeness_bound: false` |
| **`G3` Wave (`IN FLIGHT`)** | `harmos.lib.revocation`: Genesis-signed `ML-DSA-87` revocation lists (`HARMOS-SIG-V2:revocation:list`, full public keys, `90`-day window, monotonic sequences, fail-closed `revocation_clear`) + sticky Conduit revocation | **BUILT** core module (`22` self-tests + pinned transcript KAT); `GET /v1/verify/revocation-list` (`G3` Part B) closing now |
| **Stages 6–10 & `R7` (`PENDING`)** | **Stage 6:** `C3` `ML-KEM-1024` + mutual `ML-DSA-87` Conduit handshake (5 founder decisions parked) · **Stage 7:** `C4/C5` & closed-gate rebuilds (`Custodian` ×2, `Conclave` ×1) · **Stage 8 (Launch Blocker):** Additive-first PostgreSQL widening (`202` `String(64)` cols across `10` models → 128-hex `SHA-512`) + `zkml_status` drop · **Stage 9:** `C6` + `SLH-DSA` (`FIPS 205`) + dynamic proof suite + CI (`mypy`, Postgres, `ACVP KATs`) + `G1–G39` debt · **Stage 10:** Versioned regen, frontend verifiers, SDKs, prose, `1Password` (`G39`), patent counsel · **`R7`:** `KUN-PQ` implementation | **Launch Blockers:** (1) Stage 8 DB widening; (2) `slh_dsa` provider; (3) Offline witnessed Genesis `PROD` key ceremony; (4) Closing `G3` revocation enforcement |
