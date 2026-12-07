"""Contract tests: the manifest pins against the LIVE source."""
from __future__ import annotations
import importlib.util, sys
from pathlib import Path
import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent

def _load(name, relpath):
    spec = importlib.util.spec_from_file_location(name, BACKEND_ROOT / relpath)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod

@pytest.fixture(scope="module")
def kvm():
    return _load("kun_verifier_path_manifest",
                 "dev/kun/kun_verifier_path_manifest.py")

@pytest.fixture(scope="module")
def man(kvm):
    return kvm.build_manifest()

def test_has_hops(man):
    assert len(man.hops) >= 6

def test_discovered_hops_real_provenance(man):
    for h in man.hops:
        if h.status == "discovered":
            assert h.file, "hop %s/%s lacks file" % (h.stage, h.symbol)
            # Relative paths must resolve under the backend root; absolute
            # paths (the Rust twin) must exist as given.
            cand = BACKEND_ROOT / h.file
            assert cand.exists() or Path(h.file).exists(), (
                "phantom provenance %s" % h.file)
            assert h.line >= 1

def test_six_sections_represented(man):
    stages = {h.stage for h in man.hops}
    assert {"section1", "section2", "section3",
            "section4", "section5", "section6"} <= stages

def test_fri_finding_specific(man):
    assert any(h.stage == "fri" for h in man.hops)
    f = man.fri_field_finding
    assert f != "UNRESOLVED"
    assert ("KoalaBear" in f or "characteristic" in f or "constants" in f)

def test_blinded_verdict_explicit(man):
    b = man.blinded_prover_finding
    assert "referenced from" in b or "NOT referenced" in b

def test_unresolved_hops_carry_detail(man):
    for h in man.hops:
        if h.status == "unresolved":
            assert h.detail

def test_summary_renders(man):
    s = man.summary()
    for needle in ("verifier-path manifest", "FRI field finding",
                   "blinded-prover finding"):
        assert needle in s

def test_prime_pinned(kvm):
    assert kvm.KOALABEAR_P == 2**31 - 2**24 + 1

def test_report_matches_summary(kvm):
    assert kvm.report() == kvm.build_manifest().summary()
