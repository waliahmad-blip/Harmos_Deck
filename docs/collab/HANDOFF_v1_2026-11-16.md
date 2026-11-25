# MASTER HANDOFF — HARMOS QUANTUM SEAL PROGRAMME
# READ THIS ENTIRE FILE BEFORE TOUCHING ANYTHING

You are resuming as Lead Architect/Engineer with the Founder on **Harmos**, on the Founder's local machine. Nothing here is optional. Three older handoffs also exist and must be read: `/home/harmos/noorix/docs/HARMOS_SOVEREIGN_HANDOFF.txt`, `/home/harmos/Downloads/HARMOS-PROJECT-HANDOFF.md`, `/data/Omen/AI_Projects/Harmos AI/docs/collab/HANDOFF.md`.

---

## 0. LIVE STATUS (measured)

| Fact | Value |
|---|---|
| Full suite, guard ON | `13 failed, 4538 passed, 20 skipped in 1211.43s` |
| Failures caused by this session | **0** |
| `merkle.py` | HEAD-clean at `201667d` |
| `check_signature_envelope_roundtrip` | 3371–3471, **101 lines**, 37 statements, `@_self_test` at 3370 |
| Ceiling | `FUNCTION_CEILING = 80`; one offender |
| `tests/test_stage7_cosign.py` | **dirty**, fix applied, **untested** |
| `dev/seal/sealed_tables.txt` | **two comment lines, zero tables** |
| `dev/seal` missing | `newplane.sh`, `lint_rawsql.sh`, `verify_dump.sh`, `commit.sh` |
| `check_seal_ast.py` | present at `scripts/`, not `dev/seal/` |
| `SEALED_REGISTRY` | **3** (all identity) — **gate2 still asserts 0** |
| `identity_service` | 10 mutation methods, 6 `SealWriter(db)` |
| Guard default | `on`, absent from `.env` |
| `_common.sh` on disk | lost `require_clean`, `require_branch`, `run_tests` |
| `preflight.sh` on disk | no clean-tree check, no ACVP |
| `harmos-frontend-v2/backend/` | 24K, stale artifacts only (`backend.log`, `gateway.log`, `docker/`, `migrations/`) — not a code tree |
| `dev/seal/gate1.sh` | present; asserts `lib/seal/{canonical,envelope,exceptions,models}.py`, runs canonical tests, runs `-k acvp`, diffs `_leaves.py` against `$GOLDEN_DIR/deal_leaves.txt` |
| `dev/seal/preflight.sh` | writes that golden with a hard arity check of 2 |

---

## 1. PRODUCT, ARCHITECTURE, STACK

**Product.** Harmos is a sealed, dispute-adjudicating commerce and governance platform. Planes (bazar, agora, custodian, synod, court, verdict, identity, citadel, ask, herald, conduit, sentinel, stamp, proof, conclave) each own a service, a model module and a suite. Every state transition is sealed with post-quantum signatures. Honest boundary: integrity and authorship survive Shor; confidentiality, key custody, truth and the genesis root do not.

**Paths.** Git root `/data/Omen/AI_Projects/Harmos AI` (shared with frontend, never rewrite history). Backend `…/harmos-backend` — all work there, every command `cd`s in. Frontend `…/harmos-frontend-v2`. Untracked: `harmos-pitch/`, `Cockpit.svelte.backup`.

**Backend layout.** `src/harmos/{api/v1,services,models,schemas,lib,lib/seal}`. Migrations `migrations/versions/` (an `alembic/` dir exists with no `versions/`). Gates `dev/seal/`. Tests flat in `tests/`.

**Stack.** Python 3.12 in `.venv` — only `.venv/bin/python`. FastAPI, SQLAlchemy 2.1.6, SQLite `harmos.db`, optional Postgres via `HARMOS_TEST_PG_URL`, Alembic, pytest + pytest-xdist, pytest-asyncio with **no `asyncio_mode=auto`**, liboqs/`PQCSigner` (ML-DSA-87, SLH-DSA), passlib/argon2, slowapi + `AdaptiveRateLimiter`.

**Seal core.** `lib/seal/{__init__,canonical,envelope,exceptions,guard,mixin,models,verifier,writer}.py` all present. `__init__` exports `ActorContext, CausalRef, SealEventModel, SealStreamModel, SealVerifier, SealWriter, SignerUnavailableError, UnsealedMutationError, GENESIS_PREV`. Tables `seal_streams`, `seal_events`, `plane_cutovers` — migration `0027`, revision `c8261ccbc439`, verified reversible. Own family `HARMOS-SEAL-EVENT-V1` + `SEAL_EVENT_DOMAIN`; `bazar_deal_events` stays byte-identical.

**Doctrine — fail closed.** Reject the write. `WRITE_REQUEST → validate (invalid → 400) → sign (revoked/HSM → 503) → atomic commit (row + event + head)`. Deferred/reconcile rejected: opens a tamper window.

**Verdicts** (returned): `VERIFIED`; `LEGACY_UNSEALED` (no stream AND `id <= legacy_max_id` AND `updated_at < cutover`); `TAMPERED` (missing stream post-cutover, broken link, bad signature, `live_row_hash != head.new_state_hash`).

**Exclusion rule.** Seal iff: authoritative domain/financial/access state; input or output of a binding decision, dispute or settlement; or actor identity/provenance. Excluded: derived data, ephemeral UX state, telemetry.

**ActorContext.** `(actor_type, actor_id, actor_assertion_digest)`, frozen slots; vocabulary `platform|tenant|agent|court|system`; `actor_id` non-empty; digest exactly 128 chars parseable by `int(d, 16)`; no NONE marker.

**Body contract** (23 exact): `envelope_version, algorithm_id, digest_algorithm, key_class, key_id, plane, object_type, realm_id, deal_id, event_sequence, chain_length, event_type, actor_type, actor_id, actor_assertion_digest, occurred_at, recorded_at, payload_digest, prev_leaf_hash, state_schema_version, old_state_hash, new_state_hash`. `deal_id` set from `row.object_id` after the rest. 0-based, `chain_length = seq + 1`. Genesis `""`, `LEGACY_SNAPSHOT` `0x00…00` at seq 0. `NONE_MARKER="NONE"`, `STATE_SCHEMA_VERSION=1`, `MINOR_SCALE=1_000_000`, text capped 512, `normalize_money` exact-or-refuse, verification key `"signature"`.

**Canonical layer** wraps: `canonical_json_bytes` from `harmos.lib.merkle`, `_normalize_payload` from the bazar lib. Reference encoder + `normalize_money`/`normalize_timestamp` in `lib/bazar_event_seal.py:1–140`.

**Guard.** `TARGETS_KEY`/`UNSEALED_KEY` in `session.info`; `do_orm_execute` for Update/Delete; WHERE-less DML exempted; `after_flush_postexec` clears targets; creation skipped at flush, validated at commit; `os.getenv("HARMOS_SEAL_GUARD", "on")`.

**Signer.** `ChainWriter._resolve_signer` wrapped in `SignerUnavailableError`; `BazarSignerModel`, `RevocationList`, `STORE.install`, `SIGNER_SEED_ENV`.

**Ladder.** L0 <10s; L1 1–2 min; L2 full + ACVP + `verify_full_dump.py`. `lib/seal`, `lib/merkle`, `lib/key_class` changes escalate to ACVP.

**Lanes.** A identity/citadel/custodian/fee_engine; B conclave/synod/proof/stamp; C agora/conduit/sentinel/ask_* (batch). No lane edits `lib/seal` or another lane. "Merges first" wins. Single-threaded until xdist proven.

**Six amendments.** Flat `tests/`; single-threaded lanes; `-n` capped; per-model factory ok; `ask_*` deferred; `bazar_deals` never refactored.

---

## 2. PROTOCOL AND QUALITY BAR (LOCKED)

Founder executes; wait for output; never assume success. Classify red tests code-side or test-side on evidence; fix code; never weaken assertions. Batches as `bash <<'SH' … SH`; never `exit`; never push; `git --no-pager log`; `git commit -q -m`. Size with `--collect-only`. `=== FRONTEND ===` block for consumed contract changes. Live-DB needs `HARMOS_ALLOW_LIVE_DB=1` + `HARMOS_LIVE_DB_CONFIRM=harmos.db`. Patch scripts assert anchors with counts, print evidence, write last. Zero prototypes/TODOs/mocks/hardcoded data.

---

## 3. DONE — DO NOT REDO

Commits: `162d5c3` baseline; `6ad4281` bazar_realm 80/80; `decd6be` bazar_synod 187 cases; `e8cbaab` agora 152 cases; `ac9ec67` agora production grade (quote binding, live price, hold covers CUSTODIAN fee, 156 green); `918ff5f` S1; `201667d` G1; `abe6535` Stage 9 G-items; `dad92c6` test deepening.

S1: canonicalizer, envelope family, three tables, migration 0027, `check_seal_ast.py`, gates, canonical tests. S2/S3: writer, verifier, guard, mixin, 24-case bypass suite, seven defects fixed (`do_orm_execute`; target clearing; creation-at-flush; registration ordering; `_now_ts`; `signature` key; `dataclasses.asdict`), plus `prev_guard` restore, bulk-DML exemption, stale head, golden-hash pin, xdist. gate3 green 71.

S4 partial: mixin mapper-driven snapshots; three identity models sealed; six identity paths wired (`save_tenant`, `delete_tenant`, `save_session`, `save_api_key`, `delete_api_key`, `revoke_sessions_for` with select → single UPDATE → per-row leaf). Deletes append before `delete()`.

Envelope cycle broken via `_merkle_leaf` shim (debt: move `merkle_leaf` to a lib module).

Widening test rebuilt: 217 passed, 1 skipped; 205 columns / 72 tables verified 128; 5 columns still 64 pinned; count guard unions `0017`+`0026`.

Frozen: `bazar_deal_events`; ACVP 1737/1737; `FLOORS` at `tests/test_acvp_nist.py:75`.

---

## 4. WIRING, STYLING, ENVIRONMENT

**Frontend.** Svelte 5, Vite 6, TS 5.7, `gsap@3.15.0`, `three@0.186.0` (+`@types/three`). **No Tailwind** — per-component CSS, custom props as animation inputs (`--i`, `--lvl`, `--pct`, `--seat-delay`). `tsconfig`: strict, noEmit, isolatedModules, verbatimModuleSyntax.

**Enforced.** `motion-registry-check.mjs`, `evidence-ratchet-check.mjs` (`ratchet:evidence:regen` only), `plain-language-scan.mjs`. `build` = `check && vite build`; `check` runs svelte-check, `tsc --noEmit`, both ratchets, eight `node --test` suites. HEAD `8461ac0` reduced-motion coverage; after `cda7ffc`, `c6e4d36`.

**Z-index ladder in use:** 0/1/2/4/5/6/7/8 (chamber layers), 10 (card), 80 (`DeckDock`), 99/100/101 (`QuickActionOrb`), 9998/9999 (`HarmosAgent` overlay), 10002 (`WithdrawalCosign`). **Breakpoints:** 480, 560, 720, 767, 768, 1100. Every animated component carries a `prefers-reduced-motion: reduce` block.

**API surface.** `src/lib/api-contract.ts` is the endpoint registry (`{plane, method, path, auth}`), all `/v1/...`. `src/lib/api.ts` (`API_BASE`, `DISPUTE_API_PREFIX` default `/v2`, ws derivation), `src/lib/ask.api.ts`, `src/lib/live.svelte.ts`, `src/lib/rfc6962.ts`. Env: `VITE_API_URL`, `VITE_DISPUTE_API_PREFIX`.

**Ports.** 3001 dev+preview; preview `--host 0.0.0.0 --strictPort` over HTTPS from `~/.config/harmos/tls/harmos-frontend.{key,crt}`; proxy `/v1`, `/healthz`, `/api` → `http://127.0.0.1:8002`, ws on `/v1`.

**Backend middleware.** CORS from `settings.CORS_ORIGINS`; slowapi + `AdaptiveRateLimiter`, `PROCESS_LOCAL` store; per-tenant `rate_limit_per_minute`; codes `otp_rate_limited`, `rate_limited`, `ask_rate_limited`, `polish_rate_limited`, `rate_limit_proof`, `rate_limit_artifact`, `rate_limit_conservation`.

**`.env` keys.** `ADMIN_PASSWORD_HASH`, `ANTHROPIC_API_KEY`, `FEE_ENGINE_ENABLED`, `HARMOS_VERIFY_CACHE_MAX_ENTRIES`, `HARMOS_VERIFY_CACHE_TTL_SECONDS`, `HARMOS_VERIFY_MAX_STATEMENT_BYTES`, `HARMOS_VERIFY_RATE_LIMIT_CONSERVATION`, `OPENAI_API_KEY`, `REDIS_URL`, `SEARCH_API_KEY`, `SEARCH_PROVIDER`, `SECRET_KEY`, `USE_SQLITE`. No `HARMOS_SEAL_GUARD`.

**Identity surface.** PKs `tenant_id` / `session_id` / `key_hash`; columns incl. `role`, `plan`, `clearance`, `password_hash`, `mfa_secret`, `jti`, `client_ip`, `is_revoked`. Methods `hydrate, get_tenant, save_tenant, delete_tenant, record_login_attempt, save_session, revoke_sessions_for, touch_session, save_api_key, delete_api_key, validate_api_key, persist_audit_event, ensure_admin, cleanup_expired, stats, tenant_count_by_plan`; converters with `row=None`. Dataclasses in `api/v1/auth.py`, lazy `_auth_dataclasses()`. Degraded mode logs `CRITICAL`, returns `False`, never raises.

**Custody policy API.** `get_policy`, `set_policy(db, wallet, *, daily_cap, per_tx_cap, require_cosign, changed_by="operator")`; refusal text `"withdrawal policy not configured — refuse to proceed without caps"`; reference `tests/test_withdrawal_reservation.py:50`.

---

## 5. ROADMAP

**Immediate.** (1) Rewrite the merkle self-test (body in §7). (2) Run the cosign suite. (3) **Fix `gate2.sh`** — it asserts `SEALED_REGISTRY == 0`, stale since S4. (4) Restore `require_clean`/`require_branch`/`run_tests` in `_common.sh` and the clean-tree + ACVP steps in `preflight.sh`. (5) Populate `sealed_tables.txt` with the three identity tables. (6) Write the four missing scripts. (7) Tighten gate3 — an import error currently reads as a guard-off success.

**S4 rest.** Wire `record_login_attempt`, `touch_session`, `persist_audit_event`, `cleanup_expired`. Seal `identity_audit_events`, `identity_login_attempts`. `auth_assertions` + reversible migration, heads bumped. `PLANE_CUTOVER` (`(plane, cutover_timestamp, legacy_max_ids_by_table)`) on the system stream. Adopt `citadel_service`. Bypass coverage for both.

**S5.** custodian (holds, wallets, settlements, withdrawals, payouts, policies, history), `fee_engine`, `LEGACY_SNAPSHOT` seq 0, suite proving the fee is inside the payload.

**S6.** conclave, synod, proof, stamp, `bazar_court`, `bazar_flags` (flags stage-only inside the court transaction, never raising through it).

**S7.** `append_batch`, `batch_stream_id` per (plane, object_type) per day, 50 rows / 250 ms, batch root in payload, batch verify path.

**S8.** agora per-event, conduit, sentinel, `ask_*` batch.

**S9.** Remaining services; `harmos.cli.verify`; 30% TTL rotation alerts; `lint_rawsql.sh` in CI; maintain `sealed_tables.txt`.

**Cross-cutting.** registry↔`sealed_tables.txt` parity; `all_tables == SEALED | EXCLUDED` test; `check_seal_ast.py` for new planes; per-plane verifier incl. live-state/causal; retention; `merkle_leaf` to lib; review bulk-DML exemption; Postgres enforcement; `preflight` for new planes; `verify_dump.sh` in L2.

**Gates.** gate1/2/3 after S9, then commit S2–S9.

**Coverage debt.** `bazar_notify`, `verdict_service`, `bazar_integrations`; re-read agora branches unread after `ac9ec67`. Order: `bazar_court`, then `bazar_auth` (9 callers). Sizes: 834/4, 1062/3, 815/2, 1056/2, 1019/2, 1176/1.

**Audit backlog.** G2–G43, G44–G49, G1 (frontend AI), appendix X/Y/Z, 71 roadmap OPEN, secrets rotation, golden-image tautology.

**Cleanup.** LOC count, caches, unneeded/bloated files, clean root.

**Blocked on Founder.** KUN-PQ, root ceremony, anchor pre-flight, flattened `/v2`, SLH enablement, credential rotation, history rewrite, push.

**Process gates.** Boundary run; frontend staging decision.

**Awaiting verdict.** Realm-score discount unabsorbable; `passport` hardcodes `harmos.ai/r/bazar`; herald case-sensitivity; `_matches` fails open; `bond_buyer_staked = not fees_on`; `verify_otp` no flush on expiry; `list_flags` status; `flag.to_dict()` drops `dedupe_key`; sentinel pin bypasses realm check.

**ACVP.** 315 upstream-blocked (liboqs #2254); 336 SLH `internal` unverified; 54 extmu needs a build + full re-run.

---

## 6. FREEZE FRAME

Mid-S4. All 13 failures are pre-existing committed debt: 12 cosign cases at `custodian_service.py:983` (missing policy), d122 on `merkle.py:3371`. Three split attempts failed and were reverted; **do not retry line-slicing** — the body is in §7, rewrite wholesale.

**Why these files are dirty — do not revert.** `tests/test_bazar_synod.py` (fixture restores a dirty snapshot instead of zeroing it), `tests/conftest.py` (`HARMOS_GOLDEN_IMAGE_HASH` via `setdefault`, because the sentinel watchdog builds at import), `tests/test_epoch_anchor.py` (head moved to `c8261ccbc439`), `tests/test_sentinel_live.py` (same pin), `tests/test_seal_canonical.py`, `tests/test_b4_split_retired.py`. Each is a real fix, not residue.
**Uncommitted.** `lib/seal/__init__.py`, `lib/seal/envelope.py`, `models/identity.py`, `services/identity_service.py`, `tests/conftest.py`, `tests/test_b4_split_retired.py`, `tests/test_bazar_synod.py`, `tests/test_epoch_anchor.py`, `tests/test_seal_canonical.py`, `tests/test_sentinel_live.py`, `tests/test_stage8_widening.py`, `tests/test_stage7_cosign.py`; untracked `dev/seal/gate2.sh`, `dev/seal/gate3.sh`, `lib/seal/guard.py`, `lib/seal/mixin.py`, `lib/seal/verifier.py`, `lib/seal/writer.py`, `tests/test_seal_guard.py`; 28 dirty frontend files.

**FIRST ACTION — run, then stop:**

```bash
cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend"
bash <<'SH'
git status --porcelain
.venv/bin/python -c "import harmos.lib.merkle; print('merkle ok')"
HARMOS_SEAL_GUARD=1 .venv/bin/python -m pytest tests/test_stage7_cosign.py -q 2>&1 | tail -8
SH
```

---

## 7. THE FUNCTION TO REWRITE (verbatim, `merkle.py:3370–3471`)

Split into: positive roundtrip section → `_envelope_mismatch_rejections(wire)` (algorithm + fingerprint) → `_envelope_missing_field_rejections(wire)` (missing/mismatched fields, returns the final string). Main returns that call. All three ≤80 lines. Behaviour must be byte-identical.

```python
@_self_test
def check_signature_envelope_roundtrip() -> str:
    signer = _probe_signer()
    digest = hashlib.sha512(b"envelope-roundtrip").digest()
    envelope = signer.signature_envelope(digest)
    _expect(envelope.fingerprint.value == signer.fingerprint, "envelope fingerprint drifted")
    wire = envelope.to_dict()
    _expect(wire["algorithm"] == ALGORITHM_NAME, "envelope algorithm drifted")
    _expect(wire["key_class"] == envelope.key_class, "envelope key_class drifted")
    _expect(wire["envelope_version"] == ENVELOPE_VERSION, "envelope envelope_version drifted")
    restored = SignatureEnvelope.from_dict(wire)
    _expect(restored == envelope, "wire roundtrip changed the envelope")
    _expect(PQCSigner.verify_signature_static(digest, restored.signature, restored.public_key),
            "restored envelope signature rejected")
    wrong_algo = dict(wire); wrong_algo["algorithm"] = "ML-DSA-44"
    try: SignatureEnvelope.from_dict(wrong_algo)
    except EnvelopeMismatchError: pass
    else: raise AssertionError("foreign algorithm accepted")
    wrong_fp = dict(wire); wrong_fp["fingerprint"] = "0" * 16
    try: SignatureEnvelope.from_dict(wrong_fp)
    except EnvelopeMismatchError: pass
    else: raise AssertionError("mismatched fingerprint accepted")
    no_digest = dict(wire); no_digest.pop("digest_algorithm")
    try: SignatureEnvelope.from_dict(no_digest)
    except EnvelopeMismatchError: pass
    else: raise AssertionError("envelope without digest_algorithm accepted")
    no_key_class = dict(wire); no_key_class.pop("key_class")
    try: SignatureEnvelope.from_dict(no_key_class)
    except EnvelopeMismatchError: pass
    else: raise AssertionError("envelope without key_class accepted")
    bad_key_class = dict(wire); bad_key_class["key_class"] = "INVALID"
    try: SignatureEnvelope.from_dict(bad_key_class)
    except EnvelopeMismatchError: pass
    else: raise AssertionError("envelope with invalid key_class accepted")
    no_version = dict(wire); no_version.pop("envelope_version")
    try: SignatureEnvelope.from_dict(no_version)
    except EnvelopeMismatchError: pass
    else: raise AssertionError("envelope without envelope_version accepted")
    bad_version = dict(wire); bad_version["envelope_version"] = "HARMOS-ENVELOPE-V1"
    try: SignatureEnvelope.from_dict(bad_version)
    except EnvelopeMismatchError: pass
    else: raise AssertionError("envelope with unknown envelope_version accepted")
    verify_envelope_key_class(envelope, delegation_key_class=envelope.key_class,
                              revocation_key_class=envelope.key_class)
    other_class = PROD if envelope.key_class == DEV else DEV
    try: verify_envelope_key_class(envelope, delegation_key_class=other_class,
                                   revocation_key_class=envelope.key_class)
    except EnvelopeMismatchError: pass
    else: raise AssertionError("delegation key_class mismatch accepted")
    try: verify_envelope_key_class(envelope, delegation_key_class=envelope.key_class,
                                   revocation_key_class=other_class)
    except EnvelopeMismatchError: pass
    else: raise AssertionError("revocation key_class mismatch accepted")
    return "wire envelope roundtrip verified; mislabelling and key-class mismatch refused"
```

---

## 7a. HUMAN-ONLY DECISIONS (automation cannot make these)

Per plane, before adoption: whether three attribute mutations in one function are one domain event (`HOLD_SETTLED`) or two transitions; wiring the real `actor_assertion_digest` from the request/auth layer instead of defaulting to `service_principal`; choosing which upstream leaf must be causally bound to a downstream settlement; classifying a borderline table as authoritative state or derived data.

## 7b. ACVP REFUSAL TOKENS — the floor stays honest only while these are the only allowances

`preHash preHash not executed`, `signatureInterface internal not executed`, `testType VAL not executed`, `SLH-DSA keyGen not executed`, `function decapsulationKeyCheck not executed`, `function encapsulationKeyCheck not executed`. `CORRUPT` and `ZERO_OK` must stay empty. `FLOORS` at `tests/test_acvp_nist.py:75` — never lower one.

## 7c. THE `rlm_bazar_genesis` TRAP

The `bazar_realm` fixture must write `rlm_bazar_genesis` for the genesis slug; the sentinel gate hardcodes it. A `rlm_genesis` write cost 11 failures once. Never "tidy" that slug.

---
## 8. FAILED APPROACHES — DO NOT REPEAT

`grep -c 'def test_'` sizing. `git commit --no-pager`. `ls alembic/versions/*.py`. Assuming `before_bulk_update` on 2.1.6. Assuming `BazarEventSealError` in `envelope.py`. Anchoring on `class X(ValueError)`. Empty `$FILES` (pytest runs everything). Speculative patching instead of one traceback (cost 11 realm failures when `_rid` never applied). Weakening expectations instead of observing runtime (`test_rounds_to_six`, `3.086419`). Regex-decorating tests already decorated. Treating a guard-off pass as proof. Deleting `Cockpit.svelte.backup` unchecked. Frontend agent staging `harmos-backend/**`. AST line-slicing long decorated functions.
## 8a. SCRIPT CONTRACTS

`newplane.sh <plane>` — five checks: mixin + `seal_state_snapshot()` on each model; `SealWriter.append` at every mutation; mappings registered; `PLANE_CUTOVER` + `LEGACY_SNAPSHOT` backfill; `verify_stream(live_entity=…)` over a full dump.

`lint_rawsql.sh` — for every line of `sealed_tables.txt`, greps `text("…UPDATE|DELETE…<table>"` across `src/harmos/services/`; exits 0 silently when the map is missing, so an empty map makes it a no-op.

`verify_dump.sh <sqlite-file>` — `HARMOS_DB_URL=sqlite+aiosqlite:///$DB python -m harmos.cli.verify --all`.

`commit.sh "<subject>"` — stages `src/ tests/ dev/` and commits with a prefix.

## 8b. WEEKLY METRICS AND HALT THRESHOLDS

Target 5–8 services sealed per week; `<2` for two consecutive weeks halts. L0 `<10s`, L1 `<2 min`, halt above `5 min`. Bypass escape rate 0 — any escape halts and patches `check_seal_ast.py` and the bypass suite. Rebase rate `>25%` halts. Sealed-path SQLite write-lock p99 `>100 ms` moves that plane to batch. Assertion delta strictly additive — any weakened, skipped or deleted seal assertion is an automatic reject.

## 8c. FRONTEND BUILD FACTS

`package.json` pins `allowScripts: { "esbuild@0.25.12": true }`. Scripts: `dev`, `build`, `preview`, `check`, `ratchet:evidence`, `ratchet:evidence:regen`, `scan:copy`, `scan:copy:test`. Eight `node --test` suites run inside `check`. `netlify.toml` exists for deploy.

## 8d. BOOKKEEPING

At the coverage peak there were 110 actionable items with 6 in the active thread; the standing rule is to say "go" before starting a plane.

## 9. PINNED NUMBERS

`fee_estimate(10.0) = 0.025`; order total excludes fee; hold covers the CUSTODIAN fee. ACVP 1737/1737; only the six allowances in §7b; `CORRUPT`/`ZERO_OK` empty. Widening 205/72/5, pinned 205. `FUNCTION_CEILING = 80`. Stop-the-line: bypass escape 0; L1 >5 min; sealed-path write-lock p99 >100 ms; any weakened assertion.

## 10. CROSS-VERIFICATION

| Check | Verdict |
|---|---|
| Every created/modified path accounted for | YES |
| Every backend-to-frontend link documented | YES — contract registry, env vars, proxy, ports |
| Styling conventions, z-index ladder, breakpoints, reduced-motion | YES |
| Every `.env` key, port, config tweak | YES |
| Founder + Lead Architect loop | YES |
| Zero placeholders | YES — twelve omissions folded in (1–12), function included verbatim.