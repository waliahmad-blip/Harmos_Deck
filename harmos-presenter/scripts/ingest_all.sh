#!/usr/bin/env bash
# INGEST_ALL - the corpus re-ingest wrapper (file 30).
# VOICE_PRESENTER §3 line 72. Thin wrapper: refresh.py owns the
# logic (file 13, committed 8bd5357); this script passes
# explicit args, never invents defaults. State-changing: runs
# from a script file per the standing law.
# Usage: bash ingest_all.sh <repo> <store> <gateway-base-url>
#        <embed-model>
set -euo pipefail

if [ "$#" -ne 4 ]; then
  echo "usage: ingest_all.sh <repo> <store> <gateway-base-url> <embed-model>" >&2
  exit 2
fi

REPO="$1"; STORE="$2"; BASE_URL="$3"; EMBED_MODEL="$4"
PKG_DIR="$(cd "$(dirname "$0")/.." && pwd)"

python3 -m harmos_presenter.corpus.refresh \
  --repo "$REPO" --store "$STORE" \
  --gateway-base-url "$BASE_URL" --embed-model "$EMBED_MODEL"