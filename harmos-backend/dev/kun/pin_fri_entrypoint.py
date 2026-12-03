#!/usr/bin/env python3
"""B3-M1 — pin the profiler to the real FRI entry point.

Extends profile_fri_proof.py (reused via sys.modules — trap bank: dual
module instances break isinstance) with two strategies:

  A. fixture replay — import the KUN test modules, call their no-arg
     builder helpers, pool the returned values, and replay them against
     every prove-shaped callable in harmos.lib.kun.fri.
  B. dataclass config — instantiate every fully-defaulted config-shaped
     dataclass in the module and feed it to matching callables.

On success the persistent baseline dev/kun/b3_baseline.json is upgraded
to mode PROFILED with a real byte table and a verify round-trip attempt.
All loops are capped — no O(sqrt(delta)) hangs (trap bank).
"""
from __future__ import annotations

import dataclasses
import importlib
import inspect
import json
import re
import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
for p in (str(BACKEND / "dev" / "kun"), str(BACKEND / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)

import profile_fri_proof as pfp  # noqa: E402 — reused, never re-imported fresh

BASELINE_PATH = BACKEND / "dev" / "kun" / "b3_baseline.json"
MAX_POOL = 6
MAX_COMBOS_PER_CALLABLE = 24
MAX_TEST_MODULES = 12


def pool_from_tests(tests_dir: Path) -> list[tuple[str, object]]:
    """Collect values from no-arg builder helpers in KUN test modules."""
    pool: list[tuple[str, object]] = []
    candidates = sorted(
        p for p in tests_dir.glob("test_kun_*.py")
        if re.search(r"fri|proof|commit|fourteen|section", p.name)
    )[:MAX_TEST_MODULES]
    for path in candidates:
        try:
            mod = importlib.import_module(path.stem)
        except Exception as exc:  # noqa: BLE001 — a test module that will not import is recorded, not fatal
            pool.append((f"<import-fail {path.stem}>", f"{type(exc).__name__}"))
            continue
        for name, obj in sorted(vars(mod).items()):
            if name.startswith("_") or not inspect.isfunction(obj):
                continue
            if not re.match(r"(make|build|poly|fixture|sample|gen)", name):
                continue
            try:
                val = obj()
            except TypeError:
                continue
            except Exception as exc:  # noqa: BLE001 — helper blew up; record and move on
                pool.append((f"{path.stem}.{name}", f"{type(exc).__name__}: {exc}"[:80]))
                continue
            pool.append((f"{path.stem}.{name}", val))
            if len([p for p in pool]) >= MAX_POOL:
                return pool
    return pool


def usable_values(pool) -> list[object]:
    return [v for _src, v in pool if not isinstance(v, str)]


def defaulted_config_dataclasses(mod) -> list[tuple[str, type]]:
    out = []
    for name in sorted(n for n in dir(mod) if not n.startswith("_")):
        obj = getattr(mod, name)
        if not (inspect.isclass(obj) and dataclasses.is_dataclass(obj)):
            continue
        if not re.search(r"config|param|option|setting|proof|challenge", name, re.I):
            continue
        fields = dataclasses.fields(obj)
        if not fields:
            continue
        if all(
            f.default is not dataclasses.MISSING or f.default_factory is not dataclasses.MISSING
            for f in fields
        ):
            out.append((name, obj))
    return out


def prove_shaped_callables(mod):
    out = []
    for name in sorted(n for n in dir(mod) if not n.startswith("_")):
        obj = getattr(mod, name)
        if inspect.isfunction(obj) and re.search(r"prove|commit|build|open", name, re.I):
            out.append((name, "function", obj, None))
        elif inspect.isclass(obj) and re.search(r"fri|proof|prover", name, re.I):
            for mname, mobj in inspect.getmembers(obj, inspect.isfunction):
                if mname.startswith("_"):
                    continue
                if re.search(r"prove|build|open|fold|commit", mname, re.I):
                    out.append((f"{name}.{mname}", "method", mobj, obj))
    return out


def _combos(values: list[object], arity: int, cap: int):
    """Deterministic ordered combinations (with repetition) of pool values, capped."""
    count = 0
    n = len(values)
    if n == 0 or arity > 3:
        return
    if arity == 1:
        for a in values:
            if count >= cap:
                return
            yield (a,)
            count += 1
        return
    for a in values:
        for b in values:
            if count >= cap:
                return
            if arity == 2:
                yield (a, b)
            else:
                for c in values:
                    if count >= cap:
                        return
                    yield (a, b, c)
                    count += 1
            count += 1


def _invoke(label, kind, func, cls, args, log):
    try:
        if kind == "function":
            result = func(*args)
        else:
            inst = cls()
            result = func(inst, *args)
        return result
    except Exception as exc:  # noqa: BLE001 — recorded, never raised
        log.append({"candidate": label, "args": [repr(a)[:60] for a in args],
                    "ok": False, "error": f"{type(exc).__name__}: {exc}"[:160]})
        return None


def attempt_pin(mod, pool):
    log: list[dict] = []
    values = usable_values(pool)
    cfgs = defaulted_config_dataclasses(mod)
    for cname, ccls in cfgs:
        try:
            cfg = ccls()
        except Exception as exc:  # noqa: BLE001
            log.append({"candidate": cname, "how": "dataclass()", "ok": False,
                        "error": f"{type(exc).__name__}: {exc}"[:160]})
            continue
        for label, kind, func, cls in prove_shaped_callables(mod):
            try:
                arity = len([
                    p for p in inspect.signature(func).parameters.values()
                    if p.name not in ("self", "cls")
                    and p.kind not in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD)
                ])
            except (TypeError, ValueError):
                arity = 1
            if arity == 0:
                res = _invoke(f"{label}[cfg={cname}]", kind, func, cls, (), log)
                if res is not None:
                    log.append({"candidate": f"{label}[cfg={cname}]", "how": "no-arg", "ok": True})
                    return log, res
            elif arity <= 3:
                for args in _combos([cfg, *values], arity, MAX_COMBOS_PER_CALLABLE):
                    res = _invoke(f"{label}[cfg={cname}]", kind, func, cls, args, log)
                    if res is not None:
                        log.append({"candidate": f"{label}[cfg={cname}]",
                                    "how": f"cfg+pool arity={arity}", "ok": True})
                        return log, res
    # strategy A without configs: raw pool replay
    for label, kind, func, cls in prove_shaped_callables(mod):
        try:
            arity = len([
                p for p in inspect.signature(func).parameters.values()
                if p.name not in ("self", "cls")
                and p.kind not in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD)
            ])
        except (TypeError, ValueError):
            continue
        if 1 <= arity <= 3:
            for args in _combos(values, arity, MAX_COMBOS_PER_CALLABLE):
                res = _invoke(label, kind, func, cls, args, log)
                if res is not None:
                    log.append({"candidate": label, "how": f"pool arity={arity}", "ok": True})
                    return log, res
    return log, None


def main() -> int:
    mod = pfp.load_module()
    pool = pool_from_tests(BACKEND / "tests")
    log, result = attempt_pin(mod, pool)

    profile: dict = {}
    if BASELINE_PATH.exists():
        try:
            profile = json.loads(BASELINE_PATH.read_text())
        except json.JSONDecodeError:
            profile = {}
    profile.setdefault("module", mod.__name__)
    profile["pin"] = {
        "ran_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "pool": [(src, repr(v)[:120]) for src, v in pool],
        "configs_found": [n for n, _ in defaulted_config_dataclasses(mod)],
        "log": log[-40:],
    }

    if result is not None:
        leaves: list[tuple[str, str, int]] = []
        pfp.walk(result, "", leaves)
        comps = pfp.aggregate(leaves)
        total = sum(comps.values())
        profile["mode"] = "PROFILED"
        profile["proof"] = {
            "type": type(result).__name__,
            "total_bytes_estimated": total,
            "note": "ints counted at 8B (conservative; KoalaBear fits 4B)",
            "components": [
                {"component": c, "bytes": b, "pct": round(100.0 * b / total, 1)}
                for c, b in comps.items()
            ],
            "structure": pfp.structure_stats(leaves),
        }
        profile["verify_attempt"] = pfp.try_verify(mod, result)

    BASELINE_PATH.parent.mkdir(parents=True, exist_ok=True)
    BASELINE_PATH.write_text(json.dumps(profile, indent=2, default=repr) + "\n")

    print(f"PIN MODE: {profile.get('mode', 'CENSUS-ONLY')}")
    print(f"POOL SIZE: {len(pool)}  CONFIGS: {len(profile['pin']['configs_found'])}")
    if result is not None:
        print(f"PROOF TYPE: {profile['proof']['type']}  TOTAL BYTES: {total}")
        for c in profile["proof"]["components"]:
            print(f"  {c['component']:<28} {c['bytes']:>8}  {c['pct']:>5}%")
        va = profile.get("verify_attempt", {})
        print(f"VERIFY ROUND-TRIP: {va.get('entry')} ok={va.get('ok')}")
    else:
        print("Pin did not produce a proof — log records every refusal.")
    for entry in log[-10:]:
        status = "ok" if entry.get("ok") else "FAIL"
        detail = entry.get("how") or entry.get("error", "")
        print(f"  [{status}] {entry.get('candidate')}: {detail}")
    print(f"BASELINE: {BASELINE_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
