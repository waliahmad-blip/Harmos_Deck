#!/usr/bin/env bash
# Harmos — external uptime check. Run from cron every 5 minutes.
# Alerts via a webhook (set HARMOS_ALERT_WEBHOOK) or exits non-zero.
set -euo pipefail
URL="${HARMOS_HEALTH_URL:-https://api.harmos.ai/healthz}"
WEBHOOK="${HARMOS_ALERT_WEBHOOK:-}"
CODE=$(curl -sS -o /dev/null -w '%{http_code}' --max-time 10 "$URL" || echo "000")
if [ "$CODE" != "200" ]; then
  MSG="Harmos gateway DOWN: $URL returned $CODE at $(date -u +%FT%TZ)"
  echo "$MSG" >&2
  if [ -n "$WEBHOOK" ]; then
    curl -sS -X POST -H 'Content-Type: application/json' \
      -d "{\"text\":\"$MSG\"}" "$WEBHOOK" >/dev/null || true
  fi
  exit 1
fi
echo "OK: $URL returned 200"
