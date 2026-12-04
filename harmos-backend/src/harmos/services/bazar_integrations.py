# -*- coding: utf-8 -*-
"""Harmos Bazar — External Integrations (WhatsApp OTP + R2 Uploads)
USPTO Patent Pending #63/915,788

Every external dependency of the Bazar lives behind a seam, and every seam
has an honest dev-side implementation. Nothing in this module pretends:
when credentials are absent, the dev implementations say so in their
responses, and the live implementations raise a configuration error rather
than silently no-op.

THE TWO SEAMS
─────────────
1. OTP DELIVERY — `bazar_auth.OtpService` accepts any object implementing
   the `OtpSender` protocol (`send_code(phone_e164, code, **meta)`).
   · BazarAuthDevEchoSender (bazar_auth): returns the code in the API response.
     Only legal when ENV=development.
   · WhatsAppCloudSender (this module): Meta WhatsApp Cloud API.
     Activated by env: WHATSAPP_TOKEN + WHATSAPP_PHONE_ID (+ optional
     WHATSAPP_OTP_TEMPLATE, WHATSAPP_TEMPLATE_LANG).

2. PHOTO UPLOADS — listing photos go to Cloudflare R2 via presigned PUT
   URLs. The presigner here is pure-Python SigV4 (hashlib/hmac only):
   no boto3, no new packages in the venv.
   · DevUploadSigner: returns an honest stub pointing at a dev upload
     route, clearly labelled "dev".
   · R2Presigner: real SigV4 presigning. Activated by env: R2_ACCOUNT_ID,
     R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET (+ optional
     R2_PUBLIC_BASE for served URLs).

KEY DAY
───────
Set the env vars, restart the gateway. `build_otp_sender()` and
`build_upload_signer()` detect them at call time — no code change, no
flag file, no rebuild. Absent keys are not an error state; they are the
pilot configuration.
"""
from __future__ import annotations

import hashlib
import hmac as hmac_mod
import json
import logging
import os
import re
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx

from harmos.services.bazar_auth import BazarAuthDevEchoSender, OtpDeliveryError

logger = logging.getLogger("harmos.bazar.integrations")


# ==============================================================================
# SECTION 1: CONFIGURATION — read at call time, never cached at import
# ==============================================================================
# Call-time reads mean Key Day is a restart, not a deploy: the process picks
# up fresh env on boot and the seams flip themselves. It also means tests can
# patch os.environ per-case without module reloads.

_WHATSAPP_API_VERSION = "v22.0"
_WHATSAPP_TIMEOUT = 12.0          # seconds; OTPs are latency-sensitive
_R2_REGION = "auto"               # R2's SigV4 region is literally "auto"
_R2_SERVICE = "s3"
_R2_PRESIGN_TTL = 600             # 10 minutes to complete the PUT
_MAX_PHOTO_BYTES = 8 * 1024 * 1024
_ALLOWED_PHOTO_TYPES = ("image/jpeg", "image/png", "image/webp")


class IntegrationConfigError(Exception):
    """Raised when a live integration is invoked half-configured.
    Carries the missing variable names so the fix is one .env line."""

    def __init__(self, missing: Tuple[str, ...], integration: str):
        self.missing = missing
        self.integration = integration
        super().__init__(
            f"{integration} is not configured — missing env: {', '.join(missing)}")


def _env(name: str) -> Optional[str]:
    value = os.getenv(name, "").strip()
    return value or None


def whatsapp_credentials() -> Optional[Dict[str, str]]:
    """All-or-nothing: partial WhatsApp config is treated as absent in
    AUTO mode (fail open to dev echo, never half-live), but reported
    precisely by `integration_status()` so the operator sees the gap."""
    token = _env("WHATSAPP_TOKEN")
    phone_id = _env("WHATSAPP_PHONE_ID")
    if token and phone_id:
        return {
            "token": token,
            "phone_id": phone_id,
            "template": _env("WHATSAPP_OTP_TEMPLATE") or "harmos_otp",
            "lang": _env("WHATSAPP_TEMPLATE_LANG") or "en_US",
        }
    return None


def r2_credentials() -> Optional[Dict[str, str]]:
    account = _env("R2_ACCOUNT_ID")
    key_id = _env("R2_ACCESS_KEY_ID")
    secret = _env("R2_SECRET_ACCESS_KEY")
    bucket = _env("R2_BUCKET")
    if account and key_id and secret and bucket:
        return {
            "account_id": account,
            "access_key_id": key_id,
            "secret_access_key": secret,
            "bucket": bucket,
            "public_base": (_env("R2_PUBLIC_BASE") or "").rstrip("/"),
        }
    return None


def integration_status() -> Dict[str, Any]:
    """Operator-facing seam report. Powers the sentinel console's
    integration panel: which seams are live, which are dev, and exactly
    which env variable would flip each one. Never includes values —
    names only."""
    wa = whatsapp_credentials()
    r2 = r2_credentials()
    missing_wa = [n for n in ("WHATSAPP_TOKEN", "WHATSAPP_PHONE_ID")
                  if not _env(n)]
    missing_r2 = [n for n in ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID",
                              "R2_SECRET_ACCESS_KEY", "R2_BUCKET")
                  if not _env(n)]
    return {
        "otp_sender": {
            "mode": "whatsapp" if wa else "dev_echo",
            "live": wa is not None,
            "missing_env": missing_wa,
            "template": wa["template"] if wa else None,
        },
        "uploads": {
            "mode": "r2" if r2 else "dev_stub",
            "live": r2 is not None,
            "missing_env": missing_r2,
            "bucket": r2["bucket"] if r2 else None,
        },
        "checked_at": time.time(),
    }


# ==============================================================================
# SECTION 2: WHATSAPP CLOUD SENDER — the production OtpSender
# ==============================================================================
#
# Cloud API mechanics that shape this code (stated so nobody re-derives them
# at 2 AM):
#   · Business-initiated messages must be TEMPLATE messages. A plain text
#     body is only legal inside a 24h user-initiated window, which an OTP
#     request is not. So the default path is a template with the code as a
#     positional parameter (and, for authentication templates, a
#     copy-code button parameter).
#   · The template must exist and be APPROVED in the Meta app before first
#     use. Until then, Meta answers 400 with an error body we surface
#     verbatim — guessing at template state is how silent OTP loss happens.
#   · Errors carry machine-readable codes (e.g. 131030 recipient not in
#     the allowed list while the app is in dev mode). We map the common ones
#     to plain language in the raised error's context.
#
# The sender implements the OtpSender protocol from bazar_auth:
#   async def send_code(self, phone_e164: str, code: str, **meta) -> dict

class WhatsAppDeliveryError(OtpDeliveryError):
    """Delivery failed at Meta's edge. `.context` carries Meta's own error
    payload (code, title, href) so logs stay debuggable without re-calls.

    Subclasses OtpDeliveryError so the router's error transporter ships it
    as the usual honest 502 (``otp_delivery_failed``) with the context
    attached, instead of an unhandled 500 — a rejected OTP send is a
    delivery failure, never a server bug."""

    def __init__(self, message: str, context: Optional[Dict[str, Any]] = None):
        super().__init__(message, **(context or {}))


# Meta error codes worth translating for the operator console.
_META_ERROR_HINTS: Dict[int, str] = {
    131030: "recipient phone not in the app's allowed list (add the number "
            "as a test recipient, or finish app review for production)",
    131026: "recipient cannot be messaged (number not on WhatsApp, or has "
            "blocked business messages)",
    132000: "template parameter count mismatch — check WHATSAPP_OTP_TEMPLATE "
            "has exactly one body parameter for the code",
    132001: "template does not exist in this language — check "
            "WHATSAPP_OTP_TEMPLATE and WHATSAPP_TEMPLATE_LANG",
    132015: "template is paused or rejected — check template status in the "
            "Meta console",
    100:    "invalid parameter — usually a malformed phone number or token",
    190:    "access token expired or invalid — rotate WHATSAPP_TOKEN",
}


class WhatsAppCloudSender:
    """Production OTP delivery over the Meta WhatsApp Cloud API.

    Construct via `build_otp_sender()` — direct construction assumes the
    credentials exist and raises IntegrationConfigError if they do not."""

    def __init__(self, token: str, phone_id: str,
                 template: str = "harmos_otp", lang: str = "en_US"):
        if not token or not phone_id:
            raise IntegrationConfigError(
                tuple(n for n, v in (("WHATSAPP_TOKEN", token),
                                     ("WHATSAPP_PHONE_ID", phone_id))
                      if not v),
                "WhatsAppCloudSender")
        self._token = token
        self._phone_id = phone_id
        self._template = template
        self._lang = lang
        self._endpoint = (f"https://graph.facebook.com/"
                          f"{_WHATSAPP_API_VERSION}/{phone_id}/messages")

    @property
    def template_name(self) -> str:
        return self._template

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
        }

    def _template_payload(self, phone_e164: str, code: str) -> Dict[str, Any]:
        """Business-initiated OTP: template message, code as the single body
        parameter, plus the copy-code button parameter authentication
        templates carry. If the operator's template has no button, Meta
        rejects the button component with a clear 400 — which is exactly
        the honesty we want at integration time."""
        return {
            "messaging_product": "whatsapp",
            "to": phone_e164.lstrip("+"),
            "type": "template",
            "template": {
                "name": self._template,
                "language": {"code": self._lang},
                "components": [
                    {"type": "body",
                     "parameters": [{"type": "text", "text": code}]},
                    {"type": "button", "sub_type": "url", "index": 0,
                     "parameters": [{"type": "text", "text": code}]},
                ],
            },
        }

    def _text_payload(self, phone_e164: str, code: str) -> Dict[str, Any]:
        """Free-form text — legal only inside a 24h user-initiated window.
        Retained for the Meta test console's echo number and for support
        flows, never the default for OTP."""
        return {
            "messaging_product": "whatsapp",
            "to": phone_e164.lstrip("+"),
            "type": "text",
            "text": {"body": f"Your HARMOS Bazar code is {code}. "
                             f"It expires in 5 minutes."},
        }

    async def send_code(self, phone_e164: str, code: str,
                        ttl_seconds: int = 300, **meta: Any) -> Optional[str]:
        """Deliver the OTP. Returns the provider message id (wamid) — the
        OtpSender protocol's contract, the same shape BazarAuthDevEchoSender
        returns, so the service can store it straight onto the challenge
        row; the full receipt stays in the logs. Raises
        WhatsAppDeliveryError with Meta's error context on rejection.
        Never raises for network wobble without retrying once — OTP
        delivery is the login path, and a single packet drop should not
        lock a human out."""
        payload = self._template_payload(phone_e164, code)
        last_error: Optional[Dict[str, Any]] = None
        async with httpx.AsyncClient(timeout=_WHATSAPP_TIMEOUT) as client:
            for attempt in (1, 2):
                try:
                    resp = await client.post(
                        self._endpoint, headers=self._headers(), json=payload)
                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    last_error = {"transport": type(exc).__name__,
                                  "attempt": attempt}
                    continue  # one retry, then we raise honestly
                if resp.status_code in (200, 201):
                    body = resp.json()
                    message_id = ((body.get("messages") or [{}])[0]
                                  .get("id"))
                    logger.info("whatsapp otp delivered to …%s (wamid %s, "
                                "ttl %ss)", phone_e164[-4:], message_id,
                                ttl_seconds)
                    return message_id
                last_error = self._parse_meta_error(resp)
                break  # a 4xx/5xx from Meta is an answer, not a wobble
        hint = None
        if last_error and isinstance(last_error.get("code"), int):
            hint = _META_ERROR_HINTS.get(last_error["code"])
        logger.warning("whatsapp otp failed for …%s: %s",
                       phone_e164[-4:], last_error)
        raise WhatsAppDeliveryError(
            f"WhatsApp delivery failed: {hint or 'see context'}",
            context={**(last_error or {}), "hint": hint})

    @staticmethod
    def _parse_meta_error(resp: httpx.Response) -> Dict[str, Any]:
        try:
            err = resp.json().get("error") or {}
            return {"http_status": resp.status_code,
                    "code": err.get("code"),
                    "title": err.get("message"),
                    "fbtrace_id": err.get("fbtrace_id")}
        except ValueError:
            return {"http_status": resp.status_code,
                    "body": resp.text[:300]}


# ==============================================================================
# SECTION 3: R2 PRESIGNER — pure-Python SigV4 for Cloudflare R2
# ==============================================================================
#
# Why pure Python: the venv is frozen by operator policy — no new packages
# without an explicit conversation. SigV4 presigning is deterministic string
# surgery over HMAC-SHA256; hashlib and hmac are stdlib. The implementation
# below signs PUT URLs for object uploads and derives the public GET URL.
#
# R2 endpoint shape: https://<account_id>.r2.cloudflarestorage.com/<bucket>/<key>

def _sigv4_sign(key: bytes, msg: str) -> bytes:
    return hmac_mod.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def _sigv4_derive(secret: str, date: str, region: str, service: str) -> bytes:
    k_date = _sigv4_sign(("AWS4" + secret).encode("utf-8"), date)
    k_region = _sigv4_sign(k_date, region)
    k_service = _sigv4_sign(k_region, service)
    return _sigv4_sign(k_service, "aws4_request")


def _uri_encode(value: str, safe: str = "") -> str:
    keep = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~" + safe
    return "".join(c if c in keep else f"%{ord(c):02X}" for c in value)


@dataclass
class PresignedUpload:
    """What the frontend needs to PUT a photo: the URL, the exact headers
    that must accompany the PUT (the signature covers them), the public URL
    the photo will have after upload, and the expiry."""
    upload_url: str
    headers: Dict[str, str]
    public_url: str
    object_key: str
    expires_in: int
    mode: str  # "r2" | "dev"


class R2Presigner:
    """Real R2 presigning. Construct via `build_upload_signer()`."""

    def __init__(self, account_id: str, access_key_id: str,
                 secret_access_key: str, bucket: str,
                 public_base: str = ""):
        missing = tuple(n for n, v in (
            ("R2_ACCOUNT_ID", account_id),
            ("R2_ACCESS_KEY_ID", access_key_id),
            ("R2_SECRET_ACCESS_KEY", secret_access_key),
            ("R2_BUCKET", bucket)) if not v)
        if missing:
            raise IntegrationConfigError(missing, "R2Presigner")
        self._account = account_id
        self._key_id = access_key_id
        self._secret = secret_access_key
        self._bucket = bucket
        self._public_base = public_base
        self._host = f"{account_id}.r2.cloudflarestorage.com"

    def new_object_key(self, herald_id: str, filename: str,
                       content_type: str) -> str:
        ext = os.path.splitext(filename or "")[1].lower()
        if ext not in (".jpg", ".jpeg", ".png", ".webp"):
            ext = {"image/jpeg": ".jpg", "image/png": ".png",
                   "image/webp": ".webp"}.get(content_type, ".bin")
        day = datetime.now(timezone.utc).strftime("%Y/%m/%d")
        return f"bazar/{day}/{herald_id}/{uuid.uuid4().hex}{ext}"

    def public_url_for(self, object_key: str) -> str:
        if self._public_base:
            return f"{self._public_base}/{object_key}"
        return f"https://{self._host}/{self._bucket}/{object_key}"

    def presign_put(self, object_key: str, content_type: str,
                    ttl: int = _R2_PRESIGN_TTL) -> PresignedUpload:
        """SigV4 query-string presign for a single PUT. Canonical-request
        surgery, in the order AWS documents it — deviation by one character
        is a SignatureDoesNotMatch, so each step is annotated."""
        now = datetime.now(timezone.utc)
        amz_date = now.strftime("%Y%m%dT%H%M%SZ")
        date_stamp = now.strftime("%Y%m%d")
        credential_scope = f"{date_stamp}/{_R2_REGION}/{_R2_SERVICE}/aws4_request"
        credential = f"{self._key_id}/{credential_scope}"

        signed_headers = "content-type;host"
        # Object keys contain real path separators (bazar/YYYY/MM/DD/…).
        # SigV4 encodes each segment but keeps the slashes themselves —
        # encoding them as %2F signs a different path than R2 reconstructs
        # from the request line, which is a guaranteed SignatureDoesNotMatch.
        canonical_uri = ("/" + _uri_encode(self._bucket) + "/"
                         + _uri_encode(object_key, safe="/"))

        query_pairs = [
            ("X-Amz-Algorithm", "AWS4-HMAC-SHA256"),
            ("X-Amz-Credential", credential),
            ("X-Amz-Date", amz_date),
            ("X-Amz-Expires", str(min(ttl, 3600))),
            ("X-Amz-SignedHeaders", signed_headers),
        ]
        canonical_query = "&".join(
            f"{_uri_encode(k)}={_uri_encode(v)}" for k, v in sorted(query_pairs))

        canonical_headers = (f"content-type:{content_type}\n"
                             f"host:{self._host}\n")
        canonical_request = "\n".join([
            "PUT", canonical_uri, canonical_query,
            canonical_headers, signed_headers, "UNSIGNED-PAYLOAD"])

        string_to_sign = "\n".join([
            "AWS4-HMAC-SHA256", amz_date, credential_scope,
            hashlib.sha256(canonical_request.encode("utf-8")).hexdigest()])

        signing_key = _sigv4_derive(self._secret, date_stamp,
                                    _R2_REGION, _R2_SERVICE)
        signature = hmac_mod.new(
            signing_key, string_to_sign.encode("utf-8"),
            hashlib.sha256).hexdigest()

        url = (f"https://{self._host}{canonical_uri}"
               f"?{canonical_query}&X-Amz-Signature={signature}")
        return PresignedUpload(
            upload_url=url,
            headers={"Content-Type": content_type},
            public_url=self.public_url_for(object_key),
            object_key=object_key,
            expires_in=min(ttl, 3600),
            mode="r2")


class DevUploadSigner:
    """The honest stub. Returns a clearly-labelled dev upload descriptor:
    the frontend PUTs to the gateway's own dev route, which stores bytes
    in memory for the session and serves them back. Everything about it
    says 'dev' — the mode field, the URL, the log line. On Key Day the
    same frontend code receives an R2 URL and never notices the flip."""

    def __init__(self, gateway_base: str = ""):
        self._base = gateway_base.rstrip("/")
        self._store: Dict[str, Tuple[bytes, str]] = {}

    def new_object_key(self, herald_id: str, filename: str,
                       content_type: str) -> str:
        ext = os.path.splitext(filename or "")[1].lower() or ".bin"
        return f"dev/{herald_id}/{uuid.uuid4().hex}{ext}"

    def public_url_for(self, object_key: str) -> str:
        return f"{self._base}/v1/bazar/uploads/dev/{object_key}"

    def presign_put(self, object_key: str, content_type: str,
                    ttl: int = _R2_PRESIGN_TTL) -> PresignedUpload:
        logger.info("dev upload signer used for %s — set R2_* env for live",
                    object_key)
        return PresignedUpload(
            upload_url=self.public_url_for(object_key),
            headers={"Content-Type": content_type},
            public_url=self.public_url_for(object_key),
            object_key=object_key,
            expires_in=ttl,
            mode="dev")

    # -- dev byte store: the router's dev PUT/GET routes use these -------
    def store(self, object_key: str, data: bytes, content_type: str) -> None:
        self._store[object_key] = (data[:_MAX_PHOTO_BYTES], content_type)

    def fetch(self, object_key: str) -> Optional[Tuple[bytes, str]]:
        return self._store.get(object_key)


# ==============================================================================
# SECTION 4: SEAM FACTORIES — one call site each, decided at runtime
# ==============================================================================

_OTP_MODE = _env("BAZAR_OTP_MODE") or "auto"   # auto | whatsapp | dev
_UPLOAD_MODE = _env("BAZAR_UPLOAD_MODE") or "auto"  # auto | r2 | dev


def build_otp_sender():
    """The single decision point for OTP delivery.
    auto: WhatsApp if credentials exist, else BazarAuthDevEchoSender (which itself
          refuses outside ENV=development — the safety net is downstream).
    whatsapp: force live; missing credentials raise IntegrationConfigError.
    dev: force echo (useful in staging with live creds present)."""
    mode = (_env("BAZAR_OTP_MODE") or _OTP_MODE or "auto").lower()
    creds = whatsapp_credentials()
    if mode == "whatsapp" or (mode == "auto" and creds):
        if not creds:
            raise IntegrationConfigError(
                ("WHATSAPP_TOKEN", "WHATSAPP_PHONE_ID"), "build_otp_sender")
        return WhatsAppCloudSender(
            token=creds["token"], phone_id=creds["phone_id"],
            template=creds["template"], lang=creds["lang"])
    if mode == "dev" or mode == "auto":
        from harmos.config import settings
        if str(settings.ENV).strip().lower() == "production":
            raise IntegrationConfigError(
                ("WHATSAPP_TOKEN", "WHATSAPP_PHONE_ID"),
                "build_otp_sender: dev echo refused in production — "
                "configure live credentials")
        return BazarAuthDevEchoSender()
    raise IntegrationConfigError((f"unknown BAZAR_OTP_MODE={mode}",),
                                 "build_otp_sender")


_UPLOAD_SIGNER_SINGLETON: Optional[DevUploadSigner] = None


def build_upload_signer():
    """The single decision point for photo uploads. The dev signer is a
    singleton so its in-memory byte store survives across requests; the
    R2 presigner is stateless and cheap to construct per call."""
    global _UPLOAD_SIGNER_SINGLETON
    mode = (_env("BAZAR_UPLOAD_MODE") or _UPLOAD_MODE or "auto").lower()
    creds = r2_credentials()
    if mode == "r2" or (mode == "auto" and creds):
        if not creds:
            raise IntegrationConfigError(
                ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID",
                 "R2_SECRET_ACCESS_KEY", "R2_BUCKET"), "build_upload_signer")
        return R2Presigner(**creds)
    if mode in ("dev", "auto"):
        from harmos.config import settings
        if str(settings.ENV).strip().lower() == "production":
            raise IntegrationConfigError(
                ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID",
                 "R2_SECRET_ACCESS_KEY", "R2_BUCKET"),
                "build_upload_signer: dev stub refused in production — "
                "configure R2 credentials")
        if _UPLOAD_SIGNER_SINGLETON is None:
            _UPLOAD_SIGNER_SINGLETON = DevUploadSigner(
                gateway_base=_env("BAZAR_DEV_UPLOAD_BASE") or "")
        return _UPLOAD_SIGNER_SINGLETON
    raise IntegrationConfigError((f"unknown BAZAR_UPLOAD_MODE={mode}",),
                                 "build_upload_signer")


def dev_upload_store() -> Optional[DevUploadSigner]:
    """The router's dev PUT/GET routes call this: returns the dev signer
    only when dev mode is actually in effect, else None (route 404s)."""
    signer = build_upload_signer()
    return signer if isinstance(signer, DevUploadSigner) else None


class _FailingSender:
    """Forced live mode with missing env: every send raises with the exact
    missing variable names. Boot survives; the OTP route answers 503 with
    the fix spelled out — loud at the seam, never a silent fake."""

    def __init__(self, error: IntegrationConfigError):
        self._error = error

    async def send_code(self, phone_e164: str, code: str,
                        ttl_seconds: int) -> Optional[str]:
        raise self._error


def wire_otp_sender() -> str:
    """THE OTP SEAM — called once by the Bazar router at import time.

    Decides which sender the OTP service uses, from env, without touching
    Drop-2 code:
      auto     (default): WhatsApp creds present → live sender, else dev echo
      whatsapp : force live — missing creds install a sender that fails
                 loudly (503 naming the missing env vars), never fakes
      dev      : force dev echo regardless of creds

    Returns the mode string so the router can log the decision.
    KEY DAY: set the four WHATSAPP_* vars, restart — nothing else changes.
    """
    from harmos.services.bazar_auth import otp_service

    try:
        otp_service._sender = build_otp_sender()
        mode = _env("BAZAR_OTP_MODE") or "auto"
    except IntegrationConfigError as exc:
        # Only reachable in forced 'whatsapp' mode with incomplete env.
        otp_service._sender = _FailingSender(exc)
        mode = "whatsapp (INCOMPLETE — sends will 503)"
        logger.critical("OTP seam: %s", exc)
    return mode


# ==============================================================================
# SECTION 5: LISTING POLISH — paste-flow drafting against the local model
# ==============================================================================
# Facebook removed the Groups API in April 2024, so listings cannot be
# fetched from the group. What the seller CAN do is paste the raw post text;
# this seam hands it to the local agent model (read from env at call time —
# HARMOS_AGENT_OLLAMA / HARMOS_AGENT_MODEL, the same pair the agent router
# honours) and returns a strict-JSON draft the seller reviews before any of
# it touches a listing. The model never publishes; the human does.
#
# Honesty doctrine, same as every other seam: when the model is offline the
# route answers 503 saying exactly that; when the model answers garbage the
# route answers 502 saying exactly that. A draft is never fabricated
# server-side, and the response always names the model that wrote it.

_POLISH_TIMEOUT = 75.0           # seconds; a 24k-class draft is not instant
_POLISH_RATE_LIMIT = 12          # drafts per herald …
_POLISH_RATE_WINDOW = 3600.0     # … per rolling hour
_POLISH_MAX_RAW_CHARS = 8000     # schema enforces; belt-and-suspenders here

# Mirrors the frontend's LISTING_CATEGORIES so the model's pick lands on a
# real shelf; anything outside the set becomes None, never a new category.
# The 20-tag shelf vocabulary — mirrors the community's pinned taxonomy
# (phase 18): Buying & Selling (general, electronics, vehicles, fashion,
# home, kids_baby, pets, sports, solar) · Property & Work (real_estate,
# rentals, services) · Life & Community (food, health_beauty, weddings,
# education, ai_tools) · Harmos-native (digital, collectibles, other).
# Must stay in lockstep with LISTING_CATEGORIES in the frontend's
# bazar.svelte.ts — the polish seam validates against exactly this set.
POLISH_CATEGORIES = {
    "general", "electronics", "vehicles", "fashion", "home",
    "kids_baby", "pets", "sports", "solar",
    "real_estate", "rentals", "services",
    "food", "health_beauty", "weddings", "education", "ai_tools",
    "digital", "collectibles", "other",
}

_POLISH_SYSTEM = (
    "You are the Harmos Bazar listing scribe. Rewrite raw marketplace post "
    "text into one clean, honest listing draft. Hard rules: never invent "
    "specifications, condition, warranty, accessories, or history that the "
    "source text does not state; never inflate claims; keep numbers exactly "
    "as given; write in the seller's own language. Answer with STRICT JSON "
    "only — no prose, no markdown fences — shaped exactly as: "
    "{\"title\": string (max 80 chars), \"description\": string (max 2000 "
    "chars), \"category\": one of [general, electronics, vehicles, "
    "fashion, home, kids_baby, pets, sports, solar, real_estate, rentals, "
    "services, food, health_beauty, weddings, education, ai_tools, "
    "digital, collectibles, other] or null, \"listing_type\": one "
    "of [physical, digital, service] or null}."
)


class PolishError(Exception):
    """The polish seam's honest refusal. Carries ``http_status`` and
    ``to_dict()`` so the router's error transporter ships it unchanged."""

    def __init__(self, error: str, message: str, http_status: int = 503,
                 context: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.error = error
        self.message = message
        self.http_status = http_status
        self.context = context or {}

    def to_dict(self) -> Dict[str, Any]:
        return {"ok": False, "error": self.error, "message": self.message,
                "context": self.context}


def polish_config() -> Dict[str, str]:
    """Read the agent-model env pair AT CALL TIME. Key Day doctrine: env is
    the switch, never the code — and no model name is ever hardcoded here."""
    return {
        "ollama_base": (_env("HARMOS_AGENT_OLLAMA")
                        or "http://127.0.0.1:11434"),
        "model": (_env("HARMOS_AGENT_MODEL") or "harmos:latest"),
    }


# Stage-7 (H-2/D99/C12): the in-process _POLISH_CALLS dict is DELETED.
from harmos.lib.rate_window import STORE as _rate_store


async def polish_rate_check(herald_id: str) -> None:
    """Per-herald sliding window: 12 drafts/hour, shared across workers
    via the one DB-backed store. Drafting burns real model time."""
    ok, retry = await _rate_store.check_own_session(
        f"polish:{herald_id}", _POLISH_RATE_LIMIT, float(_POLISH_RATE_WINDOW))
    if not ok:
        raise PolishError(
            "polish_rate_limited",
            f"draft limit reached — try again in {int(retry) + 1}s",
            http_status=429, context={"retry_after_s": int(retry) + 1})


def _extract_json(text: str) -> Optional[Dict[str, Any]]:
    """Pull the first JSON object out of a model answer, tolerating code
    fences and chatter around it. Returns None when no object parses."""
    text = (text or "").strip()
    if not text:
        return None
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(text[start:end + 1])
    except (ValueError, TypeError):
        return None
    return data if isinstance(data, dict) else None


def validate_polish_payload(data: Dict[str, Any]) -> Dict[str, Any]:
    """Clamp the model's draft to listing-schema shape. Anything outside the
    sealed vocabularies becomes None — the seller picks manually instead of
    the draft smuggling a new word into the chain."""
    title = str(data.get("title") or "").strip()[:200]
    description = str(data.get("description") or "").strip()[:5000]
    category = str(data.get("category") or "").strip().lower()
    if category not in POLISH_CATEGORIES:
        category = None  # type: ignore[assignment]
    listing_type = str(data.get("listing_type") or "").strip().lower()
    if listing_type not in ("physical", "digital", "service"):
        listing_type = None  # type: ignore[assignment]
    if not title and not description:
        raise PolishError(
            "polish_empty_draft",
            "the model answered, but the draft was empty — paste again "
            "or write the listing directly",
            http_status=502)
    return {"title": title or None, "description": description or None,
            "category": category, "listing_type": listing_type}


async def polish_listing_draft(herald_id: str,
                               raw_text: str) -> Dict[str, Any]:
    """One paste → one reviewed draft. Rate-limited per herald, strict-JSON
    validated, model named in the response. Raises PolishError for every
    honest failure mode; never fabricates a draft."""
    await polish_rate_check(herald_id)
    cfg = polish_config()
    raw = (raw_text or "").strip()[:_POLISH_MAX_RAW_CHARS]
    if len(raw) < 4:
        raise PolishError("polish_nothing_to_do",
                          "paste the listing text first", http_status=422)

    base = {"model": cfg["model"], "stream": False,
            "messages": [{"role": "system", "content": _POLISH_SYSTEM},
                         {"role": "user", "content": raw}]}
    try:
        async with httpx.AsyncClient(timeout=_POLISH_TIMEOUT) as client:
            # Same think-flag dance as the agent router: ask for a direct
            # answer; a model that rejects `think` gets one retry without it.
            r = None
            for payload in ({**base, "think": False}, base):
                r = await client.post(f"{cfg['ollama_base']}/api/chat",
                                      json=payload)
                if r.status_code == 400 and "think" in r.text.lower() \
                        and payload is not base:
                    continue
                break
    except (httpx.ConnectError, httpx.TimeoutException) as exc:
        raise PolishError(
            "polish_model_offline",
            f"the drafting model is unreachable at {cfg['ollama_base']} — "
            "the listing form still works; write it directly or retry "
            "when the model host is up",
            context={"model": cfg["model"], "detail": str(exc)[:200]}
        ) from exc

    assert r is not None
    if r.status_code != 200:
        raise PolishError(
            "polish_model_error",
            f"the drafting model answered HTTP {r.status_code} — no draft "
            "was produced",
            http_status=502,
            context={"model": cfg["model"], "body": r.text[:200]})

    try:
        payload = r.json()
    except ValueError as exc:
        raise PolishError("polish_model_error",
                          "the drafting model returned a non-JSON envelope",
                          http_status=502,
                          context={"model": cfg["model"]}) from exc
    content = str((payload.get("message") or {}).get("content") or "")
    data = _extract_json(content)
    if data is None:
        raise PolishError(
            "polish_bad_draft",
            "the model answered but not as a draft — nothing was filled in",
            http_status=502,
            context={"model": cfg["model"], "head": content[:120]})

    draft = validate_polish_payload(data)
    draft["model"] = cfg["model"]
    draft["polished_at"] = time.time()
    draft["ok"] = True
    return draft


__all__ = [
    "IntegrationConfigError", "WhatsAppDeliveryError",
    "WhatsAppCloudSender", "R2Presigner", "DevUploadSigner",
    "PresignedUpload", "build_otp_sender", "build_upload_signer",
    "dev_upload_store", "integration_status",
    "whatsapp_credentials", "r2_credentials",
    "PolishError", "POLISH_CATEGORIES", "polish_config",
    "polish_rate_check", "validate_polish_payload", "polish_listing_draft",
]
