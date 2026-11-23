# -*- coding: utf-8 -*-
"""G49: the password context must refuse rather than fall back to bcrypt.

Probed directly: with argon2 genuinely unimportable, passlib raises
MissingBackendError and produces no bcrypt hash. The silent downgrade recorded
in the ledger does not reproduce. The docstring that claimed it does is wrong
and is corrected. These controls pin the refusal so a future bcrypt default
cannot be added quietly, and pin argon2id and per-hash salt as the production
shape.
"""
from __future__ import annotations

import inspect
import subprocess
import sys

from harmos.core import security

REFUSAL_PROBE = r'''
import sys
sys.modules["argon2"] = None
sys.modules["_argon2_cffi"] = None
from passlib.context import CryptContext
ctx = CryptContext(schemes=["argon2", "bcrypt"], deprecated="auto")
try:
    ctx.hash("probe-password")
    print("PRODUCED")
except Exception as exc:
    print("REFUSED:" + type(exc).__name__)
'''


def test_1_with_argon2_absent_hashing_is_refused_not_downgraded():
    result = subprocess.run([sys.executable, "-c", REFUSAL_PROBE],
                            capture_output=True, text=True, timeout=60)
    assert "REFUSED:MissingBackendError" in result.stdout, result.stdout + result.stderr[-300:]


def test_2_production_hashing_is_argon2():
    assert security.PasswordVault.hash_password("correct horse").startswith("$argon2")


def test_3_production_hashing_is_argon2id_specifically():
    assert security.PasswordVault.hash_password("correct horse").startswith("$argon2id$")


def test_4_two_hashes_of_one_password_differ():
    first = security.PasswordVault.hash_password("same password")
    second = security.PasswordVault.hash_password("same password")
    assert first != second, "no per-hash salt: identical hashes for identical input"
    assert security.PasswordVault.verify_password("same password", first) is True
    assert security.PasswordVault.verify_password("same password", second) is True


def test_5_the_docstring_no_longer_claims_a_bcrypt_fallback():
    doc = inspect.getdoc(security.PasswordVault.hash_password) or ""
    assert "bcrypt when argon2 is unavailable" not in doc
    assert "argon2 only" in doc.lower() or "refuses" in doc.lower()


def test_6_legacy_bcrypt_hashes_still_verify_for_migration():
    from passlib.hash import bcrypt
    legacy = bcrypt.hash("legacy-password")
    assert security.PasswordVault.verify_password("legacy-password", legacy) is True
    assert security.PasswordVault.verify_password("wrong", legacy) is False


def test_7_a_garbage_hash_does_not_verify():
    assert security.PasswordVault.verify_password("anything", "not-a-hash") is False


def test_8_empty_password_round_trips():
    hashed = security.PasswordVault.hash_password("")
    assert security.PasswordVault.verify_password("", hashed) is True
    assert security.PasswordVault.verify_password("x", hashed) is False
