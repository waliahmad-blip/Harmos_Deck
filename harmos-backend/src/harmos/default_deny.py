"""Default deny: every state-changing request needs a valid credential unless its
route template is named in PUBLIC_ROUTES. Applied once at the application level,
so no router can opt out by omission. Reviewed allowlist: see the ledger entry
that records this change."""

from fastapi import Depends
from starlette.requests import HTTPConnection

from harmos.deps import require_auth, security_scheme

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})

PUBLIC_ROUTES = frozenset({
    ("POST", "/auth/login"),
    ("POST", "/auth/refresh"),
    ("POST", "/auth/founder-login"),
    ("POST", "/auth/operator-login"),
    ("POST", "/auth/register"),
    ("POST", "/auth/mfa/recovery"),
    ("POST", "/auth/password-reset/request"),
    ("POST", "/auth/password-reset/confirm"),
    ("POST", "/auth/glyph/verify"),
    ("POST", "/auth/glyph/check"),
    ("POST", "/billing/webhook/stripe"),
    ("POST", "/ask/check-answer"),
    ("POST", "/ask/telemetry"),
    ("POST", "/bazar/telemetry"),
    ("POST", "/bazar/auth/otp"),
    ("POST", "/bazar/auth/otp/verify"),
    ("POST", "/identity/register/begin"), ("POST", "/identity/register/finish"),
    ("POST", "/identity/login/begin"), ("POST", "/identity/login/finish"),
    ("POST", "/machina/telemetry/heartbeat"),
    ("POST", "/waitlist/join"),
    ("POST", "/waitlist/pow/verify"),
    ("POST", "/waitlist/enterprise-survey"),
    ("POST", "/waitlist/redeem-invite"),
    ("POST", "/waitlist/ticket/lookup"),
    ("POST", "/waitlist/ticket/{ticket_id}/resend-confirmation"),
    ("POST", "/waitlist/ticket/{ticket_id}/verify-signature"),
    ("POST", "/waitlist/ticket/{ticket_id}/vip-boost"),
    ("POST", "/presenter/ask"),
    ("POST", "/presenter/speak"),
    ("POST", "/presenter/transcribe"),
    # Public verification: a receipt must be checkable by anyone without an
    # account (MARKETPLACE_CONTRACT.md v1.1). Templates are unprefixed —
    # proven by /auth/glyph/verify matching unauthenticated.
    ("POST", "/marketplace/verify"),
    ("GET", "/oracle/news"),
    ("GET", "/oracle/news/health"),
    ("GET", "/oracle/news/{item_id}"),
    ("GET", "/oracle/news/{item_id}/proof"),
    ("POST", "/oracle/news/{item_id}/correct"),
    ("GET", "/trees"),
    ("GET", "/proof/summary"),
    ("GET", "/bazar/signers"),
    ("POST", "/verify/conservation"),
})


async def default_deny(request: HTTPConnection, credentials=Depends(security_scheme)) -> None:
    if request.scope["type"] == "websocket" or request.method in SAFE_METHODS:
        return
    route = request.scope.get("route")
    template = getattr(route, "path", None)
    if template is not None and (request.method, template) in PUBLIC_ROUTES:
        return
    await require_auth(request, credentials)
