#!/usr/bin/env bash
# prune.sh <table> <days> [--db PATH] [--apply] — delete old rows from an
# UNSEALED table. Refuses sealed tables: their streams would outlive the rows.
set -euo pipefail
source "$(dirname "$0")/_common.sh"

TABLE="${1:-}"; DAYS="${2:-}"; shift 2 || true
[[ -n "$TABLE" && -n "$DAYS" ]] || { echo "usage: prune.sh <table> <days> [--db PATH] [--apply]" >&2; exit 4; }
[[ "$DAYS" =~ ^[0-9]+$ ]] || { echo "days must be an integer" >&2; exit 4; }

if grep -qx "$TABLE" <(sed 's/#.*//; s/[[:space:]]//g' dev/seal/sealed_tables.txt); then
  echo "refused: $TABLE is sealed — archive its stream too, not just the rows" >&2
  exit 1
fi
if ! grep -qx "$TABLE" <(sed 's/#.*//; s/[[:space:]]//g' dev/seal/excluded_tables.txt); then
  echo "refused: $TABLE is in neither list" >&2
  exit 1
fi

if grep -qx "$TABLE" <(sed 's/#.*//; s/[[:space:]]//g' dev/seal/never_prune.txt); then
  echo "refused: $TABLE is authoritative config — never pruned" >&2
  exit 1
fi

DB=""; APPLY=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --db) DB="$2"; shift 2 ;;
    --apply) APPLY=1; shift ;;
    *) echo "unknown arg $1" >&2; exit 4 ;;
  esac
done
[[ -n "$DB" ]] || { echo "--db is required" >&2; exit 4; }

CUTOFF=$(( $(date +%s) - DAYS * 86400 ))
SQL="delete from ${TABLE} where coalesce(created_at, updated_at, 0) < ${CUTOFF}"

export DB SQL TABLE
if [[ $APPLY -eq 1 ]]; then
  .venv/bin/python - <<'PY'
import os, sqlite3
c = sqlite3.connect(os.environ["DB"])
n = c.execute(os.environ["SQL"]).rowcount
c.commit()
print(f"deleted {n} rows from {os.environ['TABLE']}")
PY
else
  .venv/bin/python - <<'PY'
import os, sqlite3
c = sqlite3.connect(f"file:{os.environ['DB']}?mode=ro", uri=True)
n = c.execute(os.environ["SQL"].replace("delete from", "select count(*) from", 1)).fetchone()[0]
print(f"would delete {n} rows from {os.environ['TABLE']}")
PY
fi
