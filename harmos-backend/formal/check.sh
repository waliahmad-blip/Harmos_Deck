#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
export PATH="$HOME/.elan/bin:$PATH"
cd "$HERE/lean"
lake exe cache get
lake build
echo "Lean: all theorems proven"
if command -v easycrypt >/dev/null 2>&1; then
  cd "$HERE/easycrypt"
  easycrypt check kun_fold.ec kun_transcript.ec
  echo "EasyCrypt: all games checked"
else
  echo "EasyCrypt: not installed (opam install easycrypt)"
fi
