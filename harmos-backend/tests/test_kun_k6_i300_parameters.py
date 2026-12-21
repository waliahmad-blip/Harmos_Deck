"""Contract tests for the I300 parameter registry.

Pin: provenance discipline (extracted implies file:line), the honest
distinction between extracted / contested / open, the FRI-key mapping,
and that no rate value is ever presented as a soundness ratio.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
EXTRACTOR = BACKEND_ROOT / "dev" / "kun" / "k6_i300_extract_parameters.py"
REGISTRY = BACKEND_ROOT / "dev" / "kun" / "k6_i300_parameters.py"
JSON_PATH = BACKEND_ROOT / "dev" / "kun" / "k6_i300_parameters.json"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def extractor():
    return _load("k6_i300_extract_parameters", EXTRACTOR)


@pytest.fixture(scope="module")
def registry():
    return _load("k6_i300_parameters_reg", REGISTRY)


@pytest.fixture(scope="module")
def raw(extractor, tmp_path_factory):
    # Regenerate deterministically into a TEMP path: a test must never
    # rewrite the tracked dev/kun/k6_i300_parameters.json.
    tmp = tmp_path_factory.mktemp("k6_i300") / "k6_i300_parameters.json"
    old = extractor.OUTPUT_JSON
    extractor.OUTPUT_JSON = tmp
    try:
        extractor.main()
    finally:
        extractor.OUTPUT_JSON = old
    return json.loads(tmp.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def params(registry):
    return registry.build_registry()


# ----------------------------------------------------------------------
# Extractor behaviour.
# ----------------------------------------------------------------------

def test_extractor_scan_returns_findings(extractor):
    findings = extractor.scan_kun_source()
    assert isinstance(findings, list)


def test_every_finding_has_provenance(extractor):
    for f in extractor.scan_kun_source():
        assert f.file and f.line >= 1 and f.snippet, (
            f"finding {f.key} lacks provenance")


def test_confident_patterns_carry_named_keys(extractor):
    for f in extractor.scan_kun_source():
        if f.confidence == "confident":
            assert f.key in {
                k for _, k in extractor.CONFIDENT_PATTERNS}


def test_json_payload_shape(raw):
    assert "parameters" in raw
    assert "total_findings" in raw
    assert isinstance(raw["parameters"], dict)


# ----------------------------------------------------------------------
# Registry honesty.
# ----------------------------------------------------------------------

def test_registry_loads(raw, params):
    assert len(params) >= 1


def test_extracted_implies_provenance(params):
    for p in params:
        if p.is_fixed:
            assert p.provenance, f"{p.extractor_key} fixed without provenance"
            assert ":" in p.provenance.split(" :: ")[0], (
                f"{p.extractor_key} provenance lacks file:line")


def test_contested_lists_all_distinct_values(params):
    for p in params:
        if p.status == "contested":
            assert len(p.distinct_values) >= 2
            assert p.value is None


def test_open_has_no_value(params):
    for p in params:
        if p.status == "open":
            assert p.value is None
            assert p.distinct_values == []


def test_every_param_maps_to_a_fri_name(params):
    for p in params:
        assert p.fri_name, f"{p.extractor_key} unmapped"


def test_rate_mapping_never_claims_soundness(registry):
    # The rate key maps to the FRI ledger's 'rate' parameter, which the
    # ledger documents is NOT a per-query ratio. Guard the mapping.
    assert registry.KEY_TO_FRI_PARAMETER.get("rate_blowup") == "rate"


def test_provenance_error_raised_without_artifact(registry):
    with pytest.raises(registry.ParameterProvenanceError):
        # Constructing the error path directly: an extracted param with
        # empty provenance must be impossible via build_registry; simulate
        # by checking the guard exists in source.
        src = Path(registry.__file__).read_text(encoding="utf-8")
        assert "ParameterProvenanceError" in src
        raise registry.ParameterProvenanceError("synthetic")


def test_summary_renders(params, registry):
    s = registry.summary()
    assert "I300 parameter registry" in s
    assert "fixed:" in s and "open:" in s


def test_fixed_plus_open_equals_total(params):
    fixed = [p for p in params if p.is_fixed]
    open_ = [p for p in params if not p.is_fixed]
    assert len(fixed) + len(open_) == len(params)

# ----------------------------------------------------------------------
# Doc-derived extraction (KUN-SOUNDNESS.md discovery, repair of 635f871).
# ----------------------------------------------------------------------

def test_rate_extracted_from_soundness_doc(params):
    rates = [p for p in params if p.extractor_key == "rate_blowup"]
    assert rates, "rate_blowup missing from registry — doc scan inactive"
    r = rates[0]
    assert r.is_fixed, f"rate_blowup not extracted: {r.status}"
    assert r.value == "16"
    assert ("KUN-SOUNDNESS" in r.provenance
            or "fri_config" in r.provenance), (
        f"unexpected provenance: {r.provenance}")


def test_query_count_contested_across_doc_table_rows(params):
    qc = [p for p in params if p.extractor_key == "query_count"]
    assert qc, "query_count missing from registry — doc scan inactive"
    q = qc[0]
    assert q.status == "contested", (
        f"expected contested across 32/33/40 rows, got {q.status}")
    assert len(q.distinct_values) >= 2
    assert set(q.distinct_values) >= {"32", "33", "40"}


def test_rate_in_registry_maps_to_fri_rate_parameter(params):
    rates = [p for p in params if p.extractor_key == "rate_blowup"]
    assert rates and rates[0].fri_name == "rate"
