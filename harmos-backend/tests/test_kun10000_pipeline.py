"""Contract tests for harmos.lib.kun.kun10000_pipeline, positive and negative paths.

Invariants under test: the record on disk equals the module, verifier_built is computed from
the executed H2a record, claimable stays false, required_query_cap is the next power of two,
and every malformed input fails closed with its named error.
"""
from __future__ import annotations

import json

import pytest

from harmos.lib.kun import kun10000_pipeline as kp


def test_record_on_disk_matches_module():
    disk = json.loads(kp.RECORD_PATH.read_text(encoding="utf-8"))
    assert disk == kp.pipeline_record()


def test_verifier_built_true_and_claimable_false():
    rec = kp.pipeline_record()
    assert rec["verifier_built"] is True
    assert rec["h2a_order_enforced"] is True
    assert rec["claimable"] is False
    assert rec["branch"] == "B"


def test_required_query_cap_is_next_power_of_two():
    assert kp.required_query_cap(2501) == 4096
    assert kp.required_query_cap(4096) == 4096
    assert kp.required_query_cap(4097) == 8192
    assert kp.required_query_cap(1) == 1


@pytest.mark.parametrize("bad", [-1.0, float("nan"), float("inf"), float("-inf"), True])
def test_invalid_qrom_loss_fails_closed(bad):
    with pytest.raises(kp.PipelineError) as exc:
        kp.h1_budget(bad)
    assert str(exc.value) == "invalid_qrom_loss"


def test_grinding_credit_fails_closed():
    with pytest.raises(kp.PipelineError) as exc:
        kp.h1_budget(0.0, 1)
    assert str(exc.value) == "grinding_exceeds_implementation"


def test_h1_budget_meets_floor_at_zero_loss():
    budget = kp.h1_budget(0.0, 0)
    assert budget["meets_floor"] is True
    assert budget["claimable"] is False
    assert budget["quantum"] == pytest.approx(10004.0)
    assert budget["l_max_for_floor"] == pytest.approx(budget["fs"] - 2.0 * 10000.0)


def test_missing_h2a_record_fails_closed(monkeypatch, tmp_path):
    monkeypatch.setattr(kp, "H2A_RECORD_PATH", tmp_path / "absent.json")
    with pytest.raises(kp.PipelineError) as exc:
        kp.pipeline_record()
    assert str(exc.value) == "h2a_order_record_unreadable"


def test_missing_benchmark_record_reads_false(monkeypatch, tmp_path):
    monkeypatch.setattr(kp, "BENCH_RECORD_PATH", tmp_path / "absent.json")
    assert kp.benchmarks_exist() is False
