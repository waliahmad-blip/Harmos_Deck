
## CI-FIX (2026-12-05) — hypothesis, repo root, two traps

- ci.yml:113 now installs hypothesis==6.170.17 (pinned; not in uv.lock). The 24 collection errors on aeaa51e were all ModuleNotFoundError: hypothesis. The postgres job's identical line (156) is untouched — its two files do not import hypothesis and passed green.
- The only test importing harmos_seal_rs is tests/test_seal_canonical_differential.py, and it carries a skipif guard — CI skips it cleanly; the test job does not build the crate.
- Long-term: add hypothesis to the dev group in pyproject.toml and regenerate uv.lock; the pin is the interim.
- Repo root is "/data/Omen/AI_Projects/Harmos AI/", not harmos-backend/. The backend is a subdirectory. Pathspec-relative `git ls-files` from the subdirectory silently matches nothing outside it — run git from the repo root.
- Trap: `set -euo pipefail` pasted into an interactive shell closes the terminal on first failure. Verification blocks go through a script file.
- Trap: `find /data/Omen/AI_Projects` floods with noorix-gateway's vendored Rust crates. Scope find to the target tree.
- Trap: a CI simulation that stashes .env must export the workflow's own env: block, or conftest dies on SECRET_KEY before any test runs.
- Open: the CI test job spent 842s before failing collection — something at import time is slow. Watch runtime after the fix.
