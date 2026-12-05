#!/usr/bin/env bash
# Harmos — load test. Finds the throughput ceiling.
# Usage: ./load_test.sh [URL] [CONCURRENCY] [DURATION_S]
set -euo pipefail
URL="${1:-http://127.0.0.1:8002/healthz}"
CONC="${2:-50}"
DUR="${3:-30}"

if ! command -v hey >/dev/null 2>&1; then
  echo "hey not installed. Install: go install github.com/rakyll/hey@latest"
  echo "Or use: apt install apache2-utils && ab -n 10000 -c $CONC $URL"
  exit 1
fi

echo "=== load test: $URL, concurrency $CONC, duration ${DUR}s ==="
hey -z "${DUR}s" -c "$CONC" "$URL" | tee "/tmp/harmos_load_$(date +%s).txt"
