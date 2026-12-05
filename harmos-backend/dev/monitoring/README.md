# Harmos Monitoring (rung 2)

## What's here

- `alerts.yml` — Prometheus alert rules (gateway down, revocation expiry,
  seal failure rate, DB errors).
- `uptime_check.sh` — external curl-based check. Run from cron every 5
  minutes; alerts via `HARMOS_ALERT_WEBHOOK`.

## Wiring

1. **Prometheus**: add `rule_files: ["/path/to/dev/monitoring/alerts.yml"]`
   to `prometheus.yml`, reload.
2. **Uptime**: add to crontab:
*/5 * * * * HARMOS_ALERT_WEBHOOK=https://hooks.slack.com/... /path/to/uptime_check.sh

3. **Metrics**: the gateway exposes `/metrics` (Prometheus format). Point
Prometheus at `localhost:8002/metrics`.

## What the alerts catch

| Alert | What it means | Action |
|---|---|---|
| HarmosGatewayDown | healthz unreachable 2m | restart the gateway, check the tunnel |
| HarmosRevocationExpiringSoon | bundle < 7 days | re-issue with the rotation script |
| HarmosSealFailureRate | > 10% seals failing | check logs for UnsealedMutationError |
| HarmosDatabaseErrors | > 5% DB errors | check the connection, the migration state |
