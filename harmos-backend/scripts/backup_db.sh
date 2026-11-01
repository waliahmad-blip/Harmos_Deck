#!/usr/bin/env bash
# T16 pre-migration snapshot. Only the backend tree must be clean; frontend
# work in flight is fine. Snapshot lands outside the repo.
set -euo pipefail

ROOT="/data/Omen/AI_Projects/Harmos AI"
DB="$ROOT/harmos.db"
PY="$ROOT/harmos-backend/.venv/bin/python"
ARCHIVE="/data/Omen/AI_Projects"
STAMP="$(date +%s)"
SNAP="$ARCHIVE/harmos.db.snapshot_$STAMP"
META="$SNAP.meta.txt"

if [ -n "$(git -C "$ROOT" status --porcelain -- harmos-backend STATE.yaml)" ]; then
  echo "REFUSING: backend tree is dirty." >&2
  git -C "$ROOT" status --porcelain -- harmos-backend STATE.yaml >&2
  exit 1
fi

echo "[1/5] stopping harmos-gateway.service"
systemctl --user stop harmos-gateway.service 2>/dev/null || echo "  (not running)"

echo "[2/5] snapshotting DB -> $SNAP"
"$PY" - "$DB" "$SNAP" <<'PY'
import sqlite3, sys
src = sqlite3.connect(sys.argv[1])
dst = sqlite3.connect(sys.argv[2])
with dst:
    src.backup(dst)
dst.close(); src.close()
PY

echo "[3/5] writing metadata -> $META"
{
  echo "snapshot: $SNAP"
  echo "taken: $(date -Iseconds)"
  echo "git_head: $(git -C "$ROOT" rev-parse HEAD)"
  echo "git_branch: $(git -C "$ROOT" rev-parse --abbrev-ref HEAD)"
  echo "db_bytes: $(stat -c%s "$SNAP")"
  echo "sha256: $(sha256sum "$SNAP" | cut -d' ' -f1)"
} > "$META"

echo "[4/5] restarting harmos-gateway.service"
systemctl --user start harmos-gateway.service

echo "[5/5] done"
cat "$META"
