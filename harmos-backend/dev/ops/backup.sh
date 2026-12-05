#!/usr/bin/env bash
# Harmos — backup. Python's sqlite3 module (the CLI isn't installed).
set -euo pipefail
BK="/data/Omen/AI_Projects/Harmos AI/harmos-backend"
PY="$BK/.venv/bin/python"
DEST="${HARMOS_BACKUP_DIR:-/var/backups/harmos}"
mkdir -p "$DEST"
TS=$(date -u +%Y%m%dT%H%M%SZ)

if [ -f "$BK/harmos.db" ]; then
  OUT="$DEST/harmos-$TS.db"
  "$PY" - "$BK/harmos.db" "$OUT" <<'PY'
import sqlite3, sys
src = sqlite3.connect(sys.argv[1])
dst = sqlite3.connect(sys.argv[2])
src.backup(dst)
dst.close()
src.close()
PY
  sha256sum "$OUT" > "$OUT.sha256"
  echo "sqlite backup: $OUT"
else
  echo "no harmos.db — check DATABASE_URL for Postgres"
  exit 1
fi
