"""The app-level default-deny must not break WebSocket handshakes.

The routes authenticate their own messages. Replies are asserted strictly and
in order: the connect frame is a heartbeat, a plaintext ping gets plaintext
pong, a JSON ping gets a JSON pong, and malformed input gets an error rather
than a silent drop. The old single assert accepted any object with a type key,
so it could not tell a pong from an auth_error.
"""

import json

from fastapi.testclient import TestClient

from harmos.main import app

URL = "/v1/ws/live"


def _connect():
    return TestClient(app).websocket_connect(URL)


def test_handshake_is_accepted_and_opens_with_a_heartbeat():
    with _connect() as ws:
        first = ws.receive_json()
        assert first["type"] == "heartbeat"
        assert first["fleet_status"] == "OPERATIONAL"
        assert first["active_alerts"] == 0
        # connect() auto-subscribes exactly one default channel; pin it so a
        # change to the default is caught rather than absorbed.
        assert first["subscribed_channels"] == ["fleet.posture"]
        assert first["client_id"]
        assert first["merkle_root"].startswith("0x")
        assert len(first["merkle_root"]) == 66


def test_plaintext_ping_gets_plaintext_pong():
    with _connect() as ws:
        ws.receive_json()
        ws.send_text("ping")
        assert ws.receive_text() == "pong"


def test_json_ping_gets_a_json_pong():
    with _connect() as ws:
        ws.receive_json()
        ws.send_text('{"action": "ping"}')
        reply = ws.receive_json()
        assert reply["type"] == "pong"
        assert "timestamp" in reply


def test_malformed_json_gets_an_error_not_a_drop():
    with _connect() as ws:
        ws.receive_json()
        ws.send_text("definitely not json")
        reply = ws.receive_json()
        assert "error" in reply
        assert reply["error"]


def test_subscribe_echoes_the_channel_back():
    with _connect() as ws:
        ws.receive_json()
        ws.send_text('{"action": "subscribe", "channels": ["fleet.posture"]}')
        reply = ws.receive_json()
        assert reply["type"] == "subscribed"
        assert "fleet.posture" in reply["subscribed_channels"]


def test_unsubscribe_removes_the_channel():
    with _connect() as ws:
        ws.receive_json()
        ws.send_text('{"action": "subscribe", "channels": ["fleet.posture"]}')
        ws.receive_json()
        ws.send_text('{"action": "unsubscribe", "channels": ["fleet.posture"]}')
        reply = ws.receive_json()
        assert reply["type"] == "unsubscribed"
        assert "fleet.posture" not in reply["subscribed_channels"]


def test_the_socket_stays_open_after_an_error():
    with _connect() as ws:
        ws.receive_json()
        ws.send_text("garbage")
        ws.receive_json()
        ws.send_text("ping")
        assert ws.receive_text() == "pong"


# --- token and command surface -------------------------------------------

def _token(subject="tenant-ws", role="Operator Tier", plan="enterprise"):
    from harmos.core.security import create_access_token
    return create_access_token(subject=subject, role=role, plan=plan)


def test_a_token_query_param_does_not_break_the_handshake():
    with TestClient(app).websocket_connect(f"{URL}?token={_token()}") as ws:
        assert ws.receive_json()["type"] == "heartbeat"


def test_a_garbage_token_query_param_still_connects():
    with TestClient(app).websocket_connect(f"{URL}?token=not-a-jwt") as ws:
        assert ws.receive_json()["type"] == "heartbeat"


def test_authenticate_with_a_real_token_reports_the_tenant_and_role():
    token = _token()
    with TestClient(app).websocket_connect(URL) as ws:
        ws.receive_json()
        ws.send_text(json.dumps({"action": "authenticate", "token": token}))
        reply = ws.receive_json()
        assert reply["type"] == "authenticated"
        assert reply["tenant_id"] == "tenant-ws"
        assert reply["role"] == "Operator Tier"


def test_authenticate_with_a_bad_token_is_an_auth_error():
    with TestClient(app).websocket_connect(URL) as ws:
        ws.receive_json()
        ws.send_text(json.dumps({"action": "authenticate", "token": "nope"}))
        reply = ws.receive_json()
        assert reply["type"] == "auth_error"
        assert reply["message"] == "Invalid JWT token"


def test_an_unknown_action_names_the_action_back():
    with TestClient(app).websocket_connect(URL) as ws:
        ws.receive_json()
        ws.send_text(json.dumps({"action": "teleport"}))
        reply = ws.receive_json()
        assert "error" in reply
        assert "teleport" in reply["error"]


def test_the_client_id_query_param_is_echoed():
    with TestClient(app).websocket_connect(f"{URL}?client_id=probe-42") as ws:
        assert ws.receive_json()["client_id"] == "probe-42"


# --- dedicated domain sockets --------------------------------------------

def test_the_conclave_socket_subscribes_its_channel_and_answers_ping():
    with TestClient(app).websocket_connect("/v1/ws/conclave") as ws:
        first = ws.receive_json()
        assert first["type"] == "channel_subscribed"
        assert first["channel"] == "conclave.receipts"
        assert first["status"] == "STREAMING"
        ws.send_text("ping")
        assert ws.receive_text() == "pong"


def test_the_synod_socket_subscribes_its_channel_and_answers_ping():
    with TestClient(app).websocket_connect("/v1/ws/synod") as ws:
        first = ws.receive_json()
        assert first["type"] == "channel_subscribed"
        assert first["channel"] == "synod.quorum"
        assert first["status"] == "STREAMING"
        ws.send_text("ping")
        assert ws.receive_text() == "pong"
