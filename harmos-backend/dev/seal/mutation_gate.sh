#!/usr/bin/env bash
# mutation_gate.sh — zero surviving mutants on lib/seal.
# A surviving mutant is a weak assert. This is the only real measure of
# assert quality — not count, not coverage.
#
# Config lives in pyproject.toml [tool.mutmut]. SECRET_KEY is required
# because harmos.config.Settings() runs at import time.
set -euo pipefail
cd "$(dirname "$0")/../.."

echo "=== mutmut run ==="
SECRET_KEY=test-mutation-key .venv/bin/mutmut run 2>&1 | tail -5

echo
echo "=== results ==="
.venv/bin/mutmut results 2>&1 | tee /tmp/mutmut_results.txt

SURVIVORS=$(grep -c -i "survived" /tmp/mutmut_results.txt 2>/dev/null || true)
SURVIVORS=${SURVIVORS:-0}
SURVIVORS=$(printf '%s' "$SURVIVORS" | head -1 | tr -d '[:space:]')
NOT_CHECKED=$(grep -c -i "not checked" /tmp/mutmut_results.txt 2>/dev/null || true)
NOT_CHECKED=${NOT_CHECKED:-0}
NOT_CHECKED=$(printf '%s' "$NOT_CHECKED" | head -1 | tr -d '[:space:]')

echo
echo "survivors: $SURVIVORS"
echo "not checked: $NOT_CHECKED"

if [ "$NOT_CHECKED" -gt 0 ]; then
  echo "FAIL: $NOT_CHECKED mutants not checked — runner broken"
  exit 2
fi
if [ "$SURVIVORS" -gt 0 ]; then
  grep -i "survived" /tmp/mutmut_results.txt | head -20
  echo "FAIL: $SURVIVORS surviving mutants"
  exit 1
fi
echo "PASS: zero survivors"
