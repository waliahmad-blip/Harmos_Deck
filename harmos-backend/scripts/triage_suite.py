#!/usr/bin/env python3
"""
HARMOS triage_suite.py (D24). The 20 reds are probably ~4 root causes. This
runs a suite (or parses saved output), clusters FAILED tests by error
signature, and prints clusters biggest-first. The AI then fixes CAUSES, not
symptoms.

Usage:
  .venv/bin/python scripts/triage_suite.py --target tests/test_sentinel_live.py
  .venv/bin/python scripts/triage_suite.py --parse saved_output.txt
Env used when running: PYTHONPATH=src + the CI-safe env vars (see below).
"""
from __future__ import annotations
import argparse, os, re, subprocess, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN_ENV = {
    **os.environ,
    "PYTHONPATH": "src",
    "HARMOS_PQC_PRIVATE_KEY": os.environ.get("HARMOS_PQC_PRIVATE_KEY") or __import__("secrets").token_hex(32),
    "SECRET_KEY": "ci-only-not-a-secret",
    "USE_SQLITE": "true",
    "SQLITE_PATH": "/tmp/triage.db",
}
FAILED_RE = re.compile(r"^FAILED\s+(\S+)\s+-\s+(.*)$")


def run_suite(target: str) -> str:
    cmd = [str(ROOT / ".venv/bin/pytest") if (ROOT / ".venv/bin/pytest").exists() else "pytest",
           target, "-q", "--tb=line", "-p", "no:warnings"]
    r = subprocess.run(cmd, cwd=ROOT, env=RUN_ENV, capture_output=True, text=True)
    return r.stdout + r.stderr


def parse(text: str):
    clusters: dict[str, list[str]] = defaultdict(list)
    total = passed = 0
    for ln in text.splitlines():
        m = FAILED_RE.match(ln.strip())
        if m:
            test, err = m.group(1), m.group(2)
            sig = re.sub(r"0x[0-9a-f]+", "0xX", err)          # pointer noise
            sig = re.sub(r"\d+", "N", sig)[:140]              # numbers vary per test
            clusters[sig].append(test)
    m = re.search(r"(\d+) failed,?\s+(\d+) passed", text)
    if m:
        total, passed = int(m.group(1)), int(m.group(2))
    return clusters, total, passed


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--target", help="pytest target, e.g. tests/test_sentinel_live.py")
    g.add_argument("--parse", type=Path, help="saved pytest output file")
    a = ap.parse_args()
    text = a.parse.read_text() if a.parse else run_suite(a.target)
    clusters, nfail, npass = parse(text)
    print("=" * 72)
    print(f"TRIAGE — {nfail} failed / {npass} passed — {len(clusters)} root-cause cluster(s)")
    print("=" * 72)
    for i, (sig, tests) in enumerate(sorted(clusters.items(), key=lambda kv: -len(kv[1])), 1):
        print(f"\nCLUSTER {i} — {len(tests)} test(s) share this signature:")
        print(f"  {sig}")
        for t in tests[:6]:
            print(f"    - {t}")
        if len(tests) > 6:
            print(f"    ... +{len(tests)-6} more")
    print(f"\nNEXT: fix {len(clusters)} cause(s), not {nfail} symptom(s). "
          f"Each cause = one fixes.json entry.")


if __name__ == "__main__":
    main()