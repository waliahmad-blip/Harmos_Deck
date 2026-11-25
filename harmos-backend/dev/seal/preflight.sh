#!/usr/bin/env bash
# preflight: the tree must be clean and the ACVP floor must hold before any L1/L2.
set -euo pipefail
source "$(dirname "$0")/_common.sh"

if [[ "${SKIP_CLEAN:-0}" != "1" ]]; then
  echo "=== preflight: clean tree ==="
  require_clean
  echo "clean"
fi

echo "=== preflight: database target ==="
bash dev/seal/target.sh || true   # labels the target; --strict in CI

echo "=== preflight: golden leaves ==="
[ -f dev/seal/_leaves.py ] || die "_leaves.py is missing — the leaf formula cannot be checked"
[ -d "$GOLDEN_DIR" ] || die "golden directory is missing — run the leaf generator once"
.venv/bin/python dev/seal/_leaves.py > "$GOLDEN_DIR/deal_leaves.txt"
[[ "$(wc -l < "$GOLDEN_DIR/deal_leaves.txt")" -eq 2 ]] || die "golden arity is not 2"
echo "golden rewritten, arity 2"

echo "=== preflight: ACVP floor ==="
run_tests tests/test_acvp_nist.py tests/test_acvp_full.py
echo "ACVP floor holds"
