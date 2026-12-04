# -*- coding: utf-8 -*-
"""Process-wide revocation store — the G3 runtime seam.

The store loads a BUNDLE artifact: one Genesis-signed RevocationList per
plane, each independently verified against the pinned Genesis public key.
A single-plane list cannot govern two planes; the bundle exists so conclave
(plane 'receipts') and ask (plane 'ask') each get their own signed scope.

Configuration — required, no defaults, fail closed at startup:

    HARMOS_REVOCATION_LIST_PATH        path to the signed bundle JSON
    HARMOS_REVOCATION_GENESIS_PUBKEY   5184-hex pinned Genesis public key

The gateway calls ``load_from_env()`` in its lifespan. Missing env, missing
file, malformed bundle, bad signature, wrong root, expired list, missing
required plane — any of these refuses startup. There is no silent no-list
mode in a running server.

Freshness is re-checked on EVERY read, not only at load: a gateway that
outlives its list's expires_at must not keep serving stale clearance. An
expired list raises at the gate, which the verify surfaces report as a
failed check with the reason — never as an unchecked pass.

Reload is restart-only this wave (founder ruling 2026-11-18). A watched
hot-reload needs persistent monotonicity state across reloads and is
recorded B-wave debt, not silently dropped.

The bundle format is a plain JSON object: {"planes": {"<plane>": <list
wire dict>, ...}}. The bundle wrapper itself is NOT signed — each list
inside carries its own Genesis signature, so the wrapper adds no trust.
A stranger verifies each list from its own fields against the Genesis
key they obtained out-of-band.
"""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any, Final

from harmos.lib.key_class import declared_key_class
from harmos.lib.revocation import RevocationError, RevocationList

__all__ = [
    "REVOCATION_PATH_ENV",
    "REVOCATION_GENESIS_ENV",
    "REQUIRED_PLANES",
    "RevocationStoreError",
    "RevocationStore",
    "STORE",
    "load_from_env",
]

REVOCATION_PATH_ENV: Final[str] = "HARMOS_REVOCATION_LIST_PATH"
REVOCATION_GENESIS_ENV: Final[str] = "HARMOS_REVOCATION_GENESIS_PUBKEY"

#: Planes a running gateway must hold a signed list for. A bundle missing
#: one of these refuses startup — an absent plane would silently degrade
#: every verification on that plane to 'unchecked'.
REQUIRED_PLANES: Final[frozenset[str]] = frozenset({"receipts", "ask", "bazar"})

# Revocation bundle expiry alerting (S9-39). The bundle fails closed at
# boot when expired; these thresholds warn before that happens.
EXPIRY_WARNING_DAYS: Final[int] = 7
EXPIRY_CRITICAL_DAYS: Final[int] = 3

_EXPIRY_RANK: Final[dict[str, int]] = {
    "expired": 0, "critical": 1, "warning": 2, "ok": 3, "uninitialized": 4,
}


def classify_expiry(days_left: int) -> str:
    """Bucket days-until-expiry into an alert state."""
    if days_left < 0:
        return "expired"
    if days_left <= EXPIRY_CRITICAL_DAYS:
        return "critical"
    if days_left <= EXPIRY_WARNING_DAYS:
        return "warning"
    return "ok"


def expiry_states(lists, now: int) -> dict:
    """Per-plane expiry status over a mapping of plane -> RevocationList.

    Pure: reads only .plane, .sequence, .expires_at. Duck-typed so tests
    can pass lightweight doubles.
"""
    planes: dict[str, dict] = {}
    for plane in sorted(lists):
        lst = lists[plane]
        expires_at = int(lst.expires_at)
        days_left = (expires_at - int(now)) // 86400
        planes[plane] = {
            "sequence": int(lst.sequence),
            "expires_at": expires_at,
            "days_left": days_left,
            "state": classify_expiry(days_left),
        }
    soonest = min(planes.items(), key=lambda kv: kv[1]["expires_at"]) \
        if planes else None
    worst = min((v["state"] for v in planes.values()),
                key=lambda s: _EXPIRY_RANK.get(s, 99)) \
        if planes else "uninitialized"
    return {
        "initialized": True,
        "generated_at": int(now),
        "warning_days": EXPIRY_WARNING_DAYS,
        "critical_days": EXPIRY_CRITICAL_DAYS,
        "planes": planes,
        "soonest": ({"plane": soonest[0], **soonest[1]} if soonest else None),
        "worst_state": worst,
    }




class RevocationStoreError(RuntimeError):
    """The revocation store cannot serve a trustworthy list. Fail closed."""


class RevocationStore:
    """Holds verified per-plane lists. Thread-safe reads; load-once semantics.

    ``install`` exists for tests and the lifespan loader; it verifies the
    supersede chain against whatever was previously installed, so a test
    (or a future reload path) cannot silently roll a plane back.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._lists: dict[str, RevocationList] = {}
        self._genesis_public_key_hex: str = ""
        self._bundle_path: str = ""

    def install(self, lists: dict[str, RevocationList], *,
                genesis_public_key_hex: str, bundle_path: str = "") -> None:
        """Verify scope, class and supersede rules, then install atomically."""
        if not lists:
            raise RevocationStoreError("cannot install an empty revocation bundle")
        expected_class = declared_key_class()
        with self._lock:
            for plane, lst in lists.items():
                if lst.plane != plane:
                    raise RevocationStoreError(
                        f"bundle key {plane!r} does not match list plane {lst.plane!r}")
                if lst.genesis_public_key_hex != genesis_public_key_hex:
                    raise RevocationStoreError(
                        f"plane {plane!r}: list root differs from the pinned genesis key")
                lst.assert_supersedes(
                    self._lists.get(plane),
                    expected_key_class=expected_class, expected_plane=plane)
                lst.assert_fresh()
            self._lists = dict(lists)
            self._genesis_public_key_hex = genesis_public_key_hex
            self._bundle_path = bundle_path

    def get(self, plane: str) -> RevocationList:
        """Return the plane's list, re-checking freshness on every read.

        Raises RevocationStoreError when the plane was never loaded, and
        RevocationError when the held list has expired — the caller reports
        a failed check with the reason, never an unchecked pass.
        """
        with self._lock:
            lst = self._lists.get(plane)
        if lst is None:
            raise RevocationStoreError(
                f"no revocation list loaded for plane {plane!r} — store not initialized")
        lst.assert_fresh()
        return lst

    def bundle_document(self) -> dict[str, Any]:
        """The served artifact: every held list in wire form, plus the root.

        Freshness of each list is reported honestly per plane; an expired
        list is still served (it is public evidence) but flagged, so a
        stranger sees the staleness rather than guessing.
        """
        import time as _time
        now = int(_time.time())
        with self._lock:
            lists = dict(self._lists)
            root = self._genesis_public_key_hex
        planes: dict[str, Any] = {}
        for plane, lst in lists.items():
            planes[plane] = {
                "list": lst.to_dict(),
                "expired": now >= lst.expires_at,
                "body_digest_sha512": lst.body_digest_hex(),
            }
        return {
            "genesis_public_key_hex": root,
            "served_at": now,
            "planes": planes,
        }

    def expiry_status(self, *, now: int | None = None) -> dict:
        """Per-plane bundle expiry for operational monitoring (S9-39).

        An expired bundle fails closed at boot; this is the early-warning
        surface. Timings and sequence numbers only — no keys, no entries.
        Takes the store lock, consistent with get() and bundle_document().
        """
        import time as _time
        effective_now = int(now) if now is not None else int(_time.time())
        with self._lock:
            lists = dict(self._lists)
        if not lists:
            return {
                "initialized": False,
                "generated_at": effective_now,
                "warning_days": EXPIRY_WARNING_DAYS,
                "critical_days": EXPIRY_CRITICAL_DAYS,
                "planes": {},
                "soonest": None,
                "worst_state": "uninitialized",
            }
        return expiry_states(lists, effective_now)

    def reset_for_tests(self) -> None:
        """Drop all state. Tests only — never called by application code."""
        with self._lock:
            self._lists = {}
            self._genesis_public_key_hex = ""
            self._bundle_path = ""


#: The one process-wide store.
STORE: Final[RevocationStore] = RevocationStore()


def load_bundle_file(path: str, *, genesis_public_key_hex: str,
                     required_planes: frozenset[str] | None = None) -> dict[str, RevocationList]:
    """Read and cryptographically verify every list in a bundle file.

    required_planes defaults to REQUIRED_PLANES (startup). The issuance
    script passes the previous bundle's own planes when checking supersede
    — an older bundle predating a new plane is still valid history.
    """
    try:
        raw = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise RevocationStoreError(
            f"revocation bundle unreadable at {path}: {type(exc).__name__}") from exc
    try:
        doc = json.loads(raw)
    except ValueError as exc:
        raise RevocationStoreError("revocation bundle is not valid JSON") from exc
    if not isinstance(doc, dict) or set(doc) != {"planes"}:
        raise RevocationStoreError("bundle must be an object holding exactly 'planes'")
    planes = doc["planes"]
    if not isinstance(planes, dict) or not planes:
        raise RevocationStoreError("bundle 'planes' must be a non-empty object")
    missing = (required_planes if required_planes is not None else REQUIRED_PLANES) - set(planes)
    if missing:
        raise RevocationStoreError(
            "bundle is missing required plane(s): " + ", ".join(sorted(missing)))
    lists: dict[str, RevocationList] = {}
    for plane, wire in planes.items():
        try:
            lists[plane] = RevocationList.from_dict(
                wire, trusted_genesis_public_key_hex=genesis_public_key_hex)
        except RevocationError as exc:
            raise RevocationStoreError(f"plane {plane!r}: {exc}") from exc
    return lists


def load_from_env() -> None:
    """Startup loader. Required env, fail closed, installs into STORE."""
    path = os.environ.get(REVOCATION_PATH_ENV, "").strip()
    root = os.environ.get(REVOCATION_GENESIS_ENV, "").strip()
    missing = [name for name, value in
               ((REVOCATION_PATH_ENV, path), (REVOCATION_GENESIS_ENV, root))
               if not value]
    if missing:
        raise RevocationStoreError(
            "required revocation configuration missing: " + ", ".join(missing)
            + " — the gateway does not start without a signed revocation bundle")
    lists = load_bundle_file(path, genesis_public_key_hex=root)
    STORE.install(lists, genesis_public_key_hex=root, bundle_path=path)
    import logging
    import time as _time
    log = logging.getLogger("harmos.lib.revocation_store")
    now = int(_time.time())
    for plane, lst in sorted(lists.items()):
        days_left = (lst.expires_at - now) // 86400
        log.info("revocation bundle loaded: plane=%s sequence=%d expires_in_days=%d",
                 plane, lst.sequence, days_left)
        if days_left <= EXPIRY_WARNING_DAYS:
            log.warning(
                "revocation bundle for plane %s expires in %d day(s) — re-issue with "
                "scripts/issue_revocation_bundle.py --sequence %d --previous %s "
                "BEFORE expiry or the gateway will refuse to start/verify",
                plane, days_left, lst.sequence + 1, path)
