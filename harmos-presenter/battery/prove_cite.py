"""PROOF BATTERY - answer/cite.py (presenter file 16).

Pure map - no network, no store. Exit 0 only on all-green.
Proves: every uid family resolves to the right display string
(deck, ledger entries, ledger sections, blueprint, audit family,
tech notes, approved answers, dossiers, competitor stems), part
suffixes, prompt-block stripping, unknown-prefix refusal, bare
garbage refusal, empty refusals, determinism.

Usage: python3 prove_cite.py
"""
from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

REPO = Path("/data/Omen/AI_Projects/Harmos AI")
PKG = REPO / "harmos-presenter"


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
_pkg("harmos_presenter.retrieve", PKG / "retrieve")
_pkg("harmos_presenter.answer", PKG / "answer")
_mod("harmos_presenter.corpus.chunking", "corpus/chunking.py")
_mod("harmos_presenter.corpus.store", "corpus/store.py")
_mod("harmos_presenter.corpus.embed", "corpus/embed.py")
_mod("harmos_presenter.corpus.rerank", "corpus/rerank.py")
_mod("harmos_presenter.retrieve.search", "retrieve/search.py")
cite_mod = _mod("harmos_presenter.answer.cite", "answer/cite.py")

resolve_citation = cite_mod.resolve_citation
CiteError = cite_mod.CiteError

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


def expect_raise(name, fn, *needles):
    try:
        fn()
    except CiteError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


CASES = [
    ("slide-5", "Deck, Slide 5"),
    ("slide-10", "Deck, Slide 10"),
    ("D118", "Master Ledger, D118"),
    ("C19", "Master Ledger, C19"),
    ("E14:p2", "Master Ledger, E14 (part 2)"),
    ("ledger:1", "Master Ledger, section 1"),
    ("ledger:preamble", "Master Ledger, front matter"),
    ("blueprint:4", "Blueprint, section 4"),
    ("audit:preamble", "Audit, front matter"),
    ("kun-appb:8", "KUN Implementation Brief, section 8"),
    ("wire-format:10.2", "Wire Format, section 10.2"),
    ("cbom:whole", "CBOM, section whole"),
    ("wali-ahmad:1", "Wali Ahmad dossier, section 1"),
    ("qa-bank-noorish:X", "QA Bank (Noorish), section X"),
    ("protocol-contacts:2", "Protocol contacts dossier, section 2"),
    ("supply-chain-2027:2", "Supply Chain 2027 dossier, section 2"),
    ("pakistan-market-2026:5", "Pakistan Market 2026 dossier, section 5"),
    ("domain-glossary-2027:4", "Domain Glossary 2027, section 4"),
    ("catena-labs:2", "Catena Labs dossier, section 2"),
    ("t54:7", "T54 dossier, section 7"),
    ("[3] ledger:D120", "Master Ledger, D120"),
    ("[12] slide-1", "Deck, Slide 1"),
    ("middle-east-2027:1:p3", "Middle East 2027 dossier, section 1 "
                              "(part 3)"),
]

fails = [(u, want, resolve_citation(u)) for u, want in CASES
         if resolve_citation(u) != want]
print(f"[obs] resolved={len(CASES) - len(fails)}/{len(CASES)} "
      f"map_size={len(cite_mod.SOURCE_MAP)}")
check(f"A1 all {len(CASES)} uid families resolve to their exact "
      f"display strings", not fails,
      "; ".join(f"{u} -> {g} want {w}" for u, w, g in fails[:3]))

check("A2 deterministic: same uid, same string",
      all(resolve_citation(u) == w for u, w in CASES[:5]))

expect_raise("B1 unknown prefix refused, named",
             lambda: resolve_citation("mars-colony:1"), "mars-colony")
expect_raise("B2 bare garbage refused",
             lambda: resolve_citation("wibble"), "no known prefix")
expect_raise("B3 empty uid refused",
             lambda: resolve_citation("   "), "empty uid")
expect_raise("B4 prefix without locator refused",
             lambda: resolve_citation("ledger:"), "no locator")
expect_raise("B5 non-str uid refused with type named",
             lambda: resolve_citation(42), "int")

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)