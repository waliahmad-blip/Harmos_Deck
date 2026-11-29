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
