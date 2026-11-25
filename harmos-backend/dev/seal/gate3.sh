#!/usr/bin/env bash
# S3: the guard must FAIL the bypass suite when off and PASS it when on.
source "$(dirname "$0")/_common.sh"
say "S3 — the guard proves itself"
[ -f tests/test_seal_guard.py ] || die "tests/test_seal_guard.py missing"

say "guard OFF — bypass cases must fail"
if HARMOS_SEAL_GUARD=off $PY -m pytest tests/test_seal_guard.py -q > /tmp/g3off.log 2>&1; then
  die "bypass suite passes with the guard off — it proves nothing"
fi
errs=$(grep -c '^ERROR' /tmp/g3off.log || true)
[ "$errs" -eq 0 ] || { tail -25 /tmp/g3off.log; die "collection errors with guard off ($errs) — that is not a guard result"; }
for t in test_create_without_leaf_fails_at_commit test_mutate_without_leaf_raises \
         test_delete_without_leaf_raises test_bulk_update_raises \
         test_bulk_delete_raises test_guard_is_what_blocks; do
  grep -q "FAILED.*$t" /tmp/g3off.log \
    || { tail -25 /tmp/g3off.log; die "bypass case $t did not fail with the guard off"; }
done
say "all six bypass cases failed with the guard off, collection errors: 0"

say "guard ON — must be green"
$PY -m pytest tests/test_seal_guard.py tests/test_seal_canonical.py -q \
  > /tmp/g3on.log 2>&1 || { tail -25 /tmp/g3on.log; die "guard does not enforce"; }
grep -qE '[0-9]+ passed' /tmp/g3on.log || { tail -25 /tmp/g3on.log; die "no passes with guard on"; }
grep -q ' failed' /tmp/g3on.log && { tail -25 /tmp/g3on.log; die "guard-on run has failures"; }
tail -2 /tmp/g3on.log
say "S3 PASS"
