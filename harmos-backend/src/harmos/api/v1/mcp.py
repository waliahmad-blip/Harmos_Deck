# -*- coding: utf-8 -*-
"""Harmos MCP door — the machine-readable proof surface (Drop 7).

The deck's thesis is "Machines Act. Nobody Can Prove It." — and Harmos
answers with receipts, chains, and passports. Until now those proofs
were spoken to browsers. This file opens the same proofs to *agents*:
any MCP-speaking client (Claude, GPT, a custodian bot, a regulator's
script) can ask the ledger directly and get a verdict it can recompute
itself.

THE PROTOCOL
------------
Model Context Protocol, JSON-RPC 2.0, Streamable HTTP in its plainest
honest form: one POST endpoint, one JSON response per request. No SSE
streams (a GET returns 405 with ``Allow: POST`` — the spec blesses a
server that never streams). No JSON-RPC batching (removed from the
protocol in the 2025-03-26 revision; we answer batch arrays with a
spec-correct Invalid Request). Methods served:

  initialize                 handshake + version negotiation
  notifications/initialized  client's ready signal — accepted, no reply
  ping                       liveness — empty result, nothing else
  tools/list                 the tool manifest with full schemas
  tools/call                 run one tool, get structured proof

THE THREE TOOLS — the "prove it" trio
-------------------------------------
Every tool is READ-ONLY and answers from data that is already public
by design (the receipts wall, the Explorer's chain read, the masked
passport). Nothing here writes, nothing here leaks PII, nothing here
requires a session — the capability is knowing the identifier, same as
the public Explorer pages.

  harmos_verify_receipt      Post-quantum signature + integrity verdict
                             on one execution receipt — by ledger id or
                             by inline document. When both are given, the
                             ledger copy is canonical and the inline one
                             is cross-checked against it.
  harmos_verify_deal_chain   Recompute a Bazar deal's entire merkle
                             chain — every leaf, in order, head compared
                             against the deal's projection. Tamper names
                             the broken sequence number.
  harmos_herald_passport     The masked public passport: Verdict score,
                             sealed deal count, kept-word percentage,
                             active vouch stakes. No phone, no PII.

HONESTY CONTRACT
----------------
* A tool that cannot prove says so — ``isError: true`` with a plain
  sentence, never a fabricated verdict.
* ``verified`` means *recomputed just now*, not "looked up a flag".
* Crypto claims are labeled with the algorithm actually executed
  (NIST FIPS 204 ML-DSA-87), and ledger cross-checks are reported
  separately from signature validity — a valid signature on a document
  the ledger never saw is reported as exactly that.
* Every call is audit-logged (tool, ok/fail, ms, client) — arguments
  are logged by identifier only, never full bodies.

USPTO Patent #63/915,788 · Three sovereigns. One quorum.
"""
from __future__ import annotations

import json
import logging
import time
from typing import Any, Callable, Coroutine, Dict, List, Optional, Tuple

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from harmos.database import AsyncSessionLocal
from harmos.models.bazar import utc_now
from harmos.models.core import ExecutionReceiptModel
from harmos.services.bazar_deals import ChainWriter
from harmos.services.bazar_reputation import (
    HeraldNotFoundError,
    leaderboard_service,
)
from harmos.services.conclave_service import verify_receipt_static
from sqlalchemy import select

logger = logging.getLogger("harmos.api.v1.mcp")

router = APIRouter()


# ==============================================================================
# SECTION 0: CONSTANTS — the protocol vocabulary, closed and explicit
# ==============================================================================

SERVER_NAME = "harmos-mcp"
SERVER_VERSION = "1.0.0"

# Protocol revisions this door speaks, newest first. The initialize
# handshake negotiates: we echo the client's version when we speak it,
# otherwise we answer with our newest and the client decides whether to
# stay. (Spec: the server SHOULD respond with a version it supports;
# the client SHOULD disconnect if it cannot speak it.)
SUPPORTED_PROTOCOL_VERSIONS: Tuple[str, ...] = (
    "2025-06-18",
    "2025-03-26",
    "2024-11-05",
)
DEFAULT_PROTOCOL_VERSION = SUPPORTED_PROTOCOL_VERSIONS[0]

# JSON-RPC 2.0 error codes — the protocol's own closed vocabulary.
# Tool *execution* failures (not found, ledger unreachable) are NOT
# protocol errors: they come back as successful responses carrying
# isError: true, per MCP convention, so the agent can read the reason.
ERR_PARSE_ERROR = -32700        # body was not JSON at all
ERR_INVALID_REQUEST = -32600    # JSON, but not a JSON-RPC request
ERR_METHOD_NOT_FOUND = -32601   # method we do not serve
ERR_INVALID_PARAMS = -32602     # params failed the method's schema
ERR_INTERNAL = -32603           # our fault, honestly owned

# The instructions string an MCP client shows its model. Short, plain,
# and honest about scope: three read-only proof tools, nothing else.
SERVER_INSTRUCTIONS = (
    "Harmos proof door. Three read-only tools: verify an execution "
    "receipt's post-quantum signature (by ledger id or inline document), "
    "recompute a Bazar deal's merkle chain end to end, and read a "
    "herald's masked public passport (Verdict score, sealed deals, "
    "kept word). Every verdict is recomputed live — never cached, "
    "never a flag lookup. If a thing cannot be proven, the tool says "
    "so instead of guessing."
)

# Rate doctrine: proof reads are cheap but not free — each chain verify
# walks every leaf. A sliding window per client key keeps one runaway
# agent from walking every chain on earth in a loop. 429 is answered
# at the HTTP layer with Retry-After, before JSON-RPC parsing begins.
RATE_LIMIT_CALLS = 60           # calls ...
RATE_LIMIT_WINDOW_S = 60        # ... per rolling minute per client key

# Body doctrine: a receipt document is kilobytes, never megabytes. Any
# body past this ceiling is refused whole (413) before parsing — a
# 200 MB "receipt" is an attack or a bug, and neither deserves RAM.
MAX_BODY_BYTES = 2 * 1024 * 1024

# The audit ring: the last N tool calls, in memory, for the Sentinel
# console's eyes. Identifiers and timings only — argument bodies are
# never recorded (a receipt document is a full attestation, not log
# fodder). Process-local truth: the gateway is one process, so the
# ring is complete, not sampled.
AUDIT_RING_SIZE = 200


# ==============================================================================
# SECTION 1: THE RATE WINDOW — small, honest, in-memory
# ==============================================================================
#
# The gateway is a single process (the pilot's shape), so an in-memory
# window is the truth, not an approximation: there is no second node
# that could disagree. If the process restarts the window resets — a
# minute of extra proofs is an acceptable cost for zero new deps.

_client_calls: Dict[str, List[float]] = {}


def _client_key(request: Request) -> str:
    """Best-effort client identity for the rate window.

    Behind the cloudflared tunnel the socket peer is always local, so
    the honest chain is: CF-Connecting-IP (Cloudflare's word about the
    visitor) → X-Forwarded-For's first hop → the socket peer. Never
    trust a middle hop of XFF — the first is what the edge asserted.
    """
    cf = request.headers.get("cf-connecting-ip")
    if cf:
        return cf.strip()
    xff = request.headers.get("x-forwarded-for")
    if xff:
        first = xff.split(",")[0].strip()
        if first:
            return first
    return request.client.host if request.client else "unknown"


def _rate_check(key: str) -> Tuple[bool, int]:
    """Slide the window for ``key``. Returns (allowed, retry_after_s).
    Stale keys are pruned as we go — a client who left an hour ago
    holds no memory hostage."""
    now = time.monotonic()
    floor = now - RATE_LIMIT_WINDOW_S
    for stale in [k for k, v in _client_calls.items()
                  if not v or v[-1] <= floor]:
        _client_calls.pop(stale, None)
    calls = [t for t in _client_calls.get(key, []) if t > floor]
    if len(calls) >= RATE_LIMIT_CALLS:
        retry = max(1, int(RATE_LIMIT_WINDOW_S - (now - calls[0])) + 1)
        _client_calls[key] = calls
        return False, retry
    calls.append(now)
    _client_calls[key] = calls
    return True, 0


# The audit ring — see AUDIT_RING_SIZE's doctrine above. A deque with
# maxlen is the whole mechanism: appends never fail, old entries fall
# off the back, and the Sentinel console reads newest-first.
from collections import deque  # noqa: E402  (kept near its doctrine)

_AUDIT: "deque[Dict[str, Any]]" = deque(maxlen=AUDIT_RING_SIZE)


def _audit(tool: str, ok: bool, ms: int, client: str,
           ident: Optional[str]) -> None:
    """One line of memory per call — who asked, what proof, how long."""
    _AUDIT.append({
        "tool": tool,
        "ok": ok,
        "ms": ms,
        "client": client,
        "ident": ident,          # receipt_id / deal_id / herald_id only
        "at": utc_now(),
    })


def mcp_audit(limit: int = 50) -> List[Dict[str, Any]]:
    """Newest-first read of the ring. The Sentinel console's seam —
    same discipline as the notification dispatcher's integration
    report: observation without exposure."""
    return list(_AUDIT)[-limit:][::-1]


# ==============================================================================
# SECTION 2: JSON-RPC FRAMING — the envelope, validated before anything runs
# ==============================================================================
#
# A JSON-RPC request is: {"jsonrpc": "2.0", "id": <str|int|null>,
# "method": <str>, "params": <object>} — a notification is the same
# minus "id". We validate the envelope strictly and answer errors with
# the same discipline, because an agent reading this door should be
# able to trust the error channel as much as the result channel.

def _error_reply(msg_id: Any, code: int, message: str,
                 data: Optional[Any] = None) -> Dict[str, Any]:
    """A JSON-RPC error object. ``id`` is null when the request's own
    id could not be determined (spec mandate)."""
    err: Dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    return {"jsonrpc": "2.0", "id": msg_id, "error": err}


def _result_reply(msg_id: Any, result: Any) -> Dict[str, Any]:
    """A JSON-RPC success object — result rides verbatim."""
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def _validate_envelope(msg: Any) -> Tuple[Optional[Dict[str, Any]],
                                          Optional[Dict[str, Any]]]:
    """Check the JSON-RPC envelope. Returns (request, error_reply) —
    exactly one is non-None. The request tuple carries (id, method,
    params, is_notification) under plain keys for the dispatcher."""
    if not isinstance(msg, dict):
        return None, _error_reply(
            None, ERR_INVALID_REQUEST,
            "request body must be a single JSON-RPC object "
            "(batch arrays are not served — removed from MCP in "
            "the 2025-03-26 revision)")
    if msg.get("jsonrpc") != "2.0":
        return None, _error_reply(
            msg.get("id"), ERR_INVALID_REQUEST,
            '"jsonrpc" must be the string "2.0"')
    method = msg.get("method")
    if not isinstance(method, str) or not method:
        return None, _error_reply(
            msg.get("id"), ERR_INVALID_REQUEST,
            '"method" must be a non-empty string')
    msg_id = msg.get("id")
    is_notification = "id" not in msg
    if not is_notification and msg_id is not None and not isinstance(
            msg_id, (str, int)):
        return None, _error_reply(
            None, ERR_INVALID_REQUEST,
            '"id" must be a string, an integer, or absent')
    params = msg.get("params")
    if params is not None and not isinstance(params, dict):
        return None, _error_reply(
            msg_id, ERR_INVALID_REQUEST,
            '"params" must be an object when present '
            "(this door takes no positional arrays)")
    return {
        "id": msg_id,
        "method": method,
        "params": params or {},
        "is_notification": is_notification,
    }, None


# ==============================================================================
# SECTION 3: TOOL MANIFEST — names, schemas, annotations (closed vocabulary)
# ==============================================================================
#
# The manifest is data, not code: a client reads it via tools/list and
# can validate its own arguments before calling. ``outputSchema`` is
# declared for every tool so 2025-03-26+ clients can trust
# ``structuredContent``; older clients ignore it and read the text
# block, which carries the same JSON.

TOOL_VERIFY_RECEIPT = "harmos_verify_receipt"
TOOL_VERIFY_DEAL_CHAIN = "harmos_verify_deal_chain"
TOOL_HERALD_PASSPORT = "harmos_herald_passport"

TOOL_NAMES: Tuple[str, ...] = (
    TOOL_VERIFY_RECEIPT,
    TOOL_VERIFY_DEAL_CHAIN,
    TOOL_HERALD_PASSPORT,
)

_READ_ONLY_ANNOTATIONS: Dict[str, Any] = {
    "readOnlyHint": True,
    "destructiveHint": False,
    "idempotentHint": True,
    "openWorldHint": True,
}

_TOOLS: List[Dict[str, Any]] = [
    {
        "name": TOOL_VERIFY_RECEIPT,
        "title": "Verify an execution receipt",
        "description": (
            "Verify the post-quantum signature (NIST FIPS 204 ML-DSA-87) "
            "and integrity of one Harmos execution receipt. Pass either "
            "a receipt_id (the ledger's copy is fetched and verified) or "
            "a full receipt document (verified as provided). When both "
            "are given, the ledger copy is canonical and the inline "
            "document is cross-checked against it — a valid signature on "
            "a document the ledger never saw is reported as exactly "
            "that. The verdict is recomputed live on every call."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "receipt_id": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": 128,
                    "description": "Ledger identifier of the receipt.",
                },
                "receipt": {
                    "type": "object",
                    "description": "A full receipt document to verify "
                                   "as provided (no ledger lookup "
                                   "unless it also carries a known "
                                   "receipt_id).",
                },
            },
            "additionalProperties": False,
        },
        "outputSchema": {
            "type": "object",
            "properties": {
                "verified": {"type": "boolean"},
                "receipt_id": {"type": ["string", "null"]},
                "source": {"type": "string",
                           "enum": ["ledger", "provided"]},
                "pqc_valid": {"type": "boolean"},
                "algorithm": {"type": "string"},
                "ledger_crosscheck": {
                    "type": ["object", "null"],
                    "properties": {
                        "found_on_ledger": {"type": "boolean"},
                        "leaf_hash_matches": {"type": ["boolean", "null"]},
                    },
                },
                "details": {"type": "object"},
                "verified_at": {"type": "number"},
            },
            "required": ["verified", "source", "pqc_valid",
                         "algorithm", "verified_at"],
        },
        "annotations": dict(_READ_ONLY_ANNOTATIONS),
    },
    {
        "name": TOOL_VERIFY_DEAL_CHAIN,
        "title": "Verify a Bazar deal chain",
        "description": (
            "Recompute a Bazar deal's entire merkle chain — every sealed "
            "leaf in sequence, each hash rebuilt from its parts "
            "(prev_leaf | event_type | canonical payload | timestamp), "
            "and the computed head compared against the deal's recorded "
            "projection. Any edit, deletion, or reorder names the broken "
            "sequence number. The answer is a recomputation, never a "
            "cached flag."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "deal_id": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": 64,
                    "description": "The deal's identifier (deal_…).",
                },
            },
            "required": ["deal_id"],
            "additionalProperties": False,
        },
        "outputSchema": {
            "type": "object",
            "properties": {
                "deal_id": {"type": "string"},
                "chain_length": {"type": "integer"},
                "verified": {"type": "boolean"},
                "broken_at_seq": {"type": ["integer", "null"]},
                "head_matches_projection": {"type": "boolean"},
                "computed_head": {"type": ["string", "null"]},
                "verified_at": {"type": "number"},
            },
            "required": ["deal_id", "chain_length", "verified",
                         "head_matches_projection", "verified_at"],
        },
        "annotations": dict(_READ_ONLY_ANNOTATIONS),
    },
    {
        "name": TOOL_HERALD_PASSPORT,
        "title": "Read a herald's public passport",
        "description": (
            "The masked public passport of one Bazar herald: Verdict "
            "score, sealed deal count, kept-word percentage, active "
            "vouch stakes. Masked by design — no phone, no PII, only the "
            "sealed numbers a counterparty sees before opening a room. "
            "Trust precedes signup; this is the read that precedes "
            "trust."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "herald_id": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": 64,
                    "description": "The herald's identifier (h_…).",
                },
            },
            "required": ["herald_id"],
            "additionalProperties": False,
        },
        "outputSchema": {
            "type": "object",
            "properties": {
                "herald_id": {"type": "string"},
                "display_name": {"type": ["string", "null"]},
                "verdict": {"type": ["integer", "number", "null"]},
                "tier": {"type": ["string", "null"]},
                "sealed_deals": {"type": ["integer", "null"]},
                "disputes_lost": {"type": ["integer", "null"]},
                "kept_word_pct": {"type": ["number", "null"]},
                "vouches_received": {"type": ["integer", "null"]},
                "vouch_stakes_active": {"type": ["integer", "null"]},
                "country_hint": {"type": ["string", "null"]},
                "display_currency": {"type": ["string", "null"]},
                "member_since": {"type": ["number", "null"]},
                "masked": {"type": "boolean"},
                "read_at": {"type": "number"},
            },
            "required": ["herald_id", "masked", "read_at"],
        },
        "annotations": dict(_READ_ONLY_ANNOTATIONS),
    },
]


# ==============================================================================
# SECTION 4: TOOL HANDLERS — the three proofs, each recomputed live
# ==============================================================================
#
# Every handler takes the already-validated arguments object and returns
# (payload, is_error). A payload with is_error=True is a *tool* failure
# — the protocol exchange itself succeeded, and the content carries a
# plain sentence an agent can read aloud. Handlers never raise: their
# worst day is an honest isError, never a dropped connection.

# What a full execution receipt document is expected to carry. The
# shape notes are diagnostics, not verdicts: a receipt can verify with
# fields missing (the signature covers what it covers), and the caller
# deserves to see the inventory plainly.
_RECEIPT_EXPECTED_FIELDS: Tuple[str, ...] = (
    "receipt_id",
    "agent_id",
    "action",
    "conclave_verdict",
    "timestamp",
    "nonce",
    "manifest_hash",
    "cryptographic_attestation",
)


def _receipt_shape_notes(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Field inventory of a receipt document — which expected parts are
    present, which are absent. Honest diagnostics for the calling
    agent: 'signature invalid AND half the document missing' is a
    different story than 'signature invalid'."""
    present = [f for f in _RECEIPT_EXPECTED_FIELDS if f in doc]
    return {
        "fields_present": present,
        "fields_missing": [f for f in _RECEIPT_EXPECTED_FIELDS
                           if f not in doc],
        "field_count": len(doc),
    }


async def _tool_verify_receipt(arguments: Dict[str, Any]
                               ) -> Tuple[Dict[str, Any], bool]:
    """Verify one execution receipt — by ledger id, by inline document,
    or both (ledger copy canonical, inline cross-checked).

    The verdict comes from conclave_service.verify_receipt_static — the
    same ML-DSA-87 signature AND revocation-clearance verification the
    /v1/receipts/verify endpoint runs, executed fresh on this call against
    the startup-loaded signed revocation bundle. Ledger membership is reported
    SEPARATELY from signature validity: a beautifully signed forgery is
    still a forgery, and the answer must say so.
    """
    receipt_id = arguments.get("receipt_id")
    inline = arguments.get("receipt")

    ledger_doc: Optional[Dict[str, Any]] = None
    ledger_leaf: Optional[str] = None
    if isinstance(receipt_id, str) and receipt_id:
        s = AsyncSessionLocal()
        try:
            row = (await s.execute(
                select(ExecutionReceiptModel)
                .where(ExecutionReceiptModel.receipt_id == receipt_id)
            )).scalar_one_or_none()
            if row is not None:
                ledger_leaf = row.merkle_leaf_hash
                if row.full_receipt_json:
                    try:
                        ledger_doc = json.loads(row.full_receipt_json)
                    except (TypeError, ValueError):
                        ledger_doc = None
        finally:
            await s.close()
        if row is None and not isinstance(inline, dict):
            return ({
                "error": (f"receipt '{receipt_id}' is not on this "
                          f"ledger — and no inline document was given "
                          f"to verify"),
            }, True)

    # Choose the canonical document: the ledger's copy when we have it,
    # the caller's inline document otherwise.
    source = "ledger" if ledger_doc is not None else "provided"
    doc = ledger_doc if ledger_doc is not None else inline

    if not isinstance(doc, dict):
        if isinstance(receipt_id, str) and receipt_id:
            return ({
                "error": (f"receipt '{receipt_id}' is on the ledger but "
                          f"carries no full receipt document — the "
                          f"summary columns alone cannot be "
                          f"re-verified; export the full receipt first"),
            }, True)
        return ({
            "error": "no verifiable receipt supplied — pass receipt_id "
                     "or a full receipt document",
        }, True)

    try:
        from harmos.lib.key_class import declared_key_class
        from harmos.lib.revocation import RevocationError
        from harmos.lib.revocation_store import STORE, RevocationStoreError
        try:
            _rev_list = STORE.get("receipts")
        except (RevocationStoreError, RevocationError):
            _rev_list = None
        pqc_valid = bool(verify_receipt_static(
            doc, revocation_list=_rev_list,
            expected_key_class=declared_key_class()))
    except Exception as exc:  # noqa: BLE001 — a malformed doc is a NO
        logger.info("mcp receipt verify raised on doc: %s",
                    type(exc).__name__)
        pqc_valid = False

    # Cross-check the inline document against the ledger when both exist:
    # the inline doc's leaf hash (wherever it records one) must equal the
    # ledger row's. Uncomparable is reported as null, never guessed.
    crosscheck: Optional[Dict[str, Any]] = None
    if ledger_doc is not None and isinstance(inline, dict):
        inline_leaf = (
            inline.get("merkle_leaf_hash")
            or (inline.get("trace") or {}).get("merkle_leaf_hash")
        )
        crosscheck = {
            "found_on_ledger": True,
            "leaf_hash_matches": (None if inline_leaf is None
                                  or ledger_leaf is None
                                  else inline_leaf == ledger_leaf),
        }
    elif isinstance(receipt_id, str) and receipt_id:
        crosscheck = {
            "found_on_ledger": ledger_doc is not None,
            "leaf_hash_matches": None,
        }

    return ({
        "verified": pqc_valid,
        "receipt_id": doc.get("receipt_id")
                      or (receipt_id if isinstance(receipt_id, str)
                          else None),
        "source": source,
        "pqc_valid": pqc_valid,
        "algorithm": "NIST FIPS 204 ML-DSA-87",
        "ledger_crosscheck": crosscheck,
        "details": {
            "signature_valid": pqc_valid,
            "tamper_detected": not pqc_valid,
            "shape": _receipt_shape_notes(doc),
            "note": ("verdict recomputed live from the document — "
                     "never a cached flag"),
        },
        "verified_at": utc_now(),
    }, False)


async def _tool_verify_deal_chain(arguments: Dict[str, Any]
                                  ) -> Tuple[Dict[str, Any], bool]:
    """Recompute one deal's whole merkle chain and compare the head.

    ChainWriter.verify_chain walks every leaf in sequence and rebuilds
    each hash from its parts; the deal's recorded chain_head is the
    projection it must match. A deal that does not exist is an honest
    isError — "zero leaves" is never dressed up as "verified".
    """
    deal_id = arguments["deal_id"]  # presence guaranteed by validation
    s = AsyncSessionLocal()
    try:
        from harmos.models.bazar import (
            BazarDealEventModel,
            BazarDealModel,
        )
        deal = (await s.execute(
            select(BazarDealModel)
            .where(BazarDealModel.deal_id == deal_id)
        )).scalar_one_or_none()
        if deal is None:
            return ({
                "error": f"deal '{deal_id}' is not on this ledger",
            }, True)
        out = await ChainWriter.verify_chain(s, deal_id)

        # The chain's own vocabulary, counted: an agent reading a proof
        # should see WHAT the chain records (opened, agreed, delivered…)
        # alongside the verdict that it records it intact. Counts come
        # from the same rows the verifier just walked — no second truth.
        event_rows = (await s.execute(
            select(BazarDealEventModel.event_type)
            .where(BazarDealEventModel.deal_id == deal_id)
        )).scalars().all()
        vocabulary: Dict[str, int] = {}
        for et in event_rows:
            vocabulary[et] = vocabulary.get(et, 0) + 1
        out["event_vocabulary"] = vocabulary
        out["note"] = ("every leaf recomputed in sequence; the computed "
                       "head is compared against the deal's recorded "
                       "projection")
        return out, False
    finally:
        await s.close()


async def _tool_herald_passport(arguments: Dict[str, Any]
                                ) -> Tuple[Dict[str, Any], bool]:
    """The masked public passport — the same read the deck's public
    passport page serves, verbatim, plus the door's honesty fields.
    Burned heralds and unknown ids answer isError: trust that cannot
    name its subject is not trust."""
    herald_id = arguments["herald_id"]
    try:
        passport = await leaderboard_service.passport(herald_id)
    except HeraldNotFoundError:
        return ({
            "error": f"herald '{herald_id}' has no passport on this "
                     f"ledger (unknown, or burned)",
        }, True)
    passport["masked"] = True
    passport["read_at"] = utc_now()
    passport["note"] = ("masked by design — sealed numbers only, no "
                        "phone, no PII")
    return passport, False


# The dispatch table — tool name → (handler, required-keys, key types).
# Validation runs BEFORE any handler touches the ledger: an arguments
# object that fails the declared schema is a protocol-level invalid
# params (-32602), not a tool error.
_Handler = Callable[[Dict[str, Any]],
                    Coroutine[Any, Any, Tuple[Dict[str, Any], bool]]]

_DISPATCH: Dict[str, _Handler] = {
    TOOL_VERIFY_RECEIPT: _tool_verify_receipt,
    TOOL_VERIFY_DEAL_CHAIN: _tool_verify_deal_chain,
    TOOL_HERALD_PASSPORT: _tool_herald_passport,
}


def _validate_arguments(name: str, arguments: Any) -> Optional[str]:
    """Cheap, honest inputSchema enforcement. Returns an error sentence
    or None. This is deliberately the manifest's own rules — required
    keys, string lengths, closed property sets — not a JSON Schema
    engine; the three schemas are small enough to speak plainly."""
    if not isinstance(arguments, dict):
        return '"arguments" must be an object'
    if name == TOOL_VERIFY_RECEIPT:
        extra = set(arguments) - {"receipt_id", "receipt"}
        if extra:
            return f"unknown argument(s): {sorted(extra)}"
        rid = arguments.get("receipt_id")
        doc = arguments.get("receipt")
        if rid is None and doc is None:
            return "one of receipt_id or receipt is required"
        if rid is not None and (not isinstance(rid, str)
                                or not 1 <= len(rid) <= 128):
            return "receipt_id must be a string of 1–128 characters"
        if doc is not None and not isinstance(doc, dict):
            return "receipt must be an object (the full document)"
        return None
    if name == TOOL_VERIFY_DEAL_CHAIN:
        extra = set(arguments) - {"deal_id"}
        if extra:
            return f"unknown argument(s): {sorted(extra)}"
        did = arguments.get("deal_id")
        if not isinstance(did, str) or not 1 <= len(did) <= 64:
            return "deal_id is required — a string of 1–64 characters"
        return None
    if name == TOOL_HERALD_PASSPORT:
        extra = set(arguments) - {"herald_id"}
        if extra:
            return f"unknown argument(s): {sorted(extra)}"
        hid = arguments.get("herald_id")
        if not isinstance(hid, str) or not 1 <= len(hid) <= 64:
            return "herald_id is required — a string of 1–64 characters"
        return None
    return f"unknown tool '{name}'"


# ==============================================================================
# SECTION 5: METHOD DISPATCH — the five messages this door answers
# ==============================================================================

def _initialize_result(params: Dict[str, Any]) -> Dict[str, Any]:
    """The handshake. Negotiate the protocol revision honestly: echo the
    client's version when we speak it; otherwise answer with our newest
    and let the client decide (spec-correct behaviour). The client's
    own self-report (clientInfo) is audit-logged — knowing which agent
    implementations knock on the proof door is ops signal, and the log
    line is all we take from it."""
    requested = params.get("protocolVersion")
    if requested is not None and not isinstance(requested, str):
        raise _McpProtocolError(ERR_INVALID_PARAMS,
                                '"protocolVersion" must be a string')
    negotiated = (requested if requested in SUPPORTED_PROTOCOL_VERSIONS
                  else DEFAULT_PROTOCOL_VERSION)

    client_info = params.get("clientInfo")
    if isinstance(client_info, dict):
        logger.info("mcp initialize: client=%s/%s speaks=%s answered=%s",
                    client_info.get("name", "?"),
                    client_info.get("version", "?"),
                    requested or "?", negotiated)
    else:
        logger.info("mcp initialize: unnamed client speaks=%s answered=%s",
                    requested or "?", negotiated)

    return {
        "protocolVersion": negotiated,
        "capabilities": {
            # The honest capability set: tools only. No resources, no
            # prompts, no sampling, no roots — this door proves things;
            # it does not read the client's world and does not ask the
            # client's model to think for it.
            "tools": {"listChanged": False},
        },
        "serverInfo": {
            "name": SERVER_NAME,
            "version": SERVER_VERSION,
            "title": "Harmos Proof Door",
        },
        "instructions": SERVER_INSTRUCTIONS,
    }


def _tools_list_result(params: Dict[str, Any]) -> Dict[str, Any]:
    """The manifest. Three tools fit on one page, so a cursor is
    answered honestly: any cursor at all is invalid here (this door
    has never issued one), and the spec says an invalid cursor is a
    -32602, not a silent first page."""
    cursor = params.get("cursor")
    if cursor is not None:
        if not isinstance(cursor, str):
            raise _McpProtocolError(ERR_INVALID_PARAMS,
                                    '"cursor" must be a string')
        raise _McpProtocolError(
            ERR_INVALID_PARAMS,
            "unknown cursor — this manifest has never had a second "
            "page; ask without a cursor")
    return {"tools": _TOOLS}


async def _tools_call_result(params: Dict[str, Any],
                             client: str) -> Dict[str, Any]:
    """Run one tool and shape the MCP result: a text block carrying the
    JSON (every client reads it) plus structuredContent for 2025-03-26+
    clients that validated against outputSchema. Tool failures ride as
    isError: true with a plain sentence — never as protocol errors."""
    name = params.get("name")
    arguments = params.get("arguments", {})

    if not isinstance(name, str) or name not in _DISPATCH:
        raise _McpProtocolError(
            ERR_INVALID_PARAMS,
            f"unknown tool {name!r} — tools/list names what this "
            f"door serves")
    bad = _validate_arguments(name, arguments)
    if bad is not None:
        raise _McpProtocolError(ERR_INVALID_PARAMS, bad)

    started = time.monotonic()
    try:
        payload, is_error = await _DISPATCH[name](arguments)
    except Exception:  # noqa: BLE001 — own it, honestly
        logger.exception("mcp tool %s failed internally", name)
        payload, is_error = ({
            "error": "the proof read failed inside the gateway — the "
                     "ledger may be unreachable; nothing was verified "
                     "and nothing was lost",
        }, True)
    elapsed_ms = int((time.monotonic() - started) * 1000)

    # The audit line and ring: tool, outcome, ms, client — identifiers
    # only, never argument bodies (a receipt JSON can be a full
    # attestation document).
    ident = (arguments.get("receipt_id") or arguments.get("deal_id")
             or arguments.get("herald_id"))
    logger.info("mcp call tool=%s ok=%s ms=%d client=%s",
                name, not is_error, elapsed_ms, client)
    _audit(name, not is_error, elapsed_ms, client,
           ident if isinstance(ident, str) else None)

    text = json.dumps(payload, sort_keys=True, default=str)
    return {
        "content": [{"type": "text", "text": text}],
        "structuredContent": payload,
        "isError": is_error,
    }


class _McpProtocolError(Exception):
    """A protocol-level failure raised inside dispatch — carries the
    JSON-RPC error code the reply must use."""

    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


async def _dispatch(msg: Dict[str, Any], client: str
                    ) -> Optional[Dict[str, Any]]:
    """One validated envelope → one reply (None for notifications and
    for messages whose own validity failure must still answer with an
    id of null). The method set is closed; anything else is -32601."""
    method = msg["method"]
    msg_id = msg["id"]
    params = msg["params"]

    # Notifications never get a reply — including notifications of
    # methods we don't know (spec: no error answer to a notification).
    if msg["is_notification"]:
        if method == "notifications/initialized":
            logger.info("mcp client initialized (client=%s)", client)
        elif method == "notifications/cancelled":
            pass  # no in-flight work to cancel — reads are atomic
        else:
            logger.info("mcp notification ignored: %s", method)
        return None

    try:
        if method == "initialize":
            return _result_reply(msg_id, _initialize_result(params))
        if method == "ping":
            return _result_reply(msg_id, {})
        if method == "tools/list":
            return _result_reply(msg_id, _tools_list_result(params))
        if method == "tools/call":
            result = await _tools_call_result(params, client)
            return _result_reply(msg_id, result)
        return _error_reply(
            msg_id, ERR_METHOD_NOT_FOUND,
            f"method {method!r} is not served — this door answers "
            f"initialize, ping, tools/list, tools/call")
    except _McpProtocolError as exc:
        return _error_reply(msg_id, exc.code, exc.message)


# ==============================================================================
# SECTION 6: THE ROUTES — one POST door, one honest 405
# ==============================================================================

@router.post("/mcp", summary="MCP proof door (JSON-RPC 2.0)",
             response_description="One JSON-RPC reply per request.")
async def mcp_endpoint(request: Request) -> Response:
    """The whole MCP surface: a single POST.

    Order of operations, each honest: rate window (429 + Retry-After
    before parsing), JSON parse (-32700), envelope (-32600), dispatch.
    Notifications answer 202 with an empty body — the spec's shape for
    "accepted, nothing to say".
    """
    allowed, retry = _rate_check(_client_key(request))
    if not allowed:
        return JSONResponse(
            status_code=429,
            headers={"Retry-After": str(retry)},
            content={"error": "rate window exceeded — proof reads are "
                              "cheap, not free; slow down and retry",
                     "retry_after_s": retry},
        )

    # The size ceiling — refused whole, before a byte is parsed. The
    # Content-Length header is the cheap check; the body itself is the
    # honest one (a liar's header doesn't shrink the payload).
    length = request.headers.get("content-length")
    if length and length.isdigit() and int(length) > MAX_BODY_BYTES:
        return JSONResponse(
            status_code=413,
            content={"error": "body exceeds the 2 MB ceiling — a "
                              "receipt is kilobytes, never megabytes"},
        )
    raw = await request.body()
    if len(raw) > MAX_BODY_BYTES:
        return JSONResponse(
            status_code=413,
            content={"error": "body exceeds the 2 MB ceiling — a "
                              "receipt is kilobytes, never megabytes"},
        )

    try:
        body = json.loads(raw)
    except Exception:  # noqa: BLE001 — any parse failure is -32700
        return JSONResponse(_error_reply(
            None, ERR_PARSE_ERROR, "request body is not valid JSON"))

    msg, err = _validate_envelope(body)
    if err is not None:
        return JSONResponse(err)

    reply = await _dispatch(msg, _client_key(request))
    if reply is None:  # notification — accepted, nothing to say
        return Response(status_code=202)
    return JSONResponse(reply)


@router.get("/mcp", summary="MCP door — POST only",
            response_description="405: this door speaks POST.")
async def mcp_get_not_served() -> Response:
    """Streamable HTTP allows a server that never opens SSE streams to
    answer GET with 405 — so we do, and say why in plain words."""
    return JSONResponse(
        status_code=405,
        headers={"Allow": "POST"},
        content={"error": "the MCP door speaks POST only — one JSON-RPC "
                          "request, one JSON reply; no SSE streams",
                 "methods": ["initialize", "ping", "tools/list",
                             "tools/call"],
                 "tools": list(TOOL_NAMES),
                 "card": "/v1/mcp/card"},
    )


@router.get("/mcp/card", summary="MCP server card",
            response_description="The discovery document, for eyes and "
                                 "for crawlers.")
async def mcp_server_card() -> Dict[str, Any]:
    """The server card: everything an agent (or a human with curl)
    needs to decide whether to speak to this door — name, versions,
    the tool manifest, the transport's honest shape. Discovery should
    never require speaking the protocol first."""
    return {
        "name": SERVER_NAME,
        "version": SERVER_VERSION,
        "title": "Harmos Proof Door",
        "description": SERVER_INSTRUCTIONS,
        "endpoint": "/v1/mcp",
        "transport": "streamable-http (POST → single JSON reply; "
                     "no SSE streams, no batching)",
        "protocol_versions": list(SUPPORTED_PROTOCOL_VERSIONS),
        "authentication": "none — every tool reads data that is "
                          "public by design",
        "rate_limit": {"calls": RATE_LIMIT_CALLS,
                       "window_s": RATE_LIMIT_WINDOW_S},
        "tools": [{"name": t["name"],
                   "title": t["title"],
                   "description": t["description"]} for t in _TOOLS],
        "served_at": utc_now(),
    }


# The seams tests and consoles may hold: the router (mounted in
# router.py), the audit ring reader (Sentinel's seam), and the closed
# vocabularies (so no test hard-codes a string the protocol owns).
__all__ = [
    "SERVER_NAME",
    "SERVER_VERSION",
    "SUPPORTED_PROTOCOL_VERSIONS",
    "TOOL_NAMES",
    "mcp_audit",
    "router",
]
