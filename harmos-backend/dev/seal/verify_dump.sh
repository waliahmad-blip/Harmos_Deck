#!/usr/bin/env bash
# L2 gate: verify a full SQLite dump end to end.
# Usage: dev/seal/verify_dump.sh <sqlite-file>
set -euo pipefail
DB="${1:-}"
[[ -n "$DB" ]] || { echo "usage: verify_dump.sh <sqlite-file>" >&2; exit 4; }
[[ -f "$DB" ]] || { echo "missing dump: $DB" >&2; exit 4; }
DB="$(realpath "$DB")"
cd "$(dirname "$0")/../.."
HARMOS_DB_URL="sqlite+aiosqlite:///$DB" exec .venv/bin/python verify_full_dump.py "$DB"
