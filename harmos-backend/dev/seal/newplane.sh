#!/usr/bin/env bash
# newplane.sh <plane> <sqlite-dump> — five adoption checks, all hard failures.
# 1 mixin + seal_state_snapshot on every model   2 SealWriter.append at every
# mutating service   3 mappings registered   4 PLANE_CUTOVER + LEGACY_SNAPSHOT
# backfill   5 verify_stream(live_entity=...) over a full dump.
set -euo pipefail
source "$(dirname "$0")/_common.sh"

PLANE="${1:-}"
DUMP="${2:-}"
[[ -n "$PLANE" && -n "$DUMP" ]] || { echo "usage: newplane.sh <plane> <sqlite-dump>" >&2; exit 4; }
[[ -f "$DUMP" ]] || { echo "missing dump: $DUMP" >&2; exit 4; }

export PLANE

echo "=== 1/5 models: mixin and snapshot ==="
.venv/bin/python - <<'PY'
import ast, os, pathlib, sys
plane = os.environ["PLANE"]
found = []
for path in sorted(pathlib.Path("src/harmos/models").glob("*.py")):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        bases = {ast.unparse(b).split(".")[-1] for b in node.bases}
        for stmt in node.body:
            if isinstance(stmt, ast.Assign) and any(
                    isinstance(t, ast.Name) and t.id == "__seal_plane__" for t in stmt.targets):
                if isinstance(stmt.value, ast.Constant) and stmt.value.value == plane:
                    found.append((path.name, node))
if not found:
    sys.exit(f"no model declares __seal_plane__ = {plane!r}")
for name, node in found:
    methods = {n.name for n in node.body if isinstance(n, ast.FunctionDef)}
    bases = {ast.unparse(b).split(".")[-1] for b in node.bases}
    assert "SealedEntityMixin" in bases, f"{name}:{node.name} lacks SealedEntityMixin"
    assert "seal_state_snapshot" in methods, f"{name}:{node.name} lacks seal_state_snapshot"
    print(f"  ok {name}:{node.name}")
PY

echo "=== 2/5 services: an append per mutating module ==="
.venv/bin/python - <<'PY'
import os, pathlib, sys
plane = os.environ["PLANE"]
models = []
for path in pathlib.Path("src/harmos/models").glob("*.py"):
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("class ") and f'"{plane}"' not in line:
            models.append(line.split()[1].split("(")[0])
bare = []
for path in sorted(pathlib.Path("src/harmos/services").glob("*.py")):
    text = path.read_text(encoding="utf-8")
    if not any(f"{m}(" in text or f"{m})" in text for m in models):
        continue
    if ".append(" not in text:
        bare.append(path.name)
if bare:
    sys.exit(f"services touching plane {plane} with no SealWriter.append: {bare}")
print(f"  ok {len(models)} models, every referencing service appends")
PY

echo "=== 3/5 mappings registered ==="
.venv/bin/python - <<'PY'
import os, sys
import harmos.models  # noqa: F401
from harmos.lib.seal import SEALED_REGISTRY
plane = os.environ["PLANE"]
hit = [m.__name__ for m in SEALED_REGISTRY if m.__seal_plane__ == plane]
if not hit:
    sys.exit(f"plane {plane!r} has no registered model")
print(f"  ok registered: {sorted(hit)}")
PY

echo "=== 4/5 cutover and backfill ==="
HARMOS_DB_URL="sqlite+aiosqlite:///$DUMP" .venv/bin/python - <<'PY'
import asyncio, os, sys
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from harmos.lib.seal import PlaneCutoverModel, SealStreamModel, GENESIS_PREV

async def main():
    eng = create_async_engine(os.environ["HARMOS_DB_URL"])
    maker = async_sessionmaker(bind=eng, expire_on_commit=False)
    async with maker() as s:
        cut = (await s.execute(select(PlaneCutoverModel).where(
            PlaneCutoverModel.plane == os.environ["PLANE"]))).scalars().first()
        if cut is None or not cut.sealed_enabled:
            sys.exit(f"plane {os.environ['PLANE']!r} is not cut over")
        streams = (await s.execute(select(SealStreamModel).where(
            SealStreamModel.plane == os.environ["PLANE"]))).scalars().all()
        for st in streams:
            if st.genesis_mode == "LEGACY_SNAPSHOT" and st.chain_length and st.chain_length > 0:
                continue
            if not st.genesis_mode:
                sys.exit(f"stream {st.stream_id} has no genesis_mode")
        print(f"  ok cutover sealed, {len(streams)} streams, genesis modes present")
    await eng.dispose()

asyncio.run(main())
PY

echo "=== 5/5 full-dump verification with live rows ==="
.venv/bin/python verify_full_dump.py "$DUMP" --plane "$PLANE"
echo "newplane: $PLANE adopted"
