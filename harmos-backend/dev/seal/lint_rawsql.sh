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
  done < <(grep -rnE "text\([\"'][^\"']*\b(UPDATE|DELETE)\b[^\"']*\b${table}\b" \
             src/harmos/services/ 2>/dev/null || true)
done < "$MAP"

if [[ $status -eq 0 ]]; then
  echo "rawsql: clean"
fi
exit $status
