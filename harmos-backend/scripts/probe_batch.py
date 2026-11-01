#!/usr/bin/env python3
"""
HARMOS probe_batch.py — hardened batch probe engine.
Ledger D24, D29, D30. Addresses Red-Team targets 5.1, 5.4, and safe DB isolation.

INVARIANTS ENFORCED:
  1. Sandboxed Execution: cmd probes run with CI-safe env pointing to /tmp/probe.db.
  2. Stderr Transparency: Captures and distinguishes exit codes from missing commands.
  3. Space-Safe Paths: Resolves paths dynamically against repository root.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_SED_LINES = 100
MAX_CMD_LINES = 60

# CI-safe environment preventing probes from modifying live harmos.db
SAFE_RUN_ENV = {
    **os.environ,
    "PYTHONPATH": "src",
    "HARMOS_PQC_PRIVATE_KEY": os.environ.get("HARMOS_PQC_PRIVATE_KEY") or "0" * 64,
    "SECRET_KEY": "ci-only-not-a-secret",
    "USE_SQLITE": "true",
    "SQLITE_PATH": "/tmp/probe.db",
}


def probe_sed(p: dict) -> list[str]:
    f = ROOT / p["file"]
    if not f.exists():
        return [f"[{p['id']}] FILE NOT FOUND: {p['file']}"]
    lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
    a = max(1, int(p.get("start", 1)))
    b = min(len(lines), int(p.get("end", len(lines))))
    out = [f"[{p['id']}] sed {p['file']}:{a}-{b} ({b - a + 1} lines)"]
    for n in range(a - 1, b):
        if len(out) > MAX_SED_LINES:
            out.append("  ... (truncated output — specify a narrower line range)")
            break
        out.append(f"{n + 1:6d}| {lines[n]}")
    return out


def probe_grep(p: dict) -> list[str]:
    pattern = p.get("pattern", "")
    out = [f"[{p['id']}] grep {pattern!r}"]
    try:
        pat = re.compile(pattern)
    except re.error as e:
        return [f"[{p['id']}] INVALID REGEX PATTERN: {e}"]

    for rel in p.get("files", []):
        f = ROOT / rel
        if not f.exists():
            out.append(f"  {rel}: NOT FOUND")
            continue
        hits = 0
        lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
        for n, ln in enumerate(lines, 1):
            if pat.search(ln):
                hits += 1
                out.append(f"  {rel}:{n}: {ln.strip()[:160]}")
                if hits >= 25:
                    out.append(f"  {rel}: ... (hit limit capped at 25)")
                    break
        if not hits:
            out.append(f"  {rel}: 0 hits")
    return out


def probe_cmd(p: dict) -> list[str]:
    cmd_str = p.get("command", "")
    out = [f"[{p['id']}] $ {cmd_str}"]
    try:
        r = subprocess.run(
            cmd_str,
            shell=True,
            cwd=ROOT,
            env=SAFE_RUN_ENV,
            capture_output=True,
            text=True,
            timeout=120,
        )
        combined = []
        if r.stdout.strip():
            combined.extend(r.stdout.splitlines())
        if r.stderr.strip():
            combined.append("[stderr]")
            combined.extend(r.stderr.splitlines())

        out.extend(combined[:MAX_CMD_LINES] or ["  (no output produced)"])
        if len(combined) > MAX_CMD_LINES:
            out.append(f"  ... ({len(combined)} lines total — truncated summary)")
        out.append(f"  exit_code={r.returncode}")
    except subprocess.TimeoutExpired:
        out.append("  [ERROR] Command timed out after 120 seconds")
    except Exception as e:
        out.append(f"  [ERROR] Subprocess launch failed: {type(e).__name__}: {e}")
    return out


def main():
    ap = argparse.ArgumentParser(description="Harmos Safe Batch Probe Engine")
    ap.add_argument("--config", required=True, type=Path)
    args = ap.parse_args()

    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    probes = cfg.get("probes", [])
    if not probes:
        sys.exit("ABORT: Probe configuration file contains no probes.")

    reports_dir = ROOT / "reports"
    reports_dir.mkdir(exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    report = [f"HARMOS PROBE REPORT {stamp} — {len(probes)} probe(s)", "=" * 76]

    for p in probes:
        report.append("")
        kind = p.get("kind")
        try:
            if kind == "sed":
                report.extend(probe_sed(p))
            elif kind == "grep":
                report.extend(probe_grep(p))
            elif kind == "cmd":
                report.extend(probe_cmd(p))
            else:
                report.append(f"[{p.get('id')}] UNRECOGNIZED PROBE KIND: {kind}")
        except Exception as e:
            report.append(f"[{p.get('id')}] PROBE ERROR: {type(e).__name__}: {e}")

    body = "\n".join(report)
    report_file = reports_dir / f"probe_report_{stamp}.txt"
    report_file.write_text(body, encoding="utf-8")
    print(body)
    print(f"\nReport written to: {report_file}")


if __name__ == "__main__":
    main()