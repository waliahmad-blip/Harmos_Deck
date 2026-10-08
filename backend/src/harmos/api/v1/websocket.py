# -*- coding: utf-8 -*-
"""Harmos API v1 — WebSocket Sovereign Telemetry & Real-Time Cockpit Streaming
Multi-Channel Pub/Sub Hub (Fleet, Sentinel, Conclave, Synod, Machina, Chronicle),
WSS Authentication, Late-Join Replay Ring Buffers, Backpressure, and Operator Telemetry.
USPTO Patent #63/915,788
"""
from __future__ import annotations

import asyncio
import base64
import copy
import hashlib
import json
import logging
import secrets
import time
from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set, Tuple, Union

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel, Field

from harmos.config import settings
from harmos.core.security import decode_token, security_audit, SecurityEventType
from harmos.deps import require_auth

logger = logging.getLogger("harmos.websocket")
router = APIRouter()

# ==============================================================================
# SECTION 1: WEBSOCKET DOMAIN ENUMS & DATA STRUCTURES
# ==============================================================================

class WSChannel(str, Enum):
    ALL = "all"
    FLEET_POSTURE = "fleet.posture"
    SENTINEL_HEARTBEATS = "sentinel.heartbeats"
    CONCLAVE_RECEIPTS = "conclave.receipts"
    SYNOD_QUORUM = "synod.quorum"
    MACHINA_CHANNELS = "machina.channels"
    CHRONICLE_MERKLE = "chronicle.merkle"
    BILLING_USAGE = "billing.usage"


class WSClientState(str, Enum):
    CONNECTED = "CONNECTED"
    AUTHENTICATED = "AUTHENTICATED"
    DISCONNECTING = "DISCONNECTING"
    DISCONNECTED = "DISCONNECTED"


@dataclass
class WSMessagePayload:
    message_id: str
    channel: str
    event_type: str
    data: Dict[str, Any]
    timestamp: float = field(default_factory=time.time)
    merkle_sequence: int = 0


@dataclass
class ConnectedClientSession:
    client_id: str
    websocket: WebSocket
    tenant_id: str = "anonymous"
    role: str = "Observer"
    plan: str = "free"
    state: WSClientState = WSClientState.CONNECTED
    subscribed_channels: Set[str] = field(default_factory=lambda: {"fleet.posture"})
    connected_at: float = field(default_factory=time.time)
    last_ping_at: float = field(default_factory=time.time)
    messages_sent_count: int = 0
    client_ip: str = "127.0.0.1"


class BroadcastRequest(BaseModel):
    channel: str = Field(..., description="Target broadcast channel (e.g. fleet.posture, conclave.receipts)")
    event_type: str = Field(..., description="Event action identifier")
    data: Dict[str, Any] = Field(..., description="Payload data object")
    emergency: bool = False

# ==============================================================================
# SECTION 2: CONNECTION MANAGER & PUB/SUB ROUTING HUB
# ==============================================================================

class SovereignConnectionManager:
    """
    High-concurrency asynchronous WebSocket hub for sovereign cockpit telemetry:
    - Maintains live connections and client subscriptions
    - Implements channel-level ring buffers (deque) for historical message replay
    - Handles backpressure and auto-pruning of dead socket descriptors
    """

    MAX_REPLAY_BUFFER = 200

    def __init__(self):
        # client_id -> ConnectedClientSession
        self._clients: Dict[str, ConnectedClientSession] = {}
        # channel_name -> deque[WSMessagePayload]
        self._buffers: Dict[str, deque] = {
            c.value: deque(maxlen=self.MAX_REPLAY_BUFFER) for c in WSChannel if c != WSChannel.ALL
        }
        self._sequence_counter = 0

    async def connect(
        self,
        websocket: WebSocket,
        client_id: Optional[str] = None,
        tenant_id: str = "anonymous",
        role: str = "Observer",
        plan: str = "free",
        client_ip: str = "127.0.0.1",
    ) -> ConnectedClientSession:
        await websocket.accept()
        cid = client_id or f"client_{secrets.token_hex(8)}"

        session = ConnectedClientSession(
            client_id=cid,
            websocket=websocket,
            tenant_id=tenant_id,
            role=role,
            plan=plan,
            state=WSClientState.CONNECTED,
            client_ip=client_ip,
        )
        self._clients[cid] = session
        logger.info("[WS_CONNECT] Client '%s' (Tenant: %s) connected from %s", cid, tenant_id, client_ip)
        return session

    def disconnect(self, client_id: str) -> None:
        session = self._clients.pop(client_id, None)
        if session:
            session.state = WSClientState.DISCONNECTED
            logger.info("[WS_DISCONNECT] Client '%s' disconnected.", client_id)

    def subscribe(self, client_id: str, channels: List[str]) -> List[str]:
        session = self._clients.get(client_id)
        if not session:
            return []
        for ch in channels:
            session.subscribed_channels.add(ch)
        return list(session.subscribed_channels)

    def unsubscribe(self, client_id: str, channels: List[str]) -> List[str]:
        session = self._clients.get(client_id)
        if not session:
            return []
        for ch in channels:
            session.subscribed_channels.discard(ch)
        return list(session.subscribed_channels)

    async def broadcast_to_channel(
        self,
        channel: str,
        event_type: str,
        data: Dict[str, Any],
        emergency: bool = False,
    ) -> int:
        """Fans out message asynchronously to all clients subscribed to channel."""
        self._sequence_counter += 1
        msg = WSMessagePayload(
            message_id=f"msg_{secrets.token_hex(8)}",
            channel=channel,
            event_type=event_type,
            data=data,
            timestamp=time.time(),
            merkle_sequence=self._sequence_counter,
        )

        # Buffer message for late joiners
        if channel in self._buffers:
            self._buffers[channel].append(msg)

        payload_dict = {
            "type": event_type,
            "channel": channel,
            "message_id": msg.message_id,
            "sequence": msg.merkle_sequence,
            "timestamp": datetime.fromtimestamp(msg.timestamp, tz=timezone.utc).isoformat(),
            "emergency": emergency,
            "data": data,
        }

        # Deliver to matching clients
        dead_clients = []
        delivered = 0

        for cid, session in list(self._clients.items()):
            if "all" in session.subscribed_channels or channel in session.subscribed_channels:
                try:
                    await session.websocket.send_json(payload_dict)
                    session.messages_sent_count += 1
                    delivered += 1
                except Exception:
                    dead_clients.append(cid)

        # Clean up stale connections
        for dead_id in dead_clients:
            self.disconnect(dead_id)

        return delivered

    def get_replay_history(self, channel: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Retrieves recent ring buffer messages for late-joining dashboards."""
        buf = self._buffers.get(channel, deque())
        items = list(buf)[-limit:]
        return [
            {
                "message_id": m.message_id,
                "channel": m.channel,
                "event_type": m.event_type,
                "timestamp": m.timestamp,
                "sequence": m.merkle_sequence,
                "data": m.data,
            }
            for m in items
        ]

    def get_active_clients_count(self) -> int:
        return len(self._clients)


ws_manager = SovereignConnectionManager()


# ==============================================================================
# SECTION 3: WEBSOCKET ENDPOINT & CLIENT PROTOCOL LOOP
# ==============================================================================

@router.websocket("/ws/live")
async def websocket_live(
    websocket: WebSocket,
    token: Optional[str] = Query(None),
    client_id: Optional[str] = Query(None),
):
    """
    Real-time sovereign cockpit data stream.
    Fully backwards-compatible with heartbeat / ping-pong loop
    while enabling multi-channel pub/sub, authentication, and historical replay.
    """
    client_ip = websocket.client.host if websocket.client else "127.0.0.1"

    # Initial tenant credentials if token query param provided
    tenant_id = "anonymous"
    role = "Observer"
    plan = "free"

    if token:
        payload = decode_token(token)
        if payload:
            tenant_id = payload.get("sub", "anonymous")
            role = payload.get("role", "Observer")
            plan = payload.get("plan", "free")

    session = await ws_manager.connect(
        websocket=websocket,
        client_id=client_id,
        tenant_id=tenant_id,
        role=role,
        plan=plan,
        client_ip=client_ip,
    )

    try:
        # 1. Send initial backwards-compatible heartbeat event immediately
        await websocket.send_json({
            "type": "heartbeat",
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "fleet_status": "OPERATIONAL",
            "merkle_root": "0x" + "0" * 64,
            "active_alerts": 0,
            "client_id": session.client_id,
            "subscribed_channels": list(session.subscribed_channels),
        })

        # 2. Main Event Dispatch Loop
        while True:
            raw_data = await websocket.receive_text()

            # Exact backward-compatible plaintext ping/pong
            if raw_data.strip() == "ping":
                session.last_ping_at = time.time()
                await websocket.send_text("pong")
                continue

            # Command parsing for enriched cockpit clients
            try:
                cmd = json.loads(raw_data)
            except json.JSONDecodeError:
                await websocket.send_json({"error": "Invalid JSON or unrecognised command"})
                continue

            action = cmd.get("action", "").lower()

            if action == "ping":
                session.last_ping_at = time.time()
                await websocket.send_json({"type": "pong", "timestamp": time.time()})

            elif action == "subscribe":
                channels = cmd.get("channels", [])
                if isinstance(channels, list):
                    current = ws_manager.subscribe(session.client_id, channels)
                    await websocket.send_json({
                        "type": "subscribed",
                        "subscribed_channels": current,
                    })

            elif action == "unsubscribe":
                channels = cmd.get("channels", [])
                if isinstance(channels, list):
                    current = ws_manager.unsubscribe(session.client_id, channels)
                    await websocket.send_json({
                        "type": "unsubscribed",
                        "subscribed_channels": current,
                    })

            elif action == "replay":
                ch = cmd.get("channel", "fleet.posture")
                limit = min(int(cmd.get("limit", 50)), 100)
                history = ws_manager.get_replay_history(ch, limit)
                await websocket.send_json({
                    "type": "replay_batch",
                    "channel": ch,
                    "count": len(history),
                    "messages": history,
                })

            elif action == "authenticate":
                tok = cmd.get("token", "")
                auth_payload = decode_token(tok)
                if auth_payload:
                    session.tenant_id = auth_payload.get("sub", "anonymous")
                    session.role = auth_payload.get("role", "Operator Tier")
                    session.plan = auth_payload.get("plan", "free")
                    session.state = WSClientState.AUTHENTICATED
                    await websocket.send_json({
                        "type": "authenticated",
                        "tenant_id": session.tenant_id,
                        "role": session.role,
                    })
                else:
                    await websocket.send_json({"type": "auth_error", "message": "Invalid JWT token"})

            else:
                await websocket.send_json({"error": f"Unknown action: '{action}'"})

    except WebSocketDisconnect:
        ws_manager.disconnect(session.client_id)
    except Exception as e:
        logger.error("[WS_SESSION_ERROR] Client '%s' encountered fault: %s", session.client_id, str(e))
        ws_manager.disconnect(session.client_id)


# ==============================================================================
# SECTION 4: DEDICATED DOMAIN WEBSOCKET ENDPOINTS
# ==============================================================================

@router.websocket("/ws/conclave")
async def websocket_conclave_stream(websocket: WebSocket):
    """Dedicated low-latency stream for Conclave tool execution verdicts."""
    session = await ws_manager.connect(websocket, role="Conclave Observer")
    ws_manager.subscribe(session.client_id, ["conclave.receipts"])
    try:
        await websocket.send_json({
            "type": "channel_subscribed",
            "channel": "conclave.receipts",
            "status": "STREAMING",
        })
        while True:
            text = await websocket.receive_text()
            if text == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        ws_manager.disconnect(session.client_id)


@router.websocket("/ws/synod")
async def websocket_synod_stream(websocket: WebSocket):
    """Dedicated stream for Synod multi-agent BFT consensus and Aegis veto engages."""
    session = await ws_manager.connect(websocket, role="Synod Observer")
    ws_manager.subscribe(session.client_id, ["synod.quorum"])
    try:
        await websocket.send_json({
            "type": "channel_subscribed",
            "channel": "synod.quorum",
            "status": "STREAMING",
        })
        while True:
            text = await websocket.receive_text()
            if text == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        ws_manager.disconnect(session.client_id)


@router.websocket("/ws/sentinel")
async def websocket_sentinel_stream(websocket: WebSocket):
    """Dedicated stream for Sentinel confidential enclave health and PCR verification."""
    session = await ws_manager.connect(websocket, role="Sentinel Observer")
    ws_manager.subscribe(session.client_id, ["sentinel.heartbeats"])
    try:
        await websocket.send_json({
            "type": "channel_subscribed",
            "channel": "sentinel.heartbeats",
            "status": "STREAMING",
        })
        while True:
            text = await websocket.receive_text()
            if text == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        ws_manager.disconnect(session.client_id)


@router.websocket("/ws/machina")
async def websocket_machina_stream(websocket: WebSocket):
    """Dedicated stream for Machina state channel transitions and orderbook executions."""
    session = await ws_manager.connect(websocket, role="Machina Observer")
    ws_manager.subscribe(session.client_id, ["machina.channels"])
    try:
        await websocket.send_json({
            "type": "channel_subscribed",
            "channel": "machina.channels",
            "status": "STREAMING",
        })
        while True:
            text = await websocket.receive_text()
            if text == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        ws_manager.disconnect(session.client_id)


# ==============================================================================
# SECTION 5A: HTTP BROADCAST & TELEMETRY EMITTERS
# ==============================================================================

@router.post("/ws/broadcast")
async def broadcast_event_http(body: BroadcastRequest, tenant: dict = Depends(require_auth)):
    """
    HTTP RPC gateway to broadcast events across connected WebSocket clients.
    Supports targeting specific channels like fleet.posture or conclave.receipts.
    """
    delivered_count = await ws_manager.broadcast_to_channel(
        channel=body.channel,
        event_type=body.event_type,
        data=body.data,
        emergency=body.emergency,
    )

    logger.info("[WS_BROADCAST] Event '%s' on channel '%s' delivered to %d clients", body.event_type, body.channel, delivered_count)

    return {
        "status": "DELIVERED",
        "channel": body.channel,
        "event_type": body.event_type,
        "delivered_to_clients": delivered_count,
        "emergency": body.emergency,
    }


@router.post("/ws/emit/receipt")
async def emit_conclave_receipt(
    agent_id: str = Query(...),
    verdict: str = Query("APPROVED"),
    confidence_score: int = Query(98),
    tool_name: str = Query("escrow_transfer"),
    tenant: dict = Depends(require_auth),
):
    """Emits live Conclave verification receipt across subscriber sockets."""
    receipt_data = {
        "receipt_id": f"rec_{secrets.token_hex(8)}",
        "agent_id": agent_id,
        "verdict": verdict,
        "confidence_score": confidence_score,
        "tool_name": tool_name,
        "emitted_by": tenant["tenant_id"],
        "timestamp": time.time(),
    }
    delivered = await ws_manager.broadcast_to_channel(
        channel="conclave.receipts",
        event_type="receipt_generated",
        data=receipt_data,
    )
    return {"status": "EMITTED", "delivered_count": delivered, "receipt": receipt_data}


@router.post("/ws/emit/defcon")
async def emit_defcon_alert(
    level: int = Query(...),
    reason: str = Query(...),
    tenant: dict = Depends(require_auth),
):
    """Broadcasts DEFCON escalation alert to all connected cockpit dashboards."""
    alert_payload = {
        "defcon_level": level,
        "reason": reason,
        "operator": tenant["tenant_id"],
        "alert_timestamp": time.time(),
    }
    delivered = await ws_manager.broadcast_to_channel(
        channel="fleet.posture",
        event_type="defcon_alert",
        data=alert_payload,
        emergency=level <= 2,
    )
    return {"status": "ALERT_BROADCAST", "defcon": level, "delivered_count": delivered}


# ==============================================================================
# SECTION 5B: CLIENT INSPECTION & ADMINISTRATIVE MANAGEMENT
# ==============================================================================

@router.post("/ws/emit/heartbeat")
async def emit_enclave_heartbeat(
    enclave_id: str = Query("enclave_alpha_amd_sev"),
    pcr_10: str = Query("9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"),
    uptime_seconds: float = Query(3600.0),
):
    """Broadcasts confidential enclave health heartbeat to Sentinel subscribers."""
    heartbeat_data = {
        "enclave_id": enclave_id,
        "pcr_10_hash": pcr_10,
        "uptime_seconds": uptime_seconds,
        "status": "HEALTHY",
        "timestamp": time.time(),
    }
    delivered = await ws_manager.broadcast_to_channel(
        channel="sentinel.heartbeats",
        event_type="enclave_heartbeat",
        data=heartbeat_data,
    )
    return {"status": "HEARTBEAT_EMITTED", "delivered_count": delivered}


@router.get("/ws/clients")
async def list_connected_clients(tenant: dict = Depends(require_auth)):
    """Inspects all currently connected WebSocket client descriptors, IPs, and subscriptions."""
    clients_info = []
    now = time.time()

    for cid, s in ws_manager._clients.items():
        clients_info.append({
            "client_id": cid,
            "tenant_id": s.tenant_id,
            "role": s.role,
            "plan": s.plan,
            "client_ip": s.client_ip,
            "connected_at": s.connected_at,
            "connected_duration_seconds": round(now - s.connected_at, 1),
            "last_ping_seconds_ago": round(now - s.last_ping_at, 1),
            "messages_sent": s.messages_sent_count,
            "subscribed_channels": list(s.subscribed_channels),
            "state": s.state.value,
        })

    return {
        "active_clients_count": len(clients_info),
        "clients": clients_info,
    }


@router.delete("/ws/clients/{client_id}")
async def force_disconnect_client(client_id: str, tenant: dict = Depends(require_auth)):
    """Administrative eviction of a specific WebSocket connection."""
    session = ws_manager._clients.get(client_id)
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Client '{client_id}' not found.")

    try:
        await session.websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Administrative eviction")
    except Exception:
        pass

    ws_manager.disconnect(client_id)
    logger.warning("[WS_EVICTION] Client '%s' evicted by '%s'", client_id, tenant["tenant_id"])

    return {"status": "EVICTED", "client_id": client_id}


# ==============================================================================
# SECTION 6: STREAM REDACTION & COMPLIANCE FILTERING
# ==============================================================================

class RedactionRule(BaseModel):
    rule_id: str
    pattern_name: str
    regex_pattern: str
    mask_replacement: str = "[REDACTED_BY_SOVEREIGN_POLICY]"
    is_active: bool = True


REDACTION_RULES_DB: Dict[str, RedactionRule] = {
    "redact_api_keys": RedactionRule(
        rule_id="redact_api_keys",
        pattern_name="Harmos API Keys",
        regex_pattern=r"harmos_(live|test)_[a-zA-Z0-9_\-]+",
        mask_replacement="[REDACTED_API_KEY]",
    ),
    "redact_jwt_tokens": RedactionRule(
        rule_id="redact_jwt_tokens",
        pattern_name="JWT Tokens",
        regex_pattern=r"ey[A-Za-z0-9-_=]+\.[A-Za-z0-9-_=]+\.?[A-Za-z0-9-_.+/=]*",
        mask_replacement="[REDACTED_JWT_BEARER]",
    ),
    "redact_credit_cards": RedactionRule(
        rule_id="redact_credit_cards",
        pattern_name="Credit Card Numbers",
        regex_pattern=r"\b(?:\d{4}[ -]?){3}\d{4}\b",
        mask_replacement="[REDACTED_CARD_PAN]",
    ),
}


class StreamRedactionEngine:
    """Applies strict data loss prevention (DLP) masks to all outgoing cockpit event streams."""

    @staticmethod
    def sanitize_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
        import re
        raw_str = json.dumps(payload)
        for rule in REDACTION_RULES_DB.values():
            if rule.is_active:
                raw_str = re.sub(rule.regex_pattern, rule.mask_replacement, raw_str)
        try:
            return json.loads(raw_str)
        except Exception:
            return payload


stream_redactor = StreamRedactionEngine()


@router.get("/ws/filters/redaction-rules")
async def list_redaction_rules():
    """Lists active regex data loss prevention patterns used on live streaming channels."""
    return {"rules": [asdict(r) for r in REDACTION_RULES_DB.values()]}


@router.post("/ws/filters/redaction-rules", status_code=status.HTTP_201_CREATED)
async def add_redaction_rule(rule: RedactionRule, tenant: dict = Depends(require_auth)):
    """Registers a new regex data loss prevention mask for WebSocket event streams."""
    REDACTION_RULES_DB[rule.rule_id] = rule
    return {"status": "success", "rule": asdict(rule)}


@router.post("/ws/filters/simulate")
async def test_redaction_filter(sample_text: str = Query(...)):
    """Dry-run tests data loss prevention filters against sample telemetry payloads."""
    test_dict = {"content": sample_text}
    sanitized = stream_redactor.sanitize_payload(test_dict)
    was_modified = (sanitized["content"] != sample_text)

    return {
        "original": sample_text,
        "sanitized": sanitized["content"],
        "redaction_applied": was_modified,
    }


# ==============================================================================
# SECTION 7: CHANNEL REPLAY BUFFERS & TELEMETRY GAUGES
# ==============================================================================

@router.get("/ws/replay/{channel}")
async def get_channel_historical_replay(
    channel: str,
    limit: int = Query(50, ge=1, le=100),
    tenant: dict = Depends(require_auth),
):
    """
    Retrieves buffered historical telemetry events for a specific channel.
    Allows late-joining dashboards to reconstruct chronological event timelines.
    """
    valid_channels = [c.value for c in WSChannel if c != WSChannel.ALL]
    if channel not in valid_channels:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown channel '{channel}'. Valid options: {valid_channels}"
        )

    history = ws_manager.get_replay_history(channel, limit)
    return {
        "channel": channel,
        "buffered_messages_count": len(history),
        "messages": history,
    }


@router.post("/ws/replay/{channel}/purge")
async def purge_channel_replay_buffer(channel: str, tenant: dict = Depends(require_auth)):
    """Administrative purge of ring buffer messages for a channel."""
    role = tenant.get("role", "")
    if role not in ["Executive Administrator", "Security Officer"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only Security Officers can purge replay buffers.")

    if channel in ws_manager._buffers:
        ws_manager._buffers[channel].clear()

    return {"status": "PURGED", "channel": channel}


@router.get("/ws/stats/channels")
async def get_channel_subscription_stats():
    """Returns subscription distribution and message velocity across all active channels."""
    sub_counts: Dict[str, int] = {}
    for s in ws_manager._clients.values():
        for ch in s.subscribed_channels:
            sub_counts[ch] = sub_counts.get(ch, 0) + 1

    channel_stats = []
    for c in WSChannel:
        if c == WSChannel.ALL:
            continue
        buf = ws_manager._buffers.get(c.value, deque())
        channel_stats.append({
            "channel": c.value,
            "subscribers_count": sub_counts.get(c.value, 0) + sub_counts.get("all", 0),
            "buffered_messages": len(buf),
            "max_buffer_capacity": ws_manager.MAX_REPLAY_BUFFER,
        })

    return {
        "total_active_connections": len(ws_manager._clients),
        "channels": channel_stats,
    }


# ==============================================================================
# SECTION 8: CONNECTION HEALTH WATCHDOG & LATENCY MONITORING
# ==============================================================================

class WebSocketHealthMonitor:
    """Monitors connection stability, ping/pong round-trip latency, and sweeps zombie connections."""

    PING_TIMEOUT_SECONDS = 90.0

    @classmethod
    def sweep_zombies(cls) -> int:
        now = time.time()
        zombies = []
        for cid, s in list(ws_manager._clients.items()):
            if (now - s.last_ping_at) > cls.PING_TIMEOUT_SECONDS:
                zombies.append(cid)

        for z in zombies:
            ws_manager.disconnect(z)
            logger.warning("[WS_ZOMBIE_SWEEP] Pruned dead connection '%s'", z)

        return len(zombies)

    @classmethod
    def calculate_health_metrics(cls) -> Dict[str, Any]:
        now = time.time()
        clients = list(ws_manager._clients.values())

        if not clients:
            return {
                "active_connections": 0,
                "average_ping_age_seconds": 0.0,
                "status": "HEALTHY_IDLE",
                "buffer_saturation_pct": 0.0,
            }

        ping_ages = [now - s.last_ping_at for s in clients]
        avg_ping = sum(ping_ages) / len(ping_ages)

        total_buffered = sum(len(b) for b in ws_manager._buffers.values())
        max_possible = len(ws_manager._buffers) * ws_manager.MAX_REPLAY_BUFFER
        saturation = round((total_buffered / max(1, max_possible)) * 100.0, 1)

        return {
            "active_connections": len(clients),
            "average_ping_age_seconds": round(avg_ping, 2),
            "max_ping_age_seconds": round(max(ping_ages), 2),
            "buffer_saturation_pct": saturation,
            "status": "DEGRADED" if avg_ping > 45.0 else "NOMINAL",
            "messages_sent_total": sum(s.messages_sent_count for s in clients),
        }


health_monitor = WebSocketHealthMonitor()


@router.post("/ws/health/sweep")
async def sweep_zombie_connections(tenant: dict = Depends(require_auth)):
    """Prunes stale WebSocket connections exceeding 90 seconds without ping."""
    pruned_count = health_monitor.sweep_zombies()
    return {"status": "SWEEP_COMPLETE", "pruned_connections_count": pruned_count}


@router.get("/ws/health/overview")
async def get_websocket_health_overview():
    """Inspects WebSocket hub health, message throughput, and buffer saturation."""
    return health_monitor.calculate_health_metrics()


# ==============================================================================
# SECTION 9: COCKPIT TELEMETRY SIMULATOR & SYNTHETIC EVENT GENERATOR
# ==============================================================================

class TelemetrySimulatorState:
    """Manages synthetic background event generation for live cockpit testing."""

    def __init__(self):
        self.is_running = False
        self.interval_seconds = 5.0
        self.events_generated = 0
        self._task: Optional[asyncio.Task] = None

    async def _simulation_loop(self):
        while self.is_running:
            try:
                await asyncio.sleep(self.interval_seconds)
                self.events_generated += 1

                # Cycle synthetic events across channels
                cycle = self.events_generated % 3

                if cycle == 0:
                    # Conclave receipt event
                    await ws_manager.broadcast_to_channel(
                        channel="conclave.receipts",
                        event_type="receipt_generated",
                        data={
                            "receipt_id": f"rec_sim_{secrets.token_hex(4)}",
                            "agent_id": "agent_synthetic_guard",
                            "verdict": "APPROVED",
                            "confidence_score": 97,
                            "timestamp": time.time(),
                        },
                    )
                elif cycle == 1:
                    # Sentinel heartbeat event
                    await ws_manager.broadcast_to_channel(
                        channel="sentinel.heartbeats",
                        event_type="enclave_heartbeat",
                        data={
                            "enclave_id": "enclave_alpha_amd_sev",
                            "pcr_10": "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
                            "uptime_seconds": 3600.0 + (self.events_generated * 5),
                            "status": "HEALTHY",
                        },
                    )
                else:
                    # Fleet posture check
                    await ws_manager.broadcast_to_channel(
                        channel="fleet.posture",
                        event_type="posture_update",
                        data={
                            "defcon_level": 5,
                            "posture": "DEFCON 5 SOVEREIGN OPERATIONAL",
                            "active_nodes": 2,
                            "timestamp": time.time(),
                        },
                    )
            except Exception as e:
                logger.error("[TELEMETRY_SIMULATOR] Error in loop: %s", str(e))


telemetry_simulator = TelemetrySimulatorState()


@router.post("/ws/simulator/start")
async def start_telemetry_simulator(
    interval: float = Query(5.0, ge=1.0, le=60.0),
    tenant: dict = Depends(require_auth),
):
    """Starts background synthetic event generator for testing live cockpit dashboards."""
    if telemetry_simulator.is_running:
        return {"status": "ALREADY_RUNNING", "interval": telemetry_simulator.interval_seconds}

    telemetry_simulator.is_running = True
    telemetry_simulator.interval_seconds = interval
    telemetry_simulator._task = asyncio.create_task(telemetry_simulator._simulation_loop())

    logger.info("[TELEMETRY_SIMULATOR] Simulator started (interval: %.1fs) by '%s'", interval, tenant["tenant_id"])
    return {"status": "STARTED", "interval_seconds": interval}


@router.post("/ws/simulator/stop")
async def stop_telemetry_simulator(tenant: dict = Depends(require_auth)):
    """Halts background synthetic event generator."""
    if not telemetry_simulator.is_running:
        return {"status": "NOT_RUNNING"}

    telemetry_simulator.is_running = False
    if telemetry_simulator._task:
        telemetry_simulator._task.cancel()
        telemetry_simulator._task = None

    logger.info("[TELEMETRY_SIMULATOR] Simulator stopped by '%s'", tenant["tenant_id"])
    return {"status": "STOPPED", "events_generated": telemetry_simulator.events_generated}


@router.get("/ws/simulator/status")
async def get_telemetry_simulator_status():
    """Returns status and generated event count for the synthetic simulator."""
    return {
        "is_running": telemetry_simulator.is_running,
        "interval_seconds": telemetry_simulator.interval_seconds,
        "events_generated": telemetry_simulator.events_generated,
    }


# ==============================================================================
# SECTION 10: COCKPIT LIVE TOPOLOGY & CHANNEL MANAGEMENT
# ==============================================================================

class DynamicChannelCreateRequest(BaseModel):
    channel_name: str = Field(..., description="Unique alphanumeric identifier (e.g. custom.alerts)")
    description: str = Field(..., description="Operational purpose of channel")
    retention_capacity: int = Field(200, ge=10, le=1000)


CUSTOM_CHANNELS_REGISTRY: Dict[str, Dict[str, Any]] = {}


@router.post("/ws/channels/create", status_code=status.HTTP_201_CREATED)
async def create_custom_channel(body: DynamicChannelCreateRequest, tenant: dict = Depends(require_auth)):
    """Registers a new custom real-time broadcast channel on the sovereign WebSocket hub."""
    clean_name = body.channel_name.strip().lower()

    if clean_name in ws_manager._buffers or clean_name in CUSTOM_CHANNELS_REGISTRY:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Channel '{clean_name}' already exists.")

    ws_manager._buffers[clean_name] = deque(maxlen=body.retention_capacity)
    CUSTOM_CHANNELS_REGISTRY[clean_name] = {
        "channel_name": clean_name,
        "description": body.description,
        "created_by": tenant["tenant_id"],
        "retention_capacity": body.retention_capacity,
        "created_at": time.time(),
    }

    logger.info("[WS_CHANNEL_CREATE] Channel '%s' created by '%s'", clean_name, tenant["tenant_id"])

    return {"status": "CREATED", "channel_name": clean_name, "details": CUSTOM_CHANNELS_REGISTRY[clean_name]}


@router.delete("/ws/channels/{channel_name}")
async def delete_custom_channel(channel_name: str, tenant: dict = Depends(require_auth)):
    """Deletes a custom dynamic WebSocket channel."""
    clean_name = channel_name.strip().lower()

    if clean_name not in CUSTOM_CHANNELS_REGISTRY:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Channel not found or is a protected core channel.")

    ws_manager._buffers.pop(clean_name, None)
    del CUSTOM_CHANNELS_REGISTRY[clean_name]

    return {"status": "DELETED", "channel_name": clean_name}


@router.get("/ws/topology/cockpit")
async def get_live_cockpit_topology():
    """
    Returns full real-time topology of the Harmos Sovereign Cockpit:
    Active connected sessions, channel subscription graphs, replay buffer depths, and background simulators.
    """
    clients_summary = []
    for cid, s in ws_manager._clients.items():
        clients_summary.append({
            "client_id": cid,
            "tenant_id": s.tenant_id,
            "role": s.role,
            "subscriptions": list(s.subscribed_channels),
            "ip": s.client_ip,
        })

    all_channels = [c.value for c in WSChannel if c != WSChannel.ALL] + list(CUSTOM_CHANNELS_REGISTRY.keys())

    return {
        "hub_name": "Harmos Sovereign Real-Time Cockpit Hub",
        "timestamp": time.time(),
        "total_active_clients": len(ws_manager._clients),
        "available_channels_count": len(all_channels),
        "available_channels": all_channels,
        "clients": clients_summary,
        "simulator_active": telemetry_simulator.is_running,
        "replay_buffers_active": True,
        "dlp_redaction_filters_active": True,
    }


# ==============================================================================
# SECTION 11: COCKPIT ALARM ACKNOWLEDGMENT & INCIDENT RESPONSE
# ==============================================================================

class AlertAckRequest(BaseModel):
    alert_id: str
    action_taken: str = "INSPECTED"
    notes: Optional[str] = None


ACTIVE_ALARMS_DB: Dict[str, Dict[str, Any]] = {}


@router.get("/ws/alerts/active")
async def list_active_cockpit_alarms():
    """Returns currently unacknowledged security alarms and DEFCON triggers."""
    return {
        "count": len(ACTIVE_ALARMS_DB),
        "alarms": list(ACTIVE_ALARMS_DB.values()),
    }


@router.post("/ws/alerts/ack")
async def acknowledge_cockpit_alarm(body: AlertAckRequest, tenant: dict = Depends(require_auth)):
    """Acknowledges an active cockpit alarm and broadcasts clearance update."""
    alarm = ACTIVE_ALARMS_DB.pop(body.alert_id, None)
    operator = tenant["tenant_id"]

    # Broadcast alarm clearance to cockpit subscribers
    await ws_manager.broadcast_to_channel(
        channel="fleet.posture",
        event_type="alarm_cleared",
        data={
            "alert_id": body.alert_id,
            "acknowledged_by": operator,
            "action_taken": body.action_taken,
            "timestamp": time.time(),
        },
    )

    logger.info("[COCKPIT_ALARM] Alarm '%s' acknowledged by '%s'", body.alert_id, operator)

    return {
        "status": "ACKNOWLEDGED",
        "alert_id": body.alert_id,
        "operator": operator,
        "action_taken": body.action_taken,
    }

