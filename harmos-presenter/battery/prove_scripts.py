"""PROOF BATTERY - the three scripts (presenter files 30-32).

Offline by design: bash -n syntax, the usage guards (wrong
arg counts exit 2, named), verify_local's store probe against
a REAL synthetic store, the eval-set probe against the REAL
committed sets, and the wrapper-content checks (refresh and
run_eval actually invoked; no hardcoded hosts or models).
Exit 0 only on all-green.

Usage: python3 prove_scripts.py
"""
from __future__ import annotations

import importlib.util
import json
import stat
import subprocess
import sys
import tempfile
import types
from pathlib import Path

REPO = Path("/data/Omen/AI_Projects/Harmos AI")
PKG = REPO / "harmos-presenter"
SCRIPTS = PKG / "scripts"

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


def run(args, **kw):
    return subprocess.run(args, capture_output=True, text=True,
                          **kw)


ingest = SCRIPTS / "ingest_all.sh"
evalsh = SCRIPTS / "eval.sh"
verify = SCRIPTS / "verify_local.sh"

for script, label in ((ingest, "ingest_all"), (evalsh, "eval"),
                      (verify, "verify_local")):
    check(f"S1 {label}: exists, readable, bash -n clean",
          script.is_file()
          and run(["bash", "-n", str(script)]).returncode == 0)

r = run(["bash", str(ingest)])
check("S2 ingest_all: wrong args exit 2, usage named",
      r.returncode == 2 and "usage:" in r.stderr
      and "ingest_all.sh" in r.stderr)
r = run(["bash", str(evalsh)])
check("S3 eval: wrong args exit 2, usage named",
      r.returncode == 2 and "usage:" in r.stderr
      and "eval.sh" in r.stderr)
r = run(["bash", str(verify)])
check("S4 verify_local: wrong args exit 2, usage named",
      r.returncode == 2 and "usage:" in r.stderr
      and "verify_local.sh" in r.stderr)

body_i = ingest.read_text(encoding="utf-8")
body_e = evalsh.read_text(encoding="utf-8")
body_v = verify.read_text(encoding="utf-8")
# 2026-11-15: the wrappers used `python3 -m harmos_presenter.<mod>`, which
# fails ModuleNotFoundError (no directory on sys.path holds that package).
# They now go through the launcher's `run` subcommand, which binds the
# package and calls the committed module's main(). S5 asserts that path.
body_m = (PKG / "__main__.py").read_text(encoding="utf-8")
check("S5 the wrappers invoke the committed owners "
      "(refresh.py, run_eval.py) via the launcher - logic never duplicated",
      'python3 "$PKG_DIR" run corpus.refresh' in body_i
      and 'python3 "$PKG_DIR" run eval.run_eval' in body_e
      and '"corpus.refresh"' in body_m and '"eval.run_eval"' in body_m
      and "python3 -m harmos_presenter" not in body_i + body_e)
r = run(["python3", "-I", str(PKG), "run", "corpus.refresh", "--help"])
check("S5b the launcher resolves corpus.refresh (no ModuleNotFoundError)",
      r.returncode == 0 and "--store" in r.stdout, r.stderr[-200:])
r = run(["python3", "-I", str(PKG), "run", "eval.run_eval", "--help"])
check("S5c the launcher resolves eval.run_eval (no ModuleNotFoundError)",
      r.returncode == 0 and "--store" in r.stdout, r.stderr[-200:])
check("S6 no hardcoded hosts or models anywhere "
      "(every model/base-url is an explicit arg)",
      "127.0.0.1" not in body_i and "127.0.0.1" not in body_e
      and "noorix" not in body_i and "noorix" not in body_e
      and "noorix" not in body_v)

# 2026-11-15: since the launcher fix, eval.sh really reaches run_eval, so
# the store argument is opened. Run inside a temp dir so nothing is left
# in the caller's cwd, and assert the 8 args got PAST the wrapper's guard
# and the launcher: exit is not the usage code 2, no usage text, and no
# ModuleNotFoundError. The run then fails at the dummy gateway, as it must.
with tempfile.TemporaryDirectory() as s7_tmp:
    r = run(["bash", str(evalsh), "r", "s", "b", "e", "rr", "c",
             "i", "50"], cwd=s7_tmp)
check("S7 eval accepts the optional founder bars (8 args -> no "
      "usage error, launcher resolves run_eval)",
      r.returncode != 2 and "usage:" not in r.stderr
      and "ModuleNotFoundError" not in r.stderr
      and "run_eval.py" in r.stderr, r.stderr[-200:])

with tempfile.TemporaryDirectory() as tmp:
    store = Path(tmp) / "store" / "h.sqlite"
    store.parent.mkdir()
    sys.path.insert(0, str(REPO))

    def _pkg(n, p):
        m = types.ModuleType(n)
        m.__path__ = [str(p)]
        sys.modules[n] = m

    def _mod(n, r_):
        s = importlib.util.spec_from_file_location(n, PKG / r_)
        m = importlib.util.module_from_spec(s)
        sys.modules[n] = m
        s.loader.exec_module(m)
        return m

    _pkg("harmos_presenter", PKG)
    _pkg("harmos_presenter.corpus", PKG / "corpus")
    _pkg("harmos_presenter.corpus.ingest",
         PKG / "corpus" / "ingest")
    _mod("harmos_presenter.corpus.chunking", "corpus/chunking.py")
    store_mod = _mod("harmos_presenter.corpus.store",
                     "corpus/store.py")
    ingest_mod = _mod("harmos_presenter.corpus.ingest."
                      "load_ledger",
                      "corpus/ingest/load_ledger.py")
    Chunk = sys.modules["harmos_presenter.corpus.chunking"].Chunk
    conn = store_mod.open_store(store)
    chunks = ingest_mod.load_ledger(
        REPO / "HARMOS_MASTER_LEDGER_v1.6.md",
        ingest_date="2026-11-10")
    store_mod.upsert_chunks(
        conn, chunks,
        [[1.0, 0.0] + [0.0] * 10 for _ in chunks])
    conn.close()

    r = run(["bash", str(verify), str(REPO), str(store)])
    print(f"[obs] verify_local tail: {r.stdout.strip().splitlines()[-1] if r.stdout else ''!r} rc={r.returncode}")
    check("S8 verify_local runs green against a real synthetic "
          "store + the real eval sets",
          r.returncode == 0
          and "ALL GREEN" in r.stdout
          # 2026-11-15: was a hardcoded "chunks: 114"; the ledger grows,
          # so assert the count verify_local reads back equals the count
          # this script wrote into the store.
          and f"chunks: {len(chunks)}" in r.stdout,
          f"wrote {len(chunks)} chunks")

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)