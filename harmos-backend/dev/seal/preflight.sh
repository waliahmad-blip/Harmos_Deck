#!/usr/bin/env bash
# preflight: the tree must be clean and the ACVP floor must hold before any L1/L2.
set -euo pipefail
source "$(dirname "$0")/_common.sh"

echo "=== preflight: clean tree ==="
require_clean
echo "clean"

echo "=== preflight: golden leaves ==="
GOLDEN_DIR="dev/seal/.golden"
if [[ -f dev/seal/_leaves.py && -d "$GOLDEN_DIR" ]]; then
  .venv/bin/python dev/seal/_leaves.py > "$GOLDEN_DIR/deal_leaves.txt"
  [[ "$(wc -l < "$GOLDEN_DIR/deal_leaves.txt")" -eq 2 ]] \
    || { echo "golden arity is not 2" >&2; exit 1; }
  echo "golden rewritten, arity 2"
fi

echo "=== preflight: ACVP floor ==="
run_tests tests/test_acvp_nist.py tests/test_acvp_full.py
echo "ACVP floor holds"
