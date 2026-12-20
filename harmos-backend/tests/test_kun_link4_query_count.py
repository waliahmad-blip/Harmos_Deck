"""K6-B1 Link-4 query_count binding tests against generated production data."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from harmos.lib.kun.fri_config import CURRENT, FriConfig
from harmos.lib.kun.relation_link4 import ClassKind, bind_sourced_bounds

BACKEND = Path(__file__).resolve().parents[1]
ARTIFACT = BACKEND / "dev" / "kun" / "k6b1_expected.json"


def _load_expected():
    return json.loads(ARTIFACT.read_text())


def _config():
    return CURRENT


def _batching_key(bounds):
    for key in bounds:
        rendered = getattr(key, "name", str(key))
        if "BATCH" in rendered.upper():
            return key
    raise AssertionError("batching key not found")


def _bits(value):
    if isinstance(value, bool):
        raise AssertionError("boolean bound value")
    if isinstance(value, int):
        return value
    text = str(value)
    m = re.search(r"2\^-(\d+)", text)
    if m:
        return int(m.group(1))
    nums = re.findall(r"\d+", text)
    assert nums, text
    return int(nums[-1])


def _batching_bits(bounds):
    return _bits(bounds[_batching_key(bounds)])


def test_artifact_has_link4_section():
    data = _load_expected()
    assert "link4" in data
    assert "base_query_count" in data["link4"]
    assert "base_batching_bits" in data["link4"]
    assert "bounds_no_query_count" in data["link4"]
    assert "bounds_query_count_1" in data["link4"]
    assert "bounds_query_count_51" in data["link4"]


def test_default_signature_is_backwards_compatible():
    cfg = _config()
    default = bind_sourced_bounds(cfg)
    none = bind_sourced_bounds(cfg, query_count=None)
    assert default == none
    assert _batching_bits(default) == _load_expected()["link4"]["base_batching_bits"]


@pytest.mark.parametrize("q", [1, 2, 3, 8, 33])
def test_query_count_scales_batching_bound_linearly(q):
    cfg = _config()
    base = int(_load_expected()["link4"]["base_batching_bits"])
    bounds = bind_sourced_bounds(cfg, query_count=q)
    assert _batching_bits(bounds) == base * q


def test_query_count_one_matches_default():
    cfg = _config()
    one = bind_sourced_bounds(cfg, query_count=1)
    default = bind_sourced_bounds(cfg)
    assert one == default


@pytest.mark.parametrize("q", [0, -1, -33])
def test_nonpositive_query_count_rejected(q):
    cfg = _config()
    with pytest.raises(ValueError):
        bind_sourced_bounds(cfg, query_count=q)


def test_non_batching_classes_unchanged_by_query_count():
    cfg = _config()
    default = bind_sourced_bounds(cfg)
    scaled = bind_sourced_bounds(cfg, query_count=51)
    batch_key = _batching_key(default)
    for key in default:
        if key == batch_key:
            continue
        assert default[key] == scaled[key]


def test_generated_artifact_bounds_match_live_computation():
    cfg = _config()
    data = _load_expected()["link4"]
    live_default = bind_sourced_bounds(cfg)
    live_1 = bind_sourced_bounds(cfg, query_count=1)
    live_51 = bind_sourced_bounds(cfg, query_count=51)
    assert _batching_bits(live_default) == int(data["base_batching_bits"])
    assert _batching_bits(live_1) == int(data["bounds_query_count_1_bits"])
    assert _batching_bits(live_51) == int(data["bounds_query_count_51_bits"])


def test_classkind_batch_member_exists():
    names = [getattr(m, "name", str(m)) for m in ClassKind]
    assert any("BATCH" in name.upper() for name in names)
