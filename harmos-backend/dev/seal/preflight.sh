#!/usr/bin/env bash
source "$(dirname "$0")/_common.sh"
say "preflight"
[ -d src/harmos/lib/seal ] || die "run this after S1 files exist"
say "capturing deal-leaf golden"
$PY dev/seal/_leaves.py > "$GOLDEN_DIR/deal_leaves.txt"
[ "$(wc -l < "$GOLDEN_DIR/deal_leaves.txt")" -eq 2 ] || die "bad golden arity"
say "golden captured"
