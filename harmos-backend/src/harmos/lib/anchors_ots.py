"""Submit 32-byte Merkle roots to OpenTimestamps calendars, and audit them later.

A root produced by ``harmos.lib.epoch`` is local until an independent calendar
commits to it. This module submits a root to every configured calendar, returns
the proof bytes from the first calendar that accepted it, and can later report
whether that proof has reached a Bitcoin block. Those are two different answers
and they are never merged: a calendar says it took the root, only a Bitcoin node
says a block exists. Nothing here reports a timestamp that a node has not
confirmed at or below its current tip.

Configuration is read only from the mapping handed to ``load_config``. No slot
has a default, and a missing slot names itself in the error. Submissions are
pinned to the URLs they were given, one calendar failing never stops the others,
and a submission where every calendar fails raises ``NoCalendarAccepted`` with
each reason attached so an operator can see exactly what refused and why.

Every failure is typed and attributable: a bad root raises ``MalformedRoot``, an
unparsable proof raises ``MalformedProof``, an unreachable Bitcoin node yields
``complete=False`` with an error string instead of an exception, and no path
through this file can turn a network problem into a claim that a root is
anchored.
"""

from __future__ import annotations

import base64
import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Final, cast

from opentimestamps.calendar import RemoteCalendar, UrlWhitelist
from opentimestamps.core.notary import (
    BitcoinBlockHeaderAttestation,
    PendingAttestation,
    TimeAttestation,
)
from opentimestamps.core.op import OpSHA256
from opentimestamps.core.serialize import (
    BytesDeserializationContext,
    BytesSerializationContext,
)
from opentimestamps.core.timestamp import DetachedTimestampFile, Timestamp

__all__ = [
    "AnchorsOtsAnchorStatus",
    "AnchorsOtsError",
    "BitcoinRpc",
    "CalendarVerdict",
    "MalformedProof",
    "MalformedRoot",
    "NoCalendarAccepted",
    "OtsConfig",
    "Submission",
    "UnconfirmedResource",
    "load_config",
    "submit_root",
    "verify_proof",
]

ROOT_HEX_LEN: Final[int] = 64
ROOT_BYTES: Final[int] = 32
MIN_CALENDARS: Final[int] = 2

SLOT_CALENDAR_ALICE: Final[str] = "HARMOS_OTS_CALENDAR_ALICE"
SLOT_CALENDAR_BOB: Final[str] = "HARMOS_OTS_CALENDAR_BOB"
SLOT_CALENDARS: Final[str] = "HARMOS_OTS_CALENDARS"
SLOT_RPC_URL: Final[str] = "HARMOS_OTS_BITCOIN_RPC_URL"
SLOT_RPC_USER: Final[str] = "HARMOS_OTS_BITCOIN_RPC_USER"
SLOT_RPC_PASSWORD: Final[str] = "HARMOS_OTS_BITCOIN_RPC_PASSWORD"

_DEFAULT_RPC_TIMEOUT: Final[float] = 10.0
_MAX_REASON_CHARS: Final[int] = 240
_JSONRPC_ID: Final[str] = "harmos-ots"
_HEX_DIGITS: Final[frozenset[str]] = frozenset("0123456789abcdefABCDEF")

# A bare serialized Timestamp does not carry its own initial message, and every
# verdict here is read from attestations, which do not depend on it. A detached
# .ots file does carry its digest and is therefore tried first.
_PLACEHOLDER_MSG: Final[bytes] = b"\x00" * ROOT_BYTES


# ---------------------------------------------------------------------------
# Failures
# ---------------------------------------------------------------------------


class AnchorsOtsError(Exception):
    """Base class for every failure this module reports."""


class MalformedRoot(AnchorsOtsError):
    """The root to be submitted is not 64 hexadecimal characters."""


class MalformedProof(AnchorsOtsError):
    """The supplied bytes are not an OpenTimestamps proof."""


class NoCalendarAccepted(AnchorsOtsError):
    """Every configured calendar refused or failed; the verdicts say which."""

    def __init__(self, verdicts: list[CalendarVerdict]) -> None:
        self.verdicts = verdicts
        detail = "; ".join(
            f"{verdict.url}: {verdict.error or 'rejected'}" for verdict in verdicts
        )
        super().__init__(
            f"no calendar accepted the root ({detail or 'no calendars configured'})"
        )


class UnconfirmedResource(AnchorsOtsError):
    """A required configuration slot is missing, empty, or insufficient."""

    def __init__(self, slot: str, reason: str = "") -> None:
        self.slot = slot
        message = f"configuration slot {slot} is missing or empty"
        if reason:
            message = f"configuration slot {slot}: {reason}"
        super().__init__(message)


# ---------------------------------------------------------------------------
# Value types
# ---------------------------------------------------------------------------


@dataclass
class CalendarVerdict:
    """What one calendar did with one submission."""

    url: str
    accepted: bool
    error: str | None = None
    proof: bytes | None = None


@dataclass
class Submission:
    """The verdicts from every calendar, plus the accepted proof bytes."""

    verdicts: list[CalendarVerdict]
    proof: bytes


@dataclass
class AnchorsOtsAnchorStatus:
    """Whether a proof has reached Bitcoin, as confirmed by a node."""

    complete: bool
    block_height: int | None
    pending: int
    error: str | None = None


@dataclass
class BitcoinRpc:
    """Bitcoin Core JSON-RPC endpoint. The password never appears in a repr."""

    url: str
    user: str
    password: str = field(repr=False)
    timeout: float = _DEFAULT_RPC_TIMEOUT

    def call(self, method: str, params: list[object]) -> object:
        """Call one JSON-RPC 1.0 method and return its result.

        Raises ``AnchorsOtsError`` naming the cause for a non-2xx response, an
        unreachable or timed-out socket, an empty body, a body that is not JSON,
        a JSON-RPC error object, or a response that carries no result.
        """
        if not isinstance(method, str) or not method:
            raise AnchorsOtsError("rpc method must be a non-empty string")

        body = json.dumps(
            {
                "jsonrpc": "1.0",
                "id": _JSONRPC_ID,
                "method": method,
                "params": list(params),
            }
        ).encode("utf-8")
        credentials = base64.b64encode(
            f"{self.user}:{self.password}".encode("utf-8")
        ).decode("ascii")
        request = urllib.request.Request(
            self.url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Authorization": f"Basic {credentials}",
            },
            method="POST",
        )

        call_timeout = (
            float(self.timeout)
            if self.timeout and self.timeout > 0
            else _DEFAULT_RPC_TIMEOUT
        )
        try:
            with urllib.request.urlopen(request, timeout=call_timeout) as response:
                # A redirect is followed by urllib before we see the response, so
                # the only safe rule is to refuse anything read from a host other
                # than the one configured.
                located = response.geturl() if hasattr(response, "geturl") else None
                if isinstance(located, str) and _host_of(located) != _host_of(self.url):
                    raise AnchorsOtsError(
                        f"bitcoin rpc redirected to {_host_of(located)}, refusing to "
                        "read the response"
                    )
                raw = response.read()
        except urllib.error.HTTPError as exc:
            raise AnchorsOtsError(
                f"bitcoin rpc returned HTTP {exc.code} for {method}"
            ) from exc
        except urllib.error.URLError as exc:
            raise AnchorsOtsError(
                f"bitcoin rpc unreachable: {_short_reason(exc)}"
            ) from exc
        except TimeoutError as exc:
            raise AnchorsOtsError(f"bitcoin rpc timed out on {method}") from exc

        if not raw:
            raise AnchorsOtsError(f"bitcoin rpc returned an empty body for {method}")
        try:
            document = json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise AnchorsOtsError(
                f"bitcoin rpc returned {len(raw)} bytes that are not JSON"
            ) from exc
        if not isinstance(document, dict):
            raise AnchorsOtsError("bitcoin rpc returned a JSON document that is not an object")

        error = document.get("error")
        if error:
            detail = error.get("message") if isinstance(error, dict) else error
            raise AnchorsOtsError(
                f"bitcoin rpc error on {method}: {str(detail)[:_MAX_REASON_CHARS]}"
            )
        if "result" not in document:
            raise AnchorsOtsError(f"bitcoin rpc response for {method} carries no result")
        return document["result"]


@dataclass
class OtsConfig:
    """Resolved configuration: two named calendars, an explicit set, and an RPC."""

    calendar_alice: str
    calendar_bob: str
    rpc: BitcoinRpc
    calendars: list[str]


# ---------------------------------------------------------------------------
# Small shared helpers
# ---------------------------------------------------------------------------


def _short_reason(exc: BaseException) -> str:
    """One line naming the cause, with no credentials and no stack."""
    if isinstance(exc, urllib.error.HTTPError):
        reason = f"HTTP {exc.code} {exc.reason}"
    elif isinstance(exc, urllib.error.URLError):
        reason = f"unreachable: {exc.reason}"
    elif isinstance(exc, TimeoutError):
        reason = "timed out"
    else:
        detail = str(exc).strip() or "no detail"
        reason = f"{type(exc).__name__}: {detail}"
    return reason[:_MAX_REASON_CHARS]


def _host_of(url: str) -> str:
    return urllib.parse.urlsplit(url).hostname or ""


def _clean(value: str | None) -> str:
    return value.strip() if isinstance(value, str) else ""


def _require_slot(env: Mapping[str, str], slot: str) -> str:
    value = _clean(env.get(slot))
    if not value:
        raise UnconfirmedResource(slot)
    return value


def _split_calendars(value: str) -> list[str]:
    ordered: list[str] = []
    for chunk in value.split(","):
        url = chunk.strip()
        if url and url not in ordered:
            ordered.append(url)
    return ordered


def _distinct_urls(values: Iterable[object]) -> list[str]:
    ordered: list[str] = []
    for value in values:
        if not isinstance(value, str):
            raise UnconfirmedResource(
                SLOT_CALENDARS,
                f"calendar entry is {type(value).__name__}, not text",
            )
        url = value.strip()
        if url and url not in ordered:
            ordered.append(url)
    return ordered


def _require_two_calendars(values: Sequence[str]) -> list[str]:
    if isinstance(values, (str, bytes)):
        raise UnconfirmedResource(
            SLOT_CALENDARS,
            f"expected a sequence of calendar URLs, got a single {type(values).__name__}",
        )
    try:
        collected = _distinct_urls(list(values))
    except TypeError as exc:
        raise UnconfirmedResource(
            SLOT_CALENDARS, f"expected a sequence of calendar URLs, got {type(values).__name__}"
        ) from exc
    if len(collected) < MIN_CALENDARS:
        raise UnconfirmedResource(
            SLOT_CALENDARS,
            f"need at least {MIN_CALENDARS} distinct calendar URLs, got {len(collected)}",
        )
    return collected


def _validate_root(root_hex: str) -> bytes:
    if not isinstance(root_hex, str):
        raise MalformedRoot(
            f"root must be {ROOT_HEX_LEN} hexadecimal characters, got "
            f"{type(root_hex).__name__}"
        )
    text = root_hex.strip()
    if len(text) != ROOT_HEX_LEN:
        raise MalformedRoot(
            f"root must be {ROOT_HEX_LEN} hexadecimal characters, got "
            f"{len(text)} characters"
        )
    offenders = sorted({char for char in text if char not in _HEX_DIGITS})
    if offenders:
        raise MalformedRoot(
            f"root contains non-hexadecimal characters {offenders[:4]!r}"
        )
    return bytes.fromhex(text)


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------


def load_config(env: Mapping[str, str]) -> OtsConfig:
    """Resolve configuration from a mapping. Reads nothing else.

    The Bitcoin RPC endpoint is validated first, then its user, then its
    password, so the reported slot is the first one actually missing. The
    calendar set comes from ``HARMOS_OTS_CALENDARS`` when it is present, and
    otherwise from the named Alice and Bob slots; either way it must hold at
    least two distinct URLs, because one calendar is not independent evidence.
    """
    rpc_url = _require_slot(env, SLOT_RPC_URL)
    rpc_user = _require_slot(env, SLOT_RPC_USER)
    rpc_password = _require_slot(env, SLOT_RPC_PASSWORD)

    alice = _clean(env.get(SLOT_CALENDAR_ALICE))
    bob = _clean(env.get(SLOT_CALENDAR_BOB))
    explicit = _clean(env.get(SLOT_CALENDARS))

    if explicit:
        calendars = _split_calendars(explicit)
    else:
        if not alice:
            raise UnconfirmedResource(SLOT_CALENDAR_ALICE)
        if not bob:
            raise UnconfirmedResource(SLOT_CALENDAR_BOB)
        calendars = [url for url in (alice, bob) if url]
        calendars = list(dict.fromkeys(calendars))

    if len(calendars) < MIN_CALENDARS:
        raise UnconfirmedResource(
            SLOT_CALENDARS,
            f"need at least {MIN_CALENDARS} distinct calendar URLs, got {len(calendars)}",
        )

    rpc = BitcoinRpc(url=rpc_url, user=rpc_user, password=rpc_password)
    return OtsConfig(
        calendar_alice=alice, calendar_bob=bob, rpc=rpc, calendars=calendars
    )


# ---------------------------------------------------------------------------
# Submission
# ---------------------------------------------------------------------------


def _build_calendar(url: str, allowed: Sequence[str]) -> RemoteCalendar:
    """A calendar client pinned to exactly the configured URLs."""
    whitelist: UrlWhitelist | None
    try:
        whitelist = UrlWhitelist(list(allowed))
    except TypeError:
        whitelist = None
    if whitelist is not None:
        try:
            return RemoteCalendar(url, whitelist=whitelist)
        except TypeError:
            whitelist = None
    return RemoteCalendar(url)


def _require_http_url(url: str) -> None:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        raise ValueError(f"calendar URL {url!r} is not an http or https URL")


def _serialize_detached(timestamp: Timestamp) -> bytes:
    context = BytesSerializationContext()
    DetachedTimestampFile(OpSHA256(), timestamp).serialize(context)
    return context.getbytes()


def _submit_to_calendar(
    url: str, root: bytes, allowed: Sequence[str], timeout: float
) -> bytes:
    """One calendar, one attempt. Returns the proof bytes or raises."""
    _require_http_url(url)
    calendar = _build_calendar(url, allowed)
    timestamp = calendar.submit(root, timeout=timeout)
    if not isinstance(timestamp, Timestamp):
        raise AnchorsOtsError(
            f"calendar returned {type(timestamp).__name__}, not a timestamp"
        )
    return _serialize_detached(timestamp)


def submit_root(
    root_hex: str,
    calendars: Sequence[str],
    timeout: float = 10.0,
    attempts: int = 2,
) -> Submission:
    """Submit one root to every calendar and return the first accepted proof.

    Raises ``MalformedRoot`` when the root is not 64 hexadecimal characters,
    ``UnconfirmedResource`` when fewer than two distinct calendar URLs are
    supplied, and ``NoCalendarAccepted`` when every calendar refused. A single
    calendar failing, timing out or answering with something that is not a proof
    becomes that calendar's verdict and never aborts the rest.
    """
    root = _validate_root(root_hex)
    urls = _require_two_calendars(calendars)
    if not isinstance(attempts, int) or isinstance(attempts, bool):
        raise AnchorsOtsError(
            f"attempts must be an int, got {type(attempts).__name__}"
        )
    if attempts < 1:
        raise AnchorsOtsError(f"attempts must be at least 1, got {attempts}")
    if not isinstance(timeout, (int, float)) or isinstance(timeout, bool) or timeout <= 0:
        raise AnchorsOtsError(f"timeout must be a positive number, got {timeout!r}")

    verdicts: list[CalendarVerdict] = []
    accepted_proof: bytes | None = None

    for url in urls:
        accepted = False
        failure: str | None = None
        accepted_candidate: bytes | None = None
        for _ in range(attempts):
            try:
                candidate = _submit_to_calendar(url, root, urls, float(timeout))
            except Exception as exc:  # any calendar failure becomes a verdict
                failure = _short_reason(exc)
                continue
            if not candidate:
                failure = "calendar returned an empty proof"
                continue
            accepted = True
            failure = None
            accepted_candidate = candidate
            if accepted_proof is None:
                accepted_proof = candidate
            break
        verdicts.append(
            CalendarVerdict(
                url=url,
                accepted=accepted,
                error=failure,
                proof=accepted_candidate,
            )
        )

    if accepted_proof is None:
        raise NoCalendarAccepted(verdicts)
    return Submission(verdicts=verdicts, proof=accepted_proof)


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------


def _parse_proof(proof: bytes) -> Timestamp:
    if not isinstance(proof, (bytes, bytearray, memoryview)):
        raise MalformedProof(f"proof must be bytes, got {type(proof).__name__}")
    raw = bytes(proof)
    if not raw:
        raise MalformedProof("proof is 0 bytes")

    reasons: list[str] = []
    try:
        detached = DetachedTimestampFile.deserialize(BytesDeserializationContext(raw))
        return detached.timestamp
    except Exception as exc:  # any parse failure is a MalformedProof
        reasons.append(f"detached: {_short_reason(exc)}")
    try:
        return Timestamp.deserialize(
            BytesDeserializationContext(raw), _PLACEHOLDER_MSG
        )
    except Exception as exc:
        reasons.append(f"timestamp: {_short_reason(exc)}")
    raise MalformedProof(
        f"proof of {len(raw)} bytes did not deserialize ({'; '.join(reasons)})"
    )


def _iter_attestations(timestamp: Timestamp) -> Iterator[TimeAttestation]:
    """Yield every attestation in the tree once, whatever the traversal shape."""
    enumerate_all = getattr(timestamp, "all_attestations", None)
    if callable(enumerate_all):
        for item in enumerate_all():
            yield cast(
                TimeAttestation, item[-1] if isinstance(item, tuple) else item
            )
        return

    stack: list[Timestamp] = [timestamp]
    seen: set[int] = set()
    while stack:
        node = stack.pop()
        identity = id(node)
        if identity in seen:
            continue
        seen.add(identity)
        for attestation in cast(Iterable[TimeAttestation], node.attestations):
            yield attestation
        children = getattr(node.ops, "values", None)
        if callable(children):
            stack.extend(cast(Iterable[Timestamp], children()))


def verify_proof(proof: bytes, rpc: BitcoinRpc, timeout: float = 10.0) -> AnchorsOtsAnchorStatus:
    """Report whether a proof has reached a Bitcoin block, as a node sees it.

    Raises ``MalformedProof`` when the bytes are not an OpenTimestamps proof. An
    unreachable, slow or misbehaving node never raises: it yields
    ``complete=False``, ``block_height=None``, the pending count, and an error
    naming the cause. Completion is only ever claimed when the attested block is
    at or below the node's current tip.

    This function has no root argument, so it reports what the proof attests and
    nothing about which root that proof belongs to; a caller comparing against a
    stored root must do that comparison itself.
    """
    timestamp = _parse_proof(proof)

    pending = 0
    heights: set[int] = set()
    for attestation in _iter_attestations(timestamp):
        if isinstance(attestation, PendingAttestation):
            pending += 1
        elif isinstance(attestation, BitcoinBlockHeaderAttestation):
            height = attestation.height
            if isinstance(height, int) and not isinstance(height, bool):
                heights.add(height)

    if not heights:
        return AnchorsOtsAnchorStatus(complete=False, block_height=None, pending=pending)

    node = rpc if rpc.timeout == timeout else replace(rpc, timeout=timeout)
    try:
        tip = node.call("getblockcount", [])
    except Exception as exc:  # an unreachable node must never become a claim
        return AnchorsOtsAnchorStatus(
            complete=False,
            block_height=None,
            pending=pending,
            error=f"bitcoin node unavailable: {_short_reason(exc)}",
        )

    if isinstance(tip, bool) or not isinstance(tip, int):
        return AnchorsOtsAnchorStatus(
            complete=False,
            block_height=None,
            pending=pending,
            error=f"getblockcount returned {type(tip).__name__}, not a block height",
        )

    confirmed = sorted(height for height in heights if height <= tip)
    if not confirmed:
        return AnchorsOtsAnchorStatus(
            complete=False,
            block_height=None,
            pending=pending,
            error=(
                f"attested block {min(heights)} is above the node tip {tip}, "
                "so the block is not yet known"
            ),
        )

    return AnchorsOtsAnchorStatus(
        complete=True, block_height=confirmed[-1], pending=pending
    )