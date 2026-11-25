#!/usr/bin/env bash
# S1: canonicalizer correctness, ACVP floor, deal-leaf formula unchanged, lint.
source "$(dirname "$0")/_common.sh"
say "S1 — seal core"
for f in canonical.py envelope.py exceptions.py models.py __init__.py; do
  [ -f "src/harmos/lib/seal/$f" ] || die "missing lib/seal/$f"
done
$PY -m pytest tests/test_seal_canonical.py -q 2>&1 | tail -3 || die "canonicalizer tests"
say "seal lint"
$PY dev/seal/check_seal_ast.py || die "seal lint"
say "deal-leaf formula"
[ -f "$GOLDEN_DIR/deal_leaves.txt" ] || die "run preflight.sh first"
$PY dev/seal/_leaves.py > /tmp/leaves_now.txt
diff -u "$GOLDEN_DIR/deal_leaves.txt" /tmp/leaves_now.txt || die "leaf formula drifted"
say "ACVP floor"
$PY -m pytest tests/ -k acvp -q 2>&1 | tail -3
say "S1 PASS"
