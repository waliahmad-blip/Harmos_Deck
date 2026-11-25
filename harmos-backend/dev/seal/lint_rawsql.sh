#!/usr/bin/env bash
# lint_rawsql: a raw text() UPDATE/DELETE on a sealed table bypasses the ORM guard.
# Exits 0 silently when the map is missing, so an empty map is a no-op.
set -euo pipefail
source "$(dirname "$0")/_common.sh"

MAP="dev/seal/sealed_tables.txt"
[[ -f "$MAP" ]] || exit 0

status=0
while IFS= read -r line; do
  table="$(printf '%s' "${line%%#*}" | tr -d '[:space:]')"
  [[ -z "$table" ]] && continue
  while IFS= read -r hit; do
    [[ -z "$hit" ]] && continue
    echo "RAW $table: $hit"
    status=1
  done < <(grep -rnE "text\([\"']\s*(UPDATE|DELETE\s+FROM|INSERT\s+INTO)\s+${table}\b" \
             src/harmos/ 2>/dev/null \
           | grep -v -e "src/harmos/db/session.py" -e "src/harmos/database.py" || true)
done < "$MAP"

if [[ $status -eq 0 ]]; then
  echo "rawsql: clean"
fi
exit $status
