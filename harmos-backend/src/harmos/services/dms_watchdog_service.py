# -*- coding: utf-8 -*-
"""Loopback listener for the dead man's switch watchdog.

The enclave POSTs each signed pulse to POST /v1/dms/pulse. The listener binds
to loopback only, refuses oversized and malformed bodies before any
verification runs, and answers 202 for accepted pulses and 403 for refused ones.
The watchdog's own tick loop is driven by the entrypoint, not by a request.
"""
from __future__ import annotations

import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from harmos.services.dms_watchdog import DmsWatchdog, DmsWatchdogError

_log = logging.getLogger("harmos.dms_watchdog.listener")

PULSE_PATH: str = "/v1/dms/pulse"
REARM_PATH: str = "/v1/dms/rearm"
STATUS_PATH: str = "/v1/dms/status"
MAX_BODY_BYTES: int = 16_384
LOOPBACK_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "::1"})


class _PulseHandler(BaseHTTPRequestHandler):
    server_version = "harmos-dms-watchdog"
    sys_version = ""

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        _log.debug("request " + format, *args)

    def _send(self, status: int, payload: dict[str, Any], close: bool = False) -> None:
        body = json.dumps(payload, sort_keys=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if close:
            self.send_header("Connection", "close")
            self.close_connection = True
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:  # noqa: N802
        if self.path == STATUS_PATH:
            self._send(405, {"accepted": False, "reason": "method not allowed"})
            return
        if self.path not in (PULSE_PATH, REARM_PATH):
            self._send(404, {"accepted": False, "reason": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            self._send(411, {"accepted": False, "reason": "Content-Length is required"})
            return
        if length < 0 or length > MAX_BODY_BYTES:
            self._send(413, {"accepted": False, "reason": "body exceeds the pulse size limit"},
                       close=True)
            return
        raw = self.rfile.read(length)
        try:
            pulse = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            self._send(400, {"accepted": False, "reason": "body is not valid JSON"})
            return
        if not isinstance(pulse, dict):
            self._send(400, {"accepted": False, "reason": "body must be a JSON object"})
            return
        watchdog = self.server.watchdog  # type: ignore[attr-defined]
        if self.path == REARM_PATH:
            accepted, reason = watchdog.accept_rearm(pulse)
        else:
            accepted, reason = watchdog.accept_pulse(pulse)
        self._send(202 if accepted else 403, {"accepted": accepted, "reason": reason})

    def do_GET(self) -> None:  # noqa: N802
        if self.path == STATUS_PATH:
            self._send(200, self.server.watchdog.peek_status())  # type: ignore[attr-defined]
            return
        self._send(405, {"accepted": False, "reason": "method not allowed"})


class WatchdogService:
    """Owns the loopback listener. Starts and stops cleanly, including when never started."""

    def __init__(self, watchdog: DmsWatchdog, *, host: str = "127.0.0.1", port: int = 8765) -> None:
        if host not in LOOPBACK_HOSTS:
            raise DmsWatchdogError("listener must bind to loopback only (127.0.0.1 or ::1)")
        self._watchdog = watchdog
        self._server = ThreadingHTTPServer((host, port), _PulseHandler)
        self._server.watchdog = watchdog  # type: ignore[attr-defined]
        self._thread: threading.Thread | None = None

    @property
    def port(self) -> int:
        return int(self._server.server_address[1])

    def start(self) -> None:
        if self._thread is not None:
            raise DmsWatchdogError("listener already started")
        self._thread = threading.Thread(target=self._server.serve_forever,
                                        name="dms-listener", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._thread is None:
            self._server.server_close()
            return
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5.0)
        self._thread = None

    def tick(self) -> bool:
        """Advance the silence timer once. Returns the trip latch."""
        return self._watchdog.check()
