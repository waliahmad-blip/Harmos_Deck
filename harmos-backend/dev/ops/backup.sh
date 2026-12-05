#!/usr/bin/env bash
# Harmos — backup. SQLite .backup (atomic) or pg_dump.
set -euo pipefail
BK="/data/Omen/AI_Projects/Harmos AI/harmos-backend"
DEST="${HARMOS_BACKUP_DIR:-/var/backups/harmos}"
mkdir -p "$DEST"
TS=$(date -u +%Y%m%dT%H%M%SZ)

if [ -f "$BK/harmos.db" ]; then
  OUT="$DEST/harmos-$TS.db"
  sqlite3 "$BK/harmos.db" ".backup '$OUT'"
  sha256sum "$OUT" > "$OUT.sha256"
  echo "sqlite backup: $OUT"
else
  echo "no harmos.db — check DATABASE_URL for Postgres"
  exit 1
fi
