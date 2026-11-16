"""Anti-regression gate: no simulated PQ anywhere in src/harmos/.

Ledger §5 Stage 1 D6 and §7 Part 11. Three checks:

1. Forbidden tokens — the fake signature formats and seed literals the
   simulation used. Zero occurrences, no exceptions.
2. Forbidden regexes — private_seed assignment and the hardcoded
   manifest_matches True.
3. Structural rules — exactly one PQCSigner class, and nothing under
   src/harmos/ imports packages/.

Run: PYTHONPATH=src .venv/bin/python -m pytest tests/test_no_simulated_pq.py -q
"""
import ast
import pathlib
import re

import pytest

SRC = pathlib.Path(__file__).resolve().parent.parent / "src" / "harmos"

FORBIDDEN_TOKENS = [
    "04mldsa_",
    "04pqc_",
    "mldsa87_",
    "ML_DSA_87_SK::",
    "ML_DSA_87_PK::",
    "ML_DSA_87_STATIC_VERIFY::",
    "MLDSA87_PUBKEY::",
    "MLDSA87_SLASH_KERNEL::",
    "ML-DSA-87:PUBLIC:",
    "GENESIS_PQC:",
    "harmos_sovereign_master_seed",
]

FORBIDDEN_PATTERNS = [
    (re.compile(r"private_seed\s*="), "private_seed assignment"),
    (re.compile(r"manifest_matches.*True"), "hardcoded manifest_matches True"),
]


def _py_files():
    return sorted(SRC.rglob("*.py"))


def _read(path):
    return path.read_text(encoding="utf-8", errors="replace")


def _rel(path):
    return path.relative_to(SRC.parent.parent)


class TestForbiddenTokens:
    def test_src_exists(self):
        assert SRC.is_dir(), f"missing {SRC}"

    def test_python_files_found(self):
        assert len(_py_files()) > 50, "src/harmos/ looks empty — wrong path?"

    @pytest.mark.parametrize("token", FORBIDDEN_TOKENS)
    def test_token_absent(self, token):
        hits = []
        for path in _py_files():
            for lineno, line in enumerate(_read(path).splitlines(), 1):
                if token in line:
                    hits.append(f"{_rel(path)}:{lineno}: {line.strip()}")
        assert not hits, f"forbidden token {token!r} found:\n" + "\n".join(hits)


class TestForbiddenPatterns:
    @pytest.mark.parametrize(
        "pattern,label", FORBIDDEN_PATTERNS, ids=[p[1] for p in FORBIDDEN_PATTERNS]
    )
    def test_pattern_absent(self, pattern, label):
        hits = []
        for path in _py_files():
            for lineno, line in enumerate(_read(path).splitlines(), 1):
                if pattern.search(line):
                    hits.append(f"{_rel(path)}:{lineno}: {line.strip()}")
        assert not hits, f"{label} found:\n" + "\n".join(hits)


class TestSingleSigner:
    def test_exactly_one_pqcsigner_class(self):
        found = []
        for path in _py_files():
            tree = ast.parse(_read(path), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef) and node.name == "PQCSigner":
                    found.append(f"{_rel(path)}:{node.lineno}")
        assert len(found) == 1, (
            f"expected exactly one PQCSigner, found {len(found)}:\n" + "\n".join(found)
        )


class TestImportBoundary:
    def test_nothing_imports_packages(self):
        hits = []
        for path in _py_files():
            tree = ast.parse(_read(path), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name == "packages" or alias.name.startswith("packages."):
                            hits.append(f"{_rel(path)}:{node.lineno}: import {alias.name}")
                elif isinstance(node, ast.ImportFrom):
                    mod = node.module or ""
                    if mod == "packages" or mod.startswith("packages."):
                        hits.append(f"{_rel(path)}:{node.lineno}: from {mod}")
        assert not hits, "import-boundary violation:\n" + "\n".join(hits)

class TestConduitSignsWithRealSigner:
    """Behavioural guard for the Conduit voting path.

    The earlier gate searched for banned strings only, so a SHA-256 stand-in for a
    signature passed it. These checks read the AST of ``conduit_service.py``.
    """

    CONDUIT = SRC / "services" / "conduit_service.py"

    @staticmethod
    def _tree(path):
        return ast.parse(path.read_text(encoding="utf-8"))

    def test_no_sign_hash_stand_in(self):
        names = {
            node.name
            for node in ast.walk(self._tree(self.CONDUIT))
            if isinstance(node, ast.FunctionDef)
        }
        assert "_sign_hash" not in names, "the SHA-256 stand-in signer has returned"

    def test_no_hash_keyed_by_private_key(self):
        hits = []
        for node in ast.walk(self._tree(self.CONDUIT)):
            if not isinstance(node, ast.Call):
                continue
            source = ast.unparse(node)
            if "hashlib" in source and "private_key" in source:
                hits.append(f"line {node.lineno}: {source[:120]}")
        assert not hits, f"hash computed over a private key: {hits}"

    def test_sign_message_uses_pqc_signer(self):
        source = self.CONDUIT.read_text(encoding="utf-8")
        assert "self._signer.sign(" in source
        assert "PQCSigner.verify_message(" in source

    def test_verify_fails_closed_not_raises(self):
        source = self.CONDUIT.read_text(encoding="utf-8")
        assert 'raise NotImplementedError("voter signature' not in source
