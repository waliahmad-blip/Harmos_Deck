"""The challenge-field modulus must be irreducible — computed, never trusted.

Defect found 2026-12-27: x^34 + x + 2 factors as (deg 4) * (deg 30) over FP, so the
quotient ring has zero divisors and challenge_bits is not established. The recorded
certificate asserted three `true`s; this test computes them.
"""
import importlib.util
import pathlib

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "field_irreducibility",
    pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "field_irreducibility.py",
)
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)

FP = 3221225473
INSTALLED = [2, 1] + [0] * 32 + [1]      # x^34 + x + 2
CANDIDATE = [106, 1] + [0] * 32 + [1]    # x^34 + x + 106


def test_candidate_modulus_is_irreducible():
    cert = _MOD.rabin_certificate(CANDIDATE, FP)
    assert cert["irreducible"] is True, cert


def test_installed_modulus_is_irreducible():
    cert = _MOD.rabin_certificate(INSTALLED, FP)
    assert cert["irreducible"] is True, (
        "the installed challenge-field modulus is NOT irreducible: %r" % (cert,)
    )
