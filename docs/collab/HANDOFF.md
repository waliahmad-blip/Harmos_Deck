# MASTER HANDOFF — HARMOS QUANTUM SEAL PROGRAMME
# READ THIS ENTIRE FILE BEFORE TOUCHING ANYTHING

You are resuming as Lead Architect/Engineer with the Founder on **Harmos**, on the Founder's local machine. Nothing here is optional. Archived predecessor: `docs/collab/HANDOFF_v1_2026-11-16.md` (mid-S4, superseded in full). Two older handoffs also exist and must be read: `/home/harmos/noorix/docs/HARMOS_SOVEREIGN_HANDOFF.txt`, `/home/harmos/Downloads/HARMOS-PROJECT-HANDOFF.md`.

Written 2026-11-25 from measured state at HEAD `4c226fb`.

---

## 0. LIVE STATUS (measured 2026-11-25)

| Fact | Value |
|---|---|
| HEAD | `4c226fb` — frontend commit (breach verdicts read the real contract; `sla_id` required; unbacked delivery refuses) |
| Backend working set | **one dirty file**: `harmos-backend/dev/seal/cutover.py` (carrier-scan hardening + `cutover_at` str coercion, uncommitted) |
| Untracked | `harmos-frontend-v2/src/routes/Cockpit.svelte.backup`, `harmos-pitch/` |
| SQLite dump gate | `newplane identity` **5/5 PASS**, `identity adopted`, 3 streams VERIFIED, 0 tampered |
| Suites | `identity_funnel` 3 · `identity_sso` 12 · `seal_identity_bypass` 5 · `machina_sla_verify` 3 — all green, `suites_fail=0` |
| Neon alembic head | `b41d7c2e5a93` (matches repo head) |
| Neon `plane_cutovers` | `identity`, `1795623629.212812`, event `AB335A355A8E40ADA45A1CF4E4C24D12` — sealed and linked |
| Neon `seal_streams` | `identity_login_attempt` / `'2'` / `NATIVE` / length 1 |
| Neon `bazar_signers` | `3466a3e8852cf6a2`, ACTIVE, `*`, DEV |
| Neon rows | `identity_users` 1, `identity_principals` 0, `identity_login_attempts` ids 1–5 (integer PK) |
| **Neon verify** | **`pg-verify=1`, `[no live row]` — OPEN, under test** |
| Revocation bundle | 3 planes, seq 1, ~29.9 days to expiry, loader-verified |
| Guard | `on`; `.env` still says `USE_SQLITE=true` while the process says `false` |

---

## 1. PRODUCT, ARCHITECTURE, STACK

**Product.** Harmos is a sealed, dispute-adjudicating commerce and governance platform. Planes (bazar, agora, custodian, synod, court, verdict, identity, citadel, ask, herald, conduit, sentinel, stamp, proof, conclave) each own a service, a model module and a suite. Every state transition is sealed with post-quantum signatures. Honest boundary: integrity and authorship survive Shor; confidentiality, key custody, truth and the genesis root do not.

**Paths.** Git root `/data/Omen/AI_Projects/Harmos AI` (shared with frontend, never rewrite history). Backend `…/harmos-backend` — all work there, every command `cd`s in. Frontend `…/harmos-frontend-v2`. Untracked: `harmos-pitch/`, `Cockpit.svelte.backup`.

**Backend layout.** `src/harmos/{api/v1,services,models,schemas,lib,lib/seal}`. Migrations `migrations/versions/` (an empty `alembic/` dir exists — cleanup item 73). Gates `dev/seal/`. Tests flat in `tests/`.

**Stack.** Python 3.12 in `.venv` — only `.venv/bin/python`. FastAPI, SQLAlchemy 2.1.6, SQLite `harmos.db`, Postgres/Neon in production, Alembic, pytest, pytest-asyncio with **no `asyncio_mode=auto`**, liboqs/`PQCSigner` (ML-DSA-87, SLH-DSA), passlib/argon2, slowapi + `AdaptiveRateLimiter`.

**Seal core.** `lib/seal/{__init__,canonical,envelope,exceptions,guard,mixin,models,verifier,writer}.py`. Exports `ActorContext, CausalRef, SealEventModel, SealStreamModel, SealVerifier, SealWriter, SignerUnavailableError, UnsealedMutationError, GENESIS_PREV`. Tables `seal_streams`, `seal_events`, `plane_cutovers` — migration `0027`, revision `c8261ccbc439`. Own family `HARMOS-SEAL-EVENT-V1` + `SEAL_EVENT_DOMAIN`; `bazar_deal_events` byte-identical, frozen.

**Doctrine — fail closed.** `WRITE_REQUEST → validate (invalid → 400) → sign (revoked/HSM → 503) → atomic commit (row + event + head)`.

**Verdicts.** `VERIFIED`; `LEGACY_UNSEALED` (no stream AND `id <= legacy_max_id` AND `updated_at < cutover`); `TAMPERED` (missing post-cutover stream, broken link, bad signature, `live_row_hash != head.new_state_hash`).

**Exclusion rule.** Seal iff authoritative domain/financial/access state, input or output of a binding decision/dispute/settlement, or actor identity/provenance. Excluded: derived data, ephemeral UX state, telemetry.

**ActorContext.** `(actor_type, actor_id, actor_assertion_digest)`, frozen slots; vocabulary `platform|tenant|agent|court|system`; digest exactly 128 hex chars.

**Body contract** (23 exact): `envelope_version, algorithm_id, digest_algorithm, key_class, key_id, plane, object_type, realm_id, deal_id, event_sequence, chain_length, event_type, actor_type, actor_id, actor_assertion_digest, occurred_at, recorded_at, payload_digest, prev_leaf_hash, state_schema_version, old_state_hash, new_state_hash`. 0-based; `chain_length = seq + 1`. Genesis `""`; `LEGACY_SNAPSHOT` `0x00…00` at seq 0. `STATE_SCHEMA_VERSION=1`, `MINOR_SCALE=1_000_000`, text capped 512, `normalize_money` exact-or-refuse.

**Guard.** `TARGETS_KEY`/`UNSEALED_KEY` in `session.info`; `do_orm_execute` for Update/Delete; WHERE-less DML exempted; creation validated at commit; `HARMOS_SEAL_GUARD` default `on`.

**Ladder.** L0 <10s; L1 1–2 min; L2 full + ACVP + `verify_full_dump.py`. Changes under `lib/seal`, `lib/merkle`, `lib/key_class` escalate to ACVP.

**Lanes.** A identity/citadel/custodian/fee_engine; B conclave/synod/proof/stamp; C agora/conduit/sentinel/ask_*. No lane edits `lib/seal` or another lane.

---

## 2. PROTOCOL AND QUALITY BAR (LOCKED)

Founder executes; wait for output; never assume success. Classify reds code-side or test-side on evidence; never weaken an assertion. Batches as `bash <<'SH' … SH`; never push; `git commit -q -m`. Size with `--collect-only`. `=== FRONTEND ===` block for consumed contract changes. Every packet **tees to `/tmp/*.log` and prints the path** — terminal-close destroyed three runs on 2026-11-25. Every packet opens with target, plane, expected exit codes. Every gate ships with a control that must fail. Effective target resolved before any gate (`dev/seal/target.sh`). Zero prototypes/TODOs/mocks/hardcoded data.

**Live-DB confirmation.** Alembic needs `HARMOS_ALLOW_LIVE_DB=1` **and** `HARMOS_LIVE_DB_CONFIRM=<dbname>`; the guard derives the name from the URL. The variable alembic honours is **`HARMOS_DB_URL`** — `DATABASE_URL` is ignored and a bare run falls back to SQLite.

**Driver matrix.** asyncpg wants `ssl=`; psycopg wants `sslmode=`; alembic needs a sync driver (`+psycopg`). The process `DATABASE_URL` is asyncpg.

---

## 3. DONE — DO NOT REDO

Commits: `162d5c3` baseline; `6ad4281` bazar_realm 80/80; `decd6be` bazar_synod 187; `e8cbaab` agora 152; `ac9ec67` agora production grade; `918ff5f` S1; `201667d` G1; `abe6535` Stage 9 G-items; `dad92c6` test deepening; `cf1078d`, `7d58af2`, `54ef9b7`, `daa2e65`, `8379eab`, `17dd9fa`; `b7a4b95` identity plane adopted; `4c226fb` frontend contract fix.

S1–S3 complete. S4 complete for the identity plane: nine models sealed and registered, all mutation sites sealed, plane cut over on both engines.

Session 2026-11-25 additionally: `newplane` check 1 accepts the inherited snapshot hook; check 2 rebuilt on `__seal_plane__` with per-function mutation↔append pairing, AST append detection and fetched-vs-constructed distinction, three controls; cutover moved to `load_bundle_file`/`STORE.install` and records `seal_event_id` (the `event_id`, not `global_seq`); check 4 requires the linked event to resolve; `validate_api_key` seals `last_used_at` as `API_KEY_TOUCHED`; `verify_full_dump` forwards `--plane`/`--strict`; tamper controls A (head flip) and B (signature corruption) both exit 1 with named reasons; revocation bundle re-issued at the canonical path for 30 days across 3 planes; Neon migrated to head and the delegation provisioned; identity cut over on Neon.

---

## 4. WIRING, STYLING, ENVIRONMENT

**Frontend.** Svelte 5, Vite 6, TS 5.7, `gsap@3.15.0`, `three@0.186.0`. **No Tailwind** — per-component CSS, custom props as animation inputs. `tsconfig` strict, noEmit, isolatedModules, verbatimModuleSyntax. Enforced: `motion-registry-check.mjs`, `evidence-ratchet-check.mjs`, `plain-language-scan.mjs`; `build` = `check && vite build`; eight `node --test` suites inside `check`.

**API surface.** `src/lib/api-contract.ts` registry (`{plane, method, path, auth}`), all `/v1/...`. `API_BASE`, `DISPUTE_API_PREFIX` default `/v2`. Env `VITE_API_URL`, `VITE_DISPUTE_API_PREFIX`.

**Ports.** 3001 dev+preview; preview HTTPS via `~/.config/harmos/tls/harmos-frontend.{key,crt}`; proxy `/v1`, `/healthz`, `/api` → `127.0.0.1:8002`, ws on `/v1`. Backend serves on `:8002` — `target.sh` reads its environ for the effective DB.

**Identity surface.** PKs `tenant_id`/`session_id`/`key_hash`; SSO tables `identity_principals` (PRN), `identity_credentials` (CRD), `identity_capabilities` (CAP), `identity_auth_assertions` (AAS) with `evidence_class` (`PROTOCOL_MANDATED`, `SOVEREIGN_PQ`) and purposes `ADMIT|RECOVER|INVITE`. `sla_id` is a required query parameter on the Machina verify route — 422 absent, 404 unknown.

**`.env` keys.** `ADMIN_PASSWORD_HASH`, `ANTHROPIC_API_KEY`, `FEE_ENGINE_ENABLED`, the five `HARMOS_VERIFY_*`, `OPENAI_API_KEY`, `REDIS_URL`, `SEARCH_API_KEY`, `SEARCH_PROVIDER`, `SECRET_KEY`, `USE_SQLITE` (**currently `true`, wrong**). Secrets not in `.env`: `HARMOS_PQC_PRIVATE_KEY`, `HARMOS_BAZAR_SIGNER_SEED`, `HARMOS_REVOCATION_*` live in `~/.config/harmos/pqc.env` and are sourced at boot.

---

## 5. OPEN WORK

**Top of queue — item 49, Postgres enforcement, one step out.** `[no live row]` on `identity_login_attempt/2`. The verifier's `_live_row` already coerces via `pk.type.python_type`, so coercion is not the defect. Direct-call probe queued at `/tmp/harmos_live_row_test.log` (resolves the model via `_models_by_target`, prints pk/python_type, calls `_live_row` against Neon, compares ORM select count). Branches: model absent from the registry → key mismatch; `_live_row` returns None while ORM select finds rows → lookup/session defect; both fine → stale stream. Then commit the 49-closing set, which includes the uncommitted `cutover.py` carrier scan and `cutover_at` coercion.

**Also open, ordered.** (a) `.env` → `USE_SQLITE=false` (item 99). (b) `harmos.dburl` helper with `as_sync()`/`as_async()` plus an `env.py` note (items 110, 111). (c) Empty `tenant_id` on Neon `identity_api_keys` — a data defect that made cutover skip that table (item 112). (d) Neon pooler credential rotation, folded into item 64 (item 113). (e) Frontend note: Neon carries a sealed identity stream; status stays `[no live row]` until 49 closes.

**S5.** custodian (holds, wallets, settlements, withdrawals, payouts, policies, history), `fee_engine`, `LEGACY_SNAPSHOT` seq 0, suite proving the fee is inside the payload.
**S6.** conclave, synod, proof, stamp, `bazar_court`, `bazar_flags` (stage-only inside the court transaction).
**S7.** `append_batch`, `batch_stream_id` per (plane, object_type) per day, 50 rows/250 ms, batch root in payload, batch verify path.
**S8.** agora per-event, conduit, sentinel, `ask_*` batch.
**S9.** Remaining services, 30% TTL rotation alerts, `lint_rawsql.sh` in CI, `sealed_tables.txt` upkeep.

**Cross-cutting.** 43 `all_tables == SEALED | EXCLUDED`; 44 `check_seal_ast.py` per plane (partial — check 2 now does per-plane AST work, folding still owed); 45 per-plane verifier with live-state and causal checks; 46 retention scheduling; 48 WHERE-less DML review; 50 `preflight` for new planes; 53 consolidated commit (partial).

**Coverage debt.** `bazar_notify` 834/4, `verdict_service` 1062/3, `bazar_integrations` 815/2, agora branches unread since `ac9ec67`, then `bazar_court` 1056/2 and `bazar_auth` 1019/2 (9 callers).

**Audit.** G2–G43, G44–G49, G1 frontend, appendices X/Y/Z, 71 roadmap OPEN, secrets rotation, golden-image tautology.

**Cleanup.** LOC count, caches, bloated files, clean root, `harmos-frontend-v2/backend/` decision, `Cockpit.svelte.backup`, `harmos-pitch/`, empty `alembic/`.

**Founder-only.** KUN-PQ, root ceremony, anchor pre-flight, flattened `/v2`, SLH enablement, credential rotation, history rewrite, push, per-plane §7a judgements.

**Process gates.** Boundary run; frontend staging decision.

**Awaiting verdict.** Realm-score discount; `passport` hardcoded `harmos.ai/r/bazar`; herald case-sensitivity; `_matches` fails open; `bond_buyer_staked = not fees_on`; `verify_otp` no flush on expiry; `list_flags` status; `flag.to_dict()` drops `dedupe_key`; sentinel pin bypasses realm check. ACVP 315 upstream-blocked, 336 SLH `internal`, 54 extmu.

---

## 6. FREEZE FRAME

Backend tree holds **one** deliberate uncommitted file: `dev/seal/cutover.py` (carrier scan rejecting empty object-id/realm with a rejection report; `cutover_at` `str()` coercion against a `VARCHAR(40)` column). Both are fixes; do not revert. Everything else backend-side is committed at `b7a4b95`/`4c226fb`.

Six test files remain modified-by-design from earlier sessions: `test_bazar_synod.py`, `conftest.py`, `test_epoch_anchor.py`, `test_sentinel_live.py`, `test_seal_canonical.py`, `test_b4_split_retired.py`.

`/tmp/l2-final.db` is the certified SQLite proof for the identity plane — do not delete. Its seed sidecar is `/tmp/l2-final.db.seed`; the Neon signer is `3466a3e8852cf6a2`. Latest Neon backup: `/tmp/neon_backup_20261125_205914.json` (89 tables, 57 rows).

---

## 7. THE FUNCTION ALREADY REWRITTEN

`check_signature_envelope_roundtrip` was split into three functions under the 80-line ceiling with byte-identical behaviour; 49/49 registry, ACVP 412, full suite 4551/0. Body retained in `HANDOFF_v1_2026-11-16.md` §7 for reference only — **do not re-split, do not line-slice.**

---

## 7a. HUMAN-ONLY DECISIONS

Per plane: whether three attribute mutations in one function are one domain event or two transitions; wiring the real `actor_assertion_digest` from the request layer instead of `service_principal`; which upstream leaf must be causally bound to a downstream settlement; borderline table as authoritative or derived.

## 7b. ACVP REFUSAL TOKENS

`preHash preHash not executed`, `signatureInterface internal not executed`, `testType VAL not executed`, `SLH-DSA keyGen not executed`, `function decapsulationKeyCheck not executed`, `function encapsulationKeyCheck not executed`. `CORRUPT`/`ZERO_OK` stay empty. `FLOORS` at `tests/test_acvp_nist.py:75` — never lower one.

## 7c. THE `rlm_bazar_genesis` TRAP

The `bazar_realm` fixture must write `rlm_bazar_genesis` for the genesis slug; the sentinel gate hardcodes it. Never tidy that slug. Neon's realm is `rlm_bazar_genesis`, slug `bazar`, status `active`.

---

## 8. FAILED APPROACHES — DO NOT REPEAT

`grep -c 'def test_'` sizing. `git commit --no-pager`. `ls alembic/versions/*.py`. Assuming `before_bulk_update` on 2.1.6. Empty `$FILES`. Speculative patching instead of one traceback. Weakening expectations instead of observing runtime. Treating a guard-off pass as proof. Deleting `Cockpit.svelte.backup` unchecked. Frontend agent staging `harmos-backend/**`. AST line-slicing decorated functions. **Assuming a table's column names** (`bazar_realms.is_active` cost a run — introspect `information_schema`). **`env -u DATABASE_URL` for alembic** — use `HARMOS_DB_URL`. **Guessing a model's module** — resolve via `sealed_classes()` or `Base.registry.mappers`. **Pasting a 280-line heredoc** — it echoed and silently failed to write; use two chunks into `/tmp` and `mv`.

## 8a. SCRIPT CONTRACTS

`newplane.sh <plane> <dump>` — five checks: mixin + snapshot (explicit or inherited); per-function mutation↔append pairing on the plane's models; registry mappings; `PLANE_CUTOVER` with a live `seal_event_id` and genesis modes; full-dump verify scoped to the plane.

`cutover.py <plane> --db <url|path> --seed <hex> --revocation <bundle>` — records legacy bounds, appends `PLANE_CUTOVER`, links the event, flips `sealed_enabled`. Loads the canonical bundle through `load_bundle_file`.

`verify_full_dump.py <sqlite> [--plane P] [--strict]` — SQLite magic check, then `harmos.cli.verify`.

`target.sh [--strict]` — compares `.env` against the `:8002` process environ, exits 1 on mismatch under `--strict`.

## 8b. METRICS AND HALTS

5–8 services sealed per week; `<2` for two consecutive weeks halts. L0 <10s, L1 <2 min, halt above 5 min. Bypass escape 0 — any escape halts. Rebase >25% halts. Sealed-path write-lock p99 >100 ms moves that plane to batch. Assertion delta strictly additive.

## 8c. FRONTEND BUILD FACTS

`package.json` pins `allowScripts: {"esbuild@0.25.12": true}`. Scripts `dev`, `build`, `preview`, `check`, `ratchet:evidence(:regen)`, `scan:copy(:test)`. `netlify.toml` present.

---

## 9. PINNED NUMBERS

`fee_estimate(10.0) = 0.025`; order total excludes fee; hold covers the CUSTODIAN fee. ACVP 1737/1737; only the six §7b allowances. Widening 205/72/5. `FUNCTION_CEILING = 80`. Registry 9. Bypass suite 24 cases. Identity suites 3/12/5/3.

---

## 10. CROSS-VERIFICATION

| Check | Verdict |
|---|---|
| Every created/modified path accounted for | YES — §0, §6 |
| Every backend-to-frontend link documented | YES — contract registry, env, proxy, ports |
| Styling, z-index ladder, breakpoints, reduced-motion | YES (unchanged from v1) |
| Every `.env` key, port, config tweak | YES — including the wrong `USE_SQLITE` |
| Founder + Lead Architect loop | YES |
| Zero placeholders | YES |

---

## 11. FIRST ACTION

```bash
cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend"
bash <<'OUTER' 2>&1 | tee /tmp/harmos_resume.log
bash dev/seal/target.sh || true
git log --oneline -2
git status --porcelain -- .
OUTER
echo "LOG: /tmp/harmos_resume.log"
```

Then run the `_live_row` direct-call packet to classify `[no live row]` and close item 49. Do not start S5 until 49 and 99 are closed.
