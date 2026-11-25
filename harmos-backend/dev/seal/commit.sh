#!/usr/bin/env bash
# commit.sh "<subject>" — stage the three work trees and commit with the seal prefix.
set -euo pipefail
source "$(dirname "$0")/_common.sh"

subject="${1:-}"
[[ -n "$subject" ]] || { echo "usage: commit.sh \"<subject>\"" >&2; exit 4; }

# root-level and docs files are part of the seal work too
git add src tests dev migrations verify_full_dump.py ../docs/collab/HANDOFF.md
git commit -q -m "seal: $subject"
git --no-pager log -1 --oneline
