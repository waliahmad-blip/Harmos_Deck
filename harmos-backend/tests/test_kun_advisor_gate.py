"""Pin the advisor gate: it must pass on the current tree.

If this goes red, some claim in the review draft no longer matches the code
or the arithmetic - fix the claim or the code, never the gate.
"""
from __future__ import annotations
import os
import pathlib
import subprocess
import sys

BACKEND = pathlib.Path(__file__).resolve().parents[1]
GATE = BACKEND / "dev" / "kun" / "advisor_gate.py"


def test_advisor_gate_passes():
    env = dict(os.environ)
    env["PYTHONPATH"] = str(BACKEND / "src")
    r = subprocess.run([sys.executable, str(GATE)], cwd=str(BACKEND),
                       capture_output=True, text=True, env=env, timeout=300)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-1000:]
    assert "checks passed" in r.stdout
