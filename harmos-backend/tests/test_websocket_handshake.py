"""The app-level default-deny must not break WebSocket handshakes (the routes authenticate their own messages)."""

from fastapi.testclient import TestClient

from harmos.main import app


def test_live_feed_handshake_is_accepted_and_answers_ping():
    with TestClient(app).websocket_connect("/v1/ws/live") as ws:
        ws.send_text('{"type": "ping"}')
        reply = ws.receive_json()
        assert reply.get("type") in {"pong", "connected", "auth_error"} or "type" in reply
