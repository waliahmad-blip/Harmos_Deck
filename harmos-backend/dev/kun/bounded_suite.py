"""3.1 - bounded-memory test runner: one pytest file per process, under RLIMIT_AS.

Rationale: a single test file that allocates gigabytes (the old ext_field11
import bug, 17 GB) should fail as THAT FILE, not take the whole run down.

Usage:
    python dev/kun/bounded_suite.py [--limit-mb 4096] [--json] tests/foo.py ...
"""
from __future__ import annotations

import argparse
import json
import resource
import subprocess
import sys
import time

DEFAULT_LIMIT_MB = 4096
DEFAULT_TIMEOUT = 600


def _preexec(limit_bytes):
    def pre():
        resource.setrlimit(resource.RLIMIT_AS, (limit_bytes, limit_bytes))
    return pre


def run_one(python, path, limit_mb=DEFAULT_LIMIT_MB, timeout=DEFAULT_TIMEOUT):
    t0 = time.time()
    try:
        r = subprocess.run([python, "-m", "pytest", "-q", "--tb=line", path],
                           capture_output=True, text=True, timeout=timeout,
                           preexec_fn=_preexec(limit_mb * 1024 * 1024))
        rc = r.returncode
        tail = ((r.stdout or "") + (r.stderr or ""))[-500:]
    except subprocess.TimeoutExpired:
        rc, tail = 124, "timeout after %ss" % timeout
    return {"path": path, "rc": rc, "ok": rc == 0,
            "seconds": round(time.time() - t0, 2), "tail": tail}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--limit-mb", type=int, default=DEFAULT_LIMIT_MB)
    ap.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("paths", nargs="+")
    a = ap.parse_args(argv)
    rows = [run_one(a.python, p, a.limit_mb, a.timeout) for p in a.paths]
    if a.json:
        print(json.dumps(rows, indent=2))
    else:
        for r in rows:
            print("%s %s %.2fs rc=%s" % ("PASS" if r["ok"] else "FAIL",
                                         r["path"], r["seconds"], r["rc"]))
    return 0 if all(r["ok"] for r in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
