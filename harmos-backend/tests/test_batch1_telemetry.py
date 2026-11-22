# -*- coding: utf-8 -*-
"""N2: a metric registration collision must raise, not silently return a null metric.

D158 treats the _NullMetric used when prometheus_client is absent as deliberate.
The defect is narrower: when a metric name is already registered, the ValueError
from prometheus is caught and a null metric returned, which hides the collision.
Control 1 pins that the collision raises. Controls 2 and 3 pin the behaviour that
must stay: a fresh metric is real, and an absent prometheus is the deliberate null.
"""
from __future__ import annotations

import pytest
from prometheus_client import REGISTRY

from harmos.lib.merkle import TelemetryError
from harmos.services import sentinel_service as ss


def test_1_a_duplicate_metric_name_raises_instead_of_nulling():
    name = "harmos_test_n2_duplicate_metric"
    ss._counter(name, "duplicate control", ())
    with pytest.raises(TelemetryError, match="already registered"):
        ss._counter(name, "duplicate control", ())


def test_2_a_fresh_metric_is_real_and_counts():
    name = "harmos_test_n2_fresh_metric"
    counter = ss._counter(name, "fresh control", ())
    assert not isinstance(counter, ss._NullMetric)
    counter.inc()
    assert REGISTRY.get_sample_value(name + "_total") == 1.0


def test_3_an_absent_prometheus_is_the_deliberate_null(monkeypatch):
    monkeypatch.setattr(ss, "_PromCounter", None)
    counter = ss._counter("harmos_test_n2_absent_prometheus", "absent control", ())
    assert isinstance(counter, ss._NullMetric)
