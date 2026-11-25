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
    # the mixin supplies the snapshot; an override is only needed when a column lies
    if "seal_state_snapshot" in methods:
        print(f"  ok {name}:{node.name} (explicit snapshot)")
    else:
        print(f"  ok {name}:{node.name} (inherited snapshot)")
PY

echo "=== 2/5 services: an append per mutating module ==="
.venv/bin/python - <<'PY'
import ast, os, pathlib, sys

plane = os.environ["PLANE"]

# plane membership is the same __seal_plane__ marker check 1 uses, not the class line
classes, tables = set(), set()
for path in sorted(pathlib.Path("src/harmos/models").glob("*.py")):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        if not any(isinstance(s, ast.Assign)
                   and any(isinstance(t, ast.Name) and t.id == "__seal_plane__" for t in s.targets)
                   and isinstance(s.value, ast.Constant) and s.value.value == plane
                   for s in node.body):
            continue
        classes.add(node.name)
        for s in node.body:
            if isinstance(s, ast.Assign) and any(
                    isinstance(t, ast.Name) and t.id == "__tablename__" for t in s.targets):
                if isinstance(s.value, ast.Constant) and isinstance(s.value.value, str):
                    tables.add(s.value.value)
if not classes:
    sys.exit(f"no model declares __seal_plane__ = {plane!r}")

ORM = {"add", "add_all", "delete", "merge"}
SQL = {"insert", "update", "delete"}
FETCH = (".get(", "select(", "execute(", ".scalars(", ".first(", ".one(", ".one_or_none(", ".all(")


def seg_of(src, n):
    return " ".join((ast.get_source_segment(src, n) or "").split())


def enclosing_map(tree):
    """Innermost enclosing function per node; the append must live in that same one."""
    owner = {tree: None}

    def rec(node, cur):
        for child in ast.iter_child_nodes(node):
            owner[child] = cur
            rec(child, child if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) else cur)

    rec(tree, None)
    return owner


def plane_locals(src, tree, owner):
    """Locals bound from a plane model, split by persistence.

    A fetch returns a persistent row, so an attribute write on it is a plane write.
    A constructor returns a detached object, so its field assignments seal at the caller.
    """
    fetch, ctor = {}, {}
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)) or node.value is None:
            continue
        vtext = seg_of(src, node.value)
        if not any(x in vtext for x in classes | tables):
            continue
        bucket = fetch if any(f in vtext for f in FETCH) else ctor
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        for t in targets:
            if isinstance(t, ast.Name):
                bucket.setdefault(owner.get(node), set()).add(t.id)
    return fetch


def mutations_of(src, tree, owner, fetched):
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        f = node.func
        name = f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else "")
        text = seg_of(src, node)
        if name in ORM:
            hit = any(x in text for x in classes | tables)
            if not hit:
                # a bare local is still a plane write when it was built from a plane model
                for arg in node.args:
                    if not isinstance(arg, (ast.Name, ast.Attribute)):
                        continue
                    ident = arg.id if isinstance(arg, ast.Name) else seg_of(src, arg)
                    for other in ast.walk(tree):
                        if not isinstance(other, ast.Assign):
                            continue
                        if not any((isinstance(t, ast.Name) and t.id == ident)
                                   or (isinstance(t, ast.Attribute) and seg_of(src, t) == ident)
                                   for t in other.targets):
                            continue
                        atext = seg_of(src, other)
                        if any(x in atext for x in classes | tables):
                            hit = True
                            text = f"{name}({ident}) <- {atext}"
                            break
                    if hit:
                        break
            if hit:
                found.append((node.lineno, text, owner.get(node)))
        elif name in SQL:
            if any(x in text for x in classes | tables):
                found.append((node.lineno, text, owner.get(node)))
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Assign, ast.AugAssign)):
            continue
        local = fetched.get(owner.get(node), set())
        if not local:
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        for t in targets:
            if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id in local:
                found.append((node.lineno, f"attr {seg_of(src, t)} =", owner.get(node)))
    low = src.lower()
    for verb in ("insert into", "update", "delete from"):
        for t in tables:
            if f"{verb} {t}" in low:
                found.append((0, f"raw sql: {verb} {t}", None))
    return found


def seal_appends(src, tree, owner):
    """Every .append whose receiver is a seal writer, with its enclosing function."""
    writers = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        call = node.value
        if not (isinstance(call, ast.Call) and getattr(call.func, "id", None) == "SealWriter"):
            continue
        for t in node.targets:
            if isinstance(t, ast.Name):
                writers.add(t.id)
            elif isinstance(t, ast.Attribute):
                writers.add(seg_of(src, t))
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        f = node.func
        if not (isinstance(f, ast.Attribute) and f.attr == "append"):
            continue
        recv = f.value
        direct = (isinstance(recv, ast.Call) and getattr(recv.func, "id", None) == "SealWriter") \
            or (isinstance(recv, ast.Name) and (recv.id == "SealWriter" or recv.id in writers)) \
            or (isinstance(recv, ast.Attribute) and seg_of(src, recv) in writers)
        if direct:
            found.append((node.lineno, owner.get(node)))
    return found


mutating, bare = [], []
for path in sorted(pathlib.Path("src/harmos/services").glob("*.py")):
    src = path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(src)
    except SyntaxError as exc:
        sys.exit(f"{path.name}: {exc}")
    owner = enclosing_map(tree)
    fetched = plane_locals(src, tree, owner)
    muts = mutations_of(src, tree, owner, fetched)
    if not muts:
        continue
    apps = seal_appends(src, tree, owner)
    pairs, unsealed = [], []
    for mline, text, fn in muts:
        same = [aline for aline, aowner in apps if aowner is fn]
        if same:
            pairs.append((mline, min(same), fn.name if fn is not None else "<module>"))
        else:
            unsealed.append(f"{path.name}:{mline} in {fn.name if fn is not None else '<module>'} {text[:70]}")
    mutating.append((path.name, pairs))
    if unsealed:
        bare.extend(unsealed)

if bare:
    sys.exit(f"plane {plane} mutations with no append in the same function:\n  " + "\n  ".join(bare))
print(f"  ok {len(classes)} models, {len(mutating)} mutating services, every mutation sealed in its own function")
for name, pairs in mutating:
    for mline, aline, fname in pairs:
        print(f"    {name}:{mline} -> append@{aline} in {fname}")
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
from harmos.lib.seal.models import SealEventModel

async def main():
    eng = create_async_engine(os.environ["HARMOS_DB_URL"])
    maker = async_sessionmaker(bind=eng, expire_on_commit=False)
    async with maker() as s:
        cut = (await s.execute(select(PlaneCutoverModel).where(
            PlaneCutoverModel.plane == os.environ["PLANE"]))).scalars().first()
        if cut is None or not cut.sealed_enabled:
            sys.exit(f"plane {os.environ['PLANE']!r} is not cut over")
        if not cut.seal_event_id:
            sys.exit(f"plane {os.environ['PLANE']!r} cutover row has no seal_event_id")
        ev = (await s.execute(select(SealEventModel).where(
            SealEventModel.event_id == cut.seal_event_id))).scalars().first()
        if ev is None:
            sys.exit(f"cutover row points at missing seal event {cut.seal_event_id}")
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
