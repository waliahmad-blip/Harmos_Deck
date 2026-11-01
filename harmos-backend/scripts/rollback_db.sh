#!/usr/bin/env bash
# T16 rollback. Restores the DB from a snapshot and reverts backend code to
# the recorded HEAD. Never touches the frontend tree.
set -euo pipefail

ROOT="/data/Omen/AI_Projects/Harmos AI"
DB="$ROOT/harmos.db"
SNAP="${1:?usage: rollback_db.sh <snapshot-path>}"
META="$SNAP.meta.txt"

[ -f "$SNAP" ] || { echo "no snapshot at $SNAP" >&2; exit 1; }
[ -f "$META" ] || { echo "no metadata at $META" >&2; exit 1; }

TARGET_HEAD="$(grep '^git_head:' "$META" | cut -d' ' -f2)"
echo "rolling back to HEAD $TARGET_HEAD"

echo "[1/5] stopping harmos-gateway.service"
systemctl --user stop harmos-gateway.service 2>/dev/null || echo "  (not running)"

echo "[2/5] restoring DB from $SNAP"
cp "$SNAP" "$DB"

echo "[3/5] reverting backend to $TARGET_HEAD (frontend untouched)"
git -C "$ROOT" checkout "$TARGET_HEAD" -- harmos-backend STATE.yaml

echo "[4/5] removing migration files absent from $TARGET_HEAD"
for f in "$ROOT"/harmos-backend/migrations/versions/*.py; do
  [ -e "$f" ] || continue
  rel="${f#$ROOT/}"
  if ! git -C "$ROOT" cat-file -e "$TARGET_HEAD:$rel" 2>/dev/null; then
    echo "  removing $rel"
    rm -f "$f"
  fi
done

echo "[5/5] restarting harmos-gateway.service"
systemctl --user start harmos-gateway.service

echo "done. verify:"
echo "  git -C \"$ROOT\" status --porcelain -- harmos-backend"
echo "  ls -l \"$DB\""
