# -*- coding: utf-8 -*-
"""KUN-PQ — no SRS anywhere. The transparent-setup test.

WHY THIS EXISTS
    KUN-PQ replaces KZG (which needs a trusted setup / SRS) with FRI-class
    commitments (transparent setup, no SRS). That is the property that makes
    KUN-PQ "the only rung with unconditional soundness."

    A trusted setup is a single point of compromise. If an SRS artifact
    appears in the codebase, the transparent-setup claim is false.

WHAT THIS CHECKS
    1. No SRS artifact files (.ptau, powers_of_tau, *.srs) in the tree.
    2. No SRS-related dependencies in pyproject.toml or Cargo.toml.
    3. No SRS-related imports in the KUN source.
    4. The FRI config has no trusted-setup parameters.

A failure names the artifact. The build fails.
"""
from __future__ import annotations

import pathlib
import re

import pytest


# The repository root.
ROOT = pathlib.Path(__file__).resolve().parent.parent

# SRS artifact file extensions and names.
SRS_FILE_PATTERNS = [
    "*.ptau",
    "*.srs",
    "powers_of_tau*",
    "*.zkey",
    "*.pkey",
]

# SRS-related dependency names.
SRS_DEPENDENCIES = [
    "snarkjs",
    "circom",
    "groth16",
    "powersoftau",
    "ptau",
    "kzg",
    "trusted-setup",
]

# SRS-related imports in Python.
SRS_IMPORTS = [
    "import snarkjs",
    "from snarkjs",
    "import groth16",
    "from groth16",
    "import powersoftau",
    "from powersoftau",
]


# ═══════════════════════════════════════════════════════════════════════════
# 1. No SRS artifact files
# ═══════════════════════════════════════════════════════════════════════════

def test_no_srs_artifact_files() -> None:
    """No .ptau, .srs, powers_of_tau, .zkey, or .pkey files in the tree."""
    found = []
    for pattern in SRS_FILE_PATTERNS:
        for path in ROOT.rglob(pattern):
            # Skip .git, .venv, node_modules, target
            if any(part in path.parts for part in
                   (".git", ".venv", "node_modules", "target", "__pycache__")):
                continue
            found.append(str(path.relative_to(ROOT)))

    assert not found, (
        f"SRS artifacts found: {found}. "
        "KUN-PQ uses FRI-class commitments, not KZG. No SRS.")


# ═══════════════════════════════════════════════════════════════════════════
# 2. No SRS dependencies
# ═══════════════════════════════════════════════════════════════════════════

def test_no_srs_dependencies_in_pyproject() -> None:
    """No SRS-related dependency in pyproject.toml."""
    pyproject = ROOT / "pyproject.toml"
    if not pyproject.exists():
        pytest.skip("no pyproject.toml")

    text = pyproject.read_text(encoding="utf-8").lower()
    found = [dep for dep in SRS_DEPENDENCIES if dep in text]
    assert not found, (
        f"SRS dependencies in pyproject.toml: {found}. "
        "KUN-PQ uses FRI, not KZG.")


def test_no_srs_dependencies_in_cargo() -> None:
    """No SRS-related dependency in the Rust crate's Cargo.toml."""
    cargo = ROOT.parent / "harmos-kun-rs" / "Cargo.toml"
    if not cargo.exists():
        pytest.skip("no harmos-kun-rs/Cargo.toml")

    text = cargo.read_text(encoding="utf-8").lower()
    found = [dep for dep in SRS_DEPENDENCIES if dep in text]
    assert not found, (
        f"SRS dependencies in Cargo.toml: {found}. "
        "KUN-PQ uses FRI, not KZG.")


# ═══════════════════════════════════════════════════════════════════════════
# 3. No SRS imports in the KUN source
# ═══════════════════════════════════════════════════════════════════════════

def test_no_srs_imports_in_kun_source() -> None:
    """No SRS-related import in the KUN source."""
    kun_dir = ROOT / "src" / "harmos" / "lib" / "kun"
    if not kun_dir.exists():
        pytest.skip("no kun directory")

    found = []
    for py_file in kun_dir.rglob("*.py"):
        text = py_file.read_text(encoding="utf-8")
        for imp in SRS_IMPORTS:
            if imp in text:
                found.append(f"{py_file.relative_to(ROOT)}: {imp}")

    assert not found, (
        f"SRS imports in KUN source: {found}. "
        "KUN-PQ uses FRI, not KZG.")


# ═══════════════════════════════════════════════════════════════════════════
# 4. The FRI config has no trusted-setup parameters
# ═══════════════════════════════════════════════════════════════════════════

def test_fri_config_has_no_trusted_setup() -> None:
    """The FRI config has no SRS-related fields."""
    from harmos.lib.kun.fri_config import CURRENT

    # The config fields are: num_queries, blowup, grinding_bits,
    # challenge_bits, hash_bits. None of them is an SRS parameter.
    fields = set(CURRENT.__dataclass_fields__.keys())
    srs_fields = {"srs", "powers_of_tau", "tau", "trusted_setup", "ptau"}
    overlap = fields & srs_fields
    assert not overlap, (
        f"FRI config has SRS fields: {overlap}. "
        "KUN-PQ uses FRI, not KZG.")


# ═══════════════════════════════════════════════════════════════════════════
# 5. The transparent-setup claim is documented
# ═══════════════════════════════════════════════════════════════════════════

def test_transparent_setup_is_documented() -> None:
    """The transparent-setup claim is in the architecture doc."""
    arch = ROOT / "docs" / "DECISIONS" / "KUN-ARCHITECTURE.md"
    if not arch.exists():
        pytest.skip("no KUN-ARCHITECTURE.md")

    text = arch.read_text(encoding="utf-8").lower()
    assert "transparent" in text, (
        "KUN-ARCHITECTURE.md does not mention transparent setup")
    assert "no srs" in text or "no trusted setup" in text, (
        "KUN-ARCHITECTURE.md does not mention no SRS / no trusted setup")
