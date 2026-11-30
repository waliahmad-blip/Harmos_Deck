# HARMOS — ON-CALL RUNBOOK

**Last updated:** 2026-11-27

## 1. Service map

| Service | Port | Restart |
|---|---|---|
| harmos-gateway.service | :8002 | systemctl --user restart harmos-gateway |
| harmos-model-router.service | :11437 | systemctl --user restart harmos-model-router |
| harmos-presenter.service | loopback | systemctl --user restart harmos-presenter |
| harmos-reranker.service | :8091 | systemctl --user restart harmos-reranker |
| cloudflared-harmos-gateway.service | — | systemctl restart cloudflared-harmos-gateway |
| harmos-seal-service.service | :8092 | systemctl --user restart harmos-seal-service |

Backend PID: `ss -tlnp | grep :8002`

## 2. Common failures

### 2a. 503 SEAL SIGNER UNAVAILABLE
Cause: HARMOS_BAZAR_SIGNER_SEED missing, signer revoked, or revocation expired.
Check: `grep HARMOS_BAZAR_SIGNER_SEED ~/.config/harmos/pqc.env`
Fix: set seed + restart gateway; or `systemctl --user start harmos-rotate-revocation.service`; or re-register via POST /v1/marketplace/register

### 2b. 500 column X does not exist
Cause: Neon migrations behind repo head.
Check: `HARMOS_DB_URL="$DATABASE_URL_SYNC" HARMOS_ALLOW_LIVE_DB=1 HARMOS_LIVE_DB_CONFIRM=neondb .venv/bin/alembic current`
Fix: same with `alembic upgrade head`

### 2c. 401 on public routes
Cause: PUBLIC_ROUTES in default_deny.py missing route.
Fix: add route, restart gateway.

### 2d. Webhook deliveries failing
Cause: receiver down, HMAC mismatch, or dead-lettered after 5 attempts.
Check: `psql "$DATABASE_URL_SYNC" -c "SELECT delivery_id, status, attempts, response_code, last_error FROM herald_deliveries WHERE status='FAILED' LIMIT 10;"`
Fix: retry via POST /v1/herald/deliveries/{id}/retry; receiver verifies X-Harmos-Signature: sha256=<hex>

### 2e. Seal microservice down

**Cause:** `harmos-seal-service.service` crashed or not started.

**Check:**
```bash
systemctl --user status harmos-seal-service
curl -s http://127.0.0.1:8092/health
Fix:

bash
systemctl --user restart harmos-seal-service
Impact: If HARMOS_SEAL_USE_MICROSERVICE=1, signing fails. Falls back to Python PQCSigner if flag off. Default: off.

liboqs version: microservice uses 0.13.0 (/usr/local/lib). Python backend uses 0.16.0 (/opt/liboqs-0.16/lib). Separate processes, no conflict.

2f. Rate limit 429
Cause: per-tenant limit hit (60/min default).
Fix: wait, or raise via tenant config.

## 3. Recovery

- Full restart: `systemctl --user restart harmos-gateway && sleep 2 && curl -s http://127.0.0.1:8002/healthz`
- Revocation rotation: `systemctl --user start harmos-rotate-revocation.service`
- Engine sweeps: `systemctl --user start harmos-sweep-engines.service`
- DB backup: `bash scripts/backup_db.sh`

## 4. Escalation

| Severity | Who | When |
|---|---|---|
| P0 API down | Founder | Immediately |
| P1 one plane broken | Founder | Within 1h |
| P2 one feature broken | On-call | Within 4h |
| P3 cosmetic | On-call | Next business day |

## 5. Verification after fix

1. `curl -s http://127.0.0.1:8002/healthz`
2. `curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8002/v1/trees`
3. `curl -s -X POST http://127.0.0.1:8002/v1/marketplace/verify -H "Content-Type: application/json" -d '{"key_id":"test","payload_b64":"e30=","signature_hex":"'$(python3 -c "print('0'*9254)")'"}'`
4. `curl -s -o /dev/null -w "%{http_code}\n" -X POST http://127.0.0.1:8002/v1/bazar/deals -H "Content-Type: application/json" -d '{}'` (should 401)
5. `SECRET_KEY=test-mutation-key .venv/bin/python -m pytest tests/test_acvp_nist.py -q`

## 6. Logs

`journalctl --user -u harmos-gateway -n 100 --no-pager`
`journalctl --user -u harmos-rotate-revocation -n 50 --no-pager`
`journalctl --user -u harmos-sweep-engines -n 50 --no-pager`

---

## Failure modes added 2026-11-30

### The gateway crash-loops on startup: revocation bundle

**Symptom.** `systemctl --user status harmos-gateway` shows
`activating (auto-restart)`, restart counter climbing. `/healthz` refuses.

**Cause.** `load_from_env()` refuses to start without a valid signed bundle.
The bundle is `{"planes": {plane: wire}}` with three required planes: `ask`,
`bazar`, `receipts`.

**Diagnose.**

    journalctl --user -u harmos-gateway -n 30 --no-pager | grep -i revocation
    python3 -c "import json,pathlib; d=json.loads((pathlib.Path.home()/'.config/harmos/revocation_bundle.json').read_text()); print(sorted(d.get('planes',{})))"

If the output is wire fields (`algorithm`, `signature`, …) instead of plane
names, the bundle is malformed.

**Fix.**

    set -a; . ~/.config/harmos/pqc.env; set +a
    .venv/bin/python scripts/issue_revocation_bundle.py \
        --out ~/.config/harmos/revocation_bundle.json --days 30 --sequence N
    systemctl --user restart harmos-gateway

`N` must exceed the previous bundle's sequence.

**Root cause, if it recurs.** `scripts/rotate_revocation.py` iterated the
top-level document instead of `doc["planes"]`, replacing the whole mapping
with one bogus list. Fixed 2026-11-30; the regression test is
`tests/test_revocation_rotation.py`.

### A fresh database has no genesis realm

**Symptom.** `GET /v1/bazar/realms/bazar` returns 404. Every route that
defaults to `GENESIS_REALM_ID` has nothing to point at.

**Cause.** The lifespan seeds the signer, the admin, and the realm. If any
step fails, the realm is never created.

**Diagnose.**

    journalctl --user -u harmos-gateway -n 40 --no-pager | grep -i "genesis"
    python3 -c "import sqlite3; from harmos.config import settings; c=sqlite3.connect(settings.SQLITE_PATH); print(c.execute('SELECT realm_id,status FROM bazar_realms').fetchall())"

**Fix.** The seed is idempotent. Restart the gateway; the lifespan re-runs it.
If it still fails, the journal names which step: signer, admin, or realm.

### Registration succeeds but the tenant is gone after restart

**Symptom.** A user registers, logs in, then after a gateway restart their
account does not exist.

**Cause.** `save_tenant` created the row, sealed it, but never discarded from
`_unsealed` — so `_before_commit` fired `UnsealedMutationError` and the
exception was swallowed, returning `False`. The tenant was memory-only.

**Diagnose.**

    journalctl --user -u harmos-gateway -n 40 --no-pager | grep -i "IDENTITY"
    python3 -c "import sqlite3; from harmos.config import settings; c=sqlite3.connect(settings.SQLITE_PATH); print(c.execute('SELECT tenant_id FROM identity_users').fetchall())"

**Fixed 2026-11-30.** Three writes (`save_tenant`, `save_session`,
`save_api_key`) now discard from `_unsealed` and wrap merge + seal in
`db.no_autoflush`. The proof is `tests/test_identity_writes.py`.

### A test passes alone and fails in the suite

**Symptom.** `pytest tests/test_x.py` is green; `pytest tests/` is red.

**Cause.** Process-wide state leaked from another file. Three known leaks,
all fixed 2026-11-30:

| Leak | Where | Guard |
|---|---|---|
| `HARMOS_BAZAR_SIGNER_SEED` set, never unset | `test_identity_sso` | save/restore in the fixture |
| `load_revocation()` replaced the STORE | any test that runs a lifespan | `_restore_store` autouse in `tests/conftest.py` |
| `app.dependency_overrides[get_db]` installed, never removed | `test_conclave_live` | `_clear_dependency_overrides` autouse in `tests/conftest.py` |

**Diagnose.** Bisect: run the suspect file plus the failing file.

    pytest tests/test_suspect.py tests/test_failing.py -q

If that reproduces, the suspect is the leak.

### A test declares a table and the seal partition fails

**Symptom.** `test_seal_table_partition` reports `undecided tables:
['something_dummy']`.

**Cause.** A test file defined a `SealedEntityMixin` subclass at module
level. `__init_subclass__` registers it into `Base.metadata` and
`SEALED_REGISTRY` at import time.

**Fix.** Add the table to `_TEST_ARTIFACT_TABLES` in
`tests/test_seal_table_partition.py` with a reason. The control
`test_no_undocumented_test_artifact_tables` fails if a third appears.
