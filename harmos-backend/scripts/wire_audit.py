#!/usr/bin/env python3
"""
HARMOS wire_audit.py (D28). Answers three questions no order ever asked:
  1. WIRED         — backend endpoints that have a frontend caller
  2. DEAD-BACKEND  — backend routes no UI ever calls (candidates: RBAC-kill
                     or Stage 6/7 features — a HUMAN classifies each row)
  3. DEAD-FRONTEND— UI calls with NO backend route (the /v1/agent/chat
                     silent-200 disease class; must be ZERO or explicitly
                     labeled PRE-PRODUCTION)
Static analysis only — no server needed. Output: report + console.
Usage: .venv/bin/python scripts/wire_audit.py
       (--backend/--frontend override roots if needed)
"""
from __future__ import annotations
import argparse, re, time
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT = BACKEND_ROOT.parents[0]
DEC = re.compile(r'@(?:\w+\.)(get|post|put|delete|patch)\(\s*["\']([^"\']*)["\']')
INCL = re.compile(r'include_router\(\s*(\w+)\s*(?:,[^)]*prefix\s*=\s*["\']([^"\']*)["\'])?[^)]*\)')
LOCAL_PREFIX = re.compile(r'APIRouter\(\s*(?:[^)]*prefix\s*=\s*["\']([^"\']*)["\'])?')
CALL = re.compile(r'''["'`]([^"'`\s]*?/(?:v1|api)[^"'`\s]*|/[^"'`\s]{2,})["'`]''')
WS = re.compile(r'/v1/ws|websocket|socket')
WILD = '/*'


def backend_routes(api_dir: Path) -> dict[str, list[str]]:
    routes: dict[str, list[str]] = {}
    files = {f: f.read_text(encoding="utf-8", errors="replace") for f in api_dir.glob("*.py")}
    router_py = next((f for f in files if f.name == "router.py"), None)
    prefix_map: dict[str, str] = {}
    if router_py:
        for m in INCL.finditer(files[router_py]):
            prefix_map[m.group(1)] = m.group(2) or ""
    for f, text in files.items():
        if f.name == "router.py":
            continue
        local = LOCAL_PREFIX.search(text)
        local_prefix = (local.group(1) or "") if local else ""
        for name, incl_prefix in prefix_map.items():
            if re.search(rf'\b{name}\b', text) and re.search(rf'{name}\s*=\s*APIRouter', text):
                for m in DEC.finditer(text):
                    path = (incl_prefix or "/v1") + "/" + local_prefix.strip("/") + "/" + m.group(2).strip("/")
                    path = re.sub(r'/{2,}', '/', path)
                    routes.setdefault(path, []).append(f"{f.name}:{m.group(1).upper()}")
    return routes


def frontend_calls(fe_src: Path) -> set[str]:
    calls: set[str] = set()
    for f in list(fe_src.rglob("*.ts")) + list(fe_src.rglob("*.svelte")) + list(fe_src.rglob("*.js")):
        text = f.read_text(encoding="utf-8", errors="replace")
        for m in CALL.finditer(text):
            u = m.group(1)
            if WS.search(u) or u.endswith(('.css', '.png', '.jpg', '.svg', '.woff2', '.webmanifest')):
                continue
            u = re.sub(r'\$\{[^}]*\}', WILD, u)          # template literal -> wildcard
            u = u.split('?')[0].rstrip('/') or '/'
            calls.add(u)
    return calls


def matches(call: str, route: str) -> bool:
    if call == route:
        return True
    c_parts, r_parts = call.split('/'), route.split('/')
    if len(c_parts) != len(r_parts):
        return False
    return all(c == r or c == WILD for c, r in zip(c_parts, r_parts))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", type=Path, default=BACKEND_ROOT / "src/harmos/api/v1")
    ap.add_argument("--frontend", type=Path, default=PROJECT / "harmos-frontend-v2/src")
    a = ap.parse_args()
    routes = backend_routes(a.backend)
    calls = frontend_calls(a.frontend) if a.frontend.exists() else set()
    wired, dead_b, dead_f = [], [], list(routes)
    for c in sorted(calls):
        hit = next((r for r in routes if matches(c, r)), None)
        if hit:
            wired.append((c, hit))
            if hit in dead_f:
                dead_f.remove(hit)
        else:
            dead_f_check = None
            dead_f.append(c) if not hit else None
    report = [
        "=" * 76, f"HARMOS WIRE AUDIT — {time.strftime('%Y-%m-%d %H:%M')}", "=" * 76,
        f"backend routes: {len(routes)} | frontend calls: {len(calls)}",
        f"\n--- WIRED ({len(wired)}) ---"]
    report += [f"  {c}  ->  {r}" for c, r in wired]
    report.append(f"\n--- DEAD-BACKEND: routes with no UI caller ({len([r for r in dead_b if r in routes])}) ---")
    for r in routes:
        if r not in [w[1] for w in wired]:
            report.append(f"  {r}  [{','.join(routes[r])}]")
    report.append(f"\n--- DEAD-FRONTEND: UI calls with no backend route ({len([c for c in calls if c not in [w[0] for w in wired]])}) ---")
    for c in sorted(calls):
        if c not in [w[0] for w in wired]:
            report.append(f"  {c}")
    report.append("\nVERDICT RULES: DEAD-FRONTEND must be ZERO or labeled PRE-PRODUCTION.")
    report.append("DEAD-BACKEND rows get classified by a HUMAN: RBAC-kill | Stage 6/7 feature | bug.")
    body = "\n".join(report)
    (BACKEND_ROOT / "reports").mkdir(exist_ok=True)
    out = BACKEND_ROOT / "reports" / f"wire_audit_{time.strftime('%Y%m%d-%H%M%S')}.txt"
    out.write_text(body, encoding="utf-8")
    print(body, f"\nreport saved: {out}")


if __name__ == "__main__":
    main()