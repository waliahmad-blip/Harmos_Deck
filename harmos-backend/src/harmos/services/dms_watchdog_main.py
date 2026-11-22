# -*- coding: utf-8 -*-
"""Entrypoint for the dead man's switch watchdog process.

Builds the watchdog from the environment and fails closed when any required
input is missing. Nothing starts on import. Run as:
    python -m harmos.services.dms_watchdog_main

Environment (all read from pqc.env or the unit file, never from source):
    HARMOS_DMS_PINNED_FLEET_PUBKEY  fleet PUBLIC key, 5184 hex (required)
    HARMOS_DMS_WATCHDOG_SEED        watchdog signing seed, 64 hex (required)
    HARMOS_DMS_STATE_PATH           state file path (required)
    HARMOS_DMS_TIMEOUT_S            silence timeout in seconds (default 60)
    HARMOS_DMS_LISTEN_PORT          loopback port (default 8765)
"""
from __future__ import annotations

import logging
import os
import signal
import threading
import time
from collections.abc import Callable, Mapping

from harmos.lib.merkle import PQCSigner, PQCSignerError
from harmos.services.dms_watchdog import DmsWatchdog, DmsWatchdogError
from harmos.services.dms_watchdog_service import WatchdogService

_log = logging.getLogger("harmos.dms_watchdog")

ENV_PINNED: str = "HARMOS_DMS_PINNED_FLEET_PUBKEY"
ENV_SEED: str = "HARMOS_DMS_WATCHDOG_SEED"
ENV_STATE: str = "HARMOS_DMS_STATE_PATH"
ENV_TIMEOUT: str = "HARMOS_DMS_TIMEOUT_S"
ENV_PORT: str = "HARMOS_DMS_LISTEN_PORT"
ENV_OFFICER: str = "HARMOS_DMS_OFFICER_PUBKEY"
DEFAULT_TIMEOUT_S: str = "60"
DEFAULT_PORT: str = "8765"
TICK_INTERVAL_S: float = 1.0


def _required(env: Mapping[str, str], name: str) -> str:
    value = env.get(name, "").strip()
    if not value:
        raise DmsWatchdogError(f"{name} is not set — refusing to start")
    return value


def _alarm(reason: str) -> None:
    _log.critical("dms.alarm %s", reason)


def build_from_env(env: Mapping[str, str], *,
                   monotonic: Callable[[], float] = time.monotonic,
                   ) -> tuple[DmsWatchdog, WatchdogService]:
    pinned = _required(env, ENV_PINNED)
    seed = _required(env, ENV_SEED)
    state = _required(env, ENV_STATE)
    officer = _required(env, ENV_OFFICER)
    try:
        timeout = float(env.get(ENV_TIMEOUT, DEFAULT_TIMEOUT_S).strip())
        port = int(env.get(ENV_PORT, DEFAULT_PORT).strip())
    except ValueError as exc:
        raise DmsWatchdogError(f"{ENV_TIMEOUT} and {ENV_PORT} must be numbers") from exc
    try:
        signer = PQCSigner(seed)
    except PQCSignerError as exc:
        raise DmsWatchdogError(f"{ENV_SEED} is not a valid signing seed") from exc
    watchdog = DmsWatchdog(pinned_public_key_hex=pinned, timeout_seconds=timeout,
                           state_path=state, monotonic=monotonic, alarm=_alarm,
                           trip_signer=signer, officer_public_key_hex=officer)
    service = WatchdogService(watchdog, port=port)
    return watchdog, service


def main() -> int:
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    try:
        watchdog, service = build_from_env(os.environ)
    except DmsWatchdogError as exc:
        _log.critical("dms.watchdog_refused_to_start %s", exc)
        return 2
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    service.start()
    _log.info("dms.watchdog_started port=%d", service.port)
    try:
        while not stop.wait(TICK_INTERVAL_S):
            service.tick()
    finally:
        service.stop()
        _log.info("dms.watchdog_stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
