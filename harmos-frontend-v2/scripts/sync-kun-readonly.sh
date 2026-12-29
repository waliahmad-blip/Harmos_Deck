#!/usr/bin/env bash
set -euo pipefail

REPO="waliahmad-blip/KUN"
OUT_DIR="$(cd "$(dirname "$0")/.." && pwd)/public/kun-cache"
mkdir -p "$OUT_DIR"

fetch_file() {
  local remote_path="$1"
  local local_name="$2"
  echo "[sync] fetching ${remote_path} ..."
  if gh api "repos/${REPO}/contents/${remote_path}?ref=master" --jq '.content' 2>/dev/null | base64 -d > "${OUT_DIR}/${local_name}.tmp"; then
    mv "${OUT_DIR}/${local_name}.tmp" "${OUT_DIR}/${local_name}"
    echo "  [ok] ${local_name} ($(wc -c < "${OUT_DIR}/${local_name}") bytes)"
  else
    rm -f "${OUT_DIR}/${local_name}.tmp"
    echo "  [NOT_BUILT] ${remote_path} unavailable"
  fi
}

fetch_file "dev/kun/q20000_fri_sourced_soundness_table.json" "q20000_fri_sourced_soundness_table.json"
fetch_file "dev/kun/wide_digest60160_kat.json"                "wide_digest60160_kat.json"
fetch_file "dev/kun/wide_digest6144_record.json"              "wide_digest6144_record.json"
fetch_file "kun/profile_scale.py"                             "profile_scale.py"
fetch_file "docs/SECURITY.md"                                 "SECURITY.md"
fetch_file "docs/ARCHITECTURE.md" "ARCHITECTURE.md"
fetch_file "docs/HANDOFF.md" "HANDOFF.md"
fetch_file "docs/AUDIT_METHODOLOGY.md" "AUDIT_METHODOLOGY.md"
fetch_file "docs/VERIFICATION_STATUS.md" "VERIFICATION_STATUS.md"
fetch_file "docs/ROADMAP.md"                                  "ROADMAP.md"
fetch_file "rust/src/fri20000_verify.rs"                      "fri20000_verify.rs"
fetch_file "rust/src/wide_digest60160.rs"                     "wide_digest60160.rs"

gh api "repos/${REPO}/commits?per_page=20" \
  --jq '[.[] | {sha: .sha[0:8], date: .commit.author.date, message: (.commit.message | split("\n")[0])}]' \
  > "${OUT_DIR}/recent_commits.json" || echo "[]" > "${OUT_DIR}/recent_commits.json"

python3 - "$OUT_DIR" <<'PY'
import datetime, json, pathlib, sys
out = pathlib.Path(sys.argv[1])
manifest = {
    "synced_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "source_repo": "waliahmad-blip/KUN (read-only cache)",
    "files": {
        name: {
            "present": (out / name).is_file(),
            "bytes": (out / name).stat().st_size if (out / name).is_file() else 0,
        }
        for name in [
            "q20000_fri_sourced_soundness_table.json",
            "wide_digest60160_kat.json",
            "wide_digest6144_record.json",
            "profile_scale.py",
            "SECURITY.md",
            "ARCHITECTURE.md",
            "HANDOFF.md",
            "VERIFICATION_STATUS.md",
            "AUDIT_METHODOLOGY.md",
            "ROADMAP.md",
            "fri20000_verify.rs",
            "wide_digest60160.rs",
            "recent_commits.json",
        ]
    },
}
(out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print("[ok] wrote public/kun-cache/manifest.json")
PY
