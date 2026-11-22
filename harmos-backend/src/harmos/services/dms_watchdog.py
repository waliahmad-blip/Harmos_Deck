# -*- coding: utf-8 -*-
"""Dead man's switch watchdog: a separate-process silence detector.

Runs on the same host as the gateway, as its own process. It holds NO seed. It
verifies signed pulses with the fleet PUBLIC key, pinned out of band, and it
decides silence on a monotonic clock only, so a wall-clock jump cannot create
or hide silence.

A trip latches, is persisted before the alarm fires, survives restart, and is
cleared only by an explicit re-arm that requires containment_override. A valid
pulse never clears a trip.

Alarm only: a trip calls the alarm callback once, logs one ERROR event, and
appends a trip record signed by the watchdog key when a signer is supplied.
Paging and outbound notification are out of scope for this module.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
from pathlib import Path
from typing import Any, Callable, Mapping

from prometheus_client import Counter

from harmos.lib.merkle import PQCSigner
from harmos.lib.sig_contexts import SIG_CONTEXT_PULSE, SIG_CONTEXT_REARM
from harmos.services.dms_rearm import REARM_ACTION, MAX_ACTOR_CHARS, rearm_digest

_log = logging.getLogger("harmos.dms_watchdog")

SCHEMA_VERSION: int = 1
MIN_TIMEOUT_S: float = 10.0
MAX_TIMEOUT_S: float = 3600.0
PUBLIC_KEY_HEX_LEN: int = 5184
TRIP_CONTEXT: bytes = b"HARMOS-SIG-V2:sentinel:dms-watchdog-trip"
# Raises loudly if registration fails (D158). It is not a silent null metric.
TRIPS_TOTAL = Counter("harmos_dms_watchdog_trips",
                      "Dead man's switch watchdog trips latched (alarm only).")


class DmsWatchdogError(RuntimeError):
    """A watchdog precondition failed, or its state cannot be trusted. Fail closed."""


def pulse_digest(fields: Mapping[str, Any]) -> str:
    """SHA-512 over the canonical JSON of the pulse fields."""
    canonical = json.dumps(dict(fields), sort_keys=True, separators=(",", ":"))
    return hashlib.sha512(canonical.encode("utf-8")).hexdigest()


class DmsWatchdog:
    def __init__(
        self,
        *,
        pinned_public_key_hex: str,
        timeout_seconds: float,
        state_path: str,
        monotonic: Callable[[], float],
        alarm: Callable[[str], None],
        trip_signer: PQCSigner | None = None,
        officer_public_key_hex: str | None = None,
    ) -> None:
        if len(pinned_public_key_hex) != PUBLIC_KEY_HEX_LEN:
            raise DmsWatchdogError(
                f"pinned fleet public key must be {PUBLIC_KEY_HEX_LEN} hex characters")
        if not (MIN_TIMEOUT_S <= float(timeout_seconds) <= MAX_TIMEOUT_S):
            raise DmsWatchdogError(
                f"timeout must be between {MIN_TIMEOUT_S} and {MAX_TIMEOUT_S} seconds")
        if officer_public_key_hex is not None and len(officer_public_key_hex) != PUBLIC_KEY_HEX_LEN:
            raise DmsWatchdogError(f"officer public key must be {PUBLIC_KEY_HEX_LEN} hex characters")
        self._officer = officer_public_key_hex
        self._lock = threading.Lock()
        self._pinned = pinned_public_key_hex
        self._timeout = float(timeout_seconds)
        self._path = Path(state_path)
        self._monotonic = monotonic
        self._alarm = alarm
        self._trip_signer = trip_signer
        self._tripped = False
        self._last_seq = 0
        self._last_rearm_seq = 0
        self._load()
        # Starting the timer now gives one full timeout of grace after a restart,
        # so a restart cannot itself be read as an immediate silence.
        self._last_seen = self._monotonic()

    # ----------------------------------------------------------- persistence

    def _load(self) -> None:
        if not self._path.exists():
            return
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise DmsWatchdogError(
                f"watchdog state unreadable, refusing to start: {type(exc).__name__}") from exc
        rearm_seq = raw.get("last_rearm_seq", 0) if isinstance(raw, dict) else None
        if (not isinstance(raw, dict) or raw.get("schema") != SCHEMA_VERSION
                or not isinstance(raw.get("tripped"), bool)
                or not isinstance(raw.get("last_seq"), int) or raw["last_seq"] < 0
                or not isinstance(rearm_seq, int) or rearm_seq < 0):
            raise DmsWatchdogError("watchdog state failed schema validation, refusing to start")
        self._tripped = raw["tripped"]
        self._last_seq = raw["last_seq"]
        self._last_rearm_seq = rearm_seq

    def _persist(self) -> None:
        body = json.dumps({"schema": SCHEMA_VERSION, "tripped": self._tripped,
                           "last_seq": self._last_seq,
                           "last_rearm_seq": self._last_rearm_seq}, sort_keys=True)
        tmp = self._path.with_name(self._path.name + ".tmp")
        fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.write(fd, body.encode("utf-8"))
            os.fsync(fd)
        finally:
            os.close(fd)
        os.replace(tmp, self._path)

    # ------------------------------------------------------------ pulses

    def accept_pulse(self, pulse: Mapping[str, Any]) -> tuple[bool, str]:
        """Verify one signed pulse against the pinned key. Never raises on bad input."""
        with self._lock:
            try:
                fields = pulse["fields"]
                digest = pulse["digest"]
                signature = pulse["signature"]
                seq = fields["sequence_number"]
            except (KeyError, TypeError):
                return False, "malformed pulse"
            if not isinstance(seq, int) or isinstance(seq, bool) or seq < 1:
                return False, "sequence number must be a positive integer"
            if pulse_digest(fields) != digest:
                return False, "digest mismatch: pulse fields do not match the digest"
            if not PQCSigner.verify_message(digest, signature, self._pinned,
                                            context=SIG_CONTEXT_PULSE):
                return False, "signature does not verify under the pinned fleet key"
            if seq <= self._last_seq:
                return False, f"replayed or out-of-order sequence {seq} (last accepted {self._last_seq})"
            self._last_seq = seq
            self._last_seen = self._monotonic()
            self._persist()
            return True, "accepted"

    # ------------------------------------------------------------- timer

    def peek_status(self) -> dict[str, Any]:
        """Read the state without latching or alarming. Looking must never change the switch."""
        with self._lock:
            return {
                "tripped": self._tripped,
                "last_seq": self._last_seq,
                "last_rearm_seq": self._last_rearm_seq,
                "seconds_since_pulse": round(self._monotonic() - self._last_seen, 3),
                "timeout_s": self._timeout,
            }

    def check(self) -> bool:
        """Return the latch. Latches and alarms once when silence exceeds the timeout."""
        with self._lock:
            if not self._tripped:
                silence = self._monotonic() - self._last_seen
                if silence > self._timeout:
                    self._tripped = True
                    self._persist()
                    self._announce(silence)
            return self._tripped

    def _announce(self, silence: float) -> None:
        reason = (f"DEAD MAN'S SWITCH TRIPPED: no valid pulse for {silence:.3f}s "
                  f"(timeout {self._timeout:.3f}s)")
        _log.error("dms.watchdog_tripped silence_s=%.3f timeout_s=%.3f",
                   silence, self._timeout)
        TRIPS_TOTAL.inc()
        self._alarm(reason)
        if self._trip_signer is not None:
            self._append_signed_trip(silence)

    def _append_signed_trip(self, silence: float) -> None:
        fields = {"event": "dms.watchdog_tripped", "schema": SCHEMA_VERSION,
                  "silence_s": round(silence, 3), "timeout_s": round(self._timeout, 3)}
        digest = pulse_digest(fields)
        signature = self._trip_signer.sign(digest, context=TRIP_CONTEXT)
        record = {"fields": fields, "digest": digest,
                  "signature": signature if isinstance(signature, str) else signature.hex(),
                  "key_fingerprint": self._trip_signer.fingerprint}
        trips = self._path.with_name(self._path.stem + ".trips.jsonl")
        fd = os.open(str(trips), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.write(fd, (json.dumps(record, sort_keys=True) + "\n").encode("utf-8"))
            os.fsync(fd)
        finally:
            os.close(fd)

    # ------------------------------------------------------------ re-arm

    def accept_rearm(self, record: Mapping[str, Any]) -> tuple[bool, str]:
        """Clear a trip with an officer-signed re-arm record. Never raises on bad input."""
        if self._officer is None:
            return False, "no officer key pinned: re-arm refused"
        with self._lock:
            try:
                fields = record["fields"]
                digest = record["digest"]
                signature = record["signature"]
            except (KeyError, TypeError):
                return False, "malformed re-arm record"
            if not isinstance(fields, dict) or fields.get("action") != REARM_ACTION:
                return False, "not a re-arm record"
            actor = fields.get("actor")
            if not isinstance(actor, str) or not actor or len(actor) > MAX_ACTOR_CHARS:
                return False, f"re-arm actor must be 1..{MAX_ACTOR_CHARS} characters"
            seq = fields.get("sequence")
            if not isinstance(seq, int) or isinstance(seq, bool) or seq < 1:
                return False, "re-arm sequence must be a positive integer"
            if rearm_digest(fields) != digest:
                return False, "digest mismatch: re-arm fields do not match the digest"
            if not PQCSigner.verify_message(digest, signature, self._officer,
                                            context=SIG_CONTEXT_REARM):
                return False, "signature does not verify under the pinned officer key"
            if seq <= self._last_rearm_seq:
                return False, (f"replayed or stale re-arm sequence {seq} "
                               f"(last accepted {self._last_rearm_seq})")
            self._tripped = False
            self._last_rearm_seq = seq
            self._last_seen = self._monotonic()
            self._persist()
            _log.warning("dms.watchdog_rearmed actor=%s sequence=%d", actor, seq)
            return True, "re-armed"

    def rearm(self, *, containment_override: bool, actor: str) -> None:
        """Clear a trip. Only containment_override may do it. A pulse or a restart never does."""
        if containment_override is not True:
            raise DmsWatchdogError("re-arm requires containment_override")
        if not actor or len(actor) > 128:
            raise DmsWatchdogError("re-arm requires a named actor (1..128 characters)")
        with self._lock:
            self._tripped = False
            self._last_seen = self._monotonic()
            self._persist()
            _log.warning("dms.watchdog_rearmed actor=%s", actor)
