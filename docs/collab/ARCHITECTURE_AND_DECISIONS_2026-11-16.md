# HARMOS: architecture of the work and recorded decisions (2026-11-16)
> Decisions and stage tables are as recorded. Branch and test facts in sections 7 and 9 are superseded. Current facts: `docs/collab/PROJECT_ROADMAP_AND_STAGES_2026-11-16.md` section 2. This file is a snapshot.

Status: working record. `PQ_PROJECT_RESUME.md` is the canonical resume file. Where this
document and `HARMOS_MASTER_LEDGER_v1.6.md` disagree, the ledger governs.
Each section states its source: **FOUNDER** (the founder's words), **ADOPTED** (a
recommendation the founder asked us to proceed with), or **MEASURED** (checked in the repo).
Section 9 is the cross-verification record, filled in at the end of the pass.

---

## 1. Hard constraints (apply to every change)

| # | Constraint | Source |
|---|---|---|
| C1 | No sub-post-quantum boundary. Classical-only primitives are never a primary boundary. KZG over BN254 and IPA are sub-PQ for any PQ-labelled claim. | FOUNDER |
| C2 | Standards first. Finalized FIPS 203, 204, 205 (and 206 once final). Drafts and non-standard primitives only with a documented exception. | FOUNDER |
| C3 | No downgrade. Every signed or sealed object carries algorithm ID and version. No fallback to a weaker algorithm. | FOUNDER |
| C4 | Sovereignty. No third party needed to check an object. Sole exception: text-to-speech, limited to public text by allowlist. | FOUNDER |
| C5 | Evidence labels. Only the founder's label set: `MLDSA87`, `SHARED_SECRET_MAC`, `NONE`, `EXTERNAL_RECORDED`. New labels need a founder decision. | FOUNDER; ledger label entry |
| C6 | No AI attribution anywhere in the repo, history, or docs. Automated attribution lines are stripped by a local commit-msg hook. | FOUNDER |
| C7 | Secrets are never printed, committed, or recorded. Key names and digests only. | FOUNDER |
| C8 | Verify before commit. Tests run before every commit. No commit that adds a failure. | FOUNDER |
| C9 | Billing and chat stay outside the post-quantum claim. | FOUNDER |

---

## 2. Founder decisions (verbatim authority)

These come from the founder's authorization of Phase B. Each is recorded as given.

| # | Topic | Decision |
|---|---|---|
| 1 | Shared-secret signatures | Ban completely, externally and internally. Internal service auth uses ML-KEM mutual session setup with BLAKE3 `derive_key` session keys. *(See D9: the KDF is changed to SHAKE256.)* |
| 2 | Timestamps and anchoring | Signed BLAKE3 Merkle checkpoints (ML-DSA-87 + SLH-DSA) are the canonical record. Bitcoin is optional: one 32-byte daily root, external only. No secp256k1 logic in core services. |
| 3 | zkML proof system | Hash-based FRI stack: Poseidon2 in-circuit, BLAKE3 FRI commitments (Plonky3, RISC Zero or SP1). Replaces EZKL. *(See D3: conflicts with C2; see section 5.)* |
| 4 | Domain consolidation | Merge verdict + bazar, and stamp + chronicle. Four core domains behind a `/v2/` gateway: (1) Identity & PQC Vault, (2) Ledger, Chronicle & Checkpoints, (3) Bazar, Disputes & Verdicts, (4) zkML Prover & Verifier. |
| 5 | Legacy receipts | Wrap the 16 existing receipts into a PQC-signed migration checkpoint now. Reject unversioned formats at the API boundary from today. *(See D4: the immediacy is adjusted; see section 4.)* |
| 6 | Root key | Two-tier: SLH-DSA master root, 3-of-5, offline ceremony. The root signs rotated ML-DSA-87 operational keys held in KMS/HSM. The root never touches an online server. |
| 7 | Proving key | Move `pk.key` out of the repo to dedicated secure storage with an offline backup. Ledger records path, generation recipe and checksum. Automated hash-verified fetch. |
| 8 | `.fix_backups` | Trace and disable the generator first, then archive and clean. |
| 9 | Encrypted DB backups | Move out of the repo to secure offline storage. Log location metadata in the ledger. |
| 10 | Verifying key | Confirm it has no private material, then rename to an explicit `.pub` name so the `.gitignore` rules stop clashing. |
| 11 | Deleted images | Confirm no active reference, then commit the deletion. |
| 12 | Commit attribution | Disable automated trailers in Git config and hooks. Human authorship only. |
| 13 | Official resume | `PQ_PROJECT_RESUME.md` is the single canonical resume. Archive the other two. |
| 14 | Canonical branch | One primary post-quantum working branch. Verify finished work is merged, delete stale duplicates. |
| 15 | Auxiliary folders | Keep `harmos-infra`. Archive `laptop-drafts`. Keep `harmos-pitch` only if a build or deploy workflow references it. |
| 16 | Critical remediation order | P1: replace the fake Conduit signature with real ML-DSA-87 sign and verify. P2: repair the Ask verifier, with cryptographic test vectors. P3: remove the classical fallback from the signer, so no downgrade path remains. |

---

## 3. Adopted recommendations (items the founder asked us to proceed with)

These are the 11 open questions, with the external review's adjustments included. The
founder asked for these to be recorded and carried out without further questions.

| # | Topic | Adopted position | Review adjustment included |
|---|---|---|---|
| A1 | Conduit validator keys | Permissioned registry of validator ML-DSA-87 public keys. Signed by a k-of-n Synod quorum. Recorded in chronicle. Genesis signs only the root. | Genesis signs the first Synod manifest (bootstrap chain). Each record binds `HARMOS-KEYID-V2`, `valid_from_epoch`, `valid_until_epoch`, and a revocation status. Verification checks the epoch and revocation. |
| A2 | Ask digest | Canonical length-prefixed fields, SHA-512, domain tag. | Domain tag also passed as ML-DSA context (`ctx`, FIPS 204 §5.2). Six tamper tests in the same commit: payload byte, swapped `plane_id`, swapped evidence label, mismatched key ID, wrong epoch, corrupted signature. |
| A3 | Item 16 work | Agent prepares patches and tests. A named specialist reviews and merges crypto changes. | CODEOWNERS on `packages/crypto_core/` and `conduit_service.py`. |
| A4 | Receipt cutoff | Stop unversioned issuance now. Wrap the 16 rows into a checkpoint. Leave the 2 canonical rows untouched. | Inspect the 16 rows first. Rows made by the fake Conduit signer or the HMAC fallback must not carry an `MLDSA87` label. Their label stays `NONE`, with a separate `legacy` flag. No new label is created (C5). Rejection of unversioned formats follows a 30-day notice, after the caller check. |
| A5 | ZK proving key access | Environment variable `HARMOS_ZK_PARAMS_DIR` points at the secure store. Tests skip locally when unset. | In CI (`CI=true`) a missing variable fails the suite. FRI parameters are public and pinned by digest, not treated as secrets. |
| A6 | Primary PQ branch | `main` is the only long-lived branch. `presenter-tts-d157` merges into `main` after the two registry tests pass. | Before the merge, the TTS public-text allowlist and the voice-clip non-retention tests must pass. |
| A7 | Remote branches | Check `main` contains all commits. Save an offline bundle with a manifest. Delete stale remote branches only on founder go-ahead. | Sign the bundle manifest with ML-DSA-87. |
| A8 | Verifying key name | Rename to `vk.pub`. Pinned digest unchanged. | CI scan for private-key lengths and headers in every tracked file (ML-DSA-87 sk 4,896 B, SLH-DSA-SHA2-256s sk 128 B, ML-KEM-1024 dk 3,168 B). |
| A9 | BLAKE3 and Poseidon2 | Session KDF uses SHAKE256 (FIPS 202) or KMAC256 (SP 800-185). Keccak/SHA3 FRI is the default. Poseidon2 is out of PQ claims unless a specialist grants a documented exception. | Resolves the conflict in D3 and D9. |
| A10 | Root ceremony | Witnessed offline ceremony, 5 named custodians, written SOP. Root is SLH-DSA-SHA2-256s. Current key is labelled DEV. | `HARMOS_ENV=prod` hard-blocks any chain rooted in the DEV key. |
| A11 | `/v2/` gateway | Merge verdict + bazar first, with a signed route inventory and a 90-day deprecation window (HTTP `Deprecation` per RFC 9745, `Sunset` per RFC 8594). | Chronicle (Tier 0) never imports stamp (Tier 1). |

---

## 4. Conflicts and how this record resolves them

| ID | Conflict | Resolution in this record |
|---|---|---|
| D1 | Founder item 2 says sign with ML-DSA-87 and SLH-DSA. The Conduit "signature" is currently a SHA-256 simulation. | Replace it (P1). |
| D3 | Founder item 3 uses Poseidon2 in-circuit and BLAKE3 FRI. This conflicts with C2 (Poseidon2 and BLAKE3 are not NIST standards). | Founder's words are recorded as given. Adopted A9 keeps Keccak/SHA3 FRI as the default. Poseidon2 is allowed only with a documented specialist exception. Implementation waits for that review. |
| D4 | Founder item 5 asks for immediate rejection of unversioned receipts. Decision 19 (who relies on the canon receipts) is unanswered. | Wrap now (no rejection). Rejection follows the 30-day notice and caller check (A4). |
| D9 | Founder item 1 uses BLAKE3 `derive_key` for session keys. | Replaced by SHAKE256 or KMAC256 (A9). This matches C2 and the external review. |
| D10 | Founder item 7 moves the key out of the repo, but the ZK tests need it. | Environment variable with CI fail-loud (A5). |

---

## 5. Current code architecture (measured)

### 5.1 Layout

```
Harmos AI/
├── harmos-backend/         Python API. src/harmos: api/v1 (27 routers), services (~33),
│                           lib (planes, merkle/PQCSigner, receipt, receipt_v2, epoch, anchors_ots),
│                           provers (ezkl_engine, KZG/BN254, non-PQ), models, schemas, core, middleware
├── packages/crypto_core/   Frozen research tree. Not imported by src/ (guarded by test)
├── harmos-frontend-v2/     Svelte + TypeScript
├── harmos-presenter/       Voice and text assistant (TTS via Fish Audio, public-text allowlist)
├── harmos-sdk/             TypeScript SDK        harmos-sdk-python/  Python SDK
├── harmos-infra/           Deployment definitions
├── harmos-pitch/           Pitch material (archive if unreferenced)
├── docs/                   Collab docs, DECISIONS, DOSSIERS, red-team, archive
└── HARMOS_MASTER_LEDGER_v1.6.md   Ledger (governs)
```

### 5.2 Planes (18, `harmos-backend/src/harmos/lib/planes.py`)

agora, ask, bazar, chronicle, citadel, conclave, conduit, custodian, genesis, herald,
machina, oracle, proxy, sentinel, stamp, studio, synod, verdict.
Mounted but not planes: agent, auth, billing, fleet, mcp, presenter, proof, router, trees,
verify, waitlist, websocket.

### 5.3 Measured defects (file and line)

| ID | Defect | Location |
|---|---|---|
| P1 | Conduit "signature" = SHA-256(private key + digest), labelled ML-DSA-87 | `services/conduit_service.py:1180`; called at 1199, 1259, 1308 |
| P1b | Conduit voter verify raises NotImplementedError | `conduit_service.py:1184` |
| P2 | Ask verifier expects 32-byte hex; receives a formatted string | `services/ask_pipeline.py` ~1363–1420; `api/v1/ask.py:539` |
| P3 | HMAC-SHA3-512 fallback and Ed25519 path in the frozen core | `packages/crypto_core/signer.py` lines 14, 42, 66–71, 105 (not reachable from `src/`) |
| T-a | Guard test passes despite the Conduit fake | `tests/test_no_simulated_pq.py` (token list only) |
| R-a | Presenter mounted but not in the plane registry (2 failing tests) | `lib/planes.py`; `api/v1/router.py:59` |
| K-a | Verifying key name collides with the `*.key` ignore rule | `harmos-backend/artifacts/vk.key` |
| H-a | TOTP uses HMAC-SHA1 | `api/v1/auth.py:229–234` (non-PQ 2FA, outside the claim) |

---

## 6. Target architecture

### 6.1 Crypto layering

| Layer | Primitive | Use |
|---|---|---|
| Records and receipts | ML-DSA-87 (FIPS 204), `ctx` = domain tag | Operational signatures |
| Checkpoints and root | SLH-DSA-SHA2-256s (FIPS 205) | Long-lived roots and checkpoints |
| Transport and KEM | ML-KEM-1024 (FIPS 203); X25519MLKEM768 at the edge only | Service and peer sessions |
| Digests | SHA-512 for structure; SHAKE256 for KDF, key IDs, transcripts | No SHA-256 except the Bitcoin interface |
| Session keys | SHAKE256 or KMAC256 (SP 800-185) | Replaces BLAKE3 `derive_key` (A9) |
| zkML | Keccak/SHA3 FRI (default); Poseidon2 only by documented exception | Plonky3, SP1 or RISC Zero, in STARK mode without BN254 wrapping |
| Excluded from PQ claim | Billing, chat, TOTP | C9; no PQ wording |

### 6.2 Envelope

Deterministic CBOR (RFC 8949) with fixed integer keys: magic, env_version, alg_id
(0x0101 ML-DSA-87; 0x0102 SLH-DSA-SHA2-256s), plane_id, obj_type, evidence_label, key_id
(`HARMOS-KEYID-V2`, 32 bytes), epoch, seq_nonce, payload SHA-512, payload or content URI,
signature. `legacy` flag for pre-envelope rows, label `NONE` (A4).

### 6.3 Validator registry (A1)

Record fields: `key_id`, `alg_id`, `plane_id`, `role`, `public_key`, `valid_from_epoch`,
`valid_until_epoch`, `revoked`. Chain: Genesis signs Synod manifest 0; Synod quorum signs
the validator set; the set is written to chronicle. Verification: key active at the vote's
epoch, not revoked, correct algorithm and role.

### 6.4 Domains (A11)

```
Tier 0  Ledger, Chronicle & Checkpoints   chronicle, genesis, citadel
Tier 1  Identity & PQC Vault              custodian, conclave, conduit, stamp
Tier 2  zkML Prover & Verifier            machina, proxy, oracle, ask, sentinel
Tier 3  Bazar, Disputes & Verdicts        bazar (incl. verdict), synod, agora, studio, herald
Edge    auth, proof, router, trees, verify, mcp, fleet, agent, presenter (TTS allowlist)
```
Rule: a tier imports only from lower tiers. Tier 0 never imports Tier 1.

---

## 7. Execution plan

| Step | Work | Owner | Verification |
|---|---|---|---|
| S1 | Inspect the 16 receipt rows (read-only), record shapes | agent | Recorded in this file |
| S2 | Register `presenter` (plane registry or surfaces) | agent | Two registry tests pass |
| S3 | Rename `vk.pub`; add CI key-size scan | agent | Pinned digest unchanged; scan test passes |
| S4 | Conduit P1: ML-DSA-87 sign and epoch-aware verify, with fail-closed registry | agent prepares; CODEOWNERS | Six tamper tests |
| S5 | Ask P2: canonical SHA-512 digest with `ctx`, six tamper tests | agent prepares; CODEOWNERS | Six tamper tests |
| S6 | Signer P3: delete Ed25519 and HMAC fallback; fail closed | agent prepares; CODEOWNERS | Import guard and startup test |
| S7 | Session KDF: SHAKE256 or KMAC256 in place of BLAKE3 | agent prepares; CODEOWNERS | Known-answer test |
| S8 | Wrap 16 legacy rows into a checkpoint with `legacy` flag, label `NONE` | agent | Checkpoint verifies |
| S9 | Merge `presenter-tts-d157` into `main` after S2 and TTS tests | agent | Full suite |
| S10 | Ceremony SOP draft (SLH-DSA root); DEV hard-block when `HARMOS_ENV=prod` | agent drafts; humans run ceremony | Document reviewed |
| S11 | Merge verdict and bazar; route inventory; deprecation headers | agent | Route tests |

---

## 8. Open items (only these remain)

1. Specialist review of S4–S7 (A3). Human reviewer required.
2. Root ceremony run (S10). Human task.
3. Decision 19 answer for the canon receipts (affects only the rejection date, not the wrap).
4. Remote branch deletion (A7): held until the founder's go-ahead, as recorded.

---

## 9. Cross-verification record

Filled in at the end of the pass. Each claim below is checked against the repo or a command.

Checked on the `main` tip `34b59c0` (fast-forwarded from the verified branch). Each check was run against the repository, not taken from notes.

| Item | Status | Evidence |
|---|---|---|
| S1 Inspect 16 receipt rows | DONE | Read-only: 2 rows verify as ML-DSA-87; 14 rows carry 36-byte signatures and do not verify (`docs/collab/legacy_receipts_manifest.json`). |
| S2 Presenter in registry | DONE | `planes.py` lists `presenter` under surfaces. Registry tests pass. |
| S3 `vk.pub` rename and key scan | DONE | `artifacts/vk.pub` SHA-256 matches `manifest.json` `vk_sha256`. No `vk.key` in code. `tests/test_no_private_key_material.py` passes. |
| S4 Conduit real ML-DSA-87 | DONE for signing and per-vote verification. PARTIAL for the registry: the Genesis-to-Synod-to-Conduit chain (A1) is not built; keys are registered in code and tests. | `_sign_hash` and the NotImplementedError stub are gone. `_verify_signature` runs on proposals and on both vote phases. 16 Conduit tests pass, including the negative test. |
| S5 Ask canonical digest with `ctx` | DONE for the verifier and its tamper tests. PARTIAL against A2: tests cover the root, question hash, receipt ID, nonce, wrong key, corrupted signature, and empty fields. The swapped `plane_id`, swapped label and wrong epoch cases do not apply to Ask yet, because Ask has no plane, label or epoch field in its binding. | `ask_pipeline.py` verifies via `verify_receipt_v2`. 11 Ask tests and the module doctests pass. |
| S6 Remove classical fallback | DONE in the frozen core. The packages signer now refuses. The production signer was already ML-DSA-87. | `packages/crypto_core/signer.py` has no Ed25519 or HMAC code. 5 package tests pass. |
| S7 Session KDF SHAKE256 or KMAC256 | NOT APPLICABLE TODAY. There is no BLAKE3 session KDF in the code, because the ML-KEM session layer is not built. The design stands: when built, use SHAKE256 or KMAC256. | `git grep blake3` finds only a comment about a different hasher. |
| S8 Wrap 16 legacy rows | PARTIAL. The signed migration manifest exists and labels the rows. The checkpoint rows are not written to the live database. | Manifest: 16 entries, 2 `MLDSA87`, 14 `NONE` with `legacy: true`. Live rows unchanged: all 16 SHA-256 values match the manifest. |
| S9 Merge presenter into main | DONE. The merge was a fast-forward. The branch was deleted locally, since it is merged. Presenter batteries pass: TTS 17/17, speak route 5/5. | `main` = `34b59c0`, contains `86246bc`. |
| S10 Ceremony SOP draft | DRAFT WRITTEN. The ceremony itself has not been run, and the DEV hard block is not built. | `docs/collab/ROOT_CEREMONY_SOP_DRAFT.md`. No `HARMOS_ENV` in `src/`. |
| S11 verdict + bazar merge, `/v2/` gateway | NOT DONE. Large refactor; needs the route inventory first. | No `/v2` routes in `src/`. |
| A3 Named specialist review | PARTIAL. `.github/CODEOWNERS` is written, with owners commented out, so it has no effect until the founder names them. | `CODEOWNERS` has no active rules. |
| A4 Receipt cutoff | PARTIAL. The wrap is recorded in the manifest. The unversioned-format rejection is not built, pending the 30-day notice and the caller check. | Manifest only. |
| A5 ZK key access | DONE. `HARMOS_ZK_PARAMS_DIR`; local skip; CI fails when missing. Three conservation tests pass with the variable set. | `ezkl_engine.py`, `test_conservation_zk.py`. |
| A6 Primary branch | DONE. `main` is the only local branch. | `git branch`. |
| A7 Remote branches | Bundle and signed manifest DONE. Remote deletion NOT DONE, as decided. | `bundle-manifest.json` in the snapshot folder, outside the repo. Remote branches listed unchanged. |
| A8 `vk.pub` | DONE, with the key-scan guard. | See S3. |
| A9 KDF and zkML | DONE in policy. Poseidon2 is not in any PQ claim. | No Poseidon2 in production code. |
| A10 Ceremony and DEV block | PARTIAL. SOP drafted. The DEV-rooted chain block is not built. | See S10. |
| A11 `/v2/` gateway | NOT DONE. See S11. | See S11. |

### Open items after this pass
1. Build the Genesis-to-Synod-to-Conduit key chain (A1), with epoch and revocation data in chronicle.
2. Add the plane, label and epoch fields to the Ask binding, so the remaining tamper cases apply.
3. Write the checkpoint rows for the 14 legacy receipts into the live database, through the migration path.
4. Name the CODEOWNERS reviewers, then enable the rules.
5. Build the DEV-key block.
6. Run the root ceremony, with the SOP reviewed first.
7. Route inventory and the verdict + bazar merge (S11, A11).
8. Decide the 30-day notice start date for the legacy rows (A4).
9. Remote branch deletion, once the founder confirms.



---

## 10. Phase and stage record (directive phases, with status)

The founder's directive sets four phases. Each row says what is done and what is not.

| Phase | Scope (from the directive) | Status | What is done | What is not done |
|---|---|---|---|---|
| **Phase 1** Foundation, defects, hygiene | Structural cleanup, code-to-ledger fixes, remove stubs, tests, `.gitignore` and secret hygiene | **Mostly done** | Conduit stub and fake signer replaced (`25053da`). Ask verifier fixed (`fed9af1`). Frozen core fails closed (`8d8f6f5`). Presenter registry fixed (`1505ed5`). Key rename and key scan (`e76ad76`). ZK key location (`04f2d70`). Attribution hook. Fix-backup generator and folder removed. Keys and backups moved out of repo. Images deleted. | Frontend mock-data triage (289 lines), not reviewed. Ledger header version (v1.6 vs v1.7) not reconciled. FFI boundary not prepared. |
| **Phase 2** Screens and full-stack sync | Missing screens, mock-data UI replaced with live calls, endpoint parity | **Not started** | Nothing in this pass. | All of it. The route and screen map has not been produced. |
| **Phase 3** Post-quantum migration and zkML | Crypto facade, ML-KEM sessions, SLH-DSA checkpoints, FRI zkML, root ceremony | **Partly done** | Validator key chain (`lib/validator_chain.py`, 8 tests). DEV-key block (`lib/key_class.py`, wired at startup and into the chain check, 6 tests). Legacy migration manifest (signed). Migration 0016 and model for the legacy checkpoint table (2 tests), on a temporary database. Ceremony SOP draft. | ML-KEM session layer (no code exists). SLH-DSA checkpoints (not built). FRI zkML stack (not started; EZKL still in use, labelled non-PQ). Root ceremony (not run). Checkpoint rows in the live database (blocked, see below). |
| **Phase 4** Experimental R&D | Gated behind Phase 3 and founder approval | **Gated, not started** | Nothing. | Kun Equation work is not begun and must not begin without founder approval. |

### Stage record S1–S11 (from section 7) and adopted items A1–A11 (from section 3)

| Stage / item | Status | Note |
|---|---|---|
| S1 Inspect 16 receipt rows | Done | Manifest: 2 verify as ML-DSA-87, 14 are legacy. |
| S2 Presenter in registry | Done | |
| S3 `vk.pub` and key scan | Done | |
| S4 Conduit ML-DSA-87 | Done for signing and verification. Chain now built (A1). | |
| S5 Ask canonical digest | Done for the verifier and tamper tests. | Ask binding still has no plane, label or epoch field. |
| S6 Remove classical fallback | Done in the frozen core. | |
| S7 Session KDF SHAKE256 or KMAC256 | Not applicable yet. | No session KDF exists in code. |
| S8 Wrap 16 legacy rows | Partly done. | Manifest written. Checkpoint table migration (0016) written and tested. **Not applied to the live database.** |
| S9 Merge presenter into main | Done. | Fast-forward. |
| S10 Ceremony SOP | Draft done. | Ceremony not run. |
| S11 Verdict + bazar merge, `/v2/` | **Not done.** | Large change to the route surface. Needs the route inventory and a 90-day deprecation plan built first. |
| A1 Validator key chain | Done (code and tests). | Genesis key is supplied by the operator. Its class is declared, and production refuses DEV. |
| A2 Ask digest with ctx | Done for the verifier. | See S5. |
| A3 Named reviewers | **Not done.** | CODEOWNERS owners need GitHub handles. I cannot name people. |
| A4 Receipt cutoff | Partly done. | Manifest written. Unversioned rejection not built, pending the 30-day notice. |
| A5 ZK key access | Done. | |
| A6 Primary branch | Done. | |
| A7 Remote branches | Bundle and signed manifest done. **Remote deletion not done.** | Needs your go-ahead. |
| A8 `vk.pub` | Done. | |
| A9 KDF and zkML policy | Done as policy. | |
| A10 DEV block | Done (code and tests). | |
| A11 Gateway | **Not done.** | See S11. |

### Incident (2026-11-16)

A test run migrated the live database from revision `0014` to `0016`. This applied `0015`, which dropped three `bazar_realms` split columns (one row in that table). The cause was that the migration test did not point alembic at its own database. The migration test now sets `HARMOS_DB_URL` and refuses the live path. Recovery steps taken:

- A snapshot of the altered live database is in the secure store, with a checksum.
- The empty checkpoint table was dropped, and the version was set back to `0015`. `0015` remains applied, because it is the retirement you ordered on 2026-11-08.
- The split values were not recorded anywhere in the repo or the ledger. They are recoverable only if the encrypted November backups can be opened, which has not been tried.
- No application code reads the dropped columns.

The incident is recorded in ledger appendix M.


---
> **2026-11-17 update:** `packages/crypto_core` was deleted by founder ruling. References above are historical. See `docs/adr/ADR-2026-11-17-crypto-core-deletion.md` (archive tag `archive/crypto_core-final`). Production crypto doctrine: `harmos.lib` single tree.
