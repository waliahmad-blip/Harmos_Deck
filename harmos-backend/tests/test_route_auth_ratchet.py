"""Default-deny contract: every state-changing route refuses anonymous callers
unless its template is in the reviewed public allowlist."""

from fastapi.testclient import TestClient

from harmos.default_deny import PUBLIC_ROUTES
from harmos.main import app

REVIEWED_PUBLIC = {
    ("POST", "/auth/login"), ("POST", "/auth/refresh"), ("POST", "/auth/founder-login"), ("POST", "/auth/operator-login"),
    ("POST", "/auth/register"), ("POST", "/auth/mfa/recovery"),
    ("POST", "/auth/password-reset/request"), ("POST", "/auth/password-reset/confirm"),
    ("POST", "/auth/glyph/verify"), ("POST", "/auth/glyph/check"),
    ("POST", "/billing/webhook/stripe"), ("POST", "/ask/check-answer"), ("POST", "/ask/telemetry"),
    ("POST", "/bazar/telemetry"), ("POST", "/machina/telemetry/heartbeat"),
    ("POST", "/waitlist/join"), ("POST", "/waitlist/pow/verify"),
    ("POST", "/waitlist/enterprise-survey"), ("POST", "/waitlist/redeem-invite"),
    ("POST", "/waitlist/ticket/lookup"), ("POST", "/waitlist/ticket/{ticket_id}/resend-confirmation"),
    ("POST", "/waitlist/ticket/{ticket_id}/verify-signature"),
    ("POST", "/waitlist/ticket/{ticket_id}/vip-boost"),
    ("POST", "/presenter/ask"), ("POST", "/presenter/speak"), ("POST", "/presenter/transcribe"),
}


def test_default_deny_is_installed_for_the_whole_app():
    assert any(getattr(d.dependency, "__name__", "") == "default_deny" for d in app.router.dependencies) \
        or any(getattr(d.dependency, "__name__", "") == "default_deny" for d in app.dependencies)


def test_public_allowlist_matches_the_reviewed_list():
    assert set(PUBLIC_ROUTES) == REVIEWED_PUBLIC


def test_anonymous_state_change_is_refused():
    client = TestClient(app, raise_server_exceptions=False)
    assert client.post("/v1/stamp/escrow", json={}).status_code == 401
    assert client.post("/v1/conduit/bft/vote", json={}).status_code == 401
    assert client.post("/v1/citadel/unseal", json={}).status_code == 401


def test_public_route_is_not_refused_for_being_anonymous():
    client = TestClient(app, raise_server_exceptions=False)
    assert client.post("/v1/auth/login", json={}).status_code != 401
