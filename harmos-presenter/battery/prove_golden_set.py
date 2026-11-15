"""PROOF BATTERY - eval/golden_set.jsonl (presenter file 26).

The anti-hallucination locks, mechanical:
LOCK 1: 100 lines, each valid JSON, ids unique, fields complete.
LOCK 2: every expected_uid exists in the LIVE 628-chunk census
  (all ten loaders run; an invented citation cannot pass).
LOCK 3: every expected_term appears in the cited chunk's own
  text (question, uid, content must agree).
Exit 0 only on all-green. Runs the real loaders; NO network.

Usage: python3 prove_golden_set.py
"""
from __future__ import annotations

import importlib.util
import json
import sys
import types
from pathlib import Path

REPO = Path("/data/Omen/AI_Projects/Harmos AI")
PKG = REPO / "harmos-presenter"
STAMP = "2026-11-10"
GOLDEN = PKG / "eval" / "golden_set.jsonl"


def _pkg(name, path):
    mod = types.ModuleType(name)
    mod.__path__ = [str(path)]
    sys.modules[name] = mod
    return mod


def _mod(name, relpath):
    spec = importlib.util.spec_from_file_location(name, PKG / relpath)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_pkg("harmos_presenter", PKG)
_pkg("harmos_presenter.corpus", PKG / "corpus")
_pkg("harmos_presenter.corpus.ingest", PKG / "corpus" / "ingest")
_mod("harmos_presenter.corpus.chunking", "corpus/chunking.py")

ingest = sys.modules["harmos_presenter.corpus.ingest"]
_mod("harmos_presenter.corpus.ingest.load_ledger",
     "corpus/ingest/load_ledger.py")
_mod("harmos_presenter.corpus.ingest.load_blueprint",
     "corpus/ingest/load_blueprint.py")
_mod("harmos_presenter.corpus.ingest.load_deck",
     "corpus/ingest/load_deck.py")
_mod("harmos_presenter.corpus.ingest.load_audit",
     "corpus/ingest/load_audit.py")
_mod("harmos_presenter.corpus.ingest.load_competitors",
     "corpus/ingest/load_competitors.py")
_mod("harmos_presenter.corpus.ingest.load_tech_notes",
     "corpus/ingest/load_tech_notes.py")
_mod("harmos_presenter.corpus.ingest.load_approved_answers",
     "corpus/ingest/load_approved_answers.py")
_mod("harmos_presenter.corpus.ingest.load_market_data",
     "corpus/ingest/load_market_data.py")
_mod("harmos_presenter.corpus.ingest.load_domain_glossary",
     "corpus/ingest/load_domain_glossary.py")
_mod("harmos_presenter.corpus.ingest.load_scientific_canon",
     "corpus/ingest/load_scientific_canon.py")

DOSSIERS = REPO / "docs" / "DOSSIERS"
CHUNKS = []
CHUNKS += sys.modules[
    "harmos_presenter.corpus.ingest.load_ledger"].load_ledger(
    REPO / "HARMOS_MASTER_LEDGER_v1.6.md", ingest_date=STAMP)
CHUNKS += sys.modules[
    "harmos_presenter.corpus.ingest.load_blueprint"].load_blueprint(
    REPO / "docs" / "BLUEPRINT.v2.md", ingest_date=STAMP)
CHUNKS += sys.modules[
    "harmos_presenter.corpus.ingest.load_deck"].load_deck(
    REPO / "harmos-pitch" / "pitch-deck.md", ingest_date=STAMP)
CHUNKS += sys.modules[
    "harmos_presenter.corpus.ingest.load_audit"].load_audit(
    REPO, ingest_date=STAMP)
CHUNKS += sys.modules[
    "harmos_presenter.corpus.ingest.load_competitors"
].load_competitors(
    DOSSIERS / "market" / "competitors-2027", ingest_date=STAMP)
CHUNKS += sys.modules[
    "harmos_presenter.corpus.ingest.load_tech_notes"
].load_tech_notes(REPO, ingest_date=STAMP)
CHUNKS += sys.modules[
    "harmos_presenter.corpus.ingest.load_approved_answers"
].load_approved_answers(DOSSIERS, ingest_date=STAMP)
CHUNKS += sys.modules[
    "harmos_presenter.corpus.ingest.load_market_data"
].load_market_data(DOSSIERS / "market", ingest_date=STAMP)
CHUNKS += sys.modules[
    "harmos_presenter.corpus.ingest.load_domain_glossary"
].load_domain_glossary(DOSSIERS / "canon", ingest_date=STAMP)
CHUNKS += sys.modules[
    "harmos_presenter.corpus.ingest.load_scientific_canon"
].load_scientific_canon(DOSSIERS / "canon", ingest_date=STAMP)

BY_UID = {c.uid: c for c in CHUNKS}
print(f"[obs] live census: {len(CHUNKS)} chunks, "
      f"{len(BY_UID)} unique uids")

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


lines = GOLDEN.read_text(encoding="utf-8").splitlines()
entries = []
json_ok = True
try:
    for line in lines:
        if line.strip():
            entries.append(json.loads(line))
except json.JSONDecodeError as exc:
    json_ok = False
    check("LOCK 1a every line is valid JSON", False,
          f"line {exc.lineno}: {exc.msg}")

if json_ok:
    check(f"LOCK 1a every line is valid JSON ({len(entries)} "
          "entries)", True)
    ids = [e.get("id") for e in entries]
    check("LOCK 1b 100 entries, unique ids",
          len(entries) == 100 and len(set(ids)) == 100,
          f"got {len(entries)} entries, {len(set(ids))} unique ids")
    missing_fields = [e.get("id") for e in entries
                      if not (e.get("question") and e.get("expected_uids")
                              and e.get("expected_terms"))]
    check("LOCK 1c every entry carries question, expected_uids, "
          "expected_terms", not missing_fields,
          f"missing: {missing_fields[:5]}")
    all_uids = [u for e in entries for u in e["expected_uids"]]
    dead_uids = [u for u in all_uids if u not in BY_UID]
    check("LOCK 2 every expected_uid exists in the LIVE census "
          "(an invented citation cannot pass)",
          not dead_uids, f"dead uids: {dead_uids[:8]}")
    if dead_uids:
        for e in entries:
            if any(u not in BY_UID for u in e["expected_uids"]):
                print(f"DEAD-ENTRY {e['id']}: {e['expected_uids']}")
        print(f"BATTERY: LOCK 2 FAILED - "
              f"{len(dead_uids)} dead uids listed above")
        sys.exit(1)

    def _norm(t):
        return " ".join(t.split())

    mismatches = []
    for e in entries:
        blob = _norm(" ".join(
            f"{BY_UID[u].heading} {BY_UID[u].text}"
            for u in e["expected_uids"]))
        for term in e["expected_terms"]:
            if term not in blob:
                mismatches.append(f"{e['id']}: {term!r} not in "
                                  f"{e['expected_uids']}")
    check("LOCK 3 every expected_term lives in its cited chunk's "
          "own text (question, uid, content agree)",
          not mismatches, "; ".join(mismatches[:8]))

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)