#!/usr/bin/env python3
"""Regenerate dev/kun/advisor_gate_record.json from a live run of advisor_gate.py.

Parses the gate's own stdout, never re-implements a check. Stamps the short commit and
the UTC time, writes atomically, and prints what it wrote.
"""
from __future__ import annotations

import datetime
import json
import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
REPO = BACKEND.parent
REC = BACKEND / "dev" / "kun" / "advisor_gate_record.json"
GATE = BACKEND / "dev" / "kun" / "advisor_gate.py"


def main() -> int:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(BACKEND / "src") + os.pathsep + env.get("PYTHONPATH", "")
    p = subprocess.run([sys.executable, str(GATE)], cwd=str(REPO), env=env,
                       capture_output=True, text=True, timeout=900)
    lines = p.stdout.splitlines()
    checks = []
    total = passed = None
    for line in lines:
        if line.startswith("PASS ") or line.startswith("FAIL "):
            status = "PASS" if line.startswith("PASS ") else "FAIL"
            body = line[5:]
            name, _, detail = body.partition(" :: ")
            checks.append({"id": str(len(checks) + 1), "name": name.strip(),
                           "status": status, "detail": detail.strip()})
        elif line.startswith("ADVISOR GATE:"):
            nums = line.split(":")[1].strip().split(" checks")[0].strip()
            a, _, b = nums.partition("/")
            passed, total = int(a), int(b)
    if not checks or total is None:
        print("GATE_PARSE_FAILED", p.stdout[-400:], p.stderr[-400:])
        return 2
    failed = sum(1 for c in checks if c["status"] == "FAIL")
    git = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=str(REPO),
                         capture_output=True, text=True)
    commit = git.stdout.strip() if git.returncode == 0 else "UNAVAILABLE"
    rec = {
        "ok": True,
        "status": "AVAILABLE",
        "commit": commit,
        "recorded_at_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_checks": total,
        "passed_checks": passed,
        "failed_checks": failed,
        "checks": checks,
    }
    tmp = REC.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(rec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(REC)
    print(f"[wrote] {REC.name} commit={commit} total={total} passed={passed} failed={failed} "
          f"parsed_checks={len(checks)} gate_rc={p.returncode}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
