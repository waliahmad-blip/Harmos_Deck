#!/usr/bin/env python3
"""B3-M0 — FRI proof profiler (docs/DECISIONS/B3-RECURSION-DESIGN.md §2).

Censuses harmos.lib.kun.fri, attempts proof generation through two
strategies — literal replay of the module's own tests, then
signature-guided synthesis — and accounts proof bytes per top-level
component. Writes dev/kun/b3_baseline.json. Exit 0 in both modes; the
report states honestly whether a proof was PROFILED or CENSUS-ONLY.
"""
from __future__ import annotations

import ast
import dataclasses
import importlib
import inspect
import json
import re
import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
RUST_TARGET = BACKEND.parent / "harmos-kun-rs" / "target" / "debug"
BASELINE_PATH = BACKEND / "dev" / "kun" / "b3_baseline.json"
KOALABEAR = 2130706433  # 2**31 - 2**24 + 1, prime (trap bank)

_MISSING = object()


def load_module():
    try:
        return importlib.import_module("harmos.lib.kun.fri")
    except ImportError:
        sys.path.insert(0, str(BACKEND / "src"))
        return importlib.import_module("harmos.lib.kun.fri")


def census(mod) -> list[str]:
    rows: list[str] = []
    for name in sorted(n for n in dir(mod) if not n.startswith("_")):
        obj = getattr(mod, name)
        if inspect.isclass(obj):
            rows.append(f"class {name}")
            if dataclasses.is_dataclass(obj):
                for f in dataclasses.fields(obj):
                    rows.append(f"    field {f.name}: {f.type}")
            for mname, mobj in inspect.getmembers(obj, inspect.isfunction):
                if mname.startswith("_"):
                    continue
                try:
                    sig = str(inspect.signature(mobj))
                except (TypeError, ValueError):
                    sig = "(?)"
                rows.append(f"    def {mname}{sig}")
        elif inspect.isfunction(obj):
            try:
                sig = str(inspect.signature(obj))
            except (TypeError, ValueError):
                sig = "(?)"
            rows.append(f"def {name}{sig}")
        elif isinstance(obj, (int, float, str, tuple, frozenset, list)):
            rows.append(f"{name} = {repr(obj)[:120]}")
    return rows


def _literal(node: ast.AST):
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        inner = _literal(node.operand)
        return -inner if inner is not _MISSING else _MISSING
    if isinstance(node, (ast.List, ast.Tuple)):
        items = [_literal(e) for e in node.elts]
        if any(i is _MISSING for i in items):
            return _MISSING
        return items
    return _MISSING


def harvest_literal_calls() -> list[dict]:
    """Call nodes in the KUN tests whose callee mentions fri/prove/commit/open
    and whose positional args are fully literal."""
    found: list[dict] = []
    tests = BACKEND / "tests"
    for path in sorted(tests.glob("test_kun_*.py")):
        if not re.search(r"fri|proof|commit", path.name):
            continue
        try:
            tree = ast.parse(path.read_text())
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            if isinstance(node.func, ast.Name):
                name = node.func.id
            elif isinstance(node.func, ast.Attribute):
                name = node.func.attr
            else:
                continue
            if not re.search(r"prove|fri|commit|open", name, re.I):
                continue
            args = [_literal(a) for a in node.args]
            if not args or any(a is _MISSING for a in args):
                continue
            found.append({"source": f"{path.name}:{name}", "args": args})
    return found


def _synth_value(param: inspect.Parameter, mod) -> object:
    n = param.name.lower()
    ann = ""
    if param.annotation is not inspect.Parameter.empty:
        ann = (
            param.annotation.__name__
            if hasattr(param.annotation, "__name__")
            else str(param.annotation)
        )
    hay = f"{n} {ann}".lower()
    if re.search(r"poly|coeff|eval", hay):
        return [pow(7, i, KOALABEAR) for i in range(16)]
    if re.search(r"degree", hay):
        return 15
    if re.search(r"seed|challenge|salt", hay):
        return bytes(range(32))
    if re.search(r"quer|count|num_|index|pos", hay):
        return 4
    if re.search(r"rounds?", hay):
        return 3
    if re.search(r"domain|size|length|^n\b|\bn\b", hay):
        return 256
    cls_name = ann.split("[")[0].strip().strip("'")
    cls = getattr(mod, cls_name, None)
    if inspect.isclass(cls):
        try:
            return cls()
        except TypeError:
            pass
    if param.default is not inspect.Parameter.empty:
        return param.default
    return _MISSING


def synth_args(func, mod):
    try:
        sig = inspect.signature(func)
    except (TypeError, ValueError):
        return None
    pos, kw = [], {}
    for p in sig.parameters.values():
        if p.name in ("self", "cls"):
            continue
        if p.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD):
            continue
        val = _synth_value(p, mod)
        if val is _MISSING:
            if p.default is not inspect.Parameter.empty:
                continue
            return None
        if p.kind is inspect.Parameter.KEYWORD_ONLY:
            kw[p.name] = val
        else:
            pos.append(val)
    return tuple(pos), kw


def candidates(mod):
    out = []
    for name in sorted(n for n in dir(mod) if not n.startswith("_")):
        obj = getattr(mod, name)
        if inspect.isfunction(obj) and re.search(r"prove|fri|commit|open", name, re.I):
            out.append((name, "function", obj))
        elif inspect.isclass(obj) and re.search(r"fri|proof", name, re.I):
            for mname, mobj in inspect.getmembers(obj, inspect.isfunction):
                if mname.startswith("_"):
                    continue
                if re.search(r"prove|open|build|create|generate|fold", mname, re.I):
                    out.append((f"{name}.{mname}", "method", (obj, mobj)))
    return out


def _construct(cls, mod, log, label):
    try:
        return cls()
    except TypeError:
        pass
    s = synth_args(cls.__init__, mod) if cls.__init__ is not object.__init__ else None
    if s:
        try:
            return cls(*s[0], **s[1])
        except TypeError as exc:
            log.append({
                "candidate": label, "how": "ctor synthesized", "ok": False,
                "error": f"{type(exc).__name__}: {exc}"[:200],
            })
    return None


def attempt(mod, literals):
    log: list[dict] = []
    for label, kind, target in candidates(mod):
        if kind == "function":
            func, offset, inst = target, 0, None
        else:
            cls, meth = target
            inst = _construct(cls, mod, log, label)
            if inst is None:
                continue
            func, offset = meth, 1
        tries: list[tuple[str, tuple, dict]] = []
        try:
            nparams = len(inspect.signature(func).parameters)
        except (TypeError, ValueError):
            nparams = None
        for lit in literals:
            if nparams is not None and len(lit["args"]) + offset == nparams:
                tries.append((f"literal {lit['source']}", tuple(lit["args"]), {}))
        s = synth_args(func, mod)
        if s:
            tries.append(("synthesized", s[0], s[1]))
        for how, args, kw in tries:
            try:
                t0 = time.perf_counter()
                if kind == "function":
                    result = func(*args, **kw)
                else:
                    result = func(inst, *args, **kw)
                ms = round((time.perf_counter() - t0) * 1000.0, 3)
                log.append({"candidate": label, "how": how, "ok": True, "ms": ms})
                return log, result
            except Exception as exc:  # noqa: BLE001 — profiler reports, never crashes
                log.append({
                    "candidate": label, "how": how, "ok": False,
                    "error": f"{type(exc).__name__}: {exc}"[:200],
                })
    return log, None


def walk(obj, path, out):
    if isinstance(obj, (bytes, bytearray)):
        out.append((path, "bytes", len(obj)))
    elif isinstance(obj, bool):
        out.append((path, "bool", 1))
    elif isinstance(obj, int):
        out.append((path, "int", 8))  # conservative; KoalaBear fits 4B
    elif isinstance(obj, float):
        out.append((path, "float", 8))
    elif isinstance(obj, str):
        out.append((path, "str", len(obj.encode("utf-8"))))
    elif dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        for f in dataclasses.fields(obj):
            walk(getattr(obj, f.name), f"{path}.{f.name}", out)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            walk(v, f"{path}[{k!r}]", out)
    elif isinstance(obj, (list, tuple)):
        out.append((path, f"seq[{len(obj)}]", 0))
        for i, v in enumerate(obj):
            walk(v, f"{path}[{i}]", out)
    elif obj is None:
        out.append((path, "none", 0))
    else:
        out.append((path, f"obj:{type(obj).__name__}", 0))


def top_component(path: str) -> str:
    if not path or path.startswith("["):
        return "<root>"
    seg = path.lstrip(".").split(".", 1)[0]
    return seg.split("[", 1)[0] or "<root>"


def aggregate(leaves):
    tops: dict[str, int] = {}
    for path, _kind, nbytes in leaves:
        key = top_component(path)
        tops[key] = tops.get(key, 0) + nbytes
    return dict(sorted(tops.items(), key=lambda kv: -kv[1]))


def structure_stats(leaves):
    kinds: dict[str, int] = {}
    depth = 0
    for path, kind, _ in leaves:
        kinds[kind] = kinds.get(kind, 0) + 1
        depth = max(depth, path.count("[") + path.count("."))
    return {
        "leaf_kinds": kinds,
        "max_depth": depth,
        "byte_leaves": sum(1 for _, k, _ in leaves if k == "bytes"),
    }


def try_verify(mod, result):
    for name in sorted(n for n in dir(mod) if not n.startswith("_")):
        obj = getattr(mod, name)
        fns = []
        if inspect.isfunction(obj) and re.search(r"verify|check", name, re.I):
            fns.append((name, obj))
        elif inspect.isclass(obj) and re.search(r"fri|proof|verif", name, re.I):
            for mname, mobj in inspect.getmembers(obj, inspect.isfunction):
                if not mname.startswith("_") and re.search(r"verify|check", mname, re.I):
                    fns.append((f"{name}.{mname}", mobj))
        for label, fn in fns:
            s = synth_args(fn, mod)
            if not s:
                continue
            args, kw = s
            try:
                t0 = time.perf_counter()
                out = fn(result, *args, **kw) if args else fn(result, **kw)
                return {
                    "entry": label, "ok": True,
                    "ms": round((time.perf_counter() - t0) * 1000.0, 3),
                    "repr": repr(out)[:200],
                }
            except Exception:  # noqa: BLE001 — best-effort probe, recorded not raised
                continue
    return {"entry": None, "ok": False}


def main() -> int:
    mod = load_module()
    rows = census(mod)
    literals = harvest_literal_calls()
    log, result = attempt(mod, literals)

    profile = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "module": mod.__name__,
        "mode": "PROFILED" if result is not None else "CENSUS-ONLY",
        "rust_binaries": sorted(
            p.name for p in RUST_TARGET.glob("kun_*") if p.is_file()
        ) if RUST_TARGET.is_dir() else [],
        "census": rows,
        "harvested_literal_calls": len(literals),
        "attempt_log": log,
    }

    if result is not None:
        leaves: list[tuple[str, str, int]] = []
        walk(result, "", leaves)
        comps = aggregate(leaves)
        total = sum(comps.values())
        profile["proof"] = {
            "type": type(result).__name__,
            "total_bytes_estimated": total,
            "note": "ints counted at 8B (conservative; KoalaBear fits 4B)",
            "components": [
                {"component": c, "bytes": b, "pct": round(100.0 * b / total, 1)}
                for c, b in comps.items()
            ],
            "structure": structure_stats(leaves),
        }
        profile["verify_attempt"] = try_verify(mod, result)

    BASELINE_PATH.parent.mkdir(parents=True, exist_ok=True)
    BASELINE_PATH.write_text(json.dumps(profile, indent=2, default=repr) + "\n")

    print(f"MODE: {profile['mode']}")
    print(f"CENSUS ENTRIES: {len(rows)}")
    print(f"LITERAL CALLS HARVESTED: {len(literals)}")
    print(f"RUST BINARIES: {', '.join(profile['rust_binaries']) or '(none)'}")
    if result is not None:
        print(f"PROOF TYPE: {profile['proof']['type']}")
        print(f"TOTAL BYTES (est): {profile['proof']['total_bytes_estimated']}")
        for c in profile["proof"]["components"]:
            print(f"  {c['component']:<28} {c['bytes']:>8}  {c['pct']:>5}%")
        va = profile.get("verify_attempt", {})
        print(f"VERIFY ATTEMPT: {va.get('entry')} ok={va.get('ok')}")
    else:
        print("No proof generated — census captured; M1 pins the entry point.")
    for entry in log:
        status = "ok" if entry.get("ok") else "FAIL"
        detail = entry.get("ms") or entry.get("error", "")
        print(f"  [{status}] {entry.get('candidate')} via {entry.get('how', '-')}: {detail}")
    print(f"BASELINE: {BASELINE_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
