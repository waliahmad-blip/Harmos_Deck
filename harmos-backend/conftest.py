# -*- coding: utf-8 -*-
"""Root conftest — makes the mutmut copy importable.

mutmut copies the project to mutants/ and runs pytest there. The editable
install's finder still points at the original src/, so `import harmos`
resolves to the original package and the mutants copy is never imported.
When running inside mutants/, remove the editable finder and prepend the
local src so the mutants copy wins.

No-op for normal runs: _here.name is the repo directory, not "mutants".
"""
import os
import sys
from pathlib import Path

# Tests run against SQLite. The production .env has USE_SQLITE=false
# (Neon), but the suite needs a disposable database and the funnel
# tests read settings.SQLITE_PATH directly.
os.environ.setdefault("USE_SQLITE", "true")
os.environ.setdefault("SQLITE_PATH", "/tmp/harmos_test.db")

# The gateway refuses to start without a signed revocation bundle. The real
# bundle lives in ~/.config/harmos/ and is produced by the rotation timer.
# Point the test session at it rather than synthesising one — the bundle is
# signed by the real Genesis key, so the startup path is exercised for real.
from pathlib import Path as _P
_rev_bundle = _P.home() / ".config" / "harmos" / "revocation_bundle.json"
if _rev_bundle.exists():
    os.environ.setdefault("HARMOS_REVOCATION_LIST_PATH", str(_rev_bundle))
    _pqc_env = _P.home() / ".config" / "harmos" / "pqc.env"
    if _pqc_env.exists():
        for _line in _pqc_env.read_text().splitlines():
            if _line.startswith("HARMOS_REVOCATION_GENESIS_PUBKEY="):
                os.environ.setdefault(
                    "HARMOS_REVOCATION_GENESIS_PUBKEY",
                    _line.split("=", 1)[1].strip().strip("'\""),
                )
                break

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


# ─────────────────────────────────────────────────────────────────────────────
# Signer stub for sealed tests
# ─────────────────────────────────────────────────────────────────────────────
# ChainWriter._resolve_signer requires a BazarSignerModel row AND
# HARMOS_BAZAR_SIGNER_SEED env var. Tests that exercise sealed paths but
# don't care about signer resolution were each provisioning a signer
# individually — this loops and breaks when a new sealed test file lands.
#
# This session-scoped stub synthesizes a signer when no ACTIVE row exists.
# Tests that DO provision a real row still hit the real path (revocation,
# key class, etc.).

import pytest as _pytest
from sqlalchemy import select as _select

from harmos.lib.merkle import PQCSigner as _PQCSigner
from harmos.services.bazar_deals import ChainWriter as _ChainWriter

_TEST_SIGNER = _PQCSigner("ab" * 32)


@_pytest.fixture(scope="session", autouse=True)
def _stub_signer_resolver():
    """Fallback signer when the test DB has no BazarSignerModel row."""
    from harmos.models.bazar import BazarSignerModel

    _original = _ChainWriter._resolve_signer

    @classmethod
    async def _stub(cls, db, realm_id):
        rows = (await db.execute(
            _select(BazarSignerModel).where(
                BazarSignerModel.status == "ACTIVE")
        )).scalars().all()
        if rows:
            return await _original(db, realm_id)

        class _Row:
            key_id = _TEST_SIGNER.fingerprint
            public_key_hex = _TEST_SIGNER.public_key_hex
            key_class = "DEV"
            realm_scope = "*"
        return _Row(), _TEST_SIGNER

    _ChainWriter._original_resolve_signer = _original
    _ChainWriter._resolve_signer = _stub
    try:
        yield
    finally:
        _ChainWriter._resolve_signer = _original


# ─────────────────────────────────────────────────────────────────────────────
# Seal-guard default: off, on for seal-specific tests
# ─────────────────────────────────────────────────────────────────────────────
# Legacy tests construct sealed models directly (test_bazar_flags._flag,
# court fixtures) without sealing. With the guard on by default, every such
# construction fires UnsealedMutationError. Fix one helper, next file breaks.
#
# The seal code runs regardless of guard state — only validation is gated.
# Default off; on only for files that PROVE the guard fires or check that
# sealed paths emit leaves.

_SEAL_MODULE_PREFIXES = ("test_s5_", "test_s6_", "test_s7_", "test_s8", "test_seal_", "test_identity_")
_SEAL_DIR_MARKERS = ("/properties/", "/integration/")


@_pytest.fixture(autouse=True)
def _seal_guard_default(request, monkeypatch):
    path = str(request.path)
    module_name = request.module.__name__.split(".")[-1] if request.module else ""
    is_seal_test = (
        any(module_name.startswith(p) for p in _SEAL_MODULE_PREFIXES)
        or any(m in path for m in _SEAL_DIR_MARKERS)
    )
    monkeypatch.setenv("HARMOS_SEAL_GUARD", "on" if is_seal_test else "off")
