#!/usr/bin/env bash
# Harmos — chaos drill. Kills the gateway, measures recovery.
# Usage: ./chaos_drill.sh
set -euo pipefail
URL="${HARMOS_HEALTH_URL:-http://127.0.0.1:8002/healthz}"
LOG="/tmp/harmos_chaos_$(date +%s).log"

echo "=== chaos drill: $URL ===" | tee "$LOG"

echo "--- 1. baseline ---" | tee -a "$LOG"
curl -sS -o /dev/null -w 'healthz -> %{http_code}\n' --max-time 5 "$URL" | tee -a "$LOG"

echo "--- 2. kill the gateway ---" | tee -a "$LOG"
PID=$(ss -ltnp 2>/dev/null | grep ':8002' | grep -oP 'pid=\K[0-9]+' | head -1 || true)
if [ -z "$PID" ]; then
  echo "  no listener on :8002 — already down" | tee -a "$LOG"
else
  echo "  killing pid $PID" | tee -a "$LOG"
  kill -9 "$PID" 2>/dev/null || true
fi
sleep 2

echo "--- 3. confirm down ---" | tee -a "$LOG"
curl -sS -o /dev/null -w 'healthz -> %{http_code}\n' --max-time 5 "$URL" | tee -a "$LOG" || echo "  down (expected)" | tee -a "$LOG"

echo "--- 4. restart ---" | tee -a "$LOG"
cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend"
REV_PATH="$HOME/.config/harmos/revocation_bundle.json"
REV_PUB=$(grep '^HARMOS_REVOCATION_GENESIS_PUBKEY=' "$HOME/.config/harmos/pqc.env" | cut -d= -f2- | tr -d "'\"" | tr -d '[:space:]')
T0=$(date +%s)
USE_SQLITE=true SQLITE_PATH="$PWD/harmos.db" \
HARMOS_REVOCATION_LIST_PATH="$REV_PATH" \
HARMOS_REVOCATION_GENESIS_PUBKEY="$REV_PUB" \
  nohup .venv/bin/python -m uvicorn harmos.main:app --host 0.0.0.0 --port 8002 > /tmp/harmos_gateway.log 2>&1 &

for i in $(seq 1 30); do
  sleep 1
  CODE=$(curl -sS -o /dev/null -w '%{http_code}' --max-time 2 "$URL" 2>/dev/null || echo "000")
  if [ "$CODE" = "200" ]; then
    T1=$(date +%s)
    echo "  recovered in $((T1 - T0))s" | tee -a "$LOG"
    exit 0
  fi
done
echo "  FAILED to recover in 30s" | tee -a "$LOG"
exit 1
