# -*- coding: utf-8 -*-
"""Pulse sender: a separate periodic process that keeps the dead man's switch fed.

It builds pulses in the WATCHDOG's wire format, signs them with the fleet key
under SIG_CONTEXT_PULSE, and POSTs them to the loopback listener every interval.
The sentinel's HeartbeatPulseDTO is not used: its digest is a different scheme,
and the watchdog would refuse it as a digest mismatch.

Sequence numbers: a fresh sender counts from the start value it is given. In
production the start value is the wall-clock second at launch, so a restarted
sender always continues above the last sequence the watchdog accepted. The
watchdog refuses any sequence at or below that value, so a restart from 1
would silence the sender permanently. This relies on the wall clock moving
forward across restarts. A backward clock step is refused loudly by the
watchdog, not silently accepted.

Every refused or failed send is logged at WARNING with an event name.
"""
from __future__ import annotations

import json
import logging
import os
import signal
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any, Mapping

from harmos.lib.merkle import PQCSigner, PQCSignerError
from harmos.services.dms_watchdog import pulse_digest
from harmos.services.dms_watchdog_service import LOOPBACK_HOSTS, MAX_BODY_BYTES
from harmos.services.sentinel_service import SIG_CONTEXT_PULSE

_log = logging.getLogger("harmos.dms_pulse_sender")

MIN_INTERVAL_S: float = 1.0
MAX_INTERVAL_S: float = 30.0
POST_TIMEOUT_S: float = 3.0
ENCLAVE_ID: str = "harmos-fleet-sender"
DEFAULT_URL: str = "http://127.0.0.1:8765/v1/dms/pulse"
DEFAULT_INTERVAL_S: str = "5"
ENV_KEY: str = "HARMOS_PQC_PRIVATE_KEY"
ENV_URL: str = "HARMOS_DMS_SENDER_URL"
ENV_INTERVAL: str = "HARMOS_DMS_SENDER_INTERVAL_S"


class PulseSenderError(RuntimeError):
    """The sender refused to start, or a configuration input is invalid."""


class PulseSender:
    def __init__(self, *, signer: PQCSigner, url: str, interval_s: float,
                 start_sequence: int = 0) -> None:
        if not (MIN_INTERVAL_S <= float(interval_s) <= MAX_INTERVAL_S):
            raise PulseSenderError(
                f"interval must be between {MIN_INTERVAL_S} and {MAX_INTERVAL_S} seconds")
        parts = urllib.parse.urlsplit(url)
        if parts.scheme != "http" or parts.hostname not in LOOPBACK_HOSTS:
            raise PulseSenderError("sender target must be a loopback http URL")
        if start_sequence < 0:
            raise PulseSenderError("start sequence must not be negative")
        self._signer = signer
        self._url = url
        self._interval = float(interval_s)
        self._seq = int(start_sequence)
        self._lock = threading.Lock()

    def next_pulse(self) -> dict[str, Any]:
        with self._lock:
            self._seq += 1
            fields = {
                "enclave_id": ENCLAVE_ID,
                "sequence_number": self._seq,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            digest = pulse_digest(fields)
            signature = self._signer.sign(digest, context=SIG_CONTEXT_PULSE)
            return {"fields": fields, "digest": digest, "signature": signature}

    def run_once(self) -> bool:
        """Build one pulse and deliver it. Returns True only on HTTP 202."""
        pulse = self.next_pulse()
        seq = pulse["fields"]["sequence_number"]
        body = json.dumps(pulse, sort_keys=True).encode("utf-8")
        if len(body) > MAX_BODY_BYTES:
            _log.error("dms.pulse_too_large seq=%d bytes=%d", seq, len(body))
            return False
        request = urllib.request.Request(self._url, data=body, method="POST",
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=POST_TIMEOUT_S) as response:
                if response.status == 202:
                    return True
                _log.warning("dms.pulse_not_accepted seq=%d status=%d", seq, response.status)
                return False
        except urllib.error.HTTPError as exc:
            _log.warning("dms.pulse_refused seq=%d status=%d", seq, exc.code)
            return False
        except (urllib.error.URLError, OSError) as exc:
            _log.warning("dms.pulse_send_failed seq=%d error=%s", seq, type(exc).__name__)
            return False

    def run_forever(self, stop: threading.Event) -> None:
        while not stop.is_set():
            self.run_once()
            stop.wait(self._interval)


def build_from_env(env: Mapping[str, str]) -> PulseSender:
    seed = env.get(ENV_KEY, "").strip()
    if not seed:
        raise PulseSenderError(f"{ENV_KEY} is not set — refusing to start")
    try:
        signer = PQCSigner(seed)
    except PQCSignerError as exc:
        raise PulseSenderError(f"{ENV_KEY} is not a valid fleet seed") from exc
    url = env.get(ENV_URL, DEFAULT_URL).strip() or DEFAULT_URL
    try:
        interval = float(env.get(ENV_INTERVAL, DEFAULT_INTERVAL_S).strip())
    except ValueError as exc:
        raise PulseSenderError(f"{ENV_INTERVAL} must be a number") from exc
    return PulseSender(signer=signer, url=url, interval_s=interval,
                       start_sequence=int(time.time()))


def main() -> int:
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    try:
        sender = build_from_env(os.environ)
    except PulseSenderError as exc:
        _log.critical("dms.sender_refused_to_start %s", exc)
        return 2
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    _log.info("dms.sender_started")
    try:
        sender.run_forever(stop)
    finally:
        _log.info("dms.sender_stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
