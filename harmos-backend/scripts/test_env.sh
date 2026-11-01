#!/usr/bin/env bash
# CI-safe test environment for HARMOS suites. Source it, don't execute it:
#   . scripts/test_env.sh && .venv/bin/pytest tests/test_sentinel_live.py -q
#
# The signing seed is generated per run unless one is already exported. It is a
# throwaway CI seed, never a production key, and never written into the repo.
# Sourcing also normalises cwd to harmos-backend, so verify_cmd strings behave
# the same whether they are run from the project root or from the backend.

[ "${BASH_SOURCE[0]}" = "$0" ] && { echo "source this file: . scripts/test_env.sh" >&2; exit 1; }

cd "$(dirname "${BASH_SOURCE[0]}")/.." || return 1

export PYTHONPATH=src
export HARMOS_PQC_PRIVATE_KEY="${HARMOS_PQC_PRIVATE_KEY:-$(python3 -c 'import secrets;print(secrets.token_hex(32))')}"
export SECRET_KEY=ci-only-not-a-secret
export USE_SQLITE=true
export SQLITE_PATH=/tmp/harmos_verify.db
# Without this, registration ignores the requested plan and every tenant
# lands on free — metered routes then 402 on the first call.
export ALLOW_PLAN_SELF_SELECT=1