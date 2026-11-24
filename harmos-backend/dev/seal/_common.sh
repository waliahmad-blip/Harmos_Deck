#!/usr/bin/env bash
set -euo pipefail
ROOT="/data/Omen/AI_Projects/Harmos AI/harmos-backend"
cd "$ROOT"
PY=".venv/bin/python"
[ -x "$PY" ] || { echo "FATAL: venv python missing"; exit 1; }
GOLDEN_DIR="$ROOT/dev/seal/.golden"
mkdir -p "$GOLDEN_DIR"
die() { echo "GATE FAIL: $*" >&2; exit 1; }
say() { printf '\n=== %s ===\n' "$*"; }
