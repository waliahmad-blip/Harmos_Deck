"""Default-deny contract: every state-changing route refuses anonymous callers
unless its template is in the reviewed public allowlist.

The ratchet is derived from the schema, not hand-listed: every non-public POST
is exercised. The allowlist itself is checked for stale entries and for entries
pointing at paths that no longer exist.
"""

import re

from fastapi.testclient import TestClient

from harmos.default_deny import PUBLIC_ROUTES
from harmos.main import app

REVIEWED_PUBLIC = {
    ("GET", "/bazar/signers"),
    ("GET", "/oracle/news"),
    ("GET", "/oracle/news/health"),
    ("GET", "/oracle/news/{item_id}"),
    ("GET", "/oracle/news/{item_id}/proof"),
    ("GET", "/proof/summary"),
    ("GET", "/trees"),
    ("POST", "/ask/check-answer"),
    ("POST", "/ask/telemetry"),
    ("POST", "/auth/founder-login"),
    ("POST", "/auth/glyph/check"),
    ("POST", "/auth/glyph/verify"),
    ("POST", "/auth/login"),
    ("POST", "/auth/mfa/recovery"),
    ("POST", "/auth/operator-login"),
    ("POST", "/auth/password-reset/confirm"),
    ("POST", "/auth/password-reset/request"),
    ("POST", "/auth/refresh"),
    ("POST", "/auth/register"),
    ("POST", "/bazar/auth/otp"),
    ("POST", "/bazar/auth/otp/verify"),
    ("POST", "/bazar/telemetry"),
    ("POST", "/billing/webhook/stripe"),
    ("POST", "/identity/login/begin"),
    ("POST", "/identity/login/finish"),
    ("POST", "/identity/register/begin"),
    ("POST", "/identity/register/finish"),
    ("POST", "/machina/telemetry/heartbeat"),
    ("POST", "/marketplace/verify"),
    ("POST", "/oracle/news/{item_id}/correct"),
    ("POST", "/presenter/ask"),
    ("POST", "/presenter/speak"),
    ("POST", "/presenter/transcribe"),
    ("POST", "/verify/conservation"),
    ("POST", "/waitlist/enterprise-survey"),
    ("POST", "/waitlist/join"),
    ("POST", "/waitlist/pow/verify"),
    ("POST", "/waitlist/redeem-invite"),
    ("POST", "/waitlist/ticket/lookup"),
    ("POST", "/waitlist/ticket/{ticket_id}/resend-confirmation"),
    ("POST", "/waitlist/ticket/{ticket_id}/verify-signature"),
    ("POST", "/waitlist/ticket/{ticket_id}/vip-boost"),
}

_PLACEHOLDER = re.compile(r"\{[^}]+\}")
_VERSION = re.compile(r"^/v[12]")


def _template(path: str) -> str:
    """Strip the mount prefix: route.path carries no version segment."""
    return _VERSION.sub("", path)


def _paths() -> dict:
    return app.openapi()["paths"]


def _concrete(path: str) -> str:
    return _PLACEHOLDER.sub("probe", path)


def _post_routes() -> set[str]:
    return {p for p, ops in _paths().items() if "post" in ops}


def test_default_deny_is_installed_for_the_whole_app():
    assert any(getattr(d.dependency, "__name__", "") == "default_deny" for d in app.router.dependencies) \
        or any(getattr(d.dependency, "__name__", "") == "default_deny" for d in app.dependencies)


def test_public_allowlist_matches_the_reviewed_list():
    assert set(PUBLIC_ROUTES) == REVIEWED_PUBLIC


def test_every_allowlist_path_is_still_mounted():
    mounted = _paths()
    missing = sorted(p for _m, p in REVIEWED_PUBLIC if "/v1" + p not in mounted)
    assert not missing, missing


def test_every_non_public_post_refuses_an_anonymous_caller():
    client = TestClient(app, raise_server_exceptions=False)
    public = {p for m, p in REVIEWED_PUBLIC if m == "POST"}
    offenders = []
    for path in sorted(_post_routes()):
        if _template(path) in public:
            continue
        status = client.post(_concrete(path), json={}).status_code
        if status != 401:
            offenders.append(f"{path} -> {status}")
    assert not offenders, "non-public POST accepted an anonymous caller:\n  " + "\n  ".join(offenders)


def test_anonymous_state_change_is_refused():
    client = TestClient(app, raise_server_exceptions=False)
    assert client.post("/v1/stamp/escrow", json={}).status_code == 401
    assert client.post("/v1/conduit/bft/vote", json={}).status_code == 401
    assert client.post("/v1/citadel/unseal", json={}).status_code == 401


def test_public_route_is_not_refused_for_being_anonymous():
    client = TestClient(app, raise_server_exceptions=False)
    assert client.post("/v1/auth/login", json={}).status_code != 401
