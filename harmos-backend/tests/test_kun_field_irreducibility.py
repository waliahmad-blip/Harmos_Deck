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
from harmos.lib.kun import ext_field34 as _ef34
INSTALLED = list(_ef34.MOD)             # read from the live module, never typed
RETIRED = [2, 1] + [0] * 32 + [1]       # x^34 + x + 2, reducible
CANDIDATE = INSTALLED


def test_candidate_modulus_is_irreducible():
    cert = _MOD.rabin_certificate(CANDIDATE, FP)
    assert cert["irreducible"] is True, cert


def test_installed_modulus_is_irreducible():
    cert = _MOD.rabin_certificate(INSTALLED, FP)
    assert cert["irreducible"] is True, (
        "the installed challenge-field modulus is NOT irreducible: %r" % (cert,)
    )


def test_retired_modulus_is_reducible():
    cert = _MOD.rabin_certificate(RETIRED, FP)
    assert cert["irreducible"] is False, cert
