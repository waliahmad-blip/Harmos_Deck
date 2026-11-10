#!/usr/bin/env bash
# EVAL - the eval-suite wrapper (file 31).
# VOICE_PRESENTER §3 line 72. Thin wrapper: run_eval.py owns
# the logic (file 29, committed 568262d); the founder's p50/p95
# bars are OPTIONAL args (2.1.5 - unset = report-only, never
# invented); the store must already exist (ingest_all first).
# Usage: bash eval.sh <repo> <store> <gateway-base-url>
#        <embed-model> <rerank-model> <chat-model>
#        <intent-model> [p50-target-ms] [p95-target-ms]
set -euo pipefail

if [ "$#" -lt 7 ] || [ "$#" -gt 9 ]; then
  echo "usage: eval.sh <repo> <store> <gateway-base-url> <embed-model> <rerank-model> <chat-model> <intent-model> [p50-target-ms] [p95-target-ms]" >&2
  exit 2
fi

REPO="$1"; STORE="$2"; BASE_URL="$3"; EMBED_MODEL="$4"
RERANK_MODEL="$5"; CHAT_MODEL="$6"; INTENT_MODEL="$7"
PKG_DIR="$(cd "$(dirname "$0")/.." && pwd)"

ARGS=(--repo "$REPO" --store "$STORE" --gateway-base-url "$BASE_URL"
      --embed-model "$EMBED_MODEL" --rerank-model "$RERANK_MODEL"
      --chat-model "$CHAT_MODEL" --intent-model "$INTENT_MODEL")
if [ "$#" -ge 8 ]; then
  ARGS+=(--p50-target-ms "$8")
fi
if [ "$#" -eq 9 ]; then
  ARGS+=(--p95-target-ms "$9")
fi

python3 -m harmos_presenter.eval.run_eval "${ARGS[@]}"