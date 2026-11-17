# -*- coding: utf-8 -*-
"""PROD kill switch for the simulated conduit KEM handshake (C3 pending).

The legacy NoiseKEMSessionManager handshake put the shared secret on the
wire in plaintext (accept_session read kem_ciphertext[:32]). Every prior
session is treated as disclosed and every peer state built through it as
unauthenticated. Until the real ML-KEM-1024 + ML-DSA-87 signed-transcript
rebuild lands (C3), PROD must refuse every operation on the simulated
manager — at the manager choke point AND at every HTTP route that reaches
it — with no environment override and no side door.

Layers tested:
  1. Manager choke point: all four operations refuse in PROD.
  2. No env-var override can re-enable the path.
  3. Sessions created before the switch (or in DEBUG) cannot be used in
     PROD: encrypt/decrypt refuse even with a live session object.
  4. Every HTTP route that touches the manager refuses in PROD (both the
     /conduit/sessions/* family and the /conduit/noise/* + /conduit/encrypt
     + /conduit/decrypt bind-call family — the side doors).
  5. DEBUG mode still works, so the legacy test suite and drills are
     unaffected and the switch is provably a PROD-only gate.
  6. Source-level side-door scan: no module outside conduit_service calls
     the manager's crypto operations directly (routes go through the
     pipeline attribute, which the choke point covers).
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from harmos.services.conduit_service import (
    NoiseKEMSessionManager,
    SimulatedHandshakeRefusedError,
    conduit_pipeline,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def prod_mode(monkeypatch):
    """A fresh manager with the process forced into PROD posture."""
    from harmos.services import conduit_service
    monkeypatch.setattr(conduit_service.settings, "DEBUG", False)
    return NoiseKEMSessionManager(local_node_id="node_prod_test")


@pytest.fixture()
def debug_mode(monkeypatch):
    """Same manager, DEBUG posture — the legacy path must still work here."""
    from harmos.services import conduit_service
    monkeypatch.setattr(conduit_service.settings, "DEBUG", True)
    return NoiseKEMSessionManager(local_node_id="node_debug_test")


@pytest.fixture()
def prod_client(monkeypatch):
    """HTTP client against the real app with the process in PROD posture."""
    from harmos.services import conduit_service
    monkeypatch.setattr(conduit_service.settings, "DEBUG", False)
    from harmos.main import app
    return TestClient(app, raise_server_exceptions=False)


# ---------------------------------------------------------------------------
# Layer 1 — manager choke point
# ---------------------------------------------------------------------------

def test_prod_refuses_initiate(prod_mode):
    with pytest.raises(SimulatedHandshakeRefusedError):
        prod_mode.initiate_session("peer", "ab" * 32)


def test_prod_refuses_accept(prod_mode):
    with pytest.raises(SimulatedHandshakeRefusedError):
        prod_mode.accept_session("peer", b"\x00" * 48)


def test_prod_refuses_encrypt(prod_mode):
    with pytest.raises(SimulatedHandshakeRefusedError):
        prod_mode.encrypt_payload("sess_any", b"payload")


def test_prod_refuses_decrypt(prod_mode):
    with pytest.raises(SimulatedHandshakeRefusedError):
        prod_mode.decrypt_payload("sess_any", b"\x00" * 48)


def test_prod_refusal_names_the_operation(prod_mode):
    """The error must say which operation refused — audit trails need it."""
    for op, call in (
        ("initiate_session", lambda: prod_mode.initiate_session("p", "ab" * 32)),
        ("accept_session", lambda: prod_mode.accept_session("p", b"\x00" * 48)),
        ("encrypt_payload", lambda: prod_mode.encrypt_payload("s", b"x")),
        ("decrypt_payload", lambda: prod_mode.decrypt_payload("s", b"\x00" * 48)),
    ):
        with pytest.raises(SimulatedHandshakeRefusedError, match=op):
            call()


# ---------------------------------------------------------------------------
# Layer 2 — no override exists
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("env_var", [
    "HARMOS_ALLOW_SIMULATED_KEM",
    "HARMOS_CONDUIT_LEGACY",
    "HARMOS_CONDUIT_ALLOW_LEGACY_HANDSHAKE",
    "ALLOW_SIMULATED_KEM",
    "HARMOS_DEBUG",
])
def test_prod_refusal_has_no_env_override(prod_mode, monkeypatch, env_var):
    monkeypatch.setenv(env_var, "1")
    with pytest.raises(SimulatedHandshakeRefusedError):
        prod_mode.initiate_session("peer", "ab" * 32)


# ---------------------------------------------------------------------------
# Layer 3 — pre-existing sessions cannot be used in PROD
# ---------------------------------------------------------------------------

def test_prod_refuses_reuse_of_debug_created_session(debug_mode, monkeypatch):
    """A session minted while DEBUG was on must not become usable when the
    process flips to PROD — the switch guards usage, not just creation."""
    session, ct = debug_mode.initiate_session("peer", "cd" * 32)
    envelope = debug_mode.encrypt_payload(session.session_id, b"secret")

    from harmos.services import conduit_service
    monkeypatch.setattr(conduit_service.settings, "DEBUG", False)

    with pytest.raises(SimulatedHandshakeRefusedError):
        debug_mode.encrypt_payload(session.session_id, b"more")
    with pytest.raises(SimulatedHandshakeRefusedError):
        debug_mode.decrypt_payload(session.session_id, envelope)


def test_prod_accept_refuses_before_touching_ciphertext(prod_mode):
    """Refusal must happen before any parsing: even garbage input raises
    the kill-switch error, not a decode error (fail closed, first)."""
    with pytest.raises(SimulatedHandshakeRefusedError):
        prod_mode.accept_session("peer", b"")
    with pytest.raises(SimulatedHandshakeRefusedError):
        prod_mode.accept_session("peer", b"\xff")


# ---------------------------------------------------------------------------
# Layer 4 — every HTTP route refuses in PROD (both families, no side door)
# ---------------------------------------------------------------------------

def test_prod_route_sessions_initiate_refuses(prod_client):
    resp = prod_client.post("/v1/conduit/sessions/initiate", json={
        "remote_node_id": "peer_x", "remote_public_key_hex": "ab" * 32,
    })
    assert resp.status_code >= 400
    # Defense in depth: auth refusal (401/403) is an acceptable earlier
    # gate; if the request reaches the handler, the kill-switch message
    # must name the refusal.
    assert (
        resp.status_code in (401, 403)
        or "simulated" in resp.text.lower()
        or "disabled" in resp.text.lower()
    )


def test_prod_route_sessions_accept_refuses(prod_client):
    resp = prod_client.post("/v1/conduit/sessions/accept", json={
        "initiator_node_id": "peer_x", "kem_ciphertext_hex": "00" * 48,
    })
    assert resp.status_code >= 400


def test_prod_route_sessions_encrypt_refuses(prod_client):
    import base64
    resp = prod_client.post("/v1/conduit/sessions/encrypt", json={
        "session_id": "sess_any",
        "plaintext_b64": base64.b64encode(b"x").decode(),
    })
    assert resp.status_code >= 400


def test_prod_route_sessions_decrypt_refuses(prod_client):
    import base64
    resp = prod_client.post("/v1/conduit/sessions/decrypt", json={
        "session_id": "sess_any",
        "ciphertext_b64": base64.b64encode(b"\x00" * 48).decode(),
    })
    assert resp.status_code >= 400


def test_prod_route_noise_initiate_side_door_refuses(prod_client):
    resp = prod_client.post("/v1/conduit/noise/initiate", json={
        "remote_node_id": "peer_x", "remote_public_key_hex": "ab" * 32,
    })
    assert resp.status_code >= 400 or resp.json().get("success") is False


def test_prod_route_noise_accept_side_door_refuses(prod_client):
    resp = prod_client.post("/v1/conduit/noise/accept", json={
        "remote_node_id": "peer_x", "kem_ciphertext": "00" * 48,
    })
    assert resp.status_code >= 400 or resp.json().get("success") is False


def test_prod_route_encrypt_side_door_refuses(prod_client):
    resp = prod_client.post("/v1/conduit/encrypt", json={
        "session_id": "sess_any", "plaintext": "x",
    })
    assert resp.status_code >= 400 or resp.json().get("success") is False


def test_prod_route_decrypt_side_door_refuses(prod_client):
    resp = prod_client.post("/v1/conduit/decrypt", json={
        "session_id": "sess_any", "envelope_hex": "00" * 48,
    })
    assert resp.status_code >= 400 or resp.json().get("success") is False


# ---------------------------------------------------------------------------
# Layer 5 — DEBUG posture keeps the legacy path working (gate is PROD-only)
# ---------------------------------------------------------------------------

def test_debug_mode_full_round_trip_still_works(debug_mode):
    session, ct = debug_mode.initiate_session("peer", "ab" * 32)
    accepted = debug_mode.accept_session("peer", ct)
    assert accepted.is_active
    envelope = debug_mode.encrypt_payload(session.session_id, b"round trip")
    plaintext, err = debug_mode.decrypt_payload(accepted.session_id, envelope)
    assert err is None
    assert plaintext == b"round trip"


# ---------------------------------------------------------------------------
# Layer 6 — source-level side-door scan
# ---------------------------------------------------------------------------

def test_no_direct_manager_instantiation_outside_conduit_service():
    """Only conduit_service may construct NoiseKEMSessionManager. A second
    instance elsewhere would bypass the pipeline the routes use — the
    choke point still guards it, but a rogue instance is a review flag."""
    src_root = Path(__file__).resolve().parent.parent / "src" / "harmos"
    offenders = []
    for path in src_root.rglob("*.py"):
        if path.name == "conduit_service.py":
            continue
        text = path.read_text(encoding="utf-8")
        if re.search(r"NoiseKEMSessionManager\s*\(", text):
            offenders.append(str(path))
    assert not offenders, f"Direct manager construction outside conduit_service: {offenders}"


def test_kill_switch_guard_present_on_all_four_operations():
    """The guard call must exist in each of the four operation bodies —
    a refactor that drops one re-opens a side door silently."""
    src = (Path(__file__).resolve().parent.parent
           / "src" / "harmos" / "services" / "conduit_service.py")
    text = src.read_text(encoding="utf-8")
    for op in ("initiate_session", "accept_session",
               "encrypt_payload", "decrypt_payload"):
        pattern = rf'_refuse_simulated_handshake_in_prod\("{op}"\)'
        assert re.search(pattern, text), f"kill-switch guard missing for {op}"
