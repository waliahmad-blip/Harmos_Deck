# Regression: apply_fixes must preserve CRLF while callers write \n.
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "scripts" / "apply_fixes.py"


def _apply(fixes, tmp_path):
    spec = tmp_path / "fixes.json"
    spec.write_text(json.dumps(fixes), encoding="utf-8")
    return subprocess.run([sys.executable, str(TOOL), "--fixes", str(spec), "--apply"], capture_output=True, text=True)


def test_crlf_preserved_with_lf_anchors(tmp_path):
    target = ROOT / "scripts" / "_crlf_probe.txt"
    target.write_bytes(b"a\r\nb\r\nc\r\n")
    try:
        res = _apply({"fixes": [{"id": "p", "type": "replace", "file": "scripts/_crlf_probe.txt", "find": "b\n", "replace": "B\n"}]}, tmp_path)
        assert res.returncode == 0, res.stdout + res.stderr
        assert target.read_bytes() == b"a\r\nB\r\nc\r\n"
    finally:
        target.unlink(missing_ok=True)
