"""Measure the recorded half of the PROOF panel and write status/proof_manifest.json.

Ledger D158 §7. Run it from the repo (the founder runs it before a deploy):
    harmos-backend/.venv/bin/python harmos-backend/scripts/build_proof_manifest.py

Every number is measured by this run; nothing is copied from a document:
  battery   every harmos-presenter/battery/prove_*.py (prove_dossier per dossier),
            exit code and its BATTERY line
  suite     the backend pytest run: passed / failed counts and exit code
  builder   harmos-builder HEAD, T3 name probe over its tracked files, and the
            four guard-script hashes against D156 §3
  wire_v2   the counts line of docs/collab/WIRE_V2_RULINGS_PREPARED.md
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
BACKEND = REPO / "harmos-backend"
BATTERY = REPO / "harmos-presenter" / "battery"
BUILDER = REPO.parent / "harmos-builder"
AGENT = Path.home() / "harmos-setup" / "agent"
D156_HASHES = {  # ledger D156 §3, SHA-512 first 32 hex
    "bundle_guard.py": "b6e0ba01e9c3c8359ee27fa5f2be3638",
    "snapshot_builder.sh": "a65f7360897bf2ac179db6d42e53f993",
    "test_bundle_guard.sh": "870725dacc3ac5b2884da0df78712ffa",
    "test_closure_drift.py": "108336afee7d04e68240474738148731",
}
T3_STEMS = ("merkle", "security", "verify", "provers", "circuits", "artifacts")


def run(cmd: list[str], cwd: Path | None = None, timeout: int = 900) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)


def battery() -> dict:
    scripts, passed = [], 0
    ledger = REPO / "HARMOS_MASTER_LEDGER_v1.6.md"
    for path in sorted(BATTERY.glob("prove_*.py")):
        if path.name == "prove_dossier.py":
            continue
        args = [str(ledger)] if path.name == "prove_load_ledger.py" else []
        r = run([sys.executable, "-I", str(path), *args], cwd=Path("/tmp"))
        line = next((ln for ln in r.stdout.splitlines()[::-1] if ln.startswith("BATTERY")), "")
        scripts.append({"script": path.name, "rc": r.returncode, "line": line[:80]})
        passed += r.returncode == 0
    dossiers = sorted((REPO / "docs" / "DOSSIERS").rglob("*.md"))
    d_pass = 0
    for d in dossiers:
        text = d.read_text(encoding="utf-8", errors="ignore")
        m = re.search(r"^\|\s*(?:Corpus\s+)?Tier\s*\|\s*([^|]+)\|", text, re.M | re.I)
        tier = (m.group(1).strip().lower().split(" ")[0] if m else "?")
        tier = "approved answers" if tier.startswith("approved") else tier
        d_pass += run([sys.executable, "-I", str(BATTERY / "prove_dossier.py"), str(d), tier]).returncode == 0
    return {"scripts_total": len(scripts), "scripts_exit_0": passed,
            "failing": [s for s in scripts if s["rc"] != 0],
            "dossiers_total": len(dossiers), "dossiers_pass": d_pass}


def suite() -> dict:
    r = run([str(BACKEND / ".venv" / "bin" / "pytest"), "-q", "-p", "no:cacheprovider"], cwd=BACKEND, timeout=1800)
    tail = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
    counts = {k: int(v) for v, k in re.findall(r"(\d+) (passed|failed|errors?|skipped)", tail)}
    return {"exit": r.returncode, "summary": tail, **counts}


def builder() -> dict:
    head = run(["git", "-C", str(BUILDER), "rev-parse", "HEAD"])
    files = run(["git", "-C", str(BUILDER), "ls-files"]).stdout.splitlines()
    t3 = [f for f in files if any(Path(f).stem.lower() == s or f"/{s}/" in f"/{f.lower()}"
                                  for s in T3_STEMS) and f.lower().endswith((".py", ".rs", ".json", ".onnx", ".sol"))]
    hashes = {}
    for name, recorded in D156_HASHES.items():
        p = AGENT / name
        now = hashlib.sha512(p.read_bytes()).hexdigest()[:32] if p.is_file() else None
        hashes[name] = {"recorded": recorded, "now": now, "match": now == recorded}
    return {"head": head.stdout.strip() if head.returncode == 0 else None, "tracked_files": len(files),
            "t3_named_files": len(t3), "t3_status": "T3_ABSENT" if not t3 else "T3_PRESENT",
            "guard_hashes": hashes,
            "c21_lift": "covered by D156 §3" if all(h["match"] for h in hashes.values())
            else "SUSPENDED (D156 §7b): a hashed script changed; re-review, battery and negative guard must be recorded"}


def wire_v2() -> dict:
    text = (REPO / "docs" / "collab" / "WIRE_V2_RULINGS_PREPARED.md").read_text(encoding="utf-8")
    s9 = re.search(r"Section 9 \((\d+) items\): READ-CLOSED (\d+), PREPARED (\d+), NEEDS (\d+)", text)
    dr = re.search(r"D-rulings \((\d+)\): PREPARED (\d+), NEEDS (\d+)", text)
    return {"section9": dict(zip(("items", "read_closed", "prepared", "needs"), map(int, s9.groups()))) if s9 else None,
            "rulings": dict(zip(("total", "prepared", "needs"), map(int, dr.groups()))) if dr else None,
            "rulings_recorded_with_ledger_d_number": 0, "frozen": False}


def main() -> int:
    out = {"generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "battery": battery(), "suite": suite(), "builder": builder(), "wire_v2": wire_v2()}
    target = BACKEND / "status" / "proof_manifest.json"
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: (v if k == "generated_at" else {kk: vv for kk, vv in v.items() if kk != "failing"})
                      for k, v in out.items()}, indent=1)[:2000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
