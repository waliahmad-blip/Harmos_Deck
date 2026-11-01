#!/usr/bin/env bash
# HARMOS status.sh (D26) — ONE command = the whole battlefield.
# Usage: bash scripts/status.sh     (run from harmos-backend/)
set -u
BACKEND="$(cd "$(dirname "$0")/.." && pwd)"
PROJECT="$(dirname "$BACKEND")"

echo "==================== HARMOS STATUS $(date '+%Y-%m-%d %H:%M') ===================="
echo "--- git ---"
git -C "$BACKEND" branch --show-current 2>/dev/null
git -C "$BACKEND" log --oneline -3 2>/dev/null
DIRTY=$(git -C "$BACKEND" status --porcelain 2>/dev/null | wc -l)
echo "uncommitted changes: $DIRTY"

echo "--- STATE.yaml (position + next_action) ---"
if [ -f "$PROJECT/STATE.yaml" ]; then
  grep -E "^\s*(stage|item|next_action|overall_core_build_pct):" "$PROJECT/STATE.yaml" | head -6
  echo "--- open threads ---"
  awk '/^open_threads:/,/^[a-z_]+:/' "$PROJECT/STATE.yaml" | grep -E "^\s+T[0-9]+" | head -15
else
  echo "STATE.yaml MISSING — bootstrap it before any work (D22)."
fi

echo "--- suites (last known from STATE) ---"
grep -A3 "suite_sentinel" "$PROJECT/STATE.yaml" 2>/dev/null | head -4 || echo "(none)"

echo "--- execution log tail ---"
tail -5 "$PROJECT/docs/execution-log.md" 2>/dev/null || echo "log missing (P-03!)"

echo "--- hygiene quick-scan (must all be zero) ---"
TOKENS=$(grep -rnE "04mldsa_|mldsa87_|harmos_sovereign_master_seed" "$BACKEND/src/harmos" 2>/dev/null | wc -l)
DEFAULTS=$(grep -rn "change-me-in-production" "$PROJECT" --include="*.py" --include="*.yml" --include="*.yaml" 2>/dev/null | grep -v ".venv" | wc -l)
echo "forbidden tokens: $TOKENS | default secrets: $DEFAULTS"
echo "==============================================================================="