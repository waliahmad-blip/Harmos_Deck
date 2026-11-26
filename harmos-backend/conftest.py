# -*- coding: utf-8 -*-
"""Root conftest — makes the mutmut copy importable.

mutmut copies the project to mutants/ and runs pytest there. The editable
install's finder still points at the original src/, so `import harmos`
resolves to the original package and the mutants copy is never imported.
When running inside mutants/, remove the editable finder and prepend the
local src so the mutants copy wins.

No-op for normal runs: _here.name is the repo directory, not "mutants".
"""
import sys
from pathlib import Path

_here = Path(__file__).resolve().parent
_src = _here / "src"

if _here.name == "mutants":
    removed = []
    for finder in list(sys.meta_path):
        mod = type(finder).__module__.lower()
        cls = type(finder).__name__.lower()
        if "editable" in mod or "editable" in cls:
            sys.meta_path.remove(finder)
            removed.append(type(finder).__name__)
    if removed:
        print(f"[conftest] removed editable finders: {removed}")

if _src.is_dir() and str(_src) not in sys.path:
    sys.path.insert(0, str(_src))
