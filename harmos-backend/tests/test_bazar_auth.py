# -*- coding: utf-8 -*-
"""Bazar auth proof suite — normalization, OTP, minting, sessions.

The auth plane is where a wrong answer is worse than a refusal: an OTP that
verifies when it should not, a session that outlives revocation, a second
Herald minted for one phone. So the cases here are dominated by negatives,
and every positive is paired with the thing that must *not* happen.

Real JWT signing (conftest supplies the PQC key), real digests, real
constant-time compare in the model. No stubbed crypto.
"""
from __future__ import annotations

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from harmos.config import settings
from harmos.core.security import TokenType, jwt_manager
from harmos.database import Base
import harmos.models  # noqa: F401
from harmos.models.bazar import (
    BazarHeraldModel, BazarNotificationPrefModel, BazarOtpCodeModel,
    BazarRealmMemberModel, BazarRealmModel, BazarSessionModel,
    HeraldStatus, HeraldTier, MemberRole, sha512_hex, utc_now)
from harmos.services import bazar_auth
from harmos.services.bazar_auth import (
    GENESIS_REALM_ID, OTP_LENGTH, OTP_MAX_ATTEMPTS,
    OTP_MAX_PER_IP_PER_HOUR, OTP_MAX_PER_PHONE_PER_HOUR,
    OTP_RESEND_COOLDOWN_SECONDS, OTP_TTL_SECONDS, OWNER_PLACEHOLDER,
    SESSION_TTL_DAYS, AuthService, BazarAuthError, DevEchoSender,
    HeraldBurnedError, HeraldService, HeraldSuspendedError,
    InvalidPhoneError, OfacBlockedError, OtpDeliveryError,
    OtpExhaustedError, OtpExpiredError, OtpMismatchError, OtpNotFoundError,
    OtpRateLimitedError, OtpService, PhoneNormalizer, SessionExpiredError,
    SessionRevokedError, SessionService)


PHONE = "+15551234567"
OTHER = "+442071234567"


# ══════════════════════════════════════════════════════════════════════════
# Fixtures and helpers
# ══════════════════════════════════════════════════════════════════════════

@pytest_asyncio.fixture()
async def db(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/auth.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession,
                               expire_on_commit=False)
    async with maker() as session:
        yield session
    await engine.dispose()


@pytest.fixture()
def dev(monkeypatch):
    monkeypatch.setattr(settings, "ENV", "development")


async def _otp_row(db, phone=PHONE, code="123456", *, salt="s" * 16,
                   expires_in=OTP_TTL_SECONDS, attempts=0,
                   max_attempts=OTP_MAX_ATTEMPTS, consumed=None, ip=None,
                   created_at=None):
    row = BazarOtpCodeModel(
        phone_e164=phone,
        code_sha256=sha512_hex(f"{code}|{salt}".encode("utf-8")),
        salt=salt, channel="whatsapp",
        expires_at=utc_now() + expires_in, attempts=attempts,
        max_attempts=max_attempts, consumed_at=consumed, request_ip=ip)
    db.add(row)
    await db.flush()
    if created_at is not None:
        row.created_at = created_at
        await db.flush()
    return row


async def _herald_row(db, herald_id="HLD-A", phone=PHONE,
                      status=HeraldStatus.ACTIVE, name="Tester"):
    h = BazarHeraldModel(
        herald_id=herald_id, phone_e164=phone,
        phone_sha256=sha512_hex(phone.encode("utf-8")),
        display_name=name, status=status, verdict=50,
        country_hint="US")
    db.add(h)
    await db.flush()
    return h


async def _realm(db, *, settings_map=None, owner=OWNER_PLACEHOLDER,
                 member_count=0):
    r = BazarRealmModel(
        realm_id=GENESIS_REALM_ID, slug="genesis", name="Genesis",
        owner_herald_id=owner, settings=settings_map,
        member_count=member_count)
    db.add(r)
    await db.flush()
    return r


def _service(sender=None):
    return OtpService(sender=sender)


# ══════════════════════════════════════════════════════════════════════════
# Normalizer
# ══════════════════════════════════════════════════════════════════════════

class TestNormalize:
    @pytest.mark.parametrize("raw,expected", [
        ("+1 555 123 4567", "+15551234567"),
        ("+1-555-123-4567", "+15551234567"),
        ("(+1) 555.123.4567", "+15551234567"),
        ("0015551234567", "+15551234567"),
        ("15551234567", "+15551234567"),
        ("  +15551234567  ", "+15551234567"),
    ])
    def test_canonicalizes(self, raw, expected):
        assert PhoneNormalizer.normalize(raw) == expected

    @pytest.mark.parametrize("raw", ["", "   ", "abc", "+1", "+0123456789",
                                     "1234567", "+1234567890123456"])
    def test_rejects(self, raw):
        with pytest.raises(InvalidPhoneError):
            PhoneNormalizer.normalize(raw)

    def test_rejects_non_string(self):
        with pytest.raises(InvalidPhoneError):
            PhoneNormalizer.normalize(None)

    def test_received_is_masked(self):
        with pytest.raises(InvalidPhoneError) as exc:
            PhoneNormalizer.normalize("+1234567890123456")
        assert exc.value.context["received"].endswith("***")


class TestOfac:
    @pytest.mark.parametrize("phone,country", [
        ("+989121234567", "IR"), ("+8501234567", "KP"),
        ("+5355512345", "CU"), ("+963112345678", "SY"),
        ("+79161234567", "RU"), ("+375291234567", "BY")])
    def test_every_blocked_prefix(self, phone, country):
        assert PhoneNormalizer.ofac_screen(phone) == (False, country)

    def test_clear_number_passes(self):
        assert PhoneNormalizer.ofac_screen(PHONE) == (True, None)

    def test_neighbour_not_blocked(self):
        # +371 Latvia is not +375 Belarus
        assert PhoneNormalizer.ofac_screen("+37112345678") == (True, None)


class TestCountryHint:
    def test_known_prefix(self):
        assert PhoneNormalizer.country_hint("+971501234567") == "AE"

    def test_longest_prefix_wins(self):
        assert PhoneNormalizer.country_hint("+966501234567") == "SA"

    def test_unknown_is_xx(self):
        assert PhoneNormalizer.country_hint("+9991234567") == "XX"


class TestFingerprint:
    def test_is_sha512_hex(self):
        fp = PhoneNormalizer.fingerprint(PHONE)
        assert len(fp) == 128
        assert fp == sha512_hex(PHONE.encode("utf-8"))

    def test_deterministic_and_distinct(self):
        assert PhoneNormalizer.fingerprint(PHONE) == \
            PhoneNormalizer.fingerprint(PHONE)
        assert PhoneNormalizer.fingerprint(PHONE) != \
            PhoneNormalizer.fingerprint(OTHER)


class TestMask:
    def test_keeps_ends(self):
        masked = PhoneNormalizer.mask(PHONE)
        assert masked.startswith("+1")
        assert masked.endswith("67")
        assert len(masked) == len(PHONE)
        assert "*" in masked

    def test_short_input(self):
        assert PhoneNormalizer.mask("+123") == "+***"


# ══════════════════════════════════════════════════════════════════════════
# OTP request
# ══════════════════════════════════════════════════════════════════════════

class TestRequestOtp:
    @pytest.mark.asyncio
    async def test_happy_path_stores_digest_only(self, db, dev):
        out = await _service().request_otp(PHONE, db=db)
        assert out["ok"] is True
        assert out["delivery"] == "sent"
        assert out["attempts_allowed"] == OTP_MAX_ATTEMPTS
        assert out["cooldown_s"] == OTP_RESEND_COOLDOWN_SECONDS
        code = out["dev_code"]
        assert len(code) == OTP_LENGTH and code.isdigit()

        row = (await db.execute(select(BazarOtpCodeModel))).scalars().one()
        assert row.phone_e164 == PHONE
        assert row.code_sha256 != code
        assert row.salt
        assert row.code_sha256 == sha512_hex(f"{code}|{row.salt}".encode())
        assert row.check(code) is True
        assert row.consumed_at is None

    @pytest.mark.asyncio
    async def test_refuses_outside_development(self, db, monkeypatch):
        monkeypatch.setattr(settings, "ENV", "production")
        with pytest.raises(OtpDeliveryError, match="refusing to fake"):
            await _service().request_otp(PHONE, db=db)

    @pytest.mark.asyncio
    async def test_refusal_leaves_no_row(self, db, monkeypatch):
        monkeypatch.setattr(settings, "ENV", "production")
        with pytest.raises(OtpDeliveryError):
            await _service().request_otp(PHONE, db=db)
        rows = (await db.execute(select(BazarOtpCodeModel))).scalars().all()
        assert rows == []

    @pytest.mark.asyncio
    async def test_no_dev_code_outside_dev_but_sent(self, db, dev,
                                                    monkeypatch):
        class Silent:
            async def send_code(self, phone, code, ttl):
                return None

        out = await _service(Silent()).request_otp(PHONE, db=db)
        assert "dev_code" not in out
        assert out["delivery"] == "unconfirmed"

    @pytest.mark.asyncio
    async def test_ofac_blocks_before_any_row(self, db, dev):
        with pytest.raises(OfacBlockedError) as exc:
            await _service().request_otp("+989121234567", db=db)
        assert exc.value.context["country"] == "IR"
        rows = (await db.execute(select(BazarOtpCodeModel))).scalars().all()
        assert rows == []

    @pytest.mark.asyncio
    async def test_cooldown_blocks_immediate_resend(self, db, dev):
        svc = _service()
        await svc.request_otp(PHONE, db=db)
        with pytest.raises(OtpRateLimitedError) as exc:
            await svc.request_otp(PHONE, db=db)
        assert exc.value.context["scope"] == "cooldown"
        assert 0 < exc.value.context["retry_after_s"] <= \
            OTP_RESEND_COOLDOWN_SECONDS

    @pytest.mark.asyncio
    async def test_cooldown_clears_after_window(self, db, dev):
        await _otp_row(db, created_at=utc_now() - 120)
        out = await _service().request_otp(PHONE, db=db)
        assert out["ok"] is True

    @pytest.mark.asyncio
    async def test_phone_hourly_cap(self, db, dev):
        for _ in range(OTP_MAX_PER_PHONE_PER_HOUR):
            await _otp_row(db, created_at=utc_now() - 200)
        with pytest.raises(OtpRateLimitedError) as exc:
            await _service().request_otp(PHONE, db=db)
        assert exc.value.context["scope"] == "phone"

    @pytest.mark.asyncio
    async def test_ip_hourly_cap(self, db, dev):
        for i in range(OTP_MAX_PER_IP_PER_HOUR):
            await _otp_row(db, phone=f"+1555000000{i}", ip="10.0.0.1",
                           created_at=utc_now() - 200)
        with pytest.raises(OtpRateLimitedError) as exc:
            await _service().request_otp(PHONE, ip="10.0.0.1", db=db)
        assert exc.value.context["scope"] == "ip"

    @pytest.mark.asyncio
    async def test_rows_outside_the_hour_do_not_count(self, db, dev):
        for _ in range(OTP_MAX_PER_PHONE_PER_HOUR):
            await _otp_row(db, created_at=utc_now() - 4000)
        out = await _service().request_otp(PHONE, db=db)
        assert out["ok"] is True

    @pytest.mark.asyncio
    async def test_new_request_consumes_the_old_challenge(self, db, dev):
        old = await _otp_row(db, created_at=utc_now() - 120)
        await _service().request_otp(PHONE, db=db)
        assert old.consumed_at is not None


# ══════════════════════════════════════════════════════════════════════════
# OTP verify
# ══════════════════════════════════════════════════════════════════════════

class TestVerifyOtp:
    @pytest.mark.asyncio
    async def test_happy_path_consumes(self, db):
        row = await _otp_row(db)
        out = await _service().verify_otp(PHONE, "123456", db=db)
        assert out == {"ok": True, "phone_e164": PHONE,
                       "is_new_human": True}
        assert row.consumed_at is not None

    @pytest.mark.asyncio
    async def test_known_phone_is_not_new(self, db):
        await _herald_row(db)
        await _otp_row(db)
        out = await _service().verify_otp(PHONE, "123456", db=db)
        assert out["is_new_human"] is False

    @pytest.mark.asyncio
    async def test_single_use(self, db):
        await _otp_row(db)
        await _service().verify_otp(PHONE, "123456", db=db)
        with pytest.raises(OtpNotFoundError):
            await _service().verify_otp(PHONE, "123456", db=db)

    @pytest.mark.asyncio
    async def test_no_live_code(self, db):
        with pytest.raises(OtpNotFoundError):
            await _service().verify_otp(PHONE, "123456", db=db)

    @pytest.mark.asyncio
    async def test_wrong_code_counts_down(self, db):
        row = await _otp_row(db)
        with pytest.raises(OtpMismatchError) as exc:
            await _service().verify_otp(PHONE, "000000", db=db)
        assert exc.value.context["attempts_remaining"] == 4
        assert row.attempts == 1
        assert row.consumed_at is None

    @pytest.mark.asyncio
    async def test_last_attempt_consumes(self, db):
        row = await _otp_row(db, attempts=OTP_MAX_ATTEMPTS - 1)
        with pytest.raises(OtpMismatchError) as exc:
            await _service().verify_otp(PHONE, "000000", db=db)
        assert exc.value.context["attempts_remaining"] == 0
        assert row.consumed_at is not None

    @pytest.mark.asyncio
    async def test_exhausted_before_trying(self, db):
        row = await _otp_row(db, attempts=OTP_MAX_ATTEMPTS)
        with pytest.raises(OtpExhaustedError):
            await _service().verify_otp(PHONE, "123456", db=db)
        assert row.consumed_at is not None

    @pytest.mark.asyncio
    async def test_expired_consumes(self, db):
        row = await _otp_row(db, expires_in=-1)
        with pytest.raises(OtpExpiredError):
            await _service().verify_otp(PHONE, "123456", db=db)
        assert row.consumed_at is not None

    @pytest.mark.asyncio
    async def test_expiry_beats_a_correct_code(self, db):
        await _otp_row(db, expires_in=-1)
        with pytest.raises(OtpExpiredError):
            await _service().verify_otp(PHONE, "123456", db=db)

    @pytest.mark.parametrize("code", ["", "  ", "abcdef", "12 34"])
    @pytest.mark.asyncio
    async def test_non_digit_rejected(self, db, code):
        await _otp_row(db)
        with pytest.raises(OtpMismatchError) as exc:
            await _service().verify_otp(PHONE, code, db=db)
        assert exc.value.context["attempts_remaining"] is None

    @pytest.mark.asyncio
    async def test_code_is_whitespace_tolerant(self, db):
        await _otp_row(db)
        out = await _service().verify_otp(PHONE, " 123456 ", db=db)
        assert out["ok"] is True

    @pytest.mark.asyncio
    async def test_salt_is_load_bearing(self, db):
        # a row whose salt differs must not accept the same code
        row = await _otp_row(db, salt="x" * 16)
        row.salt = "y" * 16
        await db.flush()
        with pytest.raises(OtpMismatchError):
            await _service().verify_otp(PHONE, "123456", db=db)

    @pytest.mark.asyncio
    async def test_only_newest_live_code_is_considered(self, db):
        await _otp_row(db, code="111111", created_at=utc_now() - 300)
        await _otp_row(db, code="222222", created_at=utc_now() - 10)
        with pytest.raises(OtpMismatchError):
            await _service().verify_otp(PHONE, "111111", db=db)


# ══════════════════════════════════════════════════════════════════════════
# Herald minting
# ══════════════════════════════════════════════════════════════════════════

class TestMintHerald:
    @pytest.mark.asyncio
    async def test_mints_with_doctrine_defaults(self, db):
        realm = await _realm(db)
        herald = await HeraldService().mint_herald(PHONE, db=db)
        assert herald.verdict == HeraldService.STARTING_VERDICT == 50
        assert herald.tier == HeraldTier.PHONE_VERIFIED
        assert herald.status == HeraldStatus.ACTIVE
        assert herald.ofac_cleared is True
        assert herald.ofac_checked_at is not None
        assert herald.home_realm_id == GENESIS_REALM_ID
        assert herald.country_hint == "US"
        assert herald.phone_sha256 == PhoneNormalizer.fingerprint(PHONE)
        assert herald.display_name.startswith("Herald ")
        assert realm.member_count == 1

    @pytest.mark.asyncio
    async def test_joins_genesis_and_gets_prefs(self, db):
        await _realm(db)
        herald = await HeraldService().mint_herald(PHONE, db=db)
        member = (await db.execute(select(BazarRealmMemberModel))).scalars().one()
        assert member.herald_id == herald.herald_id
        assert member.role == MemberRole.MEMBER
        assert member.is_active is True
        prefs = await db.get(BazarNotificationPrefModel, herald.herald_id)
        assert prefs is not None

    @pytest.mark.asyncio
    async def test_idempotent(self, db):
        await _realm(db)
        svc = HeraldService()
        first = await svc.mint_herald(PHONE, db=db)
        second = await svc.mint_herald(PHONE, db=db)
        assert first.herald_id == second.herald_id
        rows = (await db.execute(select(BazarHeraldModel))).scalars().all()
        assert len(rows) == 1

    @pytest.mark.asyncio
    async def test_no_realm_still_mints(self, db):
        herald = await HeraldService().mint_herald(PHONE, db=db)
        assert herald.herald_id

    @pytest.mark.asyncio
    async def test_unknown_country_is_xx(self, db):
        herald = await HeraldService().mint_herald("+9991234567", db=db)
        assert herald.country_hint == "XX"


class TestGetHerald:
    @pytest.mark.asyncio
    async def test_by_phone_found_and_missing(self, db):
        await _herald_row(db)
        svc = HeraldService()
        assert (await svc.get_by_phone(PHONE, db=db)) is not None
        assert (await svc.get_by_phone(OTHER, db=db)) is None

    @pytest.mark.asyncio
    async def test_by_id_found_and_missing(self, db):
        await _herald_row(db)
        svc = HeraldService()
        assert (await svc.get_by_id("HLD-A", db=db)) is not None
        assert (await svc.get_by_id("HLD-NOPE", db=db)) is None


class TestOwnershipAdoption:
    @pytest.mark.asyncio
    async def test_first_signup_becomes_owner(self, db):
        realm = await _realm(db, settings_map={"auto_owner_on_first_signup": True})
        herald = await _herald_row(db)
        assert await HeraldService().maybe_adopt_genesis_ownership(
            herald, db=db) is True
        await db.refresh(realm)
        assert realm.owner_herald_id == "HLD-A"
        assert realm.settings["auto_owner_on_first_signup"] is False
        assert realm.settings["owner_adopted_at"]

    @pytest.mark.asyncio
    async def test_membership_promoted_to_owner(self, db):
        await _realm(db, settings_map={"auto_owner_on_first_signup": True})
        herald = await _herald_row(db)
        member = BazarRealmMemberModel(
            realm_id=GENESIS_REALM_ID, herald_id="HLD-A",
            role=MemberRole.MEMBER)
        db.add(member)
        await db.flush()
        await HeraldService().maybe_adopt_genesis_ownership(herald, db=db)
        assert member.role == MemberRole.OWNER

    @pytest.mark.asyncio
    async def test_membership_created_when_absent(self, db):
        await _realm(db, settings_map={"auto_owner_on_first_signup": True})
        herald = await _herald_row(db)
        await HeraldService().maybe_adopt_genesis_ownership(herald, db=db)
        member = (await db.execute(select(BazarRealmMemberModel))).scalars().one()
        assert member.role == MemberRole.OWNER

    @pytest.mark.asyncio
    async def test_second_adopter_loses(self, db):
        await _realm(db, settings_map={"auto_owner_on_first_signup": True})
        svc = HeraldService()
        first = await _herald_row(db, "HLD-A", PHONE)
        second = await _herald_row(db, "HLD-B", OTHER)
        assert await svc.maybe_adopt_genesis_ownership(first, db=db) is True
        assert await svc.maybe_adopt_genesis_ownership(second, db=db) is False

    @pytest.mark.asyncio
    async def test_flag_off_refuses(self, db):
        await _realm(db, settings_map={"auto_owner_on_first_signup": False})
        herald = await _herald_row(db)
        assert await HeraldService().maybe_adopt_genesis_ownership(
            herald, db=db) is False

    @pytest.mark.asyncio
    async def test_missing_realm_refuses(self, db):
        herald = await _herald_row(db)
        assert await HeraldService().maybe_adopt_genesis_ownership(
            herald, db=db) is False

    @pytest.mark.asyncio
    async def test_real_owner_refuses(self, db):
        await _realm(db, settings_map={"auto_owner_on_first_signup": True},
                     owner="HLD-SOMEONE")
        herald = await _herald_row(db)
        assert await HeraldService().maybe_adopt_genesis_ownership(
            herald, db=db) is False


class TestTradingGate:
    @pytest.mark.asyncio
    async def test_active_passes(self, db):
        herald = await _herald_row(db)
        await HeraldService().assert_trading_allowed(herald)

    @pytest.mark.asyncio
    async def test_suspended_refused(self, db):
        herald = await _herald_row(db, status=HeraldStatus.SUSPENDED)
        with pytest.raises(HeraldSuspendedError):
            await HeraldService().assert_trading_allowed(herald)

    @pytest.mark.asyncio
    async def test_burned_refused(self, db):
        herald = await _herald_row(db, status=HeraldStatus.BURNED)
        with pytest.raises(HeraldBurnedError):
            await HeraldService().assert_trading_allowed(herald)


class TestProfile:
    @pytest.mark.asyncio
    async def test_trims_and_truncates(self, db):
        herald = await _herald_row(db)
        out = await HeraldService().update_profile(
            "HLD-A", display_name="  " + "N" * 200 + "  ",
            bio="  " + "b" * 3000, trade_focus=[f"t{i}" for i in range(20)],
            avatar_r2_key="k" * 400, display_currency="usd",
            locale="en-US-extra", db=db)
        assert out.display_name == "N" * 128
        assert len(out.bio) == 2000
        assert len(out.trade_focus) == 12
        assert len(out.avatar_r2_key) == 256
        assert out.display_currency == "USD"
        assert out.locale == "en-US-ex"

    @pytest.mark.asyncio
    async def test_empty_name_refused(self, db):
        await _herald_row(db)
        with pytest.raises(BazarAuthError, match="cannot be empty"):
            await HeraldService().update_profile("HLD-A", display_name="   ",
                                                 db=db)

    @pytest.mark.asyncio
    async def test_unknown_herald(self, db):
        with pytest.raises(BazarAuthError, match="herald not found"):
            await HeraldService().update_profile("HLD-NOPE",
                                                 display_name="x", db=db)

    @pytest.mark.asyncio
    async def test_bad_currency_kept(self, db):
        herald = await _herald_row(db)
        before = herald.display_currency
        await HeraldService().update_profile("HLD-A",
                                             display_currency="abcd", db=db)
        assert herald.display_currency != "abcd"
        assert before == herald.display_currency or len(
            herald.display_currency) == 3

    @pytest.mark.asyncio
    async def test_touch_active(self, db):
        herald = await _herald_row(db)
        herald.last_active_at = None
        await HeraldService().touch_active("HLD-A", db=db)
        assert herald.last_active_at is not None

    @pytest.mark.asyncio
    async def test_touch_unknown_is_silent(self, db):
        await HeraldService().touch_active("HLD-NOPE", db=db)


class TestExportAndBurn:
    @pytest.mark.asyncio
    async def test_export_is_unmasked(self, db):
        herald = await _herald_row(db)
        db.add(BazarRealmMemberModel(realm_id=GENESIS_REALM_ID,
                                     herald_id="HLD-A"))
        await db.flush()
        out = await HeraldService().export_herald_data("HLD-A", db=db)
        assert out["passport"]["phone_e164"] == PHONE
        assert len(out["memberships"]) == 1
        assert "exported_at" in out

    @pytest.mark.asyncio
    async def test_export_unknown(self, db):
        with pytest.raises(BazarAuthError):
            await HeraldService().export_herald_data("HLD-NOPE", db=db)

    @pytest.mark.asyncio
    async def test_burn_erases_pii_and_keeps_the_row(self, db):
        herald = await _herald_row(db)
        db.add(BazarRealmMemberModel(realm_id=GENESIS_REALM_ID,
                                     herald_id="HLD-A"))
        db.add(BazarNotificationPrefModel(herald_id="HLD-A"))
        db.add(BazarSessionModel(jti="j1", herald_id="HLD-A",
                                 expires_at=utc_now() + 999))
        await db.flush()

        out = await HeraldService().burn_herald("HLD-A", db=db)

        assert out["ok"] is True
        assert herald.status == HeraldStatus.BURNED
        assert herald.phone_e164.startswith("burned:")
        assert herald.display_name == "Burned Herald"
        assert herald.bio is None and herald.avatar_r2_key is None
        assert herald.trade_focus is None
        assert await db.get(BazarNotificationPrefModel, "HLD-A") is None

        member = (await db.execute(select(BazarRealmMemberModel))).scalars().one()
        assert member.is_active is False
        assert member.removed_reason == "leave_and_burn"
        session = (await db.execute(select(BazarSessionModel))).scalars().one()
        assert session.revoked_at is not None
        assert session.revoke_reason == "leave_and_burn"

        # tombstone survives so sealed references still resolve
        assert await db.get(BazarHeraldModel, "HLD-A") is not None

    @pytest.mark.asyncio
    async def test_burn_returns_the_export(self, db):
        await _herald_row(db)
        out = await HeraldService().burn_herald("HLD-A", db=db)
        assert out["export"]["passport"]["herald_id"] == "HLD-A"

    @pytest.mark.asyncio
    async def test_burn_unknown(self, db):
        with pytest.raises(BazarAuthError):
            await HeraldService().burn_herald("HLD-NOPE", db=db)


# ══════════════════════════════════════════════════════════════════════════
# Sessions
# ══════════════════════════════════════════════════════════════════════════

class TestMintSession:
    @pytest.mark.asyncio
    async def test_mints_verifiable_token_and_row(self, db):
        herald = await _herald_row(db)
        out = await SessionService().mint_session(
            herald, device_label="Pixel", user_agent="UA", ip="10.0.0.1",
            db=db)
        payload = jwt_manager.decode_and_verify(out["token"],
                                                expected_type=TokenType.ACCESS)
        assert payload["sub"] == "HLD-A"
        assert payload["plane"] == "bazar"
        assert payload["jti"] == out["jti"]
        assert out["token_type"] == "bearer"
        assert out["herald"]["phone_e164"] is None  # masked
        assert 29 * 86400 < out["expires_in_s"] <= SESSION_TTL_DAYS * 86400

        row = (await db.execute(select(BazarSessionModel))).scalars().one()
        assert row.jti == out["jti"]
        assert row.device_label == "Pixel"
        assert row.user_agent == "UA"
        assert row.ip_address == "10.0.0.1"

    @pytest.mark.asyncio
    async def test_defaults_and_truncation(self, db):
        herald = await _herald_row(db)
        out = await SessionService().mint_session(
            herald, device_label="d" * 300, user_agent="", ip="", db=db)
        row = (await db.execute(select(BazarSessionModel))).scalars().one()
        assert len(row.device_label) == 128
        assert row.user_agent is None
        assert row.ip_address is None

    @pytest.mark.asyncio
    async def test_unknown_device_label(self, db):
        herald = await _herald_row(db)
        await SessionService().mint_session(herald, db=db)
        row = (await db.execute(select(BazarSessionModel))).scalars().one()
        assert row.device_label == "unknown device"


class TestValidateSession:
    async def _minted(self, db, status=HeraldStatus.ACTIVE):
        herald = await _herald_row(db, status=status)
        out = await SessionService().mint_session(herald, db=db)
        return herald, out

    @pytest.mark.asyncio
    async def test_valid_returns_pair_and_stamps(self, db):
        herald, out = await self._minted(db)
        got, row = await SessionService().validate_session(out["token"], db=db)
        assert got.herald_id == "HLD-A"
        assert row.jti == out["jti"]
        assert row.last_seen_at is not None

    @pytest.mark.asyncio
    async def test_garbage_token(self, db):
        with pytest.raises(SessionRevokedError, match="invalid token"):
            await SessionService().validate_session("not-a-token", db=db)

    @pytest.mark.asyncio
    async def test_wrong_plane_refused(self, db):
        await _herald_row(db)
        token = jwt_manager.create_token(subject="HLD-A",
                                         custom_claims={"plane": "other"})
        with pytest.raises(SessionRevokedError, match="not a bazar"):
            await SessionService().validate_session(token, db=db)

    @pytest.mark.asyncio
    async def test_unknown_jti(self, db):
        await _herald_row(db)
        token = jwt_manager.create_token(subject="HLD-A",
                                         custom_claims={"plane": "bazar"})
        with pytest.raises(SessionRevokedError, match="unknown session"):
            await SessionService().validate_session(token, db=db)

    @pytest.mark.asyncio
    async def test_revoked_carries_reason(self, db):
        herald, out = await self._minted(db)
        await SessionService().revoke_session(out["jti"], "moderation", db=db)
        with pytest.raises(SessionRevokedError) as exc:
            await SessionService().validate_session(out["token"], db=db)
        assert exc.value.context["reason"] == "moderation"

    @pytest.mark.asyncio
    async def test_expired(self, db):
        herald, out = await self._minted(db)
        row = (await db.execute(select(BazarSessionModel))).scalars().one()
        row.expires_at = utc_now() - 1
        await db.flush()
        with pytest.raises(SessionExpiredError):
            await SessionService().validate_session(out["token"], db=db)

    @pytest.mark.asyncio
    async def test_burned_owner(self, db):
        herald, out = await self._minted(db)
        herald.status = HeraldStatus.BURNED
        await db.flush()
        with pytest.raises(HeraldBurnedError):
            await SessionService().validate_session(out["token"], db=db)

    @pytest.mark.asyncio
    async def test_missing_owner(self, db):
        herald, out = await self._minted(db)
        await db.delete(herald)
        await db.flush()
        with pytest.raises(SessionRevokedError, match="no longer exists"):
            await SessionService().validate_session(out["token"], db=db)

    @pytest.mark.asyncio
    async def test_suspended_still_validates(self, db):
        """Suspension is a trading gate, not a session gate."""
        herald, out = await self._minted(db, status=HeraldStatus.SUSPENDED)
        got, _ = await SessionService().validate_session(out["token"], db=db)
        assert got.herald_id == "HLD-A"


class TestRevocation:
    @pytest.mark.asyncio
    async def test_revoke_once_then_false(self, db):
        herald = await _herald_row(db)
        out = await SessionService().mint_session(herald, db=db)
        svc = SessionService()
        assert await svc.revoke_session(out["jti"], db=db) is True
        assert await svc.revoke_session(out["jti"], db=db) is False

    @pytest.mark.asyncio
    async def test_revoke_unknown(self, db):
        assert await SessionService().revoke_session("nope", db=db) is False

    @pytest.mark.asyncio
    async def test_revoke_all_counts_only_active(self, db):
        herald = await _herald_row(db)
        svc = SessionService()
        a = await svc.mint_session(herald, db=db)
        await svc.mint_session(herald, db=db)
        await svc.revoke_session(a["jti"], db=db)
        assert await svc.revoke_all_sessions("HLD-A", db=db) == 1
        assert await svc.revoke_all_sessions("HLD-A", db=db) == 0

    @pytest.mark.asyncio
    async def test_list_sessions_newest_first_and_capped(self, db):
        herald = await _herald_row(db)
        svc = SessionService()
        for i in range(55):
            out = await svc.mint_session(herald, db=db)
            row = (await db.execute(
                select(BazarSessionModel).where(
                    BazarSessionModel.jti == out["jti"]))).scalars().one()
            row.created_at = utc_now() + i
        await db.flush()
        listed = await svc.list_sessions("HLD-A", db=db)
        assert len(listed) == 50
        assert listed[0]["created_at"] > listed[-1]["created_at"]


# ══════════════════════════════════════════════════════════════════════════
# Composed auth flow
# ══════════════════════════════════════════════════════════════════════════

class TestAuthFlow:
    def _auth(self):
        return AuthService(OtpService(), HeraldService(), SessionService())

    @pytest.mark.asyncio
    async def test_request_code_delegates(self, db, dev):
        out = await self._auth().request_code(PHONE, db=db)
        assert out["dev_code"]

    @pytest.mark.asyncio
    async def test_new_human_login_mints_and_owns(self, db, dev):
        realm = await _realm(db, settings_map={"auto_owner_on_first_signup": True})
        svc = self._auth()
        req = await svc.request_code(PHONE, db=db)
        out = await svc.login_with_otp(PHONE, req["dev_code"],
                                       device_label="Phone", db=db)
        assert out["is_new_human"] is True
        assert out["became_realm_owner"] is True
        await db.refresh(realm)
        assert realm.owner_herald_id == out["herald"]["herald_id"]

        herald, _ = await svc.authenticate(out["token"], db=db)
        assert herald.herald_id == out["herald"]["herald_id"]

    @pytest.mark.asyncio
    async def test_returning_human_does_not_mint_twice(self, db, dev):
        await _realm(db, settings_map={"auto_owner_on_first_signup": True})
        svc = self._auth()
        req = await svc.request_code(PHONE, db=db)
        first = await svc.login_with_otp(PHONE, req["dev_code"], db=db)
        # clear the cooldown for the second request
        row = (await db.execute(select(BazarOtpCodeModel))).scalars().one()
        row.created_at = utc_now() - 200
        await db.flush()
        req2 = await svc.request_code(PHONE, db=db)
        second = await svc.login_with_otp(PHONE, req2["dev_code"], db=db)
        assert second["is_new_human"] is False
        assert second["became_realm_owner"] is False
        assert second["herald"]["herald_id"] == first["herald"]["herald_id"]
        rows = (await db.execute(select(BazarHeraldModel))).scalars().all()
        assert len(rows) == 1

    @pytest.mark.asyncio
    async def test_suspended_login_refused(self, db, dev):
        herald = await _herald_row(db, status=HeraldStatus.SUSPENDED)
        svc = self._auth()
        req = await svc.request_code(PHONE, db=db)
        with pytest.raises(HeraldSuspendedError):
            await svc.login_with_otp(PHONE, req["dev_code"], db=db)

    @pytest.mark.asyncio
    async def test_wrong_code_login(self, db, dev):
        svc = self._auth()
        await svc.request_code(PHONE, db=db)
        with pytest.raises(OtpMismatchError):
            await svc.login_with_otp(PHONE, "000000", db=db)

    @pytest.mark.asyncio
    async def test_logout_then_token_dead(self, db, dev):
        await _realm(db)
        svc = self._auth()
        req = await svc.request_code(PHONE, db=db)
        out = await svc.login_with_otp(PHONE, req["dev_code"], db=db)
        assert (await svc.logout(out["jti"], db=db))["ok"] is True
        with pytest.raises(SessionRevokedError):
            await svc.authenticate(out["token"], db=db)

    @pytest.mark.asyncio
    async def test_logout_everywhere_counts(self, db, dev):
        await _realm(db)
        svc = self._auth()
        req = await svc.request_code(PHONE, db=db)
        out = await svc.login_with_otp(PHONE, req["dev_code"], db=db)
        res = await svc.logout_everywhere(out["herald"]["herald_id"], db=db)
        assert res["sessions_revoked"] == 1


# ══════════════════════════════════════════════════════════════════════════
# Vocabulary
# ══════════════════════════════════════════════════════════════════════════

class TestVocabulary:
    @pytest.mark.parametrize("exc,code,status", [
        (InvalidPhoneError, "invalid_phone", 422),
        (OfacBlockedError, "ofac_blocked", 451),
        (OtpRateLimitedError, "otp_rate_limited", 429),
        (OtpNotFoundError, "otp_not_found", 404),
        (OtpExpiredError, "otp_expired", 410),
        (OtpExhaustedError, "otp_exhausted", 429),
        (OtpMismatchError, "otp_mismatch", 401),
        (OtpDeliveryError, "otp_delivery_failed", 502),
        (HeraldSuspendedError, "herald_suspended", 403),
        (HeraldBurnedError, "herald_burned", 410),
        (SessionRevokedError, "session_revoked", 401),
        (SessionExpiredError, "session_expired", 401)])
    def test_codes_and_statuses(self, exc, code, status):
        assert exc.code == code
        assert exc.http_status == status
        assert exc("m", k=1).to_dict() == {
            "ok": False, "error": code, "message": "m", "context": {"k": 1}}

    def test_base_error(self):
        assert BazarAuthError.code == "auth_error"
        assert BazarAuthError.http_status == 400

    def test_all_exports_resolve(self):
        for name in bazar_auth.__all__:
            assert hasattr(bazar_auth, name), name

    def test_dev_sender_satisfies_protocol(self):
        from harmos.services.bazar_auth import OtpSender
        assert isinstance(DevEchoSender(), OtpSender)
