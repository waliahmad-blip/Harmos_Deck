# -*- coding: utf-8 -*-
"""The Bazar engine: cadence knobs, lifecycle, one-pass behaviour, health.

The engine is the actor that swings the court's deadlines. It has no tests of
its own, so these pin what it actually does: the status document, start being
idempotent, the single-in-flight guard, dict consumption from the sweeps, and
degradation after repeated failure. The deal service is replaced by a recorder
so a pass is observable without a database.
"""
from __future__ import annotations

import asyncio
import contextlib

import pytest
import pytest_asyncio

from harmos.services import bazar_deals
from harmos.services.bazar_engine import BazarEngine

STATUS_KEYS = {
    "state", "started_at", "interval_s", "pass_count", "failure_count",
    "consecutive_failures", "last_pass_at", "last_pass_duration_s",
    "last_error", "last_auto_completed", "last_deadline_hits",
}


@pytest.fixture()
def deals(monkeypatch):
    state = {"auto": 0, "report": 0, "auto_ret": {"auto_completed": 0},
             "report_ret": {"count": 0}, "raise": None}

    class Recorder:
        async def sweep_auto_complete(self):
            state["auto"] += 1
            if state["raise"]:
                raise state["raise"]
            return state["auto_ret"]

        async def sweep_deadline_report(self):
            state["report"] += 1
            return state["report_ret"]

    monkeypatch.setattr(bazar_deals, "deal_service", Recorder())
    return state


@pytest_asyncio.fixture()
async def live_task():
    """A task that is alive but never finishes, so status reads 'running'."""
    created = []

    def install(engine):
        task = asyncio.get_running_loop().create_task(asyncio.sleep(3600))
        created.append(task)
        engine._task = task
        return task

    yield install
    for task in created:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


def test_1_a_fresh_engine_is_stopped():
    assert BazarEngine().engine_status()["state"] == "stopped"


def test_2_the_status_document_has_exactly_the_expected_keys():
    assert set(BazarEngine().engine_status()) == STATUS_KEYS


def test_3_a_fresh_engine_reports_zeroed_counters():
    status = BazarEngine().engine_status()
    assert status["pass_count"] == 0
    assert status["failure_count"] == 0
    assert status["consecutive_failures"] == 0
    assert status["last_error"] is None
    assert status["last_auto_completed"] == []
    assert status["last_deadline_hits"] == 0


def test_4_the_interval_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("BAZAR_ENGINE_INTERVAL_S", "7.5")
    assert BazarEngine().interval_s == 7.5


def test_5_a_garbage_interval_falls_back_to_the_default(monkeypatch):
    monkeypatch.setenv("BAZAR_ENGINE_INTERVAL_S", "not-a-number")
    assert BazarEngine().interval_s == 180.0


def test_6_an_empty_interval_falls_back_to_the_default(monkeypatch):
    monkeypatch.setenv("BAZAR_ENGINE_INTERVAL_S", "")
    assert BazarEngine().interval_s == 180.0


def test_7_jitter_and_backoff_come_from_the_environment(monkeypatch):
    monkeypatch.setenv("BAZAR_ENGINE_JITTER_S", "2")
    monkeypatch.setenv("BAZAR_ENGINE_MAX_BACKOFF_S", "42")
    engine = BazarEngine()
    assert engine.jitter_s == 2.0
    assert engine.max_backoff_s == 42.0


@pytest.mark.asyncio
async def test_8_start_is_idempotent(monkeypatch, deals):
    async def instant(_delay, *a, **k):
        return None

    monkeypatch.setattr(asyncio, "sleep", instant)
    engine = BazarEngine()
    await engine.start()
    first = engine._task
    await engine.start()
    assert engine._task is first
    assert engine.engine_status()["state"] == "running"
    await engine.stop()


@pytest.mark.asyncio
async def test_9_stop_without_start_is_safe():
    engine = BazarEngine()
    await engine.stop()
    assert engine._task is None
    assert engine._stop.is_set()


@pytest.mark.asyncio
async def test_10_stop_clears_the_task(monkeypatch, deals):
    async def instant(_delay, *a, **k):
        return None

    monkeypatch.setattr(asyncio, "sleep", instant)
    engine = BazarEngine()
    await engine.start()
    await engine.stop()
    assert engine._task is None
    assert engine.engine_status()["state"] == "stopped"


@pytest.mark.asyncio
async def test_11_a_pass_calls_both_sweeps(deals):
    await BazarEngine()._pass()
    assert deals["auto"] == 1
    assert deals["report"] == 1


@pytest.mark.asyncio
async def test_12_auto_completions_are_summarised_as_a_count(deals):
    deals["auto_ret"] = {"auto_completed": 3}
    engine = BazarEngine()
    await engine._pass()
    assert engine.engine_status()["last_auto_completed"] == ["3 deal(s)"]


@pytest.mark.asyncio
async def test_13_zero_auto_completions_leave_an_empty_list(deals):
    engine = BazarEngine()
    await engine._pass()
    assert engine.engine_status()["last_auto_completed"] == []


@pytest.mark.asyncio
async def test_14_deadline_hits_are_recorded_from_the_report(deals):
    deals["report_ret"] = {"count": 5}
    engine = BazarEngine()
    await engine._pass()
    assert engine.engine_status()["last_deadline_hits"] == 5


@pytest.mark.asyncio
async def test_15_a_pass_tolerates_none_from_both_sweeps(monkeypatch, deals):
    class Nones:
        async def sweep_auto_complete(self):
            return None

        async def sweep_deadline_report(self):
            return None

    monkeypatch.setattr(bazar_deals, "deal_service", Nones())
    engine = BazarEngine()
    await engine._pass()
    status = engine.engine_status()
    assert status["last_auto_completed"] == []
    assert status["last_deadline_hits"] == 0


@pytest.mark.asyncio
async def test_16_a_pass_skips_while_another_is_in_flight(deals):
    engine = BazarEngine()
    engine._in_flight = True
    await engine._pass()
    assert deals["auto"] == 0
    assert deals["report"] == 0


@pytest.mark.asyncio
async def test_17_the_in_flight_guard_clears_after_a_failure(deals):
    deals["raise"] = RuntimeError("boom")
    engine = BazarEngine()
    with pytest.raises(RuntimeError, match="boom"):
        await engine._pass()
    assert engine._in_flight is False
    assert deals["report"] == 0


@pytest.mark.asyncio
async def test_18_three_consecutive_failures_read_degraded(live_task):
    engine = BazarEngine()
    live_task(engine)
    engine._consecutive_failures = 3
    assert engine.engine_status()["state"] == "degraded"


@pytest.mark.asyncio
async def test_19_two_failures_still_read_running(live_task):
    engine = BazarEngine()
    live_task(engine)
    engine._consecutive_failures = 2
    assert engine.engine_status()["state"] == "running"


@pytest.mark.asyncio
async def test_20_degraded_requires_a_live_task(live_task):
    engine = BazarEngine()
    engine._consecutive_failures = 9
    assert engine.engine_status()["state"] == "stopped"


def test_21_the_real_deal_service_exposes_both_sweeps():
    """Guards the wiring the pass resolves at call time."""
    service = bazar_deals.deal_service
    assert callable(getattr(service, "sweep_auto_complete", None))
    assert callable(getattr(service, "sweep_deadline_report", None))
