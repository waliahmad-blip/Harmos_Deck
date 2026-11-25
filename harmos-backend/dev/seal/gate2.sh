#!/usr/bin/env bash
# gate2: the registry is exactly the adopted set, and sealed_tables agrees with it.
set -euo pipefail
source "$(dirname "$0")/_common.sh"

echo "=== gate2: registry is exact ==="
.venv/bin/python - <<'PY'
import harmos.models  # noqa: F401
from harmos.lib.seal import SEALED_REGISTRY

expected = {"identity_user", "identity_session", "identity_api_key",
            "identity_audit_event", "identity_login_attempt",
            "identity_auth_assertion", "identity_principal",
            "identity_credential", "identity_capability"}
got = {m.__seal_object_type__ for m in SEALED_REGISTRY}
assert len(SEALED_REGISTRY) == 9, f"registry holds {len(SEALED_REGISTRY)}, expected 9"
assert got == expected, f"registry drift: {sorted(got ^ expected)}"
print(f"registry: {len(SEALED_REGISTRY)} classes, exact")
PY

echo "=== gate2: sealed_tables parity ==="
.venv/bin/python - <<'PY'
import pathlib
import harmos.models  # noqa: F401
from harmos.lib.seal import SEALED_REGISTRY

listed = {ln.strip() for ln in
          pathlib.Path("dev/seal/sealed_tables.txt").read_text(encoding="utf-8").splitlines()
          if ln.strip() and not ln.lstrip().startswith("#")}
tables = {m.__tablename__ for m in SEALED_REGISTRY}
assert listed == tables, (f"sealed_tables drift: missing={sorted(tables - listed)} "
                          f"extra={sorted(listed - tables)}")
print(f"sealed_tables: {len(listed)} entries, parity")
PY
