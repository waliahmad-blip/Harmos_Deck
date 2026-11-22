# -*- coding: utf-8 -*-
"""Client for the watchdog's read-only status endpoint.

The gateway uses this to show the watchdog's real state. An unreachable or
malformed watchdog is reported as unreachable. The client never invents a state,
and it refuses any target that is not loopback.
"""
from __future__ import annotations

import json
import logging
import urllib.error
import urllib.parse
import urllib.request

from harmos.services.dms_watchdog_service import LOOPBACK_HOSTS

_log = logging.getLogger("harmos.dms_watchdog_client")

STATUS_KEYS: frozenset[str] = frozenset(
    {"tripped", "last_seq", "last_rearm_seq", "seconds_since_pulse", "timeout_s"})
TIMEOUT_S: float = 2.0


def fetch_status(url: str, timeout_s: float = TIMEOUT_S) -> dict:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "http" or parts.hostname not in LOOPBACK_HOSTS:
        raise ValueError("watchdog status target must be a loopback http URL")
    try:
        with urllib.request.urlopen(url, timeout=timeout_s) as response:
            if response.status != 200:
                _log.warning("dms.status_unreachable http_status=%d", response.status)
                return {"state": "unreachable"}
            body = json.loads(response.read())
    except (urllib.error.URLError, OSError, ValueError) as exc:
        _log.warning("dms.status_unreachable error=%s", type(exc).__name__)
        return {"state": "unreachable"}
    if not isinstance(body, dict) or set(body) != STATUS_KEYS:
        _log.warning("dms.status_unreachable error=unexpected_shape")
        return {"state": "unreachable"}
    return body
