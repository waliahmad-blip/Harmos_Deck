#!/usr/bin/env bash
# Harmos — restore drill. Backs up, restores into a temp DB, compares counts.
set -euo pipefail
BK="/data/Omen/AI_Projects/Harmos AI/harmos-backend"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

echo "=== restore drill ==="
bash "$BK/dev/ops/backup.sh" >/dev/null
LATEST=$(ls -t /var/backups/harmos/harmos-*.db 2>/dev/null | head -1)
if [ -z "$LATEST" ]; then
  echo "no backup found"; exit 1
fi
echo "backup: $LATEST"

# restore into temp
cp "$LATEST" "$TMP/restored.db"

# compare row counts on a few tables
for t in seal_events seal_streams epoch_anchors anchor_proofs; do
  A=$(sqlite3 "$BK/harmos.db" "SELECT COUNT(*) FROM $t" 2>/dev/null || echo "n/a")
  B=$(sqlite3 "$TMP/restored.db" "SELECT COUNT(*) FROM $t" 2>/dev/null || echo "n/a")
  if [ "$A" = "$B" ]; then
    echo "  $t: $A = $B ✓"
  else
    echo "  $t: $A != $B ✗"
    exit 1
  fi
done
echo "restore drill: PASS"
