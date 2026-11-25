#!/usr/bin/env bash
# Shared gate helpers. Sourced, never executed.
set -euo pipefail
BACKEND="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$BACKEND"

require_clean() {
  local dirty
  dirty="$(git status --porcelain -- src tests dev)"
  [[ -z "$dirty" ]] || { echo "dirty tree:" >&2; echo "$dirty" >&2; exit 1; }
}

require_branch() {
  local want="${1:-}" cur
  cur="$(git rev-parse --abbrev-ref HEAD)"
  [[ -z "$want" || "$cur" == "$want" ]] || { echo "on $cur, expected $want" >&2; exit 1; }
}

run_tests() { .venv/bin/python -m pytest "$@" -q; }

PY=".venv/bin/python"
GOLDEN_DIR="dev/seal/.golden"

say() { printf '\n=== %s\n' "$*"; }
die() { printf 'FAIL: %s\n' "$*" >&2; exit 1; }
