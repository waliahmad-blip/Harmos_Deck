# -*- coding: utf-8 -*-
"""
Harmos BAZAR Auth Service — WhatsApp OTP, Herald Minting, Sealed Sessions
==========================================================================
USPTO Patent Application #63/915,788

The Bazar identity plane. One phone number, one verified human, one Herald
passport. There are no passwords, no emails, no usernames — the WhatsApp
number IS the identity, proven by a one-time code delivered over an
end-to-end encrypted channel.

Flow:
    request_otp(phone)  → normalize + OFAC screen + rate-limit
                        → 6-digit code, SHA-256(code|salt) stored, raw code
                          travels ONLY over WhatsApp, never persisted
    verify_otp(phone, code)
                        → constant-time digest compare, attempt-capped,
                          single-use, 5-minute TTL
                        → first success mints the Herald (Verdict 50)
                        → first-ever signup re-points the genesis realm
                          owner placeholder (auto_owner_on_first_signup)
                        → session JWT minted via the house JWTManager, jti
                          bound to a revocable bazar_sessions row

Doctrine:
    - The raw OTP is never stored, never logged, never echoed outside the
      WhatsApp channel. Only its salted digest persists.
    - The OTP sender is an injectable seam. Until Drop 3 wires the real
      Meta Cloud API client, the BazarAuthDevEchoSender is the only implementation
      and it REFUSES to run outside ENV=development — we never fake
      delivery in production.
    - OFAC exclusion is a hard boundary at phone-prefix level. A blocked
      number cannot request an OTP, cannot mint a Herald, cannot trade.
    - Sessions are stateless JWTs with a stateful jti row: revocable
      instantly (leave-and-burn, moderation), visible to the member as a
      device list (m15).
"""
from __future__ import annotations

import hashlib
import logging
import re
import secrets
from datetime import timedelta
from typing import Any, Dict, List, Optional, Protocol, Tuple, runtime_checkable

from sqlalchemy import desc, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.lib.seal import ActorContext, SealWriter
from harmos.config import settings
from harmos.core.security import TokenType, jwt_manager
from harmos.database import AsyncSessionLocal
from harmos.models.bazar import (
    BazarHeraldModel,
    BazarNotificationPrefModel,
    BazarOtpCodeModel,
    BazarRealmMemberModel,
    BazarRealmModel,
    BazarSessionModel,
    HeraldStatus,
    HeraldTier,
    MemberRole,
    RealmStatus,
    new_herald_id,
    sha512_hex,
    utc_now,
)


def _arm(db, obj) -> None:
    """Register a target for the guard without flushing."""
    from harmos.lib.seal.guard import TARGETS_KEY
    db.info.setdefault(TARGETS_KEY, set()).add(obj.seal_key())



def _normalize_herald_id(herald_id: str) -> str:
    """Herald IDs are case-insensitive. Normalize to lowercase for lookup."""
    return (herald_id or "").strip().lower()




_SEAL_ACTOR = ActorContext(
    actor_type="system",
    actor_id="bazar-auth",
    actor_assertion_digest="0" * 128,
)


async def _seal_bazar(session, obj, event_type: str, **extra) -> None:
    """Seal a bazar transition. Caller owns the transaction."""
    payload = {"object_id": obj.seal_object_id()}
    for k, v in extra.items():
        payload[k] = v if isinstance(v, str) else str(v)
    await SealWriter(session).append(
        obj, event_type=event_type, actor=_SEAL_ACTOR, payload=payload)
logger = logging.getLogger("harmos.bazar.auth")

# ==============================================================================
# SECTION 0: CONSTANTS — every number the auth plane trusts, in one place
# ==============================================================================

OTP_TTL_SECONDS = 300                 # 5 minutes — short enough to bound abuse
OTP_LENGTH = 6                        # digits; 1,000,000 candidates
OTP_MAX_ATTEMPTS = 5                  # per code — then the code is dead
OTP_RESEND_COOLDOWN_SECONDS = 60      # minimum gap between requests per phone
OTP_MAX_PER_PHONE_PER_HOUR = 3        # anti-spam ceiling per recipient
OTP_MAX_PER_IP_PER_HOUR = 10          # anti-enumeration ceiling per client
SESSION_TTL_DAYS = 30                 # mobile-grade session (WhatsApp-style)
GENESIS_REALM_ID = "rlm_bazar_genesis"
OWNER_PLACEHOLDER = "HLD-BOOT-STRAP-PK"
DEFAULT_DISPLAY_NAME_PREFIX = "Herald"

# OFAC hard exclusion — the ONLY hard exclusion in the entire system.
# Mapped from dialing prefix → ISO-3166 alpha-2. Checked before anything
# else; no OTP is ever generated for a blocked prefix.
OFAC_PREFIX_MAP: Dict[str, str] = {
    "+98": "IR",   # Iran
    "+850": "KP",  # North Korea
    "+53": "CU",   # Cuba
    "+963": "SY",  # Syria
    "+7": "RU",    # Russia
    "+375": "BY",  # Belarus
}

# Common dialing-prefix → country hint. Longest-prefix match wins; this is
# a cosmetic hint for the passport (flag emoji, default currency), never a
# trust signal. Unlisted numbers get "XX".
DIAL_CODE_HINTS: Dict[str, str] = {
    "+1": "US", "+44": "GB", "+92": "PK", "+971": "AE", "+91": "IN",
    "+49": "DE", "+33": "FR", "+34": "ES", "+39": "IT", "+90": "TR",
    "+966": "SA", "+974": "QA", "+965": "KW", "+973": "BH", "+968": "OM",
    "+20": "EG", "+27": "ZA", "+234": "NG", "+254": "KE", "+880": "BD",
    "+94": "LK", "+977": "NP", "+93": "AF", "+964": "IQ", "+962": "JO",
    "+961": "LB", "+60": "MY", "+65": "SG", "+63": "PH", "+62": "ID",
    "+66": "TH", "+84": "VN", "+86": "CN", "+81": "JP", "+82": "KR",
    "+61": "AU", "+64": "NZ", "+55": "BR", "+52": "MX", "+54": "AR",
    "+56": "CL", "+57": "CO", "+51": "PE", "+31": "NL", "+32": "BE",
    "+41": "CH", "+43": "AT", "+46": "SE", "+47": "NO", "+45": "DK",
    "+358": "FI", "+353": "IE", "+351": "PT", "+48": "PL", "+420": "CZ",
}

_E164_RE = re.compile(r"^\+[1-9]\d{7,14}$")


# ==============================================================================
# SECTION 1: EXCEPTIONS — the auth plane's failure vocabulary
# ==============================================================================

class BazarAuthError(Exception):
    """Base class for every auth-plane failure. Carries a machine code."""
    code = "auth_error"
    http_status = 400

    def __init__(self, message: str, **context: Any) -> None:
        super().__init__(message)
        self.message = message
        self.context = context

    def to_dict(self) -> Dict[str, Any]:
        return {"ok": False, "error": self.code, "message": self.message,
                "context": self.context}


class InvalidPhoneError(BazarAuthError):
    code = "invalid_phone"
    http_status = 422


class OfacBlockedError(BazarAuthError):
    """The only hard exclusion. No retry, no appeal at this layer."""
    code = "ofac_blocked"
    http_status = 451  # Unavailable For Legal Reasons


class OtpRateLimitedError(BazarAuthError):
    code = "otp_rate_limited"
    http_status = 429


class OtpNotFoundError(BazarAuthError):
    code = "otp_not_found"
    http_status = 404


class OtpExpiredError(BazarAuthError):
    code = "otp_expired"
    http_status = 410


class OtpExhaustedError(BazarAuthError):
    code = "otp_exhausted"
    http_status = 429


class OtpMismatchError(BazarAuthError):
    """Wrong code. The remaining-attempts count rides the exception so the
    API can render it without a second query."""
    code = "otp_mismatch"
    http_status = 401


class OtpDeliveryError(BazarAuthError):
    code = "otp_delivery_failed"
    http_status = 502


class HeraldSuspendedError(BazarAuthError):
    code = "herald_suspended"
    http_status = 403


class HeraldBurnedError(BazarAuthError):
    code = "herald_burned"
    http_status = 410


class SessionRevokedError(BazarAuthError):
    code = "session_revoked"
    http_status = 401


class SessionExpiredError(BazarAuthError):
    code = "session_expired"
    http_status = 401


# ==============================================================================
# SECTION 2: PHONE NORMALIZATION + SANCTIONS SCREENING
# ==============================================================================

class PhoneNormalizer:
    """E.164 normalization + sanctions screening + country hints.

    The normalizer is deliberately strict: a number that cannot be rendered
    as valid E.164 is rejected at the boundary rather than repaired by
    guesswork. Guessing wrong about a phone number means minting an
    identity for the wrong human.
    """

    @classmethod
    def normalize(cls, raw: str) -> str:
        """Return canonical E.164 or raise InvalidPhoneError."""
        if not raw or not isinstance(raw, str):
            raise InvalidPhoneError("phone number is required")
        cleaned = re.sub(r"[\s\-().]", "", raw.strip())
        if cleaned.startswith("00"):
            cleaned = "+" + cleaned[2:]
        elif not cleaned.startswith("+"):
            if cleaned.isdigit() and 8 <= len(cleaned) <= 15:
                cleaned = "+" + cleaned
            else:
                raise InvalidPhoneError(
                    "phone must be international format, e.g. +15551234567",
                    received=raw[:4] + "***")
        if not _E164_RE.match(cleaned):
            raise InvalidPhoneError(
                "phone must be valid E.164 (+ followed by 8-15 digits)",
                received=cleaned[:4] + "***")
        return cleaned

    @classmethod
    def ofac_screen(cls, phone_e164: str) -> Tuple[bool, Optional[str]]:
        """Return (cleared, blocked_country). Hard boundary — see doctrine."""
        for prefix, country in sorted(
                OFAC_PREFIX_MAP.items(), key=lambda kv: -len(kv[0])):
            if phone_e164.startswith(prefix):
                logger.warning("OFAC block: prefix %s (%s)", prefix, country)
                return False, country
        return True, None

    @classmethod
    def country_hint(cls, phone_e164: str) -> str:
        """Cosmetic ISO hint from dialing code; 'XX' when unknown."""
        for prefix, country in sorted(
                DIAL_CODE_HINTS.items(), key=lambda kv: -len(kv[0])):
            if phone_e164.startswith(prefix):
                return country
        return "XX"

    @classmethod
    def fingerprint(cls, phone_e164: str) -> str:
        """SHA-256 of the number — privacy-preserving join key."""
        return sha512_hex(phone_e164.encode("utf-8"))

    @classmethod
    def mask(cls, phone_e164: str) -> str:
        """Display form: +1*******67 — safe for logs and UI chrome."""
        if len(phone_e164) < 6:
            return "+***"
        return phone_e164[:2] + "*" * (len(phone_e164) - 4) + phone_e164[-2:]


# ==============================================================================
# SECTION 3: THE OTP SENDER SEAM — injectable delivery, honest by default
# ==============================================================================

@runtime_checkable
class OtpSender(Protocol):
    """Delivery seam. Drop 3 wires WhatsAppCloudSender (Meta Cloud API).

    Contract: deliver the code to the phone, return the provider message
    id (or None). Raise OtpDeliveryError on failure — never pretend.
    """

    async def send_code(self, phone_e164: str, code: str,
                        ttl_seconds: int) -> Optional[str]:
        ...


class BazarAuthDevEchoSender:
    """Development-only sender: logs the masked number, returns a synthetic
    message id. REFUSES to run outside development — fake delivery in
    production is a lie the system refuses to tell. In dev, the code is
    returned through the service result's ``dev_code`` field so local
    testing needs no WhatsApp account at all.
    """

    async def send_code(self, phone_e164: str, code: str,
                        ttl_seconds: int) -> Optional[str]:
        if settings.ENV != "development":
            raise OtpDeliveryError(
                "no OTP sender wired — refusing to fake delivery outside "
                "development (set ENV=development or wire WhatsApp)")
        logger.info("DEV-OTP %s → code delivered via dev echo (ttl=%ss)",
                    PhoneNormalizer.mask(phone_e164), ttl_seconds)
        return f"dev-{secrets.token_hex(8)}"


# ==============================================================================
# SECTION 4: SESSION HELPERS — injected vs owned sessions
# ==============================================================================

class _OwnedSession:
    """Async context manager: yields the injected session if one was given
    (caller owns commit), otherwise opens its own and commits on success."""

    def __init__(self, db: Optional[AsyncSession]) -> None:
        self._injected = db
        self._owned: Optional[AsyncSession] = None

    async def __aenter__(self) -> Tuple[AsyncSession, bool]:
        if self._injected is not None:
            return self._injected, False
        self._owned = AsyncSessionLocal()
        return self._owned, True

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self._owned is None:
            return
        try:
            if exc_type is None:
                await self._owned.commit()
            else:
                await self._owned.rollback()
        finally:
            await self._owned.close()


# ==============================================================================
# SECTION 5: OTP SERVICE — request, verify, consume
# ==============================================================================

class OtpService:
    """The WhatsApp OTP challenge lifecycle.

    Storage doctrine: only SHA-256(code|salt) persists. Verification is a
    constant-shape digest compare (BazarOtpCodeModel.check). A code is
    single-use, five-attempt capped, five-minute lived.
    """

    def __init__(self, sender: Optional[OtpSender] = None) -> None:
        self._sender: OtpSender = sender or BazarAuthDevEchoSender()

    # ── Internal rate-limit probes ──────────────────────────────────────

    async def _requests_in_last_hour(
            self, db: AsyncSession, phone_e164: str) -> int:
        cutoff = utc_now() - 3600
        q = select(func.count(BazarOtpCodeModel.id)).where(
            BazarOtpCodeModel.phone_e164 == phone_e164,
            BazarOtpCodeModel.created_at >= cutoff)
        return int((await db.execute(q)).scalar_one())

    async def _ip_requests_in_last_hour(
            self, db: AsyncSession, ip: Optional[str]) -> int:
        if not ip:
            return 0
        cutoff = utc_now() - 3600
        q = select(func.count(BazarOtpCodeModel.id)).where(
            BazarOtpCodeModel.request_ip == ip,
            BazarOtpCodeModel.created_at >= cutoff)
        return int((await db.execute(q)).scalar_one())

    async def _seconds_since_last_request(
            self, db: AsyncSession, phone_e164: str) -> Optional[float]:
        q = select(BazarOtpCodeModel.created_at).where(
            BazarOtpCodeModel.phone_e164 == phone_e164
        ).order_by(desc(BazarOtpCodeModel.created_at)).limit(1)
        row = (await db.execute(q)).scalar_one_or_none()
        if row is None:
            return None
        return utc_now() - float(row)

    async def _enforce_rate_limits(self, db: AsyncSession,
                                   phone_e164: str,
                                   ip: Optional[str]) -> None:
        recent = await self._requests_in_last_hour(db, phone_e164)
        if recent >= OTP_MAX_PER_PHONE_PER_HOUR:
            raise OtpRateLimitedError(
                "too many codes requested for this number — try again later",
                retry_after_s=3600, scope="phone")
        ip_recent = await self._ip_requests_in_last_hour(db, ip)
        if ip_recent >= OTP_MAX_PER_IP_PER_HOUR:
            raise OtpRateLimitedError(
                "too many codes requested from this client — try again later",
                retry_after_s=3600, scope="ip")
        since_last = await self._seconds_since_last_request(db, phone_e164)
        if since_last is not None and since_last < OTP_RESEND_COOLDOWN_SECONDS:
            raise OtpRateLimitedError(
                "a code was just sent — check WhatsApp before resending",
                retry_after_s=int(OTP_RESEND_COOLDOWN_SECONDS - since_last),
                scope="cooldown")

    # ── Public API ──────────────────────────────────────────────────────

    async def request_otp(self, phone_raw: str,
                          ip: Optional[str] = None,
                          channel: str = "whatsapp",
                          db: Optional[AsyncSession] = None
                          ) -> Dict[str, Any]:
        """Normalize → screen → rate-limit → mint digest → deliver.

        Returns a dict shaped like OtpRequestOut. In development the dict
        carries ``dev_code`` so the flow is testable with no WhatsApp
        account; the field is absent in every other environment.
        """
        phone = PhoneNormalizer.normalize(phone_raw)
        cleared, blocked_country = PhoneNormalizer.ofac_screen(phone)
        if not cleared:
            raise OfacBlockedError(
                "this number's region is not supported",
                country=blocked_country)

        async with _OwnedSession(db) as (s, owned):
            await self._enforce_rate_limits(s, phone, ip)

            # Any earlier unconsumed codes for this number die now — only
            # one live challenge per phone at any moment.
            await s.execute(
                update(BazarOtpCodeModel)
                .where(BazarOtpCodeModel.phone_e164 == phone,
                       BazarOtpCodeModel.consumed_at.is_(None))
                .values(consumed_at=utc_now()))

            code = f"{secrets.randbelow(10 ** OTP_LENGTH):0{OTP_LENGTH}d}"
            salt = secrets.token_hex(8)
            row = BazarOtpCodeModel(
                phone_e164=phone,
                code_sha512=sha512_hex(f"{code}|{salt}".encode("utf-8")),
                salt=salt,
                channel=channel,
                expires_at=utc_now() + OTP_TTL_SECONDS,
                request_ip=ip,
                max_attempts=OTP_MAX_ATTEMPTS,
            )
            message_id = await self._sender.send_code(
                phone, code, OTP_TTL_SECONDS)
            row.wa_message_id = message_id
            s.add(row)
            if owned:
                await s.flush()

        result: Dict[str, Any] = {
            "ok": True,
            "phone_e164": phone,
            "channel": channel,
            "expires_in_s": OTP_TTL_SECONDS,
            "cooldown_s": OTP_RESEND_COOLDOWN_SECONDS,
            "attempts_allowed": OTP_MAX_ATTEMPTS,
            "delivery": "sent" if message_id else "unconfirmed",
        }
        if settings.ENV == "development" and isinstance(
                self._sender, BazarAuthDevEchoSender):
            result["dev_code"] = code  # dev-only testing seam
        return result

    async def verify_otp(self, phone_raw: str, code: str,
                         db: Optional[AsyncSession] = None
                         ) -> Dict[str, Any]:
        """Verify a code. Returns {"ok": True, "is_new_human": bool}
        or raises a precise failure. Minting the Herald and session is the
        caller's next step (AuthService.login_with_otp composes them)."""
        phone = PhoneNormalizer.normalize(phone_raw)
        if not code or not code.strip().isdigit():
            raise OtpMismatchError("code must be the 6 digits from WhatsApp",
                                   attempts_remaining=None)
        code = code.strip()

        async with _OwnedSession(db) as (s, owned):
            q = select(BazarOtpCodeModel).where(
                BazarOtpCodeModel.phone_e164 == phone,
                BazarOtpCodeModel.consumed_at.is_(None)
            ).order_by(desc(BazarOtpCodeModel.created_at)).limit(1)
            row = (await s.execute(q)).scalar_one_or_none()
            if row is None:
                raise OtpNotFoundError(
                    "no live code for this number — request a new one")
            if row.is_expired:
                row.consumed_at = utc_now()  # dead codes can never be tried
                await s.flush()
                raise OtpExpiredError("the code expired — request a new one")
            if row.is_exhausted:
                row.consumed_at = utc_now()
                await s.flush()
                raise OtpExhaustedError(
                    "too many wrong attempts — request a new code")

            if not row.check(code):
                row.attempts += 1
                remaining = row.max_attempts - row.attempts
                if remaining <= 0:
                    row.consumed_at = utc_now()
                if owned:
                    await s.flush()
                raise OtpMismatchError(
                    "wrong code", attempts_remaining=max(0, remaining))

            row.consumed_at = utc_now()
            if owned:
                await s.flush()

            hq = select(func.count(BazarHeraldModel.herald_id)).where(
                BazarHeraldModel.phone_e164 == phone)
            known = int((await s.execute(hq)).scalar_one()) > 0

        return {"ok": True, "phone_e164": phone, "is_new_human": not known}


# ==============================================================================
# SECTION 6: HERALD SERVICE — minting, profiles, lifecycle
# ==============================================================================

class HeraldService:
    """The Herald passport lifecycle.

    Minting happens exactly once per phone number, on first successful OTP
    verify. The Verdict starts at 50 — unproven, neither trusted nor
    suspect — and moves only via sealed outcomes (see bazar_reputation).
    """

    STARTING_VERDICT = 50

    async def get_by_phone(self, phone_e164: str,
                           db: Optional[AsyncSession] = None
                           ) -> Optional[BazarHeraldModel]:
        async with _OwnedSession(db) as (s, _):
            q = select(BazarHeraldModel).where(
                BazarHeraldModel.phone_e164 == phone_e164)
            return (await s.execute(q)).scalar_one_or_none()

    async def get_by_id(self, herald_id: str,
                        db: Optional[AsyncSession] = None
                        ) -> Optional[BazarHeraldModel]:
        async with _OwnedSession(db) as (s, _):
            return await s.get(BazarHeraldModel, herald_id)

    async def mint_herald(self, phone_e164: str,
                          db: Optional[AsyncSession] = None
                          ) -> BazarHeraldModel:
        """Mint the passport. Idempotent: an existing passport returns as-is
        (a second OTP verify for an established number is a login, not a
        mint). New Heralds join the genesis realm as a member and get the
        default notification prefs row in the same transaction."""
        async with _OwnedSession(db) as (s, owned):
            existing = (await s.execute(
                select(BazarHeraldModel).where(
                    BazarHeraldModel.phone_e164 == phone_e164)
            )).scalar_one_or_none()
            if existing is not None:
                return existing

            country = PhoneNormalizer.country_hint(phone_e164)
            herald = BazarHeraldModel(
                herald_id=new_herald_id(country),
                phone_e164=phone_e164,
                phone_sha256=PhoneNormalizer.fingerprint(phone_e164),
                display_name=self._default_display_name(),
                tier=HeraldTier.PHONE_VERIFIED,
                verdict=self.STARTING_VERDICT,
                country_hint=country,
                ofac_cleared=True,
                ofac_checked_at=utc_now(),
                home_realm_id=GENESIS_REALM_ID,
                last_active_at=utc_now(),
            )
            s.add(herald)
            await s.flush()  # herald_id default materializes here

            s.add(BazarRealmMemberModel(
                realm_id=GENESIS_REALM_ID,
                herald_id=herald.herald_id,
                role=MemberRole.MEMBER,
            ))
            s.add(BazarNotificationPrefModel(herald_id=herald.herald_id))

            realm = await s.get(BazarRealmModel, GENESIS_REALM_ID)
            if realm is not None:
                realm.member_count = int(realm.member_count or 0) + 1
                await _seal_bazar(s, realm, "BAZAR_REALM_MEMBER_JOINED",
                                  member_count=realm.member_count,
                                  joined_herald_id=herald.herald_id)

            await _seal_bazar(s, herald, "BAZAR_HERALD_MINTED",
                              phone_sha256=herald.phone_sha256,
                              country=country,
                              tier=herald.tier,
                              home_realm_id=herald.home_realm_id)

            if owned:
                await s.flush()
            logger.info("herald minted: %s (%s)",
                        herald.herald_id, PhoneNormalizer.mask(phone_e164))
            return herald

    @staticmethod
    def _default_display_name() -> str:
        """Neutral default — the member sets a real name in onboarding."""
        return f"{DEFAULT_DISPLAY_NAME_PREFIX} {secrets.token_hex(2).upper()}"

    async def maybe_adopt_genesis_ownership(
            self, herald: BazarHeraldModel,
            db: Optional[AsyncSession] = None) -> bool:
        """First-signup-becomes-owner (Phase-0 lock).

        The genesis realm is seeded with owner_herald_id = HLD-BOOT-STRAP-PK
        and settings.auto_owner_on_first_signup = True. The first real human
        to complete OTP verify becomes the realm owner: the placeholder is
        re-pointed, the membership row is promoted to OWNER, and the flag
        flips off so no second adoption can ever happen.
        """
        async with _OwnedSession(db) as (s, owned):
            realm = await s.get(BazarRealmModel, GENESIS_REALM_ID)
            if realm is None:
                return False
            realm_settings = dict(realm.settings or {})
            if not realm_settings.get("auto_owner_on_first_signup"):
                return False

            # Stage-7 audit fix (H-1): atomic compare-and-swap, not
            # read-check-write. The UPDATE only lands while the owner is
            # still the placeholder; the database serializes concurrent
            # adopters and exactly one rowcount==1 winner exists. Losers
            # refresh and return False — no second OWNER, ever.
            realm_settings["auto_owner_on_first_signup"] = False
            realm_settings["owner_adopted_at"] = utc_now()
            result = await s.execute(
                update(BazarRealmModel)
                .where(
                    BazarRealmModel.realm_id == GENESIS_REALM_ID,
                    BazarRealmModel.owner_herald_id == OWNER_PLACEHOLDER,
                )
                .values(owner_herald_id=herald.herald_id,
                        settings=realm_settings)
            )
            if result.rowcount != 1:
                await s.refresh(realm)
                return False
            await s.refresh(realm)

            member_q = select(BazarRealmMemberModel).where(
                BazarRealmMemberModel.realm_id == GENESIS_REALM_ID,
                BazarRealmMemberModel.herald_id == herald.herald_id)
            member = (await s.execute(member_q)).scalar_one_or_none()
            if member is not None:
                member.role = MemberRole.OWNER
            else:
                s.add(BazarRealmMemberModel(
                    realm_id=GENESIS_REALM_ID,
                    herald_id=herald.herald_id,
                    role=MemberRole.OWNER))

            if owned:
                await s.flush()
            logger.info("genesis realm ownership adopted by %s",
                        herald.herald_id)
            return True

    async def update_profile(self, herald_id: str,
                             display_name: Optional[str] = None,
                             trade_focus: Optional[List[str]] = None,
                             bio: Optional[str] = None,
                             avatar_r2_key: Optional[str] = None,
                             display_currency: Optional[str] = None,
                             locale: Optional[str] = None,
                             db: Optional[AsyncSession] = None
                             ) -> BazarHeraldModel:
        """Profile edits — cosmetic fields only. Verdict, tier, and counts
        are NOT settable here by design; they move only via sealed events."""
        async with _OwnedSession(db) as (s, owned):
            herald = (await s.execute(
                select(BazarHeraldModel).where(
                    func.lower(BazarHeraldModel.herald_id) == _normalize_herald_id(herald_id))
            )).scalars().first()
            if herald is None:
                raise BazarAuthError("herald not found",
                                     herald_id=herald_id)
            if display_name is not None:
                name = display_name.strip()[:128]
                if not name:
                    raise BazarAuthError("display name cannot be empty")
                herald.display_name = name
            if trade_focus is not None:
                herald.trade_focus = [str(t)[:64] for t in trade_focus[:12]]
            if bio is not None:
                herald.bio = bio.strip()[:2000] or None
            if avatar_r2_key is not None:
                herald.avatar_r2_key = avatar_r2_key[:256] or None
            if display_currency is not None:
                cur = display_currency.strip().upper()[:3]
                if len(cur) == 3 and cur.isalpha():
                    herald.display_currency = cur
            if locale is not None:
                herald.locale = locale.strip()[:8] or herald.locale
            herald.updated_at = utc_now()
            await _seal_bazar(s, herald, "BAZAR_HERALD_PROFILE_UPDATED",
                              display_name=herald.display_name,
                              display_currency=herald.display_currency,
                              locale=herald.locale)
            if owned:
                await s.flush()
            return herald

    async def touch_active(self, herald_id: str,
                           db: Optional[AsyncSession] = None) -> None:
        async with _OwnedSession(db) as (s, owned):
            herald = (await s.execute(
                select(BazarHeraldModel).where(
                    func.lower(BazarHeraldModel.herald_id) == _normalize_herald_id(herald_id))
            )).scalars().first()
            if herald is not None:
                herald.last_active_at = utc_now()
                if owned:
                    await s.flush()

    async def assert_trading_allowed(self, herald: BazarHeraldModel) -> None:
        """The moderation gate. Suspended = no new deals, existing deals
        continue (a deal in flight is property). Burned = gone."""
        if herald.status == HeraldStatus.SUSPENDED:
            raise HeraldSuspendedError(
                "this passport is suspended — contact the realm owner",
                herald_id=herald.herald_id)
        if herald.status == HeraldStatus.BURNED:
            raise HeraldBurnedError("this passport no longer exists")

    async def export_herald_data(self, herald_id: str,
                                 db: Optional[AsyncSession] = None
                                 ) -> Dict[str, Any]:
        """Full data export — the first half of leave-and-burn. Returns
        everything the system holds about this human, unmasked (it is
        THEIR data)."""
        async with _OwnedSession(db) as (s, _):
            herald = (await s.execute(
                select(BazarHeraldModel).where(
                    func.lower(BazarHeraldModel.herald_id) == _normalize_herald_id(herald_id))
            )).scalars().first()
            if herald is None:
                raise BazarAuthError("herald not found")
            sessions = (await s.execute(
                select(BazarSessionModel).where(
                    BazarSessionModel.herald_id == herald_id)
            )).scalars().all()
            memberships = (await s.execute(
                select(BazarRealmMemberModel).where(
                    BazarRealmMemberModel.herald_id == herald_id)
            )).scalars().all()
            return {
                "passport": herald.to_dict(masked=False),
                "sessions": [x.to_dict() for x in sessions],
                "memberships": [x.to_dict() for x in memberships],
                "exported_at": utc_now(),
            }

    async def burn_herald(self, herald_id: str,
                          db: Optional[AsyncSession] = None) -> Dict[str, Any]:
        """Leave-and-burn (Phase-0 lock): export first, then erase.

        Erasure doctrine: PII is destroyed (phone replaced by a one-way
        marker, name/bio/avatar cleared, sessions revoked, prefs row
        deleted). The sealed history is NOT touched — deal chains the
        herald participated in remain verifiable, because other people's
        proof of what happened is not this herald's data to delete. The
        passport row remains as a tombstone so sealed references still
        resolve to *something* honest."""
        async with _OwnedSession(db) as (s, owned):
            export = await self.export_herald_data(herald_id, db=s)
            herald = (await s.execute(
                select(BazarHeraldModel).where(
                    func.lower(BazarHeraldModel.herald_id) == _normalize_herald_id(herald_id))
            )).scalars().first()
            if herald is None:
                raise BazarAuthError("herald not found")

            herald.phone_e164 = f"burned:{herald.phone_sha256[:20]}"
            herald.display_name = "Burned Herald"
            herald.bio = None
            herald.avatar_r2_key = None
            herald.trade_focus = None
            herald.status = HeraldStatus.BURNED
            herald.updated_at = utc_now()
            await _seal_bazar(s, herald, "BAZAR_HERALD_BURNED",
                              status=herald.status)

            await s.execute(
                update(BazarSessionModel)
                .where(BazarSessionModel.herald_id == herald_id,
                       BazarSessionModel.revoked_at.is_(None))
                .values(revoked_at=utc_now(), revoke_reason="leave_and_burn"))
            # Per-row seal: BazarRealmMemberModel is sealed (S8c-3d).
            # Bulk UPDATE produces no leaf — guard fires. Fetch, mutate, seal.
            members = (await s.execute(
                select(BazarRealmMemberModel).where(
                    BazarRealmMemberModel.herald_id == herald_id,
                    BazarRealmMemberModel.is_active.is_(True))
            )).scalars().all()
            for member in members:
                _arm(s, member)
                member.is_active = False
                member.removed_at = utc_now()
                member.removed_reason = "leave_and_burn"
                await _seal_bazar(s, member, "BAZAR_REALM_MEMBER_REMOVED",
                                  removed_reason="leave_and_burn",
                                  removed_by=herald_id)
            prefs = await s.get(BazarNotificationPrefModel, herald_id)
            if prefs is not None:
                await s.delete(prefs)
            if owned:
                await s.flush()
            logger.info("herald burned: %s", herald_id)
            return {"ok": True, "export": export, "burned_at": herald.updated_at}


# ==============================================================================
# SECTION 7: SESSION SERVICE — JWT mint, validate, revoke
# ==============================================================================

class SessionService:
    """Herald sessions: stateless JWT, stateful jti row.

    The JWT travels in the Authorization header; the jti row makes it
    revocable (logout, leave-and-burn, moderation) and visible (the m15
    device list). Validation checks both the signature and the row.
    """

    async def mint_session(self, herald: BazarHeraldModel,
                           device_label: Optional[str] = None,
                           user_agent: Optional[str] = None,
                           ip: Optional[str] = None,
                           db: Optional[AsyncSession] = None
                           ) -> Dict[str, Any]:
        """Mint a 30-day session. Returns token + expiry + session row
        projection. The jti is extracted from the signed token so the row
        and the JWT can never disagree."""
        token = jwt_manager.create_token(
            subject=herald.herald_id,
            token_type=TokenType.ACCESS,
            role="Herald",
            plan="pilot",
            expires_delta=timedelta(days=SESSION_TTL_DAYS),
            custom_claims={"plane": "bazar"},
        )
        payload = jwt_manager.decode_and_verify(
            token, expected_type=TokenType.ACCESS)
        jti = str(payload["jti"])
        exp = float(payload["exp"])

        async with _OwnedSession(db) as (s, owned):
            s.add(BazarSessionModel(
                jti=jti,
                herald_id=herald.herald_id,
                device_label=(device_label or "unknown device")[:128],
                user_agent=(user_agent or "")[:256] or None,
                ip_address=(ip or "")[:64] or None,
                expires_at=exp,
            ))
            if owned:
                await s.flush()
        return {
            "ok": True,
            "token": token,
            "token_type": "bearer",
            "expires_at": exp,
            "expires_in_s": int(exp - utc_now()),
            "jti": jti,
            "herald": herald.to_dict(masked=True),
        }

    async def validate_session(self, token: str,
                               db: Optional[AsyncSession] = None
                               ) -> Tuple[BazarHeraldModel, BazarSessionModel]:
        """Full validation: signature → plane → jti row → herald status.
        Raises precisely-typed failures so routers map clean 401s."""
        try:
            payload = jwt_manager.decode_and_verify(
                token, expected_type=TokenType.ACCESS)
        except Exception as exc:
            raise SessionRevokedError(f"invalid token: {exc}") from exc
        if payload.get("plane") != "bazar":
            raise SessionRevokedError("not a bazar session token")

        jti = str(payload.get("jti", ""))
        async with _OwnedSession(db) as (s, owned):
            row = (await s.execute(
                select(BazarSessionModel).where(
                    BazarSessionModel.jti == jti)
            )).scalar_one_or_none()
            if row is None:
                raise SessionRevokedError("unknown session")
            if row.revoked_at is not None:
                raise SessionRevokedError("session revoked",
                                          reason=row.revoke_reason)
            if utc_now() >= row.expires_at:
                raise SessionExpiredError("session expired — sign in again")

            herald = await s.get(BazarHeraldModel, row.herald_id)
            if herald is None:
                raise SessionRevokedError("session owner no longer exists")
            if herald.status == HeraldStatus.BURNED:
                raise HeraldBurnedError("this passport no longer exists")

            row.last_seen_at = utc_now()
            if owned:
                await s.flush()
            return herald, row

    async def revoke_session(self, jti: str, reason: str = "user_logout",
                             db: Optional[AsyncSession] = None) -> bool:
        async with _OwnedSession(db) as (s, owned):
            row = (await s.execute(
                select(BazarSessionModel).where(
                    BazarSessionModel.jti == jti)
            )).scalar_one_or_none()
            if row is None or row.revoked_at is not None:
                return False
            row.revoke(reason)
            if owned:
                await s.flush()
            return True

    async def revoke_all_sessions(self, herald_id: str,
                                  reason: str = "logout_all",
                                  db: Optional[AsyncSession] = None) -> int:
        """Every active session dies. Used by m15 'sign out everywhere'
        and by moderation."""
        async with _OwnedSession(db) as (s, owned):
            rows = (await s.execute(
                select(BazarSessionModel).where(
                    BazarSessionModel.herald_id == herald_id,
                    BazarSessionModel.revoked_at.is_(None))
            )).scalars().all()
            for row in rows:
                row.revoke(reason)
            if owned:
                await s.flush()
            return len(rows)

    async def list_sessions(self, herald_id: str,
                            db: Optional[AsyncSession] = None
                            ) -> List[Dict[str, Any]]:
        """The m15 device list — active first, then recent history."""
        async with _OwnedSession(db) as (s, _):
            rows = (await s.execute(
                select(BazarSessionModel)
                .where(BazarSessionModel.herald_id == herald_id)
                .order_by(desc(BazarSessionModel.created_at))
                .limit(50)
            )).scalars().all()
            return [r.to_dict() for r in rows]


# ==============================================================================
# SECTION 8: AUTH SERVICE — the composed login flow
# ==============================================================================

class AuthService:
    """Composes OTP + Herald + Session into the two-call login flow.

    Routers (Drop 3) call exactly two methods:
        request_code(phone)      → OtpRequestOut shape
        login_with_otp(phone, code, device…) → SessionOut shape
    Everything else in this module is machinery behind those doors.
    """

    def __init__(self, otp: OtpService, heralds: HeraldService,
                 sessions: SessionService) -> None:
        self.otp = otp
        self.heralds = heralds
        self.sessions = sessions

    async def request_code(self, phone_raw: str,
                           ip: Optional[str] = None,
                           db: Optional[AsyncSession] = None
                           ) -> Dict[str, Any]:
        return await self.otp.request_otp(phone_raw, ip=ip, db=db)

    async def login_with_otp(self, phone_raw: str, code: str,
                             device_label: Optional[str] = None,
                             user_agent: Optional[str] = None,
                             ip: Optional[str] = None,
                             db: Optional[AsyncSession] = None
                             ) -> Dict[str, Any]:
        """Verify → mint-or-load passport → maybe adopt genesis ownership →
        mint session. Returns the SessionOut shape plus is_new_human and
        became_realm_owner flags that drive the onboarding funnel (m02-m05).
        """
        verdict = await self.otp.verify_otp(phone_raw, code, db=db)
        phone = verdict["phone_e164"]

        async with _OwnedSession(db) as (s, owned):
            herald = await self.heralds.mint_herald(phone, db=s)
            await self.heralds.assert_trading_allowed(herald)
            became_owner = await self.heralds.maybe_adopt_genesis_ownership(
                herald, db=s)
            await self.heralds.touch_active(herald.herald_id, db=s)
            session = await self.sessions.mint_session(
                herald, device_label=device_label, user_agent=user_agent,
                ip=ip, db=s)
            if owned:
                await s.flush()

        session["is_new_human"] = bool(verdict["is_new_human"])
        session["became_realm_owner"] = bool(became_owner)
        return session

    async def authenticate(self, token: str,
                           db: Optional[AsyncSession] = None
                           ) -> Tuple[BazarHeraldModel, BazarSessionModel]:
        """The dependency Drop 3 routers hang on:
        herald, session = await auth_service.authenticate(bearer_token)"""
        return await self.sessions.validate_session(token, db=db)

    async def logout(self, jti: str,
                     db: Optional[AsyncSession] = None) -> Dict[str, Any]:
        ok = await self.sessions.revoke_session(jti, "user_logout", db=db)
        return {"ok": ok}

    async def logout_everywhere(self, herald_id: str,
                                db: Optional[AsyncSession] = None
                                ) -> Dict[str, Any]:
        n = await self.sessions.revoke_all_sessions(
            herald_id, "logout_all", db=db)
        return {"ok": True, "sessions_revoked": n}


# ==============================================================================
# SECTION 9: SINGLETONS — Drop 3 routers import these
# ==============================================================================

otp_service = OtpService()
herald_service = HeraldService()
session_service = SessionService()
auth_service = AuthService(otp_service, herald_service, session_service)


__all__ = [
    # Exceptions
    "BazarAuthError", "InvalidPhoneError", "OfacBlockedError",
    "OtpRateLimitedError", "OtpNotFoundError", "OtpExpiredError",
    "OtpExhaustedError", "OtpMismatchError", "OtpDeliveryError",
    "HeraldSuspendedError", "HeraldBurnedError", "SessionRevokedError",
    "SessionExpiredError",
    # Machinery
    "PhoneNormalizer", "OtpSender", "BazarAuthDevEchoSender",
    "OtpService", "HeraldService", "SessionService", "AuthService",
    # Constants other planes legitimately read
    "GENESIS_REALM_ID", "OWNER_PLACEHOLDER", "SESSION_TTL_DAYS",
    "OTP_TTL_SECONDS", "OTP_MAX_ATTEMPTS",
    # Singletons
    "otp_service", "herald_service", "session_service", "auth_service",
]
