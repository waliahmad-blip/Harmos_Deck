# HARMOS — AUDIT SCOPE

**Status:** DRAFT — the boundary document. The engagement does not start until this is agreed.
**Authority:** §86.4 (B6, Phase B), distinct from C1 (audit completion, Phase C).
**Purpose:** define every trust surface, what is excluded and why, and what "done" means — before a single auditor-hour is spent.

---

## 1. The trust model (what the audit is protecting)

Harmos seals every authoritative state transition with post-quantum signatures. The honest boundary:

- **Survives Shor:** integrity, authorship
- **Does not survive Shor:** confidentiality, key custody, truth, the genesis root

The audit verifies the first line. It documents the second.

---

## 2. In scope — by trust boundary

### 2.1 The seal layer (the core asset)

| Component | Path | What the audit verifies |
|---|---|---|
| Canonical encoding | `src/harmos/lib/seal/canonical.py` | booleans refused, floats refused, `None` → `"null"`, unknown types refused, money exact-or-refuse, text capped 512 |
| Envelope | `src/harmos/lib/seal/envelope.py` | the 23-field body contract exact; 4 signing contexts distinct (`seal:event`, `bazar:deal-event`, `bazar:signer-delegation`, `marketplace:verify`); genesis `""`; `LEGACY_SNAPSHOT` `0x00…00`; 0-based sequence; `chain_length = seq + 1` |
| Writer | `src/harmos/lib/seal/writer.py` | `append`, `append_batch`, signer resolution, fail-closed on revoked/HSM |
| Verifier | `src/harmos/lib/seal/verifier.py` | `verify_stream` (VERIFIED / LEGACY_UNSEALED / TAMPERED), `verify_batch`, `verify_causal_order`, revocation forward-looking |
| Guard | `src/harmos/lib/seal/guard.py` | `TARGETS_KEY`/`UNSEALED_KEY`, `do_orm_execute`, WHERE-less DML exempted, creation validated at commit, multi-entity flush |
| Mixin | `src/harmos/lib/seal/mixin.py` | `SealedEntityMixin`, `SEALED_REGISTRY`, `__seal_plane__` |
| Models | `src/harmos/lib/seal/models.py` | `SealEventModel`, `SealStreamModel`, `PlaneCutoverModel`, `SealBatchModel` |
| Exceptions | `src/harmos/lib/seal/exceptions.py` | the 5 classes, fail-closed taxonomy |
| Merkle | `src/harmos/lib/merkle.py` | RFC 6962, odd-node promotion (never duplication), `PQCSigner`, domain separation |
| Deal chain | `src/harmos/lib/bazar_event_seal.py` | the frozen deal chain, byte-identical to the seal layer |
| Revocation | `src/harmos/lib/revocation.py` | supersede chain, `assert_fresh`, `assert_supersedes` |
| Revocation store | `src/harmos/lib/revocation_store.py` | `install`, `get`, `bundle_document`, `expiry_status`, fail-closed |
| Key class | `src/harmos/lib/key_class.py` | `DEV` / `STAGING` / `PROD`, `declared_key_class()` |

### 2.2 The Rust seal microservice

| Component | Path | What the audit verifies |
|---|---|---|
| ML-DSA-87 service | `harmos-seal-rs/src/bin/service.rs` | sign/verify over HTTP on `:8092`, FIPS 204 §5.2 context encoding (`sign_with_ctx_str` / `verify_with_ctx_str`, not hand-rolled `ctx ‖ M`) |
| Library | `harmos-seal-rs/src/lib.rs` | sign, verify, verify_static, context binding |
| Client | `src/harmos/lib/seal_microservice_client.py` | the Python side of the HTTP contract |
| Differential | `tests/test_cross_implementation.py` | Python ↔ Rust byte-identical, 7 tests |
| liboqs coexistence | systemd `oqs.conf`, `/etc/ld.so.conf.d/00-liboqs-016.conf` | 0.13.0 (Rust, static) vs 0.16.0 (Python, shared) — no symbol collision |

### 2.3 The Rust bridge

| Component | Path | What the audit verifies |
|---|---|---|
| Bridge | `src/harmos/lib/rust_bridge.py` | `canonical_hash`, `merkle_leaf`, `merkle_node`, `merkle_root`, `domain_leaf_hash`, `domain_canonical_hash`, `canonical_hash_hex`; `hasattr` fallback per function |
| Differential | `tests/test_rust_bridge_differential.py` | 10 tests, byte-identical Rust vs Python |
| Feature flag | `HARMOS_SEAL_BACKEND=rust\|python\|auto` | default `auto`, rollback via env var |

### 2.4 The KUN circuit (rung 7)

| Component | Path | What the audit verifies |
|---|---|---|
| Section 1 — operator | `src/harmos/lib/kun/section1_operator.py` | the nine terms, assembly |
| Section 2 — power sums | `section2_power_sums_r1cs.py`, `section2_spectral_verify_r1cs.py` | Leverrier–Faddeev on ρ only, spectral verify |
| Section 3 — Newton | `section3_newton_r1cs.py` | Newton's identities, O(d²) not O(d⁴) |
| Section 4 — eigenpair | `section4_eigenpair_r1cs.py` | Half B only (‖Mv − λv‖ ≤ τ) |
| Section 5 — range | `section5_range_r1cs.py`, `section5_lookup_argument.py` | bit/limb/lookup modes, exact-cover grand-product fold |
| Section 6 — SOS | `section6_sos_r1cs.py` | sum-of-squares certificate, degree bound 8 (F6) |
| Biorthogonality | `biorthogonality_r1cs.py` | ⟨φ\|ψ⟩ = 1 exact (Appendix B §8) |
| Shared types | `r1cs_types.py` | `LinearConstraint`, `MulConstraint` (extracted §104) |
| Rust mirror | `harmos-kun-rs/src/*.rs` | byte-identical to Python |
| The fourteen | `tests/test_kun_fourteen.py` | the acceptance gate |
| Count ratchet | `tests/test_kun_r1cs_count_ratchet.py` | 15 pinned counts, aggregate 5803/458 |
| Soundness | `docs/DECISIONS/KUN-SOUNDNESS-LEDGER.md` | 124.83 bits, 17-bit grinding |
| Standards | `docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md` | Blake3 proposed (inner), SHA-512 outer (D150) |
| No-SRS | `tests/test_kun_no_srs.py` | transparent setup, zero SRS artifacts |
| Cross-field | `tests/test_kun_cross_field.py` | Mersenne31 agreement |

### 2.5 The KUN prover

| Component | Path | What the audit verifies |
|---|---|---|
| SOS prover | `src/harmos/lib/kun/sos_prover.py` | scalar (Lagrange four-square), polynomial (root-pairing), honest refusal |
| Descent driver | `descent_driver.py` | five phases, per-axis adaptive steps, honest stall |
| Residual | `kun_residual.py` | interval floor (al-Biruni), backward-error bound |
| Problem | `kun_problem.py` | manifold, unit-sphere re-projection, exterior-penalty barrier |
| Operator adapter | `kun_operator_adapter.py` | params discovered from AST, scale normalization by Frobenius |
| Blinded prover | `blinded_prover.py` | two-share splitting, FS challenges, anti-cherry-picking, `published_view()` |

### 2.6 The KUN B3 (recursive proof compression)

| Component | Path | What the audit verifies |
|---|---|---|
| Batched FRI | `src/harmos/lib/kun/batched.py`, `batched_r1cs.py` | f=4 adopted, 7.74× compression |
| Recursion | `recursion.py` | one-level scaffold, FS-bound statements |
| Accumulator | `accumulate.py` | `link_i = H(DOMAIN ‖ link_{i−1} ‖ stmt_i)`, tip commits to the chain in order |
| FRI | `fri.py` | SHA-512 inside commitment layers (D150) |
| Floor | `docs/DECISIONS/B3-FLOOR-L1.md`, `B3-M5-COMPOSED-FLOOR.md` | 124.83 bits preserved at every stage |
| Baseline | `dev/kun/b3_baseline.json` | PROFILED, FriProof 5,208B est, queries = 95.9% |

### 2.7 The revocation layer

| Component | Path | What the audit verifies |
|---|---|---|
| Rotation | `scripts/rotate_revocation.py` | unwraps `doc["planes"]`, iterates plane→wire, re-wraps, refuses if a `REQUIRED_PLANES` entry would be dropped |
| TTL | `src/harmos/lib/revocation_store.py` | `EXPIRY_WARNING_DAYS=7`, `EXPIRY_CRITICAL_DAYS=3`, `classify_expiry`, `expiry_states` |
| Public route | `src/harmos/api/v1/verify.py` | `GET /v1/verify/revocation-status` — timings only, no keys |
| Rotation test | `tests/test_revocation_rotation.py` | 5 tests, the malformed shape refused |

### 2.8 The migration chain

| Component | Path | What the audit verifies |
|---|---|---|
| Versions | `migrations/versions/*.py` | 32 migrations, head `d4e2b8f1a736` |
| Guard | `src/harmos/lib/migration_guard.py` | `HARMOS_ALLOW_LIVE_DB`, `HARMOS_LIVE_DB_CONFIRM`, `HARMOS_ALLOW_DESTRUCTIVE` |
| Destructive drops | `0025_drop_state_transitions`, `0015_retire_revenue_split` | named, guarded |
| Widening | `0017`, `0026` | `identity_api_keys.key_id` 128, `ask_claims.text_hash` 128, `citadel_keys.fingerprint` 128 |

### 2.9 The identity plane (9 sealed models)

| Component | Path | What the audit verifies |
|---|---|---|
| SSO service | `src/harmos/services/identity_sso_service.py` | WebAuthn passkeys (begin/finish), PQ capabilities (`ADMIT`/`RECOVER`/`INVITE`), `evidence_class` (`PROTOCOL_MANDATED`, `SOVEREIGN_PQ`), `CREDENTIAL_USED` seal |
| Identity service | `identity_service.py` | API keys (`key_id` 128), `last_used_at` sealed as `API_KEY_TOUCHED`, sessions, login attempts, audit events |
| Events endpoint | `src/harmos/api/v1/identity_sso.py` | `_IDENTITY_EVENTS` (20 types), 422 on unknown |
| Models | `src/harmos/models/identity.py`, `identity_sso.py` | 9 sealed models |

### 2.10 The bazar plane (13 sealed models)

| Component | Path | What the audit verifies |
|---|---|---|
| Deals | `src/harmos/services/bazar_deals.py` | `open_deal`, `add_tracking`, `cancel_deal`, boolean payloads, multi-entity flush |
| Court | `bazar_court.py` | `open_dispute`, `_run_tier1`, `_escalate`, `_tier3`, `_apply_ruling`, `appeal` |
| Realm | `bazar_realm.py` | `create_realm` (one seal, not three), `owner_tenant_id`, `primary_realm_for_tenant` |
| Auth | `bazar_auth.py` | OTP, sessions, herald, `_OwnedSession` |
| Reputation | `bazar_reputation.py` | verdict recompute, moderation, leaderboard, `ModerationError` |
| Flags | `bazar_flags.py` | `list_flags`, `act_on_flag`, `FlagStatus` string constants |
| Notify | `bazar_notify.py` | webhooks, HMAC-SHA256, dead-letter at `MAX_ATTEMPTS=5` |
| Integrations | `bazar_integrations.py` | WhatsApp, R2 presigning (SigV4), polish |
| Models | `src/harmos/models/bazar.py` | 13 sealed, 6 gap, 7 exclude |

### 2.11 The custody plane (11 sealed models)

| Component | Path | What the audit verifies |
|---|---|---|
| Custodian | `src/harmos/services/custodian_service.py` | `CustodyCosigner`, `CustodyHold`, `CustodyLedgerEntry`, `CustodyPayout`, `CustodySettlement`, `CustodyWallet`, `DisputeCase`, `EvidencePacket`, `VerdictRecord`, `WithdrawalPolicy`, `WithdrawalRequest` |
| Exact arithmetic | `normalize_money`, `MINOR_SCALE` | integer minor units, exact-or-refuse |
| Fee engine | `fee_estimate(10.0) = 0.025` | pinned |

### 2.12 The agora plane (4 sealed models)

| Component | Path | What the audit verifies |
|---|---|---|
| Agora | `src/harmos/services/agora_service.py` | `AgoraListing`, `AgoraOrder`, `AgoraQuote`, `AgoraRating` |
| Order events | `agora_order_events` | excluded (derived) |

### 2.13 The conclave plane (2 sealed models)

| Component | Path | What the audit verifies |
|---|---|---|
| Conclave | `src/harmos/services/conclave_service.py` | `EscrowAction`, `EscrowCosignature`, escrow resolution columns (`c3f9a1d7e2b4`) |
| Receipts | `src/harmos/api/v1/conclave.py` | `POST /v1/conclave/receipts/verify`, `batch-verify`, `merkle-proof`, `export`, `agent/{id}/summary`, `manifest` |

### 2.14 The synod plane (1 sealed model)

| Component | Path | What the audit verifies |
|---|---|---|
| Synod | `src/harmos/services/synod_service.py` | `SynodTranscriptModel`, the three councils: Harmos (`SYNTHESIS`), Noorix (`ANTITHESIS`), Aegis (`IMMUTABLE_REDLINE`, `AEGIS_CONSTITUTIONAL_VETO` — veto overrides any 2-of-3 quorum) |
| The mesh | 22 legions, 10 chambers, 305 agents | each seat named, each model bound |
| Consensus matrix | `GET /v1/synod/agents/consensus-matrix` | the deliberation surface |

### 2.15 The ask plane (8 sealed models)

| Component | Path | What the audit verifies |
|---|---|---|
| Pipeline | `src/harmos/services/ask_pipeline.py` | `AskAppealModel`, `AskClaimModel`, `AskEvidenceModel`, `AskFeedbackModel`, `AskQueryModel`, `AskReceiptModel`, `AskVerdictModel`, `AskWatchModel` |
| Verification | `run_verification` | multi-entity + receipt |

### 2.16 The oracle plane (2 sealed models)

| Component | Path | What the audit verifies |
|---|---|---|
| News | `src/harmos/services/oracle_news_service.py` | RSS connector, dedup by `content_hash`, cluster by normalized headline, corrections append-only, ETag 30s, `feed_mode` |
| Semantic | `oracle_semantic.py` | embedder (2560-dim), reranker (cosine-via-embed) |
| Service | `oracle_service.py` | telemetry, metrics, subsystems |
| Probe | `src/harmos/api/v1/oracle.py` | `/v1/models` not `/` (302), `settings.ORACLE_EMBED_BASE` not a literal |
| Scheduler | `scripts/fetch_news.py`, `harmos-news-fetch.timer` | store self-install, idempotent, exit codes |

### 2.17 The verdict plane (5 excluded tables)

| Component | Path | What the audit verifies |
|---|---|---|
| Verdict service | `src/harmos/services/verdict_service.py` | `verdict_citations`, `verdict_disputes`, `verdict_evidence`, `verdict_records`, `verdict_timeline` (excluded); `VerdictRecord` sealed under `custody` |
| Batch rule | `POST /v1/verdict/disputes/batch-rule` | `ruled`, `failed`, `error_code`, `retry_after_s`, 503 on all-signer-failed |
| Stats | `GET /v1/verdict/stats/summary` | the summary surface |

### 2.18 The herald plane

| Component | Path | What the audit verifies |
|---|---|---|
| Herald | `src/harmos/services/herald_service.py` | webhooks (HMAC-SHA256, real HTTP POST, `response_code`, dead-letter at `MAX_ATTEMPTS=5`), deliveries, subscriptions, templates, broadcasts |

### 2.19 The chronicle plane

| Component | Path | What the audit verifies |
|---|---|---|
| Chronicle | `src/harmos/services/chronicle_service.py` | audit events, channels |

### 2.20 The proxy plane

| Component | Path | What the audit verifies |
|---|---|---|
| Proxy | `src/harmos/services/proxy_service.py` | OpenAI-compatible, `hmk_` keys (SHA-256 only), API keys, receipts |

### 2.21 The citadel plane

| Component | Path | What the audit verifies |
|---|---|---|
| Citadel | `src/harmos/services/citadel_service.py` | keys (`key_id`, `fingerprint` 128, `public_key_hex`, `algorithm`, `is_active`), attestation, PCR registers |

### 2.22 The conduit plane

| Component | Path | What the audit verifies |
|---|---|---|
| Conduit | `src/harmos/services/conduit_service.py` | peers, topology, mesh sync, CRDT sync |
| Membership | `src/harmos/models/conduit_membership.py` | **excluded** — not-yet-authoritative (§96.2), writer ratchet guards it |

### 2.23 The sentinel plane

| Component | Path | What the audit verifies |
|---|---|---|
| Sentinel | `src/harmos/services/sentinel_service.py` | circuit breaker, dead man's switch, quarantine; realm-scoped tenant requirement; `containment_override` permission; 403 reason codes (`realm_ownership_required`, `containment_override_required`) |

### 2.24 The stamp plane

| Component | Path | What the audit verifies |
|---|---|---|
| Stamp | `src/harmos/services/stamp_service.py` | tags, twins, fx quotes; `signature_status` (`signed`/`unsigned`); `BASE_RATES`, inverted pairs |

### 2.25 The proof/trees plane

| Component | Path | What the audit verifies |
|---|---|---|
| Trees | `src/harmos/services/trees_service.py` | RFC 6962, `GET /v1/trees`, `proof/{id}`, `consistency` |
| Proof | `src/harmos/services/proof_service.py` | `GET /v1/proof/summary` |
| Anchors | `src/harmos/models/anchors.py`, `scripts/anchor_epoch.py` | `EpochAnchorModel`, `AnchorProofModel`, OTS proofs (Bitcoin-timestamped, externally verifiable) |
| Privacy | `?include_receipt_ids=true` | opt-in, default off |

### 2.26 The marketplace API

| Component | Path | What the audit verifies |
|---|---|---|
| M1 | `POST /v1/marketplace/register` | realm + signer + delegation + one-time seed; server stores only `public_key_hex` |
| M2 | `POST /v1/marketplace/verify` | no auth, `verified: false` is a result not an error, context binding |
| M3 | rate limits + quota | pending |
| M4 | webhooks | real HTTP POST + HMAC |
| M5 | SDK | built, unpublished |
| Contract | `docs/MARKETPLACE_CONTRACT.md` v1.1 | the external integrator contract |

### 2.27 The API surface

| Component | Path | What the audit verifies |
|---|---|---|
| Routes | `src/harmos/api/v1/*.py` | 765 `/v1` routes, 0 `/v2` |
| Default-deny | `src/harmos/default_deny.py` | `PUBLIC_ROUTES` allowlist, every non-public POST exercised |
| Rate limits | `src/harmos/middleware.py` | per-tenant (`tenant:<id>` or `ip:<addr>`), `TenantMiddleware` |
| Route auth ratchet | `tests/test_route_auth_ratchet.py` | 6 tests, stale entries refused |

### 2.28 The auth layer

| Component | Path | What the audit verifies |
|---|---|---|
| Auth | `src/harmos/api/v1/auth.py` | founder-login, operator-login, glyph check/verify, password reset, refresh, register, MFA recovery |
| Deps | `src/harmos/deps.py` | `require_auth`, `require_herald`, `require_realm_tenant`, `get_current_tenant` |

### 2.29 The genesis seed

| Component | Path | What the audit verifies |
|---|---|---|
| Seed | `src/harmos/services/genesis_seed.py` | `ensure_genesis_signer`, `seed_genesis_realm`, `ensure_admin`; boot order signer → admin → realm; the guard gotcha (discard from `_unsealed` after append) |

### 2.30 The root ceremony

| Component | Path | What the audit verifies |
|---|---|---|
| Ceremony | `scripts/root_ceremony.py` | SLH-DSA-SHAKE-256s, 96-byte seed, 3-of-5 Shamir (M1279 modulus), air-gap check, witness, 8 steps |
| Provisional root | `~/.config/harmos/root_ceremony_log.json` | 1-of-3, `airgap_forced: true` — honest about being provisional |
| Proper ceremony | offline laptop | the forcing function: `HARMOS_ENV=prod` refuses a DEV-class key |

### 2.31 The deploy

| Component | Path | What the audit verifies |
|---|---|---|
| Gateway | `harmos-gateway.service` | `:8002`, `EnvironmentFile=%h/.config/harmos/pqc.env` |
| Model router | `harmos-model-router.service` | `:11437` |
| Presenter | `harmos-presenter.service` | `:8300`, `glimmer`/`bolt`/`embed` |
| Seal service | `harmos-seal-service.service` | `:8092`, `LD_LIBRARY_PATH=/usr/local/lib` (0.13.0) |
| News fetch | `harmos-news-fetch.timer` | every 30 min, `Persistent=true` |
| Revocation rotation | `harmos-rotate-revocation.timer` | daily |
| Engine sweeps | `harmos-sweep-engines.timer` | every 15 min |
| Tunnel | `cloudflared-harmos-gateway.service` | `api.harmos.ai` → `:8002` |
| liboqs | `/etc/ld.so.conf.d/00-liboqs-016.conf` | 0.16.0 first for Python |

### 2.32 The CI

| Component | Path | What the audit verifies |
|---|---|---|
| Root CI | `.github/workflows/ci.yml` | lint, typecheck, audit, test, docker, migrations, postgres |
| KUN gate | `.github/workflows/kun-gate.yml` | KUN circuit, Rust tests, differential CLIs |
| Seal gate | `.github/workflows/seal-gate.yml` | lint-rawsql, liboqs builds, ACVP, full suite |
| CI-only values | the workflows | dev seed, four `HARMOS_VERIFY_*` knobs, migration guard env — throwaway, never production |

### 2.33 The gates

| Gate | Path | What the audit verifies |
|---|---|---|
| ACVP | `tests/test_acvp_nist.py` | 1737/1737 vectors, `FLOORS` never lowered |
| Mutation | `dev/seal/mutation_gate.sh` | 0/0 survivors on 4 files |
| Property | `tests/test_seal_properties.py` | Hypothesis invariants |
| Differential | `tests/differential/` | SQLite vs PG byte-identical |
| Partition | `tests/test_seal_table_partition.py` | 50 sealed + 41 excluded, no undecided, writer ratchet |
| Tombstone | `tests/test_stage5_tombstone_ratchet.py` | retired identifiers, exact budget |
| PQ boundary | `tests/test_pq_boundary_ratchet.py` | sub-PQ sites, exact budget |
| Naming doctrine | `tests/test_naming_doctrine.py` | Noorix names only, no third-party model names |
| No-SRS | `tests/test_kun_no_srs.py` | transparent setup |

### 2.34 The SDKs

| Component | Path | What the audit verifies |
|---|---|---|
| Python | `sdk/python/` | `harmos_sdk-0.1.0`, `register_marketplace`, `verify`, error taxonomy |
| JS | `sdk/js/` | `0.1.0`, same contract |
| Naming sweep | both READMEs | no forbidden model names (§92) |

### 2.35 The frontend contract

| Component | Path | What the audit verifies |
|---|---|---|
| Registry | `harmos-frontend-v2/src/lib/api-contract.ts` | every route declared, `{plane, method, path, auth}` |
| Env | `VITE_API_URL`, `VITE_DISPUTE_API_PREFIX` | the contract surface |

---

## 3. What is NOT in scope

| Component | Why excluded |
|---|---|
| Frontend implementation (`harmos-frontend-v2/src/**` except the contract registry) | separate codebase, separate audit |
| Docs prose (`docs/**` except the soundness/standards/decision docs) | prose, not code |
| Dev tooling (`dev/seal/*.sh` except the mutation gate) | not shipped |
| The 6 consumer-sealed planes (citadel, conduit, proof, sentinel, stamp, verdict) | no authoritative state of their own (§64) — their consumers ARE in scope |
| `conduit_membership` | excluded by design until registration lands (§96.2) |
| The 4 differing error classes | deferred by design (§104.1) |
| The 9 same-name classes | informational only (rename, not merge) |
| `harmos-pitch/`, `Cockpit.svelte.backup` | untracked artifacts |

---

## 4. The manifest

The auditor receives a manifest: every in-scope file with its SHA-256 at the audit commit. A file not in the manifest is not audited; a file in the manifest that changes after the audit commit invalidates the audit for that file.

**Manifest generation:** `scripts/audit_manifest.py` (to be written) — walks the in-scope paths, emits `{path: sha256}` as JSON, committed alongside the audit report.

**The manifest covers:** every path in §2, plus the Rust crates (`harmos-seal-rs/`, `harmos-kun-rs/`), the migrations, the workflows, and the trust-touching scripts (`root_ceremony.py`, `rotate_revocation.py`, `fetch_news.py`, `anchor_epoch.py`).

---

## 5. Deliverables

| # | Deliverable | Format |
|---|---|---|
| 1 | Findings report | every finding: severity, file, line, description, remediation |
| 2 | Severity taxonomy | agreed before the audit starts (§6) |
| 3 | Remediation plan | per finding: fix, owner, timeline |
| 4 | Re-audit scope | which findings require re-verification after fix |
| 5 | Public summary | the honest one-page version, no marketing |
| 6 | The manifest | `{path: sha256}` JSON, committed |
| 7 | The CBOM | cryptographic bill of materials — every algorithm, every key, every deprecation row (IR 8547) |
| 8 | NIST conformance evidence | FIPS 203/204/205, SP 800-208 if LMS is chosen |

---

## 6. Severity taxonomy (agreed before the audit)

| Severity | Definition | Example |
|---|---|---|
| **Critical** | a signature can be forged, a seal bypassed, a verdict falsified, or a key extracted without detection | canonical encoding collision; guard bypass; ML-DSA-87 context confusion |
| **High** | a trust boundary can be crossed by an unprivileged caller | auth bypass; default-deny hole; replay across contexts |
| **Medium** | a fail-closed boundary degrades to fail-open under a specific condition | expiry check skipped on one path; revocation asymmetry |
| **Low** | a correctness bug with no security impact | wrong error code; off-by-one in a count |
| **Informational** | style, naming, documentation | the 9 same-name classes |

---

## 7. Sequence (no durations — the order is the contract)

1. **Scope agreed** — this document signed
2. **Manifest generated** — every in-scope file hashed
3. **Seal layer** — canonical, envelope, writer, verifier, guard, merkle, revocation
4. **Rust seal microservice** — FIPS 204 §5.2, liboqs coexistence, differential
5. **Rust bridge** — canonical/merkle differential, feature flag
6. **KUN circuit** — sections 1–6, biorthogonality, the fourteen, count ratchet, soundness
7. **KUN prover** — SOS, descent, residual, operator adapter, blinded prover
8. **KUN B3** — batched FRI, recursion, accumulator, floor
9. **Revocation** — rotation, TTL, public route
10. **Migration chain** — versions, guard, destructive drops, widening
11. **Identity plane** — SSO, WebAuthn, capabilities, events
12. **Bazar plane** — deals, court, realm, auth, reputation, flags, notify, integrations
13. **Custody plane** — 11 models, exact arithmetic
14. **Agora, conclave, synod** — the remaining sealed planes
15. **Ask, oracle, verdict** — the pipeline planes
16. **Herald, chronicle, proxy, citadel, conduit, sentinel, stamp** — the infrastructure planes
17. **Proof/trees** — RFC 6962, anchors, OTS
18. **Marketplace API** — M1–M5
19. **API surface** — 765 routes, default-deny, rate limits
20. **Auth layer** — sessions, API keys, MFA
21. **Genesis seed** — signer, realm, admin, boot order
22. **Root ceremony** — SLH-DSA, Shamir, air-gap
23. **Deploy** — systemd, tunnel, liboqs
24. **CI** — three workflows, CI-only values
25. **Gates** — ACVP, mutation, property, differential, ratchets
26. **SDKs** — python, js, naming sweep
27. **Frontend contract** — the registry
28. **Findings consolidated** — severity assigned
29. **Report delivered** — remediation plan agreed
30. **Re-audit scope defined** — the loop closes

---

## 8. Acceptance criteria — what "done" means

1. Every in-scope file audited against its manifest hash
2. Every finding has a severity from the agreed taxonomy
3. Every Critical/High finding has a remediation plan with an owner
4. The public summary is honest (no finding hidden, no severity inflated)
5. The re-audit scope is defined
6. The CBOM is complete (every algorithm, every key, every deprecation row)
7. NIST conformance is verified (FIPS 203/204/205, SP 800-208 if LMS)
8. The manifest is committed alongside the report

---

## 9. What this document does NOT do

- It does not select the auditor (founder's call)
- It does not set the price (founder's call)
- It does not promise zero findings (an audit that finds nothing is an audit that looked at nothing)
- It does not replace C1 (audit completion + public report, Phase C)
- It does not audit the frontend implementation (separate codebase, separate audit)

---

## 10. The one-line summary

The audit covers every trust surface — the seal layer, the Rust microservice, the bridge, the KUN circuit and prover, the revocation layer, the migration chain, all 14 planes, the marketplace, the API surface, the auth layer, the genesis seed, the root ceremony, the deploy, the CI, the gates, the SDKs, and the frontend contract — with an exact file manifest, an agreed severity taxonomy, a CBOM, and an honest public summary.
