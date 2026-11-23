"""NIST ACVP contract for this liboqs build.

Executed cases must match. A 404 file is a failure. A named refusal is
not a pass. This does not claim the ten sets passed.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from harmos.services.acvp_nist import REQUIRED, backend_banner, run_directory

VECTOR_ROOT = ROOT / "tests" / "vectors" / "acvp"

FLOORS = {
    "ML-DSA-sigGen-FIPS204": 90,
    "ML-DSA-sigGen-FIPS204-tr1": 90,
    "ML-DSA-sigVer-FIPS204": 45,
    "ML-KEM-encapDecap-FIPS203": 165,
    "ML-KEM-encapDecap-FIPS203-tr1": 195,
    "ML-KEM-keyGen-FIPS203": 75,
    "SLH-DSA-sigVer-FIPS205": 168,
    "SLH-DSA-sigGen-FIPS205": 84,
}
ZERO_OK = {
    "ML-DSA-keyGen-FIPS204",
    "SLH-DSA-keyGen-FIPS205",
}
# Upstream has no sigVer-tr1 or keyGen-tr1 set; every REQUIRED directory
# is now a real set, so nothing is tolerated as a 404 body.
CORRUPT: set[str] = set()
ALLOWED = (
    "preHash preHash not executed",
    "signatureInterface internal not executed",
    "testType VAL not executed",
    "Signature.generate_keypair has no seed argument",
    "KeyEncapsulation.generate_keypair has no seed argument",
    "SLH-DSA keyGen not executed",
    "SLH-DSA hedged sigGen not executed",
    "function decapsulationKeyCheck not executed",
    "function encapsulationKeyCheck not executed",
)


def test_backend_banner_is_explicit():
    banner = backend_banner()
    print(banner)
    assert "ML-DSA-87" in banner
    assert "ML-KEM-1024" in banner


def test_required_directories_are_the_tree():
    present = {path.name for path in VECTOR_ROOT.iterdir() if path.is_dir()}
    assert present == set(REQUIRED)
    assert set(FLOORS) | ZERO_OK | CORRUPT == set(REQUIRED)


@pytest.mark.parametrize("name", REQUIRED)
def test_acvp_directory(name: str):
    report = run_directory(name, VECTOR_ROOT)
    print(report.line())
    if name in CORRUPT:
        assert "404: Not Found" in report.corrupt
        assert report.executed == 0
        return
    assert not report.corrupt, report.corrupt
    assert report.failed == 0
    assert report.passed == report.executed
    for note in report.notes:
        assert any(token in note for token in ALLOWED), note
    if name in FLOORS:
        assert report.executed >= FLOORS[name], report.line()
        return
    assert name in ZERO_OK
    assert report.executed == 0
    assert report.unsupported > 0
