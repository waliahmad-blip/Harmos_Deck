#!/usr/bin/env python3
"""HARMOS wire_audit.py (D28) — WIRED / DEAD-BACKEND / DEAD-FRONTEND.

Backend HTTP surface comes from the OpenAPI schema, so router prefixes,
multi-line decorators and import aliases cannot be missed. Websocket routes
never reach that schema, so they are read from the decorators in
api/v1/websocket.py and mounted under the same /v1 prefix.

Frontend side reads the api client modules only, with comments stripped
first: the route table in api.ts is documentation, and counting it as
wiring is how this report used to lie.

Requires HARMOS_PQC_PRIVATE_KEY because importing the app builds the signer.
"""
from __future__ import annotations

import re
import sys
import time
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT = BACKEND_ROOT.parent
FRONTEND_LIB = PROJECT / "harmos-frontend-v2" / "src" / "lib"
REPORTS = BACKEND_ROOT / "reports"
WS_SOURCE = BACKEND_ROOT / "src" / "harmos" / "api" / "v1" / "websocket.py"
API_PREFIX = "/v1"

# A URL literal runs to whitespace or a quote. The old class stopped at '(',
# which cut ${encodeURIComponent(id)} in half and dropped the rest of the
# path — every mid-path parameter route read as dead.
URL = re.compile(r"/v1/[^\s\"'`]*")
WS_DECORATOR = re.compile(r"@router\.websocket\(\s*[\"']([^\"']+)[\"']")


def strip_comments(src: str) -> str:
    """Drop block and line comments.

    Assumes no string literal in the client contains '/*' or starts a line
    with '//'. True for api.ts as of this writing — every '/*' hit there is
    a real comment. If that ever stops being true the audit under-reports,
    which is the safe direction for a report.
    """
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return "\n".join(l for l in src.splitlines() if not l.lstrip().startswith("//"))


def _interp(s: str, i: int) -> tuple[str, int]:
    depth, j = 1, i + 2
    while j < len(s) and depth:
        if s[j] == "{":
            depth += 1
        elif s[j] == "}":
            depth -= 1
        j += 1
    return s[i + 2:j - 1], j


def normalise(url: str) -> str:
    """Reduce a client URL to the shape the OpenAPI schema uses.

    ${encodeURIComponent(x)} -> {p}. A query builder is dropped outright:
    qs() returns '?k=v' and no route path contains it.
    """
    out: list[str] = []
    i = 0
    while i < len(url):
        if url.startswith("${", i):
            body, i = _interp(url, i)
            if not (body.lstrip().startswith("qs(") or "?" in body or "&" in body):
                out.append("{p}")
        else:
            out.append(url[i])
            i += 1
    url = "".join(out).split("?")[0].rstrip("/")
    # A query string interpolated by name (${q}, ${query}) is not a path
    # parameter. A real one is always its own segment, so a glued trailing
    # {p} is a query suffix and comes off.
    segs = [s[:-3] if s.endswith("{p}") and s != "{p}" else s for s in url.split("/")]
    return "/".join(segs).rstrip("/")


def to_regex(path: str) -> re.Pattern[str]:
    parts = []
    for seg in path.strip("/").split("/"):
        if seg.startswith("{") or seg == "*" or seg.startswith("$"):
            parts.append("[^/]+")
        else:
            parts.append(re.escape(seg))
    return re.compile("^/" + "/".join(parts) + "$")


def backend_paths() -> list[str]:
    sys.path.insert(0, str(BACKEND_ROOT / "src"))
    from harmos.main import app

    return sorted(app.openapi()["paths"])


def backend_streams() -> list[str]:
    if not WS_SOURCE.exists():
        return []
    text = WS_SOURCE.read_text(encoding="utf-8", errors="replace")
    return sorted(API_PREFIX + p for p in WS_DECORATOR.findall(text))


def frontend_calls() -> set[str]:
    calls: set[str] = set()
    files = sorted(FRONTEND_LIB.glob("api.ts")) + sorted(FRONTEND_LIB.glob("*.api.ts"))
    for path in files:
        text = strip_comments(path.read_text(encoding="utf-8", errors="replace"))
        for match in URL.finditer(text):
            url = normalise(match.group(0))
            if url:
                calls.add(url)
    return calls


def main() -> int:
    backend = backend_paths()
    streams = backend_streams()
    frontend = frontend_calls()
    b_re = [to_regex(p) for p in backend]
    f_re = [to_regex(c) for c in frontend]

    wired = [p for p in backend if any(r.match(p) for r in f_re)]
    dead_backend = [p for p in backend if p not in wired]
    s_re = [to_regex(s) for s in streams]
    dead_frontend = [c for c in sorted(frontend)
                     if not any(r.match(c) for r in b_re + s_re)]
    wired_streams = [s for s in streams if any(r.match(s) for r in f_re)]
    dead_streams = [s for s in streams if s not in wired_streams]

    lines = ["=" * 76, "HARMOS WIRE AUDIT — " + time.strftime("%Y-%m-%d %H:%M"), "=" * 76,
             "backend routes: %d | backend streams: %d | frontend calls: %d"
             % (len(backend), len(streams), len(frontend)),
             "--- WIRED (" + str(len(wired)) + ") ---"]
    lines += ["  " + p for p in wired]
    lines += ["--- WIRED STREAMS (" + str(len(wired_streams)) + ") ---"]
    lines += ["  " + s for s in wired_streams]
    lines += ["--- DEAD STREAMS (" + str(len(dead_streams)) + ") ---"]
    lines += ["  " + s for s in dead_streams]
    lines += ["--- DEAD-BACKEND: routes with no UI caller (" + str(len(dead_backend)) + ") ---"]
    lines += ["  " + p for p in dead_backend]
    lines += ["--- DEAD-FRONTEND: UI calls with no backend route (" + str(len(dead_frontend)) + ") ---"]
    lines += ["  " + c for c in dead_frontend]
    lines += ["VERDICT RULES: DEAD-FRONTEND must be ZERO or labeled PRE-PRODUCTION.",
              "DEAD-BACKEND rows get classified by a HUMAN: RBAC-kill | Stage 6/7 feature | bug.",
              "CAVEAT: the client side matches literal /v1/ strings only. A wrapper that",
              "builds its URL from a variable is invisible here, so a DEAD-BACKEND row",
              "means 'no literal caller', NOT 'no caller'. Classify with that in mind."]

    report = "\n".join(lines)
    REPORTS.mkdir(exist_ok=True)
    out = REPORTS / ("wire_audit_" + time.strftime("%Y%m%d-%H%M%S") + ".txt")
    out.write_text(report, encoding="utf-8")
    print(report)
    print("report saved: " + str(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
