# -*- coding: utf-8 -*-
"""N2: a metric registration collision must raise, not silently return a null metric.

D158 treats the _NullMetric used when prometheus_client is absent as deliberate.
The defect is narrower: when a metric name is already registered, the ValueError
from prometheus is caught and a null metric returned, which hides the collision.
Names are made unique per run so the file is re-runnable in one process.
"""
from __future__ import annotations

import itertools

import pytest
from prometheus_client import REGISTRY

from harmos.lib.merkle import TelemetryError
from harmos.services import sentinel_service as ss

_SEQ = itertools.count()


def _name(stem: str) -> str:
    return f"harmos_test_n2_{stem}_{next(_SEQ)}"


def test_1_a_duplicate_metric_name_raises_instead_of_nulling():
    name = _name("duplicate")
    ss._counter(name, "duplicate control", ())
    with pytest.raises(TelemetryError, match="already registered"):
        ss._counter(name, "duplicate control", ())


def test_2_the_collision_error_names_the_metric():
    name = _name("named")
    ss._counter(name, "named control", ())
    with pytest.raises(TelemetryError) as exc:
        ss._counter(name, "named control", ())
    assert name in str(exc.value)


def test_3_a_fresh_metric_is_real_and_counts():
    name = _name("fresh")
    counter = ss._counter(name, "fresh control", ())
    assert not isinstance(counter, ss._NullMetric)
    counter.inc()
    assert REGISTRY.get_sample_value(name + "_total") == 1.0


def test_4_a_fresh_metric_accepts_labels_and_counts_per_label():
    name = _name("labelled")
    counter = ss._counter(name, "labelled control", ("outcome",))
    assert not isinstance(counter, ss._NullMetric)
    counter.labels(outcome="ok").inc()
    counter.labels(outcome="ok").inc()
    counter.labels(outcome="bad").inc()
    assert REGISTRY.get_sample_value(name + "_total", {"outcome": "ok"}) == 2.0
    assert REGISTRY.get_sample_value(name + "_total", {"outcome": "bad"}) == 1.0


def test_5_a_histogram_collision_also_raises():
    name = _name("histogram")
    ss._histogram(name, "histogram control", (0.1, 1.0))
    with pytest.raises(TelemetryError, match="already registered"):
        ss._histogram(name, "histogram control", (0.1, 1.0))


def test_6_an_absent_prometheus_is_the_deliberate_null(monkeypatch):
    monkeypatch.setattr(ss, "_PromCounter", None)
    counter = ss._counter(_name("absent"), "absent control", ())
    assert isinstance(counter, ss._NullMetric)


def test_7_the_null_metric_swallows_every_call():
    null = ss._NullMetric()
    null.inc()
    null.inc(5)
    null.observe(1.5)
    null.labels(a="b").inc()
