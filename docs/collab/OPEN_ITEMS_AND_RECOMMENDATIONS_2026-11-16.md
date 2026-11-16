# Open items and recommendations (2026-11-16)
> Sections A–E are as recorded. Section F and the roadmap section 4 hold the current status. Current facts: `docs/collab/PROJECT_ROADMAP_AND_STAGES_2026-11-16.md` section 2. This file is a snapshot.

Status: working list. Each item was checked against the repository on 2026-11-16 (commands
noted where they matter). Owner key: **FOUNDER** (a decision), **AGENT** (code or docs work),
**HUMAN** (a physical or organisational task), **CHECK** (needs investigation first).

Blocking column: "live" means the item changes the live database, a live route, or
production behaviour, and needs the founder's go-ahead before it runs.

---

## A. Left open from the decisions (not done)

| # | Item | Why it is open | Recommendation | Owner | Live? |
|---|---|---|---|---|---|
| A1 | Apply migrations 0015 and 0016 to the live database | Live is at `0015` (checked). `0016` exists only in code. | Take a verified backup first (the `sqlite3` backup API, not a file copy). Apply `0016` only. Record the result in the ledger. | FOUNDER | yes |
| A2 | Write the legacy checkpoint row (S8, A4) | Needs A1. The signed manifest is a file, not a database row. | After A1, insert one row: the manifest SHA-256, the counts (2 and 14), and the signer fingerprint. Do not copy receipt content. | AGENT after A1 | yes |
| A3 | Reject unversioned receipt formats (A4) | 30-day notice and caller check not done. Decision 19 (who relies on the canon receipts) is still open. | Run the caller check now (search callers and logs for the unversioned format). Start the 30-day notice. Reject after it ends. Keep the 2 canon rows verifiable. | FOUNDER, then AGENT | yes |
| A4 | Encrypted November backups and the dropped split values | The three split columns were dropped by accident (incident, ledger M1). The values are not in the repo. | Open the November backups in an isolated copy, with the key supplied by the founder. If the values are there, record them in the ledger. If not, record the loss as final. | FOUNDER (key), AGENT (restore) | no (isolated copy) |
| A5 | verdict + bazar merge and the `/v2/` gateway (S11, A11) | Large change to the route surface. Route inventory not produced. | (1) Produce the route inventory for `verdict` and `bazar`. (2) Founder signs it off. (3) Add `Deprecation` and `Sunset` headers on old routes, for 90 days. (4) Keep `chronicle` (Tier 0) separate from `stamp` (Tier 1). | AGENT (1, 3), FOUNDER (2) | yes |
| A6 | CODEOWNERS reviewers (A3) | The file is written, but owners are commented out. I cannot name people. | Founder names the reviewers with their GitHub handles. Then uncomment the rules. | FOUNDER | no |
| A7 | Root key ceremony (A10, S10) | Human task. The SOP draft is not yet reviewed. | Specialist reviews the SOP. Then run the ceremony with five custodians and a witness. Record the public key and the log. Until then, label the current key DEV. | HUMAN | no |
| A8 | Remote branch deletion (A7) | Outward-facing. Needs go-ahead. | List the remote branches. Confirm each is contained in `main`. Delete only the stale ones, after the bundle manifest is checked. | FOUNDER | yes (remote) |

## B. Gaps found in this cross-check (missed earlier)

| # | Gap | Evidence | Recommendation | Owner | Priority |
|---|---|---|---|---|---|
| B1 | **View-change votes are not signed or verified** | `api/v1/conduit.py:830` calls `engine.receive_view_change_vote(...)`. This path was not changed in the Conduit fix. | Apply the same ML-DSA-87 signing and verification to view-change votes. Add a negative test. | AGENT (specialist review) | **P0** |
| B2 | **The validator chain is not wired into any route** | `validator_chain` is referenced only by its own module and tests. The live conduit engine has no loaded registry. | Load the verified chain at startup from a signed manifest file. Fail closed when the file is missing. | AGENT | P1 |
| B3 | **The DEV-key gate covers only the chain, not the signer** | `PQCSigner` (the signer for receipts) has no key-class check. A production process could sign with a DEV seed. | Check the key class where the signer is built. Fail at startup in production. | AGENT (specialist review) | P1 |
| B4 | **`HARMOS_KEY_CLASS` is not set in deployment** | No deployment file sets it (`harmos-infra` not checked for it). The default is DEV. | Set `HARMOS_KEY_CLASS=PROD` in the production environment. Check `harmos-infra` for the production config. | FOUNDER, AGENT | P1 |
| B5 | **The migration test hazard is still there for other scripts** | `migrations/env.py` reads `HARMOS_DB_URL` or the live settings. Scripts `gen_0009.py`, `gen_0010.py`, `db_check.py`, and `replicate_log.py` also run alembic. | Make `env.py` refuse the live path unless a flag is set. Review each script. | AGENT | P1 |
| B6 | **Origin of the 14 legacy signatures is unknown** | They are 36 bytes (72 hex). The conduit fake signed 64 hex. The HMAC fallback is gone. The source is not identified. | Find the code path that wrote them (CHECK, from the git history of `execution_receipts` writers). Record the result. | AGENT (CHECK) | P1 |
| B7 | **Ask binding has no plane, label, or epoch** | Ask verifier pins its profile in code. Rows do not store one. | Store the profile with each Ask receipt. Add the plane ID to the binding. Then add the three tamper tests that do not yet apply. | AGENT (specialist review) | P2 |
| B8 | **Proxy receipts do not carry `EXTERNAL_RECORDED`** | The label is defined in `receipt_v2.py`. No proxy code uses it. (Directive defect 2.) | Issue proxy receipts with `EXTERNAL_RECORDED`. Store the profile. Test it. | AGENT | P2 |
| B9 | **TOTP uses HMAC-SHA1** | `api/v1/auth.py:234`. It is classified non-PQ, outside the claim. SHA-1 is deprecated. | Move to HMAC-SHA512 (RFC 6238 allows it). Keep the 2FA outside the PQ claim. Test that existing codes migrate. | AGENT | P2 |
| B10 | **Conduit epoch is the view number** | Validity windows use `view_number` as the epoch. The chronicle epoch is not used. | Bind the validity window to the chronicle epoch, once the chain is wired (B2). | AGENT | P2 |
| B11 | **Conduit transport is not authenticated** | Vote signing does not cover the transport. PQ-Noise is a Phase 3 item. | Plan ML-KEM-1024 plus ML-DSA-87 mutual authentication. Specialist review. | AGENT (design), specialist | P3 |
| B12 | **`status/proof_manifest.json` is untracked but used by code** | `services/proof_service.py` reads it. The file is in `harmos-backend/status/`. | Commit it, or document the generator (`scripts/build_proof_manifest.py`) and reproduce it. Do not leave a production input untracked. | AGENT, FOUNDER | P2 |
| B13 | **Ledger header and file name disagree** | File `HARMOS_MASTER_LEDGER_v1.6.md`; header `Version: 1.7`. | Record a dated decision for the version. Do not rename the file (many references). | FOUNDER | P3 |
| B14 | **Ledger "Current State" is stale** | Test counts and the branch name (`stage1-real-pqc`) are out of date. | Update the Current State block at the next session, citing appendices K to M. | AGENT | P3 |
| B15 | **Stamp and conclave endpoints return 503 "verifier unqualified"** | `api/v1/stamp.py:543, 568` and `api/v1/conclave.py:820`. | Keep closed until a verifier is qualified. Write the qualification plan. | FOUNDER (qualification), AGENT | P3 |
| B16 | **`laptop-drafts/` not archived (decision 15)** | 14 files. One of them is a resume prompt that names an AI tool, against C6. | Archive the folder under `docs/archive/`. Confirm each file is a duplicate first. | AGENT, FOUNDER | P2 |
| B17 | **`harmos-pitch/` not referenced by any workflow or infra** | `git grep` in `.github`, `harmos-infra`, `harmos-backend`: no references. | Archive it, as decision 15 said, if the founder confirms it is unused. | FOUNDER | P3 |
| B18 | **Frontend mock-pattern triage** | 70 files in `harmos-frontend-v2/src` match `mock`, `placeholder`, or `dummy`. | Classify each as legitimate, or a stub to replace with live calls. Start with the screens that feed money or identity. | AGENT | P2 |
| B19 | **`.claude/settings.local.json` is untracked and not decided** | Local tool settings. | Add it to `.gitignore`. Do not commit it. | AGENT | P3 |
| B20 | **`harmos-backend/status/` is untracked** | Same folder as B12. | Decide with B12. | FOUNDER | P2 |
| B21 | **Check which alembic runs touch the live database** | Scripts listed in B5. | Review each script and add the guard from B5. | AGENT | P1 |

## C. Phase 3 and Phase 4 work not started

| # | Item | Status | Recommendation | Owner |
|---|---|---|---|---|
| C1 | ML-KEM-1024 session layer for service-to-service traffic | No code | Design first. Use SHAKE256 or KMAC256 for the session key (A9). Specialist review. | AGENT (design), specialist |
| C2 | SLH-DSA-SHA2-256s checkpoints | Not built | Build the checkpoint over the chronicle Merkle structure, after the root ceremony (A7). | AGENT, after A7 |
| C3 | Optional Bitcoin daily copy of one 32-byte root | Not built | Keep outside core services (decision 2). Build last. | AGENT |
| C4 | FRI zkML stack (Plonky3, SP1 or RISC Zero) | Not started. EZKL (KZG over BN254, non-PQ) still in use and labelled as such. | Specialist evaluation first. Keccak or SHA3 FRI as the default (A9). | specialist |
| C5 | Conservation circuit rebuild | Not started | After C4. | specialist |
| C6 | Production Genesis key | No production key exists | Only through A7. | HUMAN |
| C7 | Phase 2 screens and full-stack sync | Not started | Route and screen map first. Then the mock replacement from B18. | AGENT |
| C8 | Phase 4 Kun Equation R&D | Gated | Do not start without founder approval and the Phase 3 gate. | FOUNDER |

## D. Things I should double-check (CHECK)

1. Whether the conduit route (`api/v1/conduit.py`) constructs the consensus engine on any live path. If it does, B1 is a live hole. If not, it is latent.
2. Whether `custodian` withdrawal is closed. The resume file said so, but the code search found only wallet freeze and close routes.
3. Whether `main` tests include the 14 legacy rows' source (B6) in any fixture.
4. Whether any external SDK depends on `vk.key` by name. The rename (`vk.pub`) changes a served artifact path.

## E. What this list does not cover

- Deployment: the production compose file, the reverse proxy, and the firewall were never checked (resume file, section 6, items 1 and 2).
- Monitoring and key rotation schedules were not reviewed.
- Performance and load tests were not run.

---

## F. Update (later the same day): decisions and status changes

### Done
- **B5 and B21 (alembic live-database guard):** `harmos/lib/migration_guard.py`, wired into `migrations/env.py`.
  - A run against the live file needs `HARMOS_ALLOW_LIVE_DB=1` and `HARMOS_LIVE_DB_CONFIRM=harmos.db`.
  - Any pending `upgrade()` that drops a column or table needs `HARMOS_ALLOW_DESTRUCTIVE=1`. Today only `0015` is flagged.
  - `env.py` loads the logging config without disabling existing loggers. Before, every migration run silenced the verify-route logs.
  - Tested on scratch databases only: 8 guard tests, and the full suite passes (1792 passed, 3 skipped).
  - The live database was not touched. It is still at `0015`.

### Decisions recorded
- **Founder handle for CODEOWNERS (A6):** create a dedicated governance handle, separate from any personal account. **Still needed from you:** the handle name. Owners are not set until then.
- **2FA (B9):**
  - Primary for admin, CODEOWNERS, cloud/KMS and root accounts: 1Password (subscription). This replaces the earlier YubiKey proposal, per the founder's instruction.
  - Fallback where hardware keys are not supported: RFC 6238 TOTP in an open-source app (Aegis or Ente Auth).
  - The password manager is 1Password (subscription). **Still to confirm:** whether 1Password is the vault that holds the TOTP fallback secrets, or the app itself.
  - The SHA-1 TOTP path stays isolated and outside the PQ claim. WebAuthn implementation is not built yet.
- **A4 (November backups):** approved only after B5 and B21 (done). The key is supplied out of band and never pasted or committed. **Still needed:** the key, for the isolated copy.

### Still open, with the review's points
- **B3 and B4 (`HARMOS_KEY_CLASS`):** the review asks that startup fail when the variable is unset. I recommend failing only in the production environment and keeping the DEV default elsewhere. Otherwise local development and tests break. Decision needed.
- **A3 (reject unversioned receipts):** do B6 first, to identify which code writes unversioned rows. Otherwise we cannot tell which writers to stop.
- **Sequencing (from the external review):** B1 (view-change votes) is the P0 and should come next, together with the B10 epoch binding and a distinct FIPS 204 context. The context must be one registry shared with the vote context. B1 is not yet built.
- **C5 before C4:** the conservation circuit goes first, to test the FRI pipeline on a small circuit.


## G. Founder approvals of 2026-11-17

See ledger appendix AB and roadmap section 13. Approved: HARMOS_KEY_CLASS fail-closed rule; Wave order; push to `origin/monorepo-2026-11-17` after a scan; bundle-first stale branch deletion; write freeze and 30-day read sunset with the label rule. Still open: the governance handle name.
