# -*- coding: utf-8 -*-
"""Harmos Bazar — The Engine (Drop 3, scheduler half)
USPTO Patent Pending #63/915,788

The court's rules and the deal machine's deadlines only bite if something
swings them. That something is this module: a small, honest asyncio
scheduler that runs the two engine sweeps on a cadence, forever, and
reports its own health so the sentinel console can see it.

    sweep_auto_complete   — digital deliveries whose inspection window
                            closed in silence complete themselves;
                            both parties earn +1 (DealService)
    sweep_deadline_report — a report of deals past their ship deadline;
                            Tier-1's R-SHIP-01 reads that evidence when a
                            dispute opens (DealService)

DESIGN RULES
────────────
· The engine is an ACTOR, not an admin. Every seal it writes carries
  actor_kind="engine" — the chain records that a machine did it.
· It is idempotent: killing it mid-sweep and restarting loses nothing;
  the sweeps re-derive their work from the rows every pass.
· It is polite: jittered cadence, exponential backoff on failure, and a
  single in-flight sweep — the SQLite single-writer rule applies to
  machines too.
· It is observable: `engine_status()` feeds the sentinel console; every
  pass is a structured log line; repeated failure goes to WARNING, not
  to silence.

WIRING (main.py, additive):
    from harmos.services.bazar_engine import bazar_engine
    # inside lifespan, before yield:
    await bazar_engine.start()
    # after yield:
    await bazar_engine.stop()
"""
from __future__ import annotations

import asyncio
import logging
import os
import random
import time
from typing import Any, Dict, List, Optional

logger = logging.getLogger("harmos.bazar.engine")


def _float_env(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, "") or default)
    except ValueError:
        return default


class BazarEngine:
    """One loop, two sweeps, zero drama.

    The cadence is deliberately slower than the problem: deadlines and
    inspection windows are measured in hours, so a sweep every few
    minutes is always early enough — and slow enough that a bug here
    degrades gracefully instead of melting the database.
    """

    def __init__(self) -> None:
        self._task: Optional[asyncio.Task] = None
        self._stop = asyncio.Event()
        self._in_flight = False
        # Health telemetry — read by engine_status(), never persisted.
        self._started_at: Optional[float] = None
        self._last_pass_at: Optional[float] = None
        self._last_pass_duration_s: Optional[float] = None
        self._pass_count = 0
        self._failure_count = 0
        self._consecutive_failures = 0
        self._last_error: Optional[str] = None
        self._last_auto_completed: List[str] = []
        self._last_deadline_hits: int = 0

    # ── Cadence knobs (env-tunable, sane defaults) ───────────────────────
    @property
    def interval_s(self) -> float:
        return _float_env("BAZAR_ENGINE_INTERVAL_S", 180.0)

    @property
    def jitter_s(self) -> float:
        return _float_env("BAZAR_ENGINE_JITTER_S", 30.0)

    @property
    def max_backoff_s(self) -> float:
        return _float_env("BAZAR_ENGINE_MAX_BACKOFF_S", 900.0)

    # ── Lifecycle ────────────────────────────────────────────────────────
    async def start(self) -> None:
        """Idempotent: a second start() is a no-op, so double-mounting the
        lifespan hook can never fork two engines."""
        if self._task is not None and not self._task.done():
            return
        self._stop.clear()
        self._started_at = time.time()
        self._task = asyncio.create_task(self._run(), name="bazar-engine")
        logger.info("bazar engine started (interval %.0fs, jitter %.0fs)",
                    self.interval_s, self.jitter_s)

    async def stop(self) -> None:
        """Graceful: finish the in-flight sweep, then land. The gateway
        shutdown path calls this; hard kills are also safe (idempotence),
        this just keeps the log clean."""
        self._stop.set()
        if self._task is not None:
            try:
                await asyncio.wait_for(self._task, timeout=10.0)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                self._task.cancel()
            self._task = None
        logger.info("bazar engine stopped after %d passes (%d failures)",
                    self._pass_count, self._failure_count)

    # ── The loop ─────────────────────────────────────────────────────────
    async def _run(self) -> None:
        # Small initial delay: let the gateway finish booting (identity
        # hydration, create_all) before the first sweep touches the DB.
        await asyncio.sleep(5.0)
        backoff = 0.0
        while not self._stop.is_set():
            started = time.monotonic()
            try:
                await self._pass()
            except Exception as exc:  # noqa: BLE001 — the loop must live
                self._failure_count += 1
                self._consecutive_failures += 1
                self._last_error = f"{type(exc).__name__}: {exc}"
                backoff = min(self.max_backoff_s,
                              30.0 * (2 ** min(self._consecutive_failures, 5)))
                logger.warning("bazar engine pass failed (%s) — backoff %.0fs",
                               self._last_error, backoff)
            else:
                self._consecutive_failures = 0
                backoff = 0.0
            finally:
                self._last_pass_at = time.time()
                self._last_pass_duration_s = time.monotonic() - started
                self._pass_count += 1

            wait = self.interval_s + random.uniform(0, self.jitter_s) + backoff
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=wait)
            except asyncio.TimeoutError:
                pass  # timeout = keep looping; event = stop was requested

    async def _pass(self) -> None:
        """One full engine pass. The single-in-flight guard makes a slow
        sweep skip the next tick rather than pile up."""
        if self._in_flight:
            logger.info("bazar engine: previous pass still running — skip")
            return
        self._in_flight = True
        try:
            from harmos.services.bazar_deals import deal_service

            # Both sweeps return dicts: auto_completed is a COUNT,
            # breached is the id list — consume them as dicts.
            auto = await deal_service.sweep_auto_complete() or {}
            auto_n = int(auto.get("auto_completed") or 0)
            self._last_auto_completed = (
                [f"{auto_n} deal(s)"] if auto_n else [])

            report = await deal_service.sweep_deadline_report() or {}
            self._last_deadline_hits = int(report.get("count") or 0)

            if self._last_auto_completed or self._last_deadline_hits:
                logger.info(
                    "bazar engine pass: auto-completed %d, deadline report %d",
                    len(self._last_auto_completed), self._last_deadline_hits)
        finally:
            self._in_flight = False

    # ── Health surface ───────────────────────────────────────────────────
    def engine_status(self) -> Dict[str, Any]:
        """What the sentinel console renders. Self-report, honestly
        labelled: 'running' means the loop is alive, not that the last
        pass succeeded — consecutive_failures carries that."""
        running = self._task is not None and not self._task.done()
        state = "running" if running else "stopped"
        if running and self._consecutive_failures >= 3:
            state = "degraded"
        return {
            "state": state,
            "started_at": self._started_at,
            "interval_s": self.interval_s,
            "pass_count": self._pass_count,
            "failure_count": self._failure_count,
            "consecutive_failures": self._consecutive_failures,
            "last_pass_at": self._last_pass_at,
            "last_pass_duration_s": (round(self._last_pass_duration_s, 3)
                                     if self._last_pass_duration_s
                                     is not None else None),
            "last_error": self._last_error,
            "last_auto_completed": self._last_auto_completed,
            "last_deadline_hits": self._last_deadline_hits,
        }


bazar_engine = BazarEngine()


__all__ = ["BazarEngine", "bazar_engine"]
