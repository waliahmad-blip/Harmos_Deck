#!/usr/bin/env bash
# Commit ONLY harmos-frontend-v2 paths. Whatever else sits in the index — backend
# work in flight, another agent's staged files — is never swept into the commit.
# Uses `git commit --only`, which commits the named paths and leaves the rest of
# the index untouched. Plain `git add X && git commit` does NOT do this.
set -euo pipefail
MSG="${1:-}"
if [ -z "$MSG" ]; then echo "usage: scoped-commit.sh \"commit message\"" >&2; exit 1; fi
cd "$(git rev-parse --show-toplevel)"

# The gate must be green before anything lands. A red gate never commits, so a
# mistyped shell chain cannot push broken work through. HARMOS_SKIP_GATE=1 is the
# only override and must be deliberate.
if [ "${HARMOS_SKIP_GATE:-0}" != "1" ]; then
  echo "running gate before commit…"
  if ! (cd harmos-frontend-v2 && npm run check >/tmp/harmos-gate.log 2>&1); then
    echo "GATE RED — refusing to commit. Detail: /tmp/harmos-gate.log" >&2
    grep -E "^# (tests|pass|fail)|^not ok|error:" /tmp/harmos-gate.log | tail -20 >&2
    exit 1
  fi
  echo "gate green"
fi

mapfile -t CHANGED < <(git status --porcelain -- harmos-frontend-v2 | cut -c4-)
if [ "${#CHANGED[@]}" -eq 0 ]; then echo "no frontend changes — nothing to commit"; exit 0; fi

PATHS=()
for p in "${CHANGED[@]}"; do
  case "$p" in
    harmos-frontend-v2/*) PATHS+=("$p") ;;
    *) echo "refusing non-frontend path: $p" >&2; exit 1 ;;
  esac
done

# intent-to-add so untracked frontend files are included by --only
for p in "${PATHS[@]}"; do
  if ! git ls-files --error-unmatch "$p" >/dev/null 2>&1; then git add -N -- "$p"; fi
done

echo "committing ${#PATHS[@]} frontend path(s) only:"
printf '  %s\n' "${PATHS[@]}"
git commit -m "$MSG" --only -- "${PATHS[@]}"
