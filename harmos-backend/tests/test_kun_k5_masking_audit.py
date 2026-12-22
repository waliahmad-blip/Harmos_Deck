"""Contract tests for the masking-degree accounting audit."""

from __future__ import annotations

import importlib.util
import sys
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
def ma():
    return _load("k5_masking_audit", "dev/kun/k5_masking_audit.py")


@pytest.fixture(scope="module")
def sites(ma):
    return ma.scan()


def test_scan_runs_and_returns_list(ma, sites):
    assert isinstance(sites, list)


def test_every_site_has_provenance(sites):
    for s in sites:
        assert s.file and s.line >= 1 and s.snippet


def test_site_paths_are_relative_and_real(sites):
    for s in sites:
        assert not Path(s.file).is_absolute()
        assert (BACKEND_ROOT / s.file).exists(), f"phantom {s.file}"


def test_site_kinds_from_pattern_vocabulary(ma, sites):
    known = {k for _, k in ma.SITE_PATTERNS}
    for s in sites:
        assert s.kind in known


def test_summary_shape(ma, sites):
    summ = ma.summarize(sites)
    for key in ("total_sites", "sites_with_numeric_degree",
                "accounting_gap", "docs_mention_masking"):
        assert key in summ
    assert summ["total_sites"] == len(sites)
    assert summ["accounting_gap"] == (
        summ["total_sites"] - summ["sites_accounted_in_soundness_docs"])


def test_accounting_gap_semantics_honest(ma, sites):
    if not ma.docs_mention_masking():
        summ = ma.summarize(sites)
        assert summ["sites_accounted_in_soundness_docs"] == 0
        assert summ["accounting_gap"] == summ["total_sites"]


def test_zk_requirements_cover_critical_rules(ma):
    reqs = " ".join(ma.zk_requirements())
    for needle in ("randomness", "degree bound", "reuse",
                   "transcript", "cost"):
        assert needle in reqs


def test_reuse_rule_names_soundness_blindspot(ma):
    assert "soundness test" in " ".join(ma.zk_requirements())


def test_requirements_are_obligations_not_claims(ma):
    src = Path(ma.__file__).read_text(encoding="utf-8")
    assert "obligations, not achievements" in src


def test_report_renders(ma):
    text = ma.report()
    assert "masking-degree accounting" in text
    assert "accounting gap" in text
    assert "ZK-promotion requirements" in text


def test_statement_isolated():
    spec = importlib.util.spec_from_file_location(
        "stmt_ma", BACKEND_ROOT / "dev/kun/k6_i300_statement.py")
    stmt = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("stmt_ma", stmt)
    spec.loader.exec_module(stmt)
    assert len(stmt.build_statement().open_pins()) == 0
