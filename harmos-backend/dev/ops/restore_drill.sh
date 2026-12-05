#!/usr/bin/env bash
# Harmos — restore drill. Python's sqlite3 module.
set -euo pipefail
BK="/data/Omen/AI_Projects/Harmos AI/harmos-backend"
PY="$BK/.venv/bin/python"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

echo "=== restore drill ==="
bash "$BK/dev/ops/backup.sh" >/dev/null
LATEST=$(ls -t /var/backups/harmos/harmos-*.db 2>/dev/null | head -1)
if [ -z "$LATEST" ]; then
  echo "no backup found"; exit 1
fi
echo "backup: $LATEST"

cp "$LATEST" "$TMP/restored.db"

"$PY" - "$BK/harmos.db" "$TMP/restored.db" <<'PY'
import sqlite3, sys
src = sqlite3.connect(sys.argv[1])
dst = sqlite3.connect(sys.argv[2])
tables = ["seal_events", "seal_streams", "epoch_anchors", "anchor_proofs"]
bad = 0
for t in tables:
    try:
        a = src.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    except Exception:
        a = "n/a"
    try:
        b = dst.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    except Exception:
        b = "n/a"
    if a == b:
        print(f"  {t}: {a} = {b} OK")
    else:
        print(f"  {t}: {a} != {b} FAIL")
        bad += 1
src.close(); dst.close()
sys.exit(1 if bad else 0)
PY
echo "restore drill: PASS"
