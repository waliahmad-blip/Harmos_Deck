# -*- coding: utf-8 -*-
"""Harmos Bazar ORM Models — Sealed Market Layer (Phases 1-6).

Persistent backing store for Harmos Bazar, the sealed P2P market layer that
turns the global Harmos Bazar community (and every future Realm) into a
trust-anchored trading floor. Facebook remains the market square (discovery);
this schema is the notary (deal layer): every deal-critical write is a
merkle-sealed event, every reputation change is derived from sealed outcomes,
and every dispute is ruled by the automated three-tier court (Tier-1 state
machine, Tier-2 Synod AI jury, Tier-3 deterministic fallback) with zero human
arbiters.

Money doctrine (Phase-0 lock): Harmos never touches money. Parties pay each
other directly (Wise / crypto / PayPal / bank); proofs are uploaded, hashed
(SHA-512), and sealed into the deal's event chain. The fee engine
is modelled here but ships DISABLED (``fees_enabled=False``) until the
post-pilot flip, which requires a sealed 30-day advance notice.

Multi-tenancy doctrine (Phase-0 lock): every table carries ``realm_id``.
Realm presets (p2p / b2c / b2b) share one engine and one global trust graph;
Herald passports are portable across realms.

Tables
------
bazar_realms                realm tenants (branding, rules, fee config)
bazar_realm_members         realm roster (role per realm, portable passport)
bazar_heralds               global trader identity (Verdict, tier, passport)
bazar_otp_codes             WhatsApp OTP challenges (hashed, single-use)
bazar_sessions              herald auth sessions (JWT jti binding, revocable)
bazar_listings              items for sale (physical + digital, versioned)
bazar_listing_photos        listing media (R2 key + SHA-512 content hash)
bazar_deals                 sealed deal state machine (the heart)
bazar_deal_events           per-deal merkle chain (every state change a leaf)
bazar_deal_messages         in-deal chat (each message sealed as a leaf)
bazar_payment_proofs        uploaded payment evidence (sealed, PII-masked)
bazar_shipments             courier + tracking, checkpoint JSON timeline
bazar_digital_deliveries    sealed digital delivery (payload hash + confirm)
bazar_disputes              dispute cases (tier, state, bond accounting)
bazar_dispute_rulings       sealed rulings (ward votes, confidence, appeal)
bazar_vouches               reputation staking (+1 / -3 skin-in-the-game)
bazar_widgets               embeddable Verdict badges (one-line script keys)
bazar_notification_prefs    per-herald channel + event preferences

Design notes
------------
* All timestamps are epoch-seconds floats, matching the identity plane in
  ``models/identity.py`` exactly, so cross-plane hydration is lossless.
* JSON columns keep structured payloads (checkpoints, ward votes, FX refs)
  portable across SQLite (dev) and PostgreSQL (cloud graduation).
* Secrets are never stored in plaintext: OTP codes and session tokens are
  SHA-512 digests; payment proof PII is masked before persistence; raw
  evidence lives in R2 with only its content hash on-chain here.
* Verdict is a derived integer (50 base, only moved by sealed outcomes and
  vouch stakes). It is stored for query speed but is always recomputable
  from ``bazar_deal_events`` + ``bazar_vouches`` — the chain is the truth.

USPTO Patent #63/915,788
"""
from __future__ import annotations

import hashlib
import secrets
import time
from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, Boolean, Float, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from harmos.lib.seal.mixin import SealedEntityMixin
from harmos.database import Base


def utc_now() -> float:
    """Epoch-seconds timestamp used across the bazar plane."""
    return time.time()


def new_public_id(prefix: str) -> str:
    """URL-safe, unguessable public identifier (never the row PK in URLs)."""
    return f"{prefix}_{secrets.token_urlsafe(12)}"


def new_herald_id(country_hint: str = "XX") -> str:
    """Human-legible Herald passport number, e.g. ``HLD-7F3K-9Q2X-PK``.

    The trailing country hint is cosmetic (home realm at mint time); the
    passport itself is country-agnostic and globally portable.
    """
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ123456789"  # no 0/O/I ambiguity
    parts = ["".join(secrets.choice(alphabet) for _ in range(4)) for _ in range(3)]
    return f"HLD-{parts[0]}-{parts[1]}-{country_hint.upper()[:2]}"


# The leaf formula lives in one place; re-exported for existing importers.
from harmos.lib.leaf import merkle_leaf, sha512_hex  # noqa: F401


# ==============================================================================
# ENUM VOCABULARIES (stored as String for SQLite/PostgreSQL portability)
# ==============================================================================

class RealmType:
    """Realm engine presets — one engine, three market shapes."""
    P2P = "p2p"      # classic person-to-person group market (Harmos Bazar)
    B2C = "b2c"      # merchant storefront, one seller → many buyers
    B2B = "b2b"      # milestones, invoices, multi-approval flows


class RealmStatus:
    DRAFT = "draft"          # configured, not public yet
    ACTIVE = "active"        # open for members and deals
    SUSPENDED = "suspended"  # platform moderation action (access only)
    ARCHIVED = "archived"    # frozen, read-only, evidence preserved


class MemberRole:
    OWNER = "owner"
    MODERATOR = "moderator"
    MEMBER = "member"


class HeraldTier:
    PHONE_VERIFIED = 1   # OTP verified — deals up to the tier-1 value cap
    ID_VERIFIED = 2      # document verified — higher caps (post-pilot)


class HeraldStatus:
    ACTIVE = "active"
    SUSPENDED = "suspended"    # moderation hammer — access, never Verdict
    BURNED = "burned"          # owner-requested erasure (export-then-delete)


class ListingType:
    PHYSICAL = "physical"  # tracking-anchored inspection window
    DIGITAL = "digital"    # sealed delivery: payload hash + timestamp
    SERVICE = "service"    # fulfilled like digital (payload / inspection-only)


class ListingStatus:
    DRAFT = "draft"
    ACTIVE = "active"
    RESERVED = "reserved"   # a deal room is open against it
    SOLD = "sold"
    REMOVED = "removed"     # seller or moderation; evidence preserved


class DealState:
    """The sealed deal state machine — every transition is a merkle leaf.

    DRAFT → AGREED → PROOF_SEALED → SHIPPED → DELIVERED → COMPLETED
                                        ↘ CANCELLED / DISPUTED → (ruling) → RESOLVED
    Digital goods skip SHIPPED and route PROOF_SEALED → DELIVERED via the
    sealed-delivery leaf.
    """
    DRAFT = "draft"
    AGREED = "agreed"
    PROOF_SEALED = "proof_sealed"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    DISPUTED = "disputed"
    RESOLVED = "resolved"  # dispute ruled; terminal like COMPLETED


class DisputeTier:
    RULES = 1    # deterministic state-machine rules (~60-80% of cases)
    SYNOD = 2    # AI jury: 8 wards, quorum + confidence, sealed votes
    FALLBACK = 3 # deterministic public fallback + contested marks


class DisputeState:
    OPEN = "open"
    RULES_REVIEW = "rules_review"
    SYNOD_DELIBERATION = "synod_deliberation"
    RULED = "ruled"
    APPEALED = "appealed"          # re-deliberation with a fresh ward draw
    FINAL = "final"                # terminal — rulings are final per Covenant


class PaymentMethod:
    WISE = "wise"
    CRYPTO = "crypto"
    PAYPAL = "paypal"
    BANK = "bank"
    OTHER = "other"


class VouchStatus:
    STAKED = "staked"        # within the 3-deal observation window
    HONORED = "honored"      # vouchee stayed clean → voucher +1
    BROKEN = "broken"        # vouchee lost a dispute → voucher -3
    RELEASED = "released"    # window expired without resolution either way


# ==============================================================================
# SECTION 1: REALMS — MULTI-TENANT MARKET INSTANCES
# ==============================================================================

class BazarRealmModel(Base, SealedEntityMixin):
    __seal_plane__ = "bazar"
    __seal_object_type__ = "BAZAR_REALM"
    """A Realm — one marketplace tenant on the shared engine.

    Harmos Bazar is realm #1 and the live demo; every future group admin,
    merchant, or B2B hub who joins Agora gets an identical row. The shared
    trust graph means a Herald's Verdict earned here follows them into every
    other realm — that portability is the network moat.
    """

    __tablename__ = "bazar_realms"

    # ── Primary identity ────────────────────────────────────────────────
    realm_id: Mapped[str] = mapped_column(String(128), primary_key=True,
                                          default=lambda: new_public_id("rlm"))
    slug: Mapped[str] = mapped_column(String(128), unique=True, index=True)  # harmos.ai/r/<slug>
    name: Mapped[str] = mapped_column(String(128))
    tagline: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    realm_type: Mapped[str] = mapped_column(String(16), default=RealmType.P2P, index=True)
    status: Mapped[str] = mapped_column(String(16), default=RealmStatus.DRAFT, index=True)

    # ── Ownership ───────────────────────────────────────────────────────
    # owner_herald_id is the trading identity (phone). owner_tenant_id is the
    # login account (email, identity_users.tenant_id). A realm has exactly one
    # owner; a tenant may own several realms. Both are real and both are sealed.
    owner_herald_id: Mapped[str] = mapped_column(String(32), index=True)
    owner_tenant_id: Mapped[Optional[str]] = mapped_column(
        String(256), nullable=True, index=True)

    # ── Branding (accent from the triad; protocol glyphs stay cyan) ─────
    accent: Mapped[str] = mapped_column(String(8), default="#00E5FF")
    banner_r2_key: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)

    # ── Rule engine config (Tier-1 court reads these, per realm) ────────
    inspection_hours: Mapped[int] = mapped_column(Integer, default=72)
    ship_within_hours: Mapped[int] = mapped_column(Integer, default=48)
    tier2_escalation_usd: Mapped[float] = mapped_column(Float, default=500.0)
    dispute_bond_usd: Mapped[float] = mapped_column(Float, default=5.0)
    digital_auto_complete: Mapped[bool] = mapped_column(Boolean, default=True)

    # ── Fee engine (ARMED BUT DISABLED until the sealed flip notice) ────
    fees_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    fee_seal_usd: Mapped[float] = mapped_column(Float, default=0.10)       # beyond free tier
    free_seals_per_month: Mapped[int] = mapped_column(Integer, default=5)
    fee_escrow_pct: Mapped[float] = mapped_column(Float, default=1.5)      # Option B only
    fee_flip_notice_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    # Sealed 30-day advance notice timestamp — fees may not enable before
    # fee_flip_notice_at + 30d. The Covenant forbids silent flips.

    # ── Aggregate reputation cache (recomputable from the chain) ────────
    realm_score: Mapped[int] = mapped_column(Integer, default=50)
    member_count: Mapped[int] = mapped_column(Integer, default=0)
    sealed_deal_count: Mapped[int] = mapped_column(Integer, default=0)
    dispute_rate_bps: Mapped[int] = mapped_column(Integer, default=0)  # basis points

    # ── Extensible settings (B2B milestone templates, B2C policies…) ────
    settings: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # ── Lifecycle ───────────────────────────────────────────────────────
    created_at: Mapped[float] = mapped_column(Float, default=utc_now)
    updated_at: Mapped[float] = mapped_column(Float, default=utc_now, onupdate=utc_now)
    activated_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    __table_args__ = (
        Index("ix_bazar_realms_type_status", "realm_type", "status"),
    )

    @property
    def public_url(self) -> str:
        """Canonical realm URL shown in branding and deal links."""
        return f"https://harmos.ai/r/{self.slug}"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "realm_id": self.realm_id,
            "slug": self.slug,
            "name": self.name,
            "tagline": self.tagline,
            "realm_type": self.realm_type,
            "status": self.status,
            "owner_tenant_id": self.owner_tenant_id,
            "accent": self.accent,
            "public_url": self.public_url,
            "inspection_hours": self.inspection_hours,
            "ship_within_hours": self.ship_within_hours,
            "tier2_escalation_usd": self.tier2_escalation_usd,
            "dispute_bond_usd": self.dispute_bond_usd,
            "digital_auto_complete": self.digital_auto_complete,
            "fees_enabled": self.fees_enabled,
            "realm_score": self.realm_score,
            "member_count": self.member_count,
            "sealed_deal_count": self.sealed_deal_count,
            "dispute_rate_bps": self.dispute_rate_bps,
            "created_at": self.created_at,
        }


class BazarRealmMemberModel(Base, SealedEntityMixin):
    __seal_plane__ = "bazar"
    __seal_object_type__ = "BAZAR_REALM_MEMBER"

    def seal_object_id(self) -> str:
        """Natural identity — PK is autoincrement id."""
        return f"{self.realm_id}:{self.herald_id}"
    """Realm roster row — membership is per-realm, reputation is global.

    Removing a member revokes access to the realm only; the Herald passport
    (Verdict, seals, vouches) is never touched — it belongs to the trader.
    """

    __tablename__ = "bazar_realm_members"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    realm_id: Mapped[str] = mapped_column(String(128), index=True)
    herald_id: Mapped[str] = mapped_column(String(32), index=True)
    role: Mapped[str] = mapped_column(String(16), default=MemberRole.MEMBER)

    # ── Per-realm stats (denormalised for roster rendering) ─────────────
    realm_deal_count: Mapped[int] = mapped_column(Integer, default=0)
    realm_vouch_count: Mapped[int] = mapped_column(Integer, default=0)

    # ── Lifecycle ───────────────────────────────────────────────────────
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    joined_at: Mapped[float] = mapped_column(Float, default=utc_now)
    removed_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    removed_reason: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)

    # ── Verification note (Drop 5) ──────────────────────────────────────
    # Pinned by the owner console today, by the ward layer when that
    # machinery lands — the same column carries both. An annotation,
    # never a Verdict movement.
    verify_note: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)

    __table_args__ = (
        Index("ix_bazar_realm_members_unique", "realm_id", "herald_id", unique=True),
        Index("ix_bazar_realm_members_herald", "herald_id", "is_active"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "realm_id": self.realm_id,
            "herald_id": self.herald_id,
            "role": self.role,
            "realm_deal_count": self.realm_deal_count,
            "realm_vouch_count": self.realm_vouch_count,
            "is_active": self.is_active,
            "joined_at": self.joined_at,
            "verify_note": self.verify_note,
        }


# ==============================================================================
# SECTION 2: HERALD IDENTITY — THE GLOBAL TRADER PASSPORT
# ==============================================================================

class BazarHeraldModel(Base, SealedEntityMixin):
    __seal_plane__ = "bazar"
    __seal_object_type__ = "BAZAR_HERALD"

    def seal_realm_id(self) -> str:
        """Herald has no realm_id column. home_realm_id is set at mint
        to GENESIS_REALM_ID (or the realm they joined). Legacy rows
        with NULL fall back to the genesis realm literal."""
        return self.home_realm_id or "rlm_bazar_genesis"
    """A Herald — one verified human, one global trading identity.

    Minted on first successful WhatsApp OTP verify. The Verdict starts at 50
    (unproven) and moves ONLY via sealed outcomes: completed deals raise it,
    lost disputes cut it, vouch stakes add or subtract. Moderation can
    suspend access; nothing and nobody can edit a Verdict directly — the
    merkle chain is the only pen.
    """

    __tablename__ = "bazar_heralds"

    # ── Primary identity ────────────────────────────────────────────────
    herald_id: Mapped[str] = mapped_column(String(32), primary_key=True,
                                           default=lambda: new_herald_id())
    phone_e164: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    # SHA-512 of phone for privacy-preserving lookups/joins without PII.
    phone_sha256: Mapped[str] = mapped_column(String(128), unique=True, index=True)

    # ── Public persona ──────────────────────────────────────────────────
    display_name: Mapped[str] = mapped_column(String(128))
    avatar_r2_key: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    trade_focus: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)  # category tags
    bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # ── Verification tier (Phase-0: tier gates deal value caps) ─────────
    tier: Mapped[int] = mapped_column(Integer, default=HeraldTier.PHONE_VERIFIED, index=True)
    tier2_verified_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # ── Home + home country hint (cosmetic; passport is global) ─────────
    home_realm_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    country_hint: Mapped[str] = mapped_column(String(2), default="XX")

    # ── Verdict — the global reputation integer (chain-derived) ─────────
    verdict: Mapped[int] = mapped_column(Integer, default=50, index=True)
    sealed_deals: Mapped[int] = mapped_column(Integer, default=0)
    disputes_lost: Mapped[int] = mapped_column(Integer, default=0)
    disputes_won: Mapped[int] = mapped_column(Integer, default=0)
    contested_marks: Mapped[int] = mapped_column(Integer, default=0)  # Tier-3 marks
    vouches_received: Mapped[int] = mapped_column(Integer, default=0)
    vouches_given: Mapped[int] = mapped_column(Integer, default=0)

    # ── Free-tier accounting (5 free seals per calendar month) ──────────
    seals_used_this_month: Mapped[int] = mapped_column(Integer, default=0)
    seals_month_key: Mapped[Optional[str]] = mapped_column(String(7), nullable=True)  # "2026-10"

    # ── Preferences denormalised for fast reads (source: prefs table) ───
    display_currency: Mapped[str] = mapped_column(String(3), default="USD")
    locale: Mapped[str] = mapped_column(String(8), default="en")

    # ── Sanctions screening (OFAC — the only hard exclusion) ────────────
    ofac_cleared: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    ofac_checked_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # ── Lifecycle ───────────────────────────────────────────────────────
    status: Mapped[str] = mapped_column(String(16), default=HeraldStatus.ACTIVE, index=True)
    created_at: Mapped[float] = mapped_column(Float, default=utc_now)
    updated_at: Mapped[float] = mapped_column(Float, default=utc_now, onupdate=utc_now)
    last_active_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    __table_args__ = (
        Index("ix_bazar_heralds_verdict_active", "verdict", "status"),
    )

    @property
    def is_active(self) -> bool:
        return self.status == HeraldStatus.ACTIVE

    @property
    def kept_word_pct(self) -> float:
        """Share of closed deals that completed cleanly (0-100, 1dp)."""
        closed = self.sealed_deals + self.disputes_lost
        if closed == 0:
            return 100.0
        return round(100.0 * self.sealed_deals / closed, 1)

    def apply_verdict_delta(self, delta: int) -> None:
        """The ONLY sanctioned way to move a Verdict. Clamped to [0, 100]."""
        self.verdict = max(0, min(100, self.verdict + delta))

    def to_dict(self, masked: bool = True) -> Dict[str, Any]:
        """JSON-safe projection. ``masked=True`` (the API default) never
        exposes the raw phone number — counterparties see the passport."""
        return {
            "herald_id": self.herald_id,
            "display_name": self.display_name,
            "verdict": self.verdict,
            "tier": self.tier,
            "sealed_deals": self.sealed_deals,
            "disputes_lost": self.disputes_lost,
            "kept_word_pct": self.kept_word_pct,
            "vouches_received": self.vouches_received,
            "country_hint": self.country_hint,
            "display_currency": self.display_currency,
            "member_since": self.created_at,
            "phone_e164": None if masked else self.phone_e164,
        }


# ==============================================================================
# SECTION 3: AUTH — WHATSAPP OTP + HERALD SESSIONS
# ==============================================================================

class BazarOtpCodeModel(Base):
    """A WhatsApp OTP challenge — hashed, single-use, short-lived.

    The raw 6-digit code is NEVER persisted: only its SHA-512 digest. The
    code travels over WhatsApp (E2E encrypted) — no SMS fees, no SIM-swap
    fraud surface, delivery in 190+ countries for ~$0.015 domestically.
    """

    __tablename__ = "bazar_otp_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    phone_e164: Mapped[str] = mapped_column(String(24), index=True)
    code_sha512: Mapped[str] = mapped_column(String(128))  # SHA-512(code|salt)
    salt: Mapped[str] = mapped_column(String(32))

    # ── Delivery channel bookkeeping ────────────────────────────────────
    channel: Mapped[str] = mapped_column(String(16), default="whatsapp")
    wa_message_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    # ── Brute-force resistance ──────────────────────────────────────────
    attempts: Mapped[int] = mapped_column(Integer, default=0)   # max 5
    max_attempts: Mapped[int] = mapped_column(Integer, default=5)

    # ── Lifecycle ───────────────────────────────────────────────────────
    expires_at: Mapped[float] = mapped_column(Float)            # default +300s
    consumed_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[float] = mapped_column(Float, default=utc_now)
    request_ip: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    __table_args__ = (
        Index("ix_bazar_otp_phone_created", "phone_e164", "created_at"),
    )

    @property
    def is_expired(self) -> bool:
        return utc_now() > self.expires_at

    @property
    def is_consumed(self) -> bool:
        return self.consumed_at is not None

    @property
    def is_exhausted(self) -> bool:
        return self.attempts >= self.max_attempts

    def check(self, candidate: str) -> bool:
        """Constant-shape verification: digest compare, never raw storage."""
        digest = sha512_hex(f"{candidate}|{self.salt}".encode("utf-8"))
        return secrets.compare_digest(digest, self.code_sha512)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "phone_e164": self.phone_e164,
            "channel": self.channel,
            "attempts": self.attempts,
            "is_expired": self.is_expired,
            "is_consumed": self.is_consumed,
            "created_at": self.created_at,
        }


class BazarSessionModel(Base):
    """Herald auth session — JWT jti binding, revocable, device-labelled.

    Mirrors the identity plane's session doctrine: the JWT is stateless, but
    the jti row lets us revoke instantly (leave-and-burn, moderation) and
    gives the member a visible device list in Settings (m15).
    """

    __tablename__ = "bazar_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    jti: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    herald_id: Mapped[str] = mapped_column(String(32), index=True)

    # ── Device telemetry (shown in Settings → sessions) ─────────────────
    device_label: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    # ── Lifecycle ───────────────────────────────────────────────────────
    created_at: Mapped[float] = mapped_column(Float, default=utc_now)
    expires_at: Mapped[float] = mapped_column(Float)
    last_seen_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    revoked_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    revoke_reason: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    __table_args__ = (
        Index("ix_bazar_sessions_herald_active", "herald_id", "revoked_at"),
    )

    @property
    def is_active(self) -> bool:
        return self.revoked_at is None and utc_now() < self.expires_at

    def revoke(self, reason: str = "user_logout") -> None:
        self.revoked_at = utc_now()
        self.revoke_reason = reason

    def to_dict(self) -> Dict[str, Any]:
        return {
            "jti": self.jti,
            "herald_id": self.herald_id,
            "device_label": self.device_label,
            "is_active": self.is_active,
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "last_seen_at": self.last_seen_at,
        }


# ==============================================================================
# SECTION 4: LISTINGS — WHAT'S FOR SALE
# ==============================================================================

class BazarListingModel(Base, SealedEntityMixin):
    __seal_plane__ = "bazar"
    __seal_object_type__ = "BAZAR_LISTING"
    """A listing — any item, any value, any currency (Phase-0 lock).

    Physical listings run tracking-anchored inspection windows; digital
    listings run sealed delivery. Listings are versioned: edits after publish
    bump ``version`` and the prior version's hash stays in the seal manifest,
    so a seller can't quietly rewrite terms after a buyer engaged.
    """

    __tablename__ = "bazar_listings"

    # ── Primary identity ────────────────────────────────────────────────
    listing_id: Mapped[str] = mapped_column(String(128), primary_key=True,
                                            default=lambda: new_public_id("lst"))
    realm_id: Mapped[str] = mapped_column(String(128), index=True)
    seller_herald_id: Mapped[str] = mapped_column(String(32), index=True)

    # ── Content ─────────────────────────────────────────────────────────
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(128), index=True, nullable=True)
    listing_type: Mapped[str] = mapped_column(String(16), default=ListingType.PHYSICAL, index=True)

    # ── Price — any currency; FX ref snapshot at publish (Frankfurter) ──
    price: Mapped[float] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String(8), default="USD")
    fx_ref: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    # {"USD": 1450.0, "EUR": 1335.0, "rates_at": 1729..., "source": "frankfurter"}

    # ── Geography (cosmetic hint + OFAC screening input) ────────────────
    country: Mapped[str] = mapped_column(String(2), default="XX", index=True)
    city: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    ships_worldwide: Mapped[bool] = mapped_column(Boolean, default=True)

    # ── Deal terms offered ──────────────────────────────────────────────
    inspection_hours: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    # None → realm default (72h). Per-listing override within realm bounds.
    accepted_methods: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    # ["wise","crypto","paypal","bank"] — None means "any rail"

    # ── Sealing ─────────────────────────────────────────────────────────
    version: Mapped[int] = mapped_column(Integer, default=1)
    manifest_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    # SHA-512 over canonical(title, desc, price, currency, photo hashes, v)

    # ── State ───────────────────────────────────────────────────────────
    status: Mapped[str] = mapped_column(String(16), default=ListingStatus.DRAFT, index=True)
    view_count: Mapped[int] = mapped_column(Integer, default=0)
    deal_link_count: Mapped[int] = mapped_column(Integer, default=0)  # funnel telemetry

    # ── Lifecycle ───────────────────────────────────────────────────────
    created_at: Mapped[float] = mapped_column(Float, default=utc_now)
    updated_at: Mapped[float] = mapped_column(Float, default=utc_now, onupdate=utc_now)
    published_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    removed_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    removed_reason: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)

    __table_args__ = (
        Index("ix_bazar_listings_realm_status", "realm_id", "status"),
        Index("ix_bazar_listings_type_status", "listing_type", "status"),
        Index("ix_bazar_listings_price", "currency", "price"),
    )

    def compute_manifest_hash(self, photo_hashes: List[str]) -> str:
        """Canonical content hash — the listing's sealed fingerprint."""
        canonical = "|".join([
            str(self.version), self.title, self.description or "",
            f"{self.price:.8f}", self.currency, self.listing_type,
            ",".join(sorted(photo_hashes)),
        ])
        return sha512_hex(canonical.encode("utf-8"))

    def to_dict(self, include_photos: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        return {
            "listing_id": self.listing_id,
            "realm_id": self.realm_id,
            "seller_herald_id": self.seller_herald_id,
            "title": self.title,
            "description": self.description,
            "category": self.category,
            "listing_type": self.listing_type,
            "price": self.price,
            "currency": self.currency,
            "fx_ref": self.fx_ref,
            "country": self.country,
            "city": self.city,
            "ships_worldwide": self.ships_worldwide,
            "inspection_hours": self.inspection_hours,
            "accepted_methods": self.accepted_methods,
            "version": self.version,
            "manifest_hash": self.manifest_hash,
            "status": self.status,
            "photos": include_photos or [],
            "created_at": self.created_at,
            "published_at": self.published_at,
        }


class BazarListingPhotoModel(Base, SealedEntityMixin):
    __seal_plane__ = "bazar"
    __seal_object_type__ = "BAZAR_LISTING_PHOTO"

    def seal_object_id(self) -> str:
        """Natural identity — PK is autoincrement id."""
        return f"{self.listing_id}:{self.position}"
    """A listing photo — R2 object with a sealed content hash.

    The hash is what the listing manifest seals; the R2 key is where the
    bytes live. A swapped photo is instantly detectable: hash mismatch.
    """

    __tablename__ = "bazar_listing_photos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    listing_id: Mapped[str] = mapped_column(String(128), index=True)
    realm_id: Mapped[str] = mapped_column(String(128), index=True)

    r2_key: Mapped[str] = mapped_column(String(256))
    content_sha256: Mapped[str] = mapped_column(String(128), index=True)
    byte_size: Mapped[int] = mapped_column(Integer, default=0)
    mime: Mapped[str] = mapped_column(String(128), default="image/jpeg")
    width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    height: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    position: Mapped[int] = mapped_column(Integer, default=0)  # gallery order

    created_at: Mapped[float] = mapped_column(Float, default=utc_now)

    __table_args__ = (
        Index("ix_bazar_listing_photos_order", "listing_id", "position"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "r2_key": self.r2_key,
            "content_sha256": self.content_sha256,
            "byte_size": self.byte_size,
            "mime": self.mime,
            "width": self.width,
            "height": self.height,
            "position": self.position,
        }


# ==============================================================================
# SECTION 5: DEALS — THE SEALED HEART
# ==============================================================================

class BazarDealModel(Base, SealedEntityMixin):
    __seal_plane__ = "bazar"
    __seal_object_type__ = "BAZAR_DEAL"
    """A deal — the sealed room where two Heralds trade.

    Every meaningful moment (agreement, proof, tracking, delivery, confirm,
    completion, cancellation, dispute) is written as a merkle leaf in
    ``bazar_deal_events``. This row is the fast-read projection; the event
    chain is the truth. If they ever disagree, the chain wins and the
    projection is rebuilt.

    Money doctrine: no funds ever sit in Harmos. ``state`` only ever tracks
    *proof* of payment and *proof* of delivery — the counterparty risk is
    bounded by the inspection window and the court, not by custody.
    """

    __tablename__ = "bazar_deals"

    # ── Primary identity ────────────────────────────────────────────────
    deal_id: Mapped[str] = mapped_column(String(128), primary_key=True,
                                         default=lambda: new_public_id("deal"))
    deal_no: Mapped[int] = mapped_column(Integer, index=True)  # human seq (#4471)
    realm_id: Mapped[str] = mapped_column(String(128), index=True)
    listing_id: Mapped[str] = mapped_column(String(128), index=True)

    # ── Parties ─────────────────────────────────────────────────────────
    seller_herald_id: Mapped[str] = mapped_column(String(32), index=True)
    buyer_herald_id: Mapped[str] = mapped_column(String(32), index=True)

    # ── Terms snapshot (immutable once AGREED — edits require re-agree) ─
    price: Mapped[float] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String(8), default="USD")
    price_usd_ref: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    # Frankfurter reference at agreement time — feeds value caps and Tier-2
    # escalation thresholds regardless of the deal currency.
    listing_type: Mapped[str] = mapped_column(String(16), default=ListingType.PHYSICAL)
    inspection_hours: Mapped[int] = mapped_column(Integer, default=72)
    ship_within_hours: Mapped[int] = mapped_column(Integer, default=48)
    payment_method: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    terms: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    # {"courier_preference": "DHL", "notes": "…", "digital_license": "personal"}

    # ── State machine ───────────────────────────────────────────────────
    state: Mapped[str] = mapped_column(String(32), index=True, default="DRAFT")
    # Stage 7b: signed transition pointer. G43 lock remains the concurrency
    # control; this is the portable evidence chain above it.
    state_sequence: Mapped[int] = mapped_column(Integer, default=0)
    latest_state_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)

    # ── Chain head (fast integrity check without full walk) ─────────────
    chain_head: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    chain_length: Mapped[int] = mapped_column(Integer, default=0)

    # ── Timeline (each field set by exactly one sealed event) ───────────
    agreed_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    proof_sealed_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    shipped_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    delivered_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    inspection_ends_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    completed_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    cancelled_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    disputed_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    resolved_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # ── Deadline anchors the Tier-1 court watches ───────────────────────
    ship_deadline_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    # agreed_at + ship_within_hours — miss it and the deal tilts to buyer.

    # ── Linked dispute (nullable; one open dispute per deal) ────────────
    open_dispute_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    # ── Lifecycle ───────────────────────────────────────────────────────
    created_at: Mapped[float] = mapped_column(Float, default=utc_now)
    updated_at: Mapped[float] = mapped_column(Float, default=utc_now, onupdate=utc_now)

    __table_args__ = (
        Index("ix_bazar_deals_realm_state", "realm_id", "state"),
        Index("ix_bazar_deals_seller_state", "seller_herald_id", "state"),
        Index("ix_bazar_deals_buyer_state", "buyer_herald_id", "state"),
        Index("ix_bazar_deals_no", "realm_id", "deal_no", unique=True),
    )

    @property
    def is_terminal(self) -> bool:
        return self.state in (DealState.COMPLETED, DealState.CANCELLED, DealState.RESOLVED)

    @property
    def public_link(self) -> str:
        """The m00 funnel URL — what gets pasted into FB comments/WhatsApp."""
        return f"https://harmos.ai/d/{self.deal_id}"

    def inspection_remaining_s(self) -> Optional[float]:
        """Seconds left in the inspection window (drives m10 countdown)."""
        if self.inspection_ends_at is None:
            return None
        return max(0.0, self.inspection_ends_at - utc_now())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "deal_id": self.deal_id,
            "deal_no": self.deal_no,
            "realm_id": self.realm_id,
            "listing_id": self.listing_id,
            "seller_herald_id": self.seller_herald_id,
            "buyer_herald_id": self.buyer_herald_id,
            "price": self.price,
            "currency": self.currency,
            "price_usd_ref": self.price_usd_ref,
            "listing_type": self.listing_type,
            "inspection_hours": self.inspection_hours,
            "state": self.state,
            "is_terminal": self.is_terminal,
            "chain_head": self.chain_head,
            "chain_length": self.chain_length,
            "public_link": self.public_link,
            "agreed_at": self.agreed_at,
            "proof_sealed_at": self.proof_sealed_at,
            "shipped_at": self.shipped_at,
            "delivered_at": self.delivered_at,
            "inspection_ends_at": self.inspection_ends_at,
            "completed_at": self.completed_at,
            "created_at": self.created_at,
        }


class BazarSignerModel(Base):
    """A delegated Bazar event signer — Genesis-signed, G3-revocable.

    The delegation cert is stored as canonical JSON + signature; the
    public key is the DELEGATED key (not Genesis). Verification pins the
    Genesis root out-of-band and checks the delegation signature, key
    class, realm scope, validity window, and G3 bazar-plane revocation.
    """

    __tablename__ = "bazar_signers"

    key_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    public_key_hex: Mapped[str] = mapped_column(String(5184), nullable=False)
    key_class: Mapped[str] = mapped_column(String(8), nullable=False)
    realm_scope: Mapped[str] = mapped_column(String(128), nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    valid_from: Mapped[str] = mapped_column(String(40), nullable=False)
    valid_until: Mapped[str] = mapped_column(String(40), nullable=False)
    delegation_body_json: Mapped[str] = mapped_column(Text, nullable=False)
    delegation_signature_hex: Mapped[str] = mapped_column(String(9254), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="ACTIVE")
    created_at: Mapped[str] = mapped_column(Float, default=utc_now)


class BazarDealEventModel(Base):
    """One sealed leaf in a deal's merkle chain.

    ``leaf_hash = SHA-512(prev_leaf | event_type | canonical(payload) | ts)``.
    Verification walks the chain and recomputes — any edit, deletion, or
    reordering breaks every downstream hash. The Synod court reads ONLY
    these leaves as evidence; unsealed claims don't exist.
    """

    __tablename__ = "bazar_deal_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deal_id: Mapped[str] = mapped_column(String(128), index=True)
    realm_id: Mapped[str] = mapped_column(String(128), index=True)
    seq: Mapped[int] = mapped_column(Integer)  # 1-based position in the chain

    # ── What happened ───────────────────────────────────────────────────
    event_type: Mapped[str] = mapped_column(String(48), index=True)
    # agreed | terms_updated | proof_sealed | tracking_added | delivered |
    # confirmed | auto_completed | cancelled | dispute_opened | ruled | …
    actor_herald_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    # None = the engine itself (auto-complete, deadlines).
    actor_kind: Mapped[str] = mapped_column(String(16), default="herald")  # herald|engine|synod

    payload: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # ── The seal ────────────────────────────────────────────────────────
    prev_leaf_hash: Mapped[str] = mapped_column(String(128), default="")
    leaf_hash: Mapped[str] = mapped_column(String(128), index=True)

    # ── Signed envelope (stage 7c; NULL = legacy unsigned event) ────────
    envelope_version: Mapped[Optional[str]] = mapped_column(String(48), nullable=True)
    algorithm_id: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    digest_algorithm: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    key_class: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    key_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    actor_type: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    actor_assertion_digest: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    occurred_at: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    recorded_at: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    payload_digest: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    state_schema_version: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    old_state_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    new_state_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    signature_hex: Mapped[Optional[str]] = mapped_column(String(9254), nullable=True)

    created_at: Mapped[float] = mapped_column(Float, default=utc_now)

    __table_args__ = (
        Index("ix_bazar_deal_events_chain", "deal_id", "seq", unique=True),
        Index("ix_bazar_deal_events_type_ts", "event_type", "created_at"),
    )

    def verify(self) -> bool:
        """Recompute this leaf from its parts; True iff untampered."""
        import json as _json
        canonical = _json.dumps(self.payload or {}, sort_keys=True, separators=(",", ":"))
        return self.leaf_hash == merkle_leaf(
            self.prev_leaf_hash, self.event_type, canonical, self.created_at
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "deal_id": self.deal_id,
            "seq": self.seq,
            "event_type": self.event_type,
            "actor_herald_id": self.actor_herald_id,
            "actor_kind": self.actor_kind,
            "payload": self.payload,
            "prev_leaf_hash": self.prev_leaf_hash,
            "leaf_hash": self.leaf_hash,
            "created_at": self.created_at,
        }


class BazarDealMessageModel(Base):
    """In-deal chat — every message sealed as evidence on write.

    The m08 deal room renders these; the court reads them via their leaf
    hashes. Moderation cannot edit or delete — only a realm/platform
    moderation note can be APPENDED (which is itself a sealed event).
    """

    __tablename__ = "bazar_deal_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    message_id: Mapped[str] = mapped_column(String(128), unique=True,
                                            default=lambda: new_public_id("msg"))
    deal_id: Mapped[str] = mapped_column(String(128), index=True)
    realm_id: Mapped[str] = mapped_column(String(128), index=True)
    sender_herald_id: Mapped[str] = mapped_column(String(32), index=True)

    body: Mapped[str] = mapped_column(Text)
    body_sha256: Mapped[str] = mapped_column(String(128))
    leaf_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    # The deal-chain leaf that sealed this message (event_type=message).

    created_at: Mapped[float] = mapped_column(Float, default=utc_now)

    __table_args__ = (
        Index("ix_bazar_deal_messages_deal_ts", "deal_id", "created_at"),
    )

    def verify_body(self) -> bool:
        return self.body_sha256 == sha512_hex(self.body.encode("utf-8"))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "message_id": self.message_id,
            "deal_id": self.deal_id,
            "sender_herald_id": self.sender_herald_id,
            "body": self.body,
            "body_sha256": self.body_sha256,
            "leaf_hash": self.leaf_hash,
            "created_at": self.created_at,
        }


class BazarPaymentProofModel(Base, SealedEntityMixin):
    __seal_plane__ = "bazar"
    __seal_object_type__ = "BAZAR_PAYMENT_PROOF"

    def seal_realm_id(self) -> str:
        """Fall back to genesis realm when the row has none."""
        return str(self.realm_id) if self.realm_id else "rlm_bazar_genesis"
    """An uploaded payment proof — sealed, PII-masked, never the money.

    The file (receipt PDF, tx screenshot) goes to R2; this row keeps the
    content hash and a masked metadata projection (method, amount, last-4
    style hints only). Counterparties see that a sealed proof EXISTS and its
    hash — account details stay masked. The Synod opens the leaf only when a
    dispute demands it.
    """

    __tablename__ = "bazar_payment_proofs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    proof_id: Mapped[str] = mapped_column(String(128), unique=True,
                                          default=lambda: new_public_id("prf"))
    deal_id: Mapped[str] = mapped_column(String(128), index=True)
    realm_id: Mapped[str] = mapped_column(String(128), index=True)
    uploader_herald_id: Mapped[str] = mapped_column(String(32), index=True)

    method: Mapped[str] = mapped_column(String(16), default=PaymentMethod.WISE)
    amount: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    currency: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)

    r2_key: Mapped[str] = mapped_column(String(256))
    content_sha256: Mapped[str] = mapped_column(String(128), index=True)
    masked_meta: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    # {"sender_hint": "A*** M***", "ref_last4": "8249", "tx_network": "TRC20"}

    leaf_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    verified_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    # Verified = counterparty acknowledged the proof, not a payment rail
    # callback (Option A has none — honesty doctrine).

    created_at: Mapped[float] = mapped_column(Float, default=utc_now)

    __table_args__ = (
        Index("ix_bazar_payment_proofs_deal", "deal_id", "created_at"),
    )

    def to_dict(self, masked: bool = True) -> Dict[str, Any]:
        return {
            "proof_id": self.proof_id,
            "deal_id": self.deal_id,
            "method": self.method,
            "amount": self.amount,
            "currency": self.currency,
            "content_sha256": self.content_sha256,
            "masked_meta": self.masked_meta if masked else None,
            "leaf_hash": self.leaf_hash,
            "verified_at": self.verified_at,
            "created_at": self.created_at,
        }


# ==============================================================================
# SECTION 6: FULFILMENT — PHYSICAL TRACKING + DIGITAL SEALED DELIVERY
# ==============================================================================

class BazarShipmentModel(Base, SealedEntityMixin):
    __seal_plane__ = "bazar"
    __seal_object_type__ = "BAZAR_SHIPMENT"

    def seal_object_id(self) -> str:
        """Natural identity — PK is autoincrement id."""
        return self.shipment_id
    """Physical fulfilment — courier, tracking number, checkpoint timeline.

    ``checkpoints`` is the raw carrier timeline (AfterShip/17track post-pilot;
    manual seller updates in pilot — each manual update is a sealed event,
    and claiming "delivered" without carrier confirmation is exactly the
    fraud pattern the Tier-1 court is tuned to catch).
    """

    __tablename__ = "bazar_shipments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    shipment_id: Mapped[str] = mapped_column(String(128), unique=True,
                                             default=lambda: new_public_id("shp"))
    deal_id: Mapped[str] = mapped_column(String(128), index=True)
    realm_id: Mapped[str] = mapped_column(String(128), index=True)

    courier: Mapped[str] = mapped_column(String(128))        # dhl|fedex|ups|local|…
    tracking_no: Mapped[str] = mapped_column(String(128), index=True)
    courier_ref: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    # Provider-side tracking object id (AfterShip), when wired.

    status: Mapped[str] = mapped_column(String(24), default="label_created", index=True)
    # label_created | picked_up | in_transit | out_for_delivery | delivered | exception
    checkpoints: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    # [{"at": 1729…, "where": "Dubai hub", "status": "in_transit", "source": "carrier"|"seller"}]
    eta: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    delivered_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    delivered_source: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    # "carrier" = provider webhook; "seller_claim" = unverified, court-visible.

    created_at: Mapped[float] = mapped_column(Float, default=utc_now)
    updated_at: Mapped[float] = mapped_column(Float, default=utc_now, onupdate=utc_now)

    __table_args__ = (
        Index("ix_bazar_shipments_deal_status", "deal_id", "status"),
    )

    def add_checkpoint(self, where: str, status: str, source: str = "carrier") -> None:
        entry = {"at": utc_now(), "where": where, "status": status, "source": source}
        self.checkpoints = (self.checkpoints or []) + [entry]
        self.status = status

    def to_dict(self) -> Dict[str, Any]:
        return {
            "shipment_id": self.shipment_id,
            "deal_id": self.deal_id,
            "courier": self.courier,
            "tracking_no": self.tracking_no,
            "status": self.status,
            "checkpoints": self.checkpoints or [],
            "eta": self.eta,
            "delivered_at": self.delivered_at,
            "delivered_source": self.delivered_source,
            "created_at": self.created_at,
        }


class BazarDigitalDeliveryModel(Base, SealedEntityMixin):
    __seal_plane__ = "bazar"
    __seal_object_type__ = "BAZAR_DIGITAL_DELIVERY"

    def seal_object_id(self) -> str:
        """Natural identity — PK is autoincrement id."""
        return self.delivery_id
    """Digital fulfilment — the sealed delivery state of m10's violet panel.

    The artifact itself (file/link) is encrypted at rest in R2 with the
    buyer-visible key released only on seal. This row keeps the payload hash,
    delivery timestamp and the buyer's access confirmation. Silence inside
    the inspection window auto-completes (realm-configurable); a dead link
    is one tap to dispute with the hash as evidence.
    """

    __tablename__ = "bazar_digital_deliveries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    delivery_id: Mapped[str] = mapped_column(String(128), unique=True,
                                             default=lambda: new_public_id("dlv"))
    deal_id: Mapped[str] = mapped_column(String(128), index=True)
    realm_id: Mapped[str] = mapped_column(String(128), index=True)

    # ── Payload identity (never the payload itself in the DB) ───────────
    payload_kind: Mapped[str] = mapped_column(String(16), default="file")  # file|link
    payload_r2_key: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    payload_sha256: Mapped[str] = mapped_column(String(128), index=True)
    payload_label: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    # e.g. "ui-kit-pro-v2.zip" — display name only, not the bytes.
    payload_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # ── Sealed lifecycle ────────────────────────────────────────────────
    delivered_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    delivered_leaf_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    first_accessed_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confirmed_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    auto_completed: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[float] = mapped_column(Float, default=utc_now)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "delivery_id": self.delivery_id,
            "deal_id": self.deal_id,
            "payload_kind": self.payload_kind,
            "payload_sha256": self.payload_sha256,
            "payload_label": self.payload_label,
            "payload_bytes": self.payload_bytes,
            "delivered_at": self.delivered_at,
            "delivered_leaf_hash": self.delivered_leaf_hash,
            "confirmed_at": self.confirmed_at,
            "auto_completed": self.auto_completed,
        }


# ==============================================================================
# SECTION 7: THE AUTOMATED COURT — DISPUTES + SEALED RULINGS
# ==============================================================================

class BazarDisputeModel(Base, SealedEntityMixin):
    __seal_plane__ = "bazar"
    __seal_object_type__ = "BAZAR_DISPUTE"

    def seal_object_id(self) -> str:
        """PK is autoincrement id; the public identity is dispute_id."""
        return self.dispute_id
    """A dispute — the only way a deal stops moving forward.

    Tier flow (Phase-0 lock): Tier-1 state-machine rules first (~60-80%
    resolved here, instantly). Escalate to Tier-2 Synod when rules can't
    decide or value exceeds the realm threshold. Tier-3 is the deterministic
    public fallback with contested marks. No human arbiters exist; the
    platform's only hammer is moderation (access), never rulings.

    Bonds: each side stakes ``bond_amount`` (realm-configurable, default $5)
    at open. The loser's bond pays dispute costs; the winner's returns.
    """

    __tablename__ = "bazar_disputes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dispute_id: Mapped[str] = mapped_column(String(128), unique=True,
                                            default=lambda: new_public_id("dsp"))
    deal_id: Mapped[str] = mapped_column(String(128), index=True)
    realm_id: Mapped[str] = mapped_column(String(128), index=True)

    opened_by_herald_id: Mapped[str] = mapped_column(String(32), index=True)
    reason: Mapped[str] = mapped_column(String(128))
    # not_received | not_as_described | payment_missing | dead_payload |
    # seller_silent | buyer_silent | other
    statement: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # ── Court state ─────────────────────────────────────────────────────
    tier: Mapped[int] = mapped_column(Integer, default=DisputeTier.RULES, index=True)
    state: Mapped[str] = mapped_column(String(24), default=DisputeState.OPEN, index=True)
    rules_outcome: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    # Tier-1 result if decisive: "buyer"|"seller"|"cancel"|None (escalate).

    # ── Evidence manifest — sealed leaf hashes only, nothing else ───────
    evidence_leaves: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    # [{"leaf_hash": "…", "kind": "proof"|"tracking"|"message"|"photo"}]

    # ── Bonds ───────────────────────────────────────────────────────────
    bond_amount: Mapped[float] = mapped_column(Float, default=5.0)
    bond_buyer_staked: Mapped[bool] = mapped_column(Boolean, default=False)
    bond_seller_staked: Mapped[bool] = mapped_column(Boolean, default=False)

    # ── Value cap guardrail (auto-rulings never exceed it) ──────────────
    deal_value_usd_ref: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    within_auto_cap: Mapped[bool] = mapped_column(Boolean, default=True)

    # ── Lifecycle ───────────────────────────────────────────────────────
    opened_at: Mapped[float] = mapped_column(Float, default=utc_now)
    ruled_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    final_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    __table_args__ = (
        Index("ix_bazar_disputes_realm_state", "realm_id", "state"),
        Index("ix_bazar_disputes_tier_state", "tier", "state"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "dispute_id": self.dispute_id,
            "deal_id": self.deal_id,
            "realm_id": self.realm_id,
            "opened_by_herald_id": self.opened_by_herald_id,
            "reason": self.reason,
            "tier": self.tier,
            "state": self.state,
            "rules_outcome": self.rules_outcome,
            "evidence_leaves": self.evidence_leaves or [],
            "bond_amount": self.bond_amount,
            "within_auto_cap": self.within_auto_cap,
            "opened_at": self.opened_at,
            "ruled_at": self.ruled_at,
        }


class BazarDisputeRulingModel(Base, SealedEntityMixin):
    __seal_plane__ = "bazar"
    __seal_object_type__ = "BAZAR_DISPUTE_RULING"

    def seal_realm_id(self) -> str:
        """Fall back to genesis realm when the row has none."""
        return str(self.realm_id) if self.realm_id else "rlm_bazar_genesis"
    """A sealed ruling — the court speaks exactly once per deliberation.

    Ward votes are recorded with per-ward evidence citations; the
    deliberation transcript hash seals the Synod's reasoning. An appeal
    creates a NEW ruling row (``appeal_of`` chains them) with a freshly
    drawn ward composition — verdicts are never edited in place.
    """

    __tablename__ = "bazar_dispute_rulings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ruling_id: Mapped[str] = mapped_column(String(128), unique=True,
                                           default=lambda: new_public_id("rul"))
    dispute_id: Mapped[str] = mapped_column(String(128), index=True)
    deal_id: Mapped[str] = mapped_column(String(128), index=True)
    realm_id: Mapped[str] = mapped_column(String(128), index=True)
    tier: Mapped[int] = mapped_column(Integer)

    # ── The verdict ─────────────────────────────────────────────────────
    outcome: Mapped[str] = mapped_column(String(32))
    # buyer_favored | seller_favored | cancel_deal | contested (Tier-3)
    confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # 0-1
    quorum_size: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # ── Ward votes (Tier-2) — each vote cites evidence leaf hashes ──────
    ward_votes: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    # [{"ward": "W3", "vote": "buyer_favored", "cites": ["a71c…", "…"]}]
    transcript_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    # SHA-512 of the sealed deliberation transcript (stored in R2).

    # ── Effects applied (auditable) ─────────────────────────────────────
    verdict_deltas: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    # {"buyer": 0, "seller": -6} — applied via apply_verdict_delta only.
    bond_disposition: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    # buyer_keeps | seller_keeps | split | burned_to_costs

    # ── Appeal chain ────────────────────────────────────────────────────
    appeal_of: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    is_final: Mapped[bool] = mapped_column(Boolean, default=True)

    # ── The ruling's own seal ───────────────────────────────────────────
    ruling_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    created_at: Mapped[float] = mapped_column(Float, default=utc_now)

    def compute_ruling_hash(self) -> str:
        import json as _json
        canonical = _json.dumps({
            "dispute_id": self.dispute_id, "outcome": self.outcome,
            "confidence": self.confidence, "ward_votes": self.ward_votes,
            "verdict_deltas": self.verdict_deltas, "ts": self.created_at,
        }, sort_keys=True, separators=(",", ":"))
        return sha512_hex(canonical.encode("utf-8"))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ruling_id": self.ruling_id,
            "dispute_id": self.dispute_id,
            "deal_id": self.deal_id,
            "tier": self.tier,
            "outcome": self.outcome,
            "confidence": self.confidence,
            "quorum_size": self.quorum_size,
            "ward_votes": self.ward_votes or [],
            "transcript_hash": self.transcript_hash,
            "verdict_deltas": self.verdict_deltas,
            "bond_disposition": self.bond_disposition,
            "appeal_of": self.appeal_of,
            "is_final": self.is_final,
            "ruling_hash": self.ruling_hash,
            "created_at": self.created_at,
        }


# ==============================================================================
# SECTION 8: REPUTATION STAKES + GROWTH SURFACES
# ==============================================================================

class BazarVouchModel(Base, SealedEntityMixin):
    __seal_plane__ = "bazar"
    __seal_object_type__ = "BAZAR_VOUCH"

    def seal_object_id(self) -> str:
        """Natural identity — PK is autoincrement id."""
        return self.vouch_id
    """A vouch — one Herald staking their Verdict on a newcomer's word.

    Economics (Phase-0 lock): vouchee's first 3 deals clean → voucher +1.
    Vouchee loses a dispute inside the window → voucher −3. The asymmetry
    is deliberate: vouching must feel expensive, or it inflates into noise.
    """

    __tablename__ = "bazar_vouches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    vouch_id: Mapped[str] = mapped_column(String(128), unique=True,
                                          default=lambda: new_public_id("vch"))
    realm_id: Mapped[str] = mapped_column(String(128), index=True)  # where staked
    voucher_herald_id: Mapped[str] = mapped_column(String(32), index=True)
    vouchee_herald_id: Mapped[str] = mapped_column(String(32), index=True)

    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # sealed context
    note_sha256: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    status: Mapped[str] = mapped_column(String(16), default=VouchStatus.STAKED, index=True)
    window_deals: Mapped[int] = mapped_column(Integer, default=3)
    deals_observed: Mapped[int] = mapped_column(Integer, default=0)

    staked_at: Mapped[float] = mapped_column(Float, default=utc_now)
    resolved_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    outcome_delta: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # +1 | -3

    __table_args__ = (
        Index("ix_bazar_vouches_pair", "voucher_herald_id", "vouchee_herald_id", unique=True),
        Index("ix_bazar_vouches_vouchee_status", "vouchee_herald_id", "status"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "vouch_id": self.vouch_id,
            "realm_id": self.realm_id,
            "voucher_herald_id": self.voucher_herald_id,
            "vouchee_herald_id": self.vouchee_herald_id,
            "status": self.status,
            "deals_observed": self.deals_observed,
            "window_deals": self.window_deals,
            "staked_at": self.staked_at,
            "resolved_at": self.resolved_at,
            "outcome_delta": self.outcome_delta,
        }


class BazarWidgetModel(Base):
    """An embeddable Verdict badge — trust, exported (o21).

    One-line script tag renders a live badge anywhere on the web. Each
    impression/click is funnel telemetry: badge clicks → realm joins is the
    growth loop measured on the owner dashboard.
    """

    __tablename__ = "bazar_widgets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    widget_id: Mapped[str] = mapped_column(String(128), unique=True,
                                           default=lambda: new_public_id("wdg"))
    realm_id: Mapped[str] = mapped_column(String(128), index=True)
    herald_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    # None → realm-level badge; set → personal Verdict badge.

    kind: Mapped[str] = mapped_column(String(16), default="verdict")  # verdict|seal|realm
    theme: Mapped[str] = mapped_column(String(16), default="dark")    # dark|light
    size: Mapped[str] = mapped_column(String(16), default="compact")  # compact|full

    embed_key: Mapped[str] = mapped_column(String(128), unique=True, index=True,
                                           default=lambda: secrets.token_urlsafe(16))
    click_count: Mapped[int] = mapped_column(Integer, default=0)
    view_count: Mapped[int] = mapped_column(Integer, default=0)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[float] = mapped_column(Float, default=utc_now)

    @property
    def embed_snippet(self) -> str:
        return (f'<script src="https://harmos.ai/w/verdict.js" '
                f'data-key="{self.embed_key}"></script>')

    def to_dict(self) -> Dict[str, Any]:
        return {
            "widget_id": self.widget_id,
            "realm_id": self.realm_id,
            "herald_id": self.herald_id,
            "kind": self.kind,
            "theme": self.theme,
            "size": self.size,
            "embed_key": self.embed_key,
            "embed_snippet": self.embed_snippet,
            "click_count": self.click_count,
            "view_count": self.view_count,
            "is_active": self.is_active,
        }


class BazarNotificationPrefModel(Base):
    """Per-herald notification preferences (m15).

    Pilot default: WhatsApp, deal events only — every notification is a cost
    under the bootstrap doctrine, so the default set is deliberately narrow
    (state changes, dispute events, rulings). Marketing-style notifications
    do not exist and will not be added.
    """

    __tablename__ = "bazar_notification_prefs"

    herald_id: Mapped[str] = mapped_column(String(32), primary_key=True)

    channel: Mapped[str] = mapped_column(String(16), default="whatsapp")  # whatsapp|email|none
    events: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    # {"deal_state": true, "messages": true, "disputes": true, "marketing": false}

    quiet_hours: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    # {"start": "23:00", "end": "07:00", "tz": "Asia/Karachi"}

    display_currency: Mapped[str] = mapped_column(String(3), default="USD")
    locale: Mapped[str] = mapped_column(String(8), default="en")

    updated_at: Mapped[float] = mapped_column(Float, default=utc_now, onupdate=utc_now)

    DEFAULT_EVENTS: Dict[str, bool] = {
        "deal_state": True,
        "messages": True,
        "disputes": True,
        "rulings": True,
        "vouches": True,
        "marketing": False,
    }

    def wants(self, event: str) -> bool:
        prefs = dict(self.DEFAULT_EVENTS)
        prefs.update(self.events or {})
        return self.channel != "none" and bool(prefs.get(event, True))

    def to_dict(self) -> Dict[str, Any]:
        prefs = dict(self.DEFAULT_EVENTS)
        prefs.update(self.events or {})
        return {
            "herald_id": self.herald_id,
            "channel": self.channel,
            "events": prefs,
            "quiet_hours": self.quiet_hours,
            "display_currency": self.display_currency,
            "locale": self.locale,
        }


# ==============================================================================
# SECTION 12b: NOTIFICATION OUTBOX (DROP 6) — the chain's voice, sealed
# ==============================================================================

class BazarNotificationModel(Base):
    """One outbound signal to one herald about one sealed deal leaf.

    The outbox is the dispatcher's memory and its evidence:

    * Every decision is a row — SENT, QUEUED (pending/deferred), FAILED,
      or DROPPED. Silence is recorded with its reason, never invisible.
    * Each herald's rows form their own hash chain
      (``content_hash = SHA-512(prev | herald | event | body | ts)``).
      The deal chain proves what happened; this chain proves what the
      herald was TOLD. Two chains, two truths, cross-checkable.
    * ``receipt`` carries the provider's answer — or ``{"echo": true}``
      while the pilot runs on the dev sender. The last mile's honesty
      lives in that field until Key Day.
    """

    __tablename__ = "bazar_notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    notification_id: Mapped[str] = mapped_column(String(32), unique=True,
                                                 index=True)

    herald_id: Mapped[str] = mapped_column(String(32), index=True)
    deal_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True,
                                                   index=True)

    # ── What it was about ───────────────────────────────────────────────
    event_type: Mapped[str] = mapped_column(String(48), index=True)
    pref_key: Mapped[str] = mapped_column(String(16), default="deal_state")
    channel: Mapped[str] = mapped_column(String(16), default="whatsapp")
    body: Mapped[str] = mapped_column(Text, default="")

    # ── Delivery ────────────────────────────────────────────────────────
    # pending → sent | deferred (quiet) → sent | failed (attempts out)
    # dropped = prefs refused — terminal, recorded with the same dignity
    status: Mapped[str] = mapped_column(String(16), default="pending",
                                        index=True)
    deliver_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True,
                                                        index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    receipt: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # ── The herald-chain seal ───────────────────────────────────────────
    prev_hash: Mapped[str] = mapped_column(String(128), default="")
    content_hash: Mapped[str] = mapped_column(String(128), index=True)

    created_at: Mapped[float] = mapped_column(Float, default=utc_now)
    sent_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    __table_args__ = (
        Index("ix_bazar_notifications_herald_id_id", "herald_id", "id"),
        Index("ix_bazar_notifications_due", "status", "deliver_at"),
    )

    def verify(self) -> bool:
        """Recompute this row's seal from its parts; True iff untampered."""
        raw = (f"{self.prev_hash}|{self.herald_id}|{self.event_type}|"
               f"{self.body}|{self.created_at:.6f}")
        return hashlib.sha512(raw.encode("utf-8")).hexdigest() == \
            self.content_hash

    def to_dict(self) -> Dict[str, Any]:
        return {
            "notification_id": self.notification_id,
            "deal_id": self.deal_id,
            "event_type": self.event_type,
            "pref_key": self.pref_key,
            "channel": self.channel,
            "body": self.body,
            "status": self.status,
            "deliver_at": self.deliver_at,
            "attempts": self.attempts,
            "last_error": self.last_error,
            "receipt": self.receipt,
            "content_hash": self.content_hash,
            "created_at": self.created_at,
            "sent_at": self.sent_at,
        }


# ==============================================================================
# SECTION 13: MODERATION FLAGS (DROP 4) — the ward layer's observations
# ==============================================================================

class BazarModerationFlagModel(Base, SealedEntityMixin):
    __seal_plane__ = "bazar"
    __seal_object_type__ = "BAZAR_MODERATION_FLAG"

    def seal_realm_id(self) -> str:
        """Fall back to genesis realm when the row has none."""
        return str(self.realm_id) if self.realm_id else "rlm_bazar_genesis"
    """A moderation flag — one durable, deduplicated observation about a
    herald, raised by the ward layer (court hook, engine) or the
    sentinel, acted on by the sovereign operator EXACTLY once.

    A flag is not a punishment: it is a file a human opens. Acting on it
    routes to real access mechanics (suspend the passport, close a
    roster row, or just record a note) — never to a Verdict, which
    remains chain-derived and untouchable by moderation.

    Dedupe contract: ``dedupe_key`` identifies the pattern-instance
    (``category:herald_id`` for accumulating patterns, plus a scope for
    per-ruling signals). While a file with that key is OPEN, repeats
    MERGE into it — severity ratchets up, evidence accumulates,
    ``raise_count`` climbs — instead of flooding the console. Once
    resolved, a recurrence opens a fresh file; the resolution history
    IS the audit trail.
    """

    __tablename__ = "bazar_moderation_flags"

    # ── Identity ────────────────────────────────────────────────────────
    flag_id: Mapped[str] = mapped_column(
        String(40), primary_key=True,
        default=lambda: new_public_id("flg"))

    # ── Subject + scope ─────────────────────────────────────────────────
    herald_id: Mapped[str] = mapped_column(String(32), index=True)
    # NULL = platform-scoped (no roster row to close; the passport-level
    # hammer applies). Set when the observation is tied to a realm.
    realm_id: Mapped[Optional[str]] = mapped_column(
        String(128), nullable=True, index=True)

    # ── The observation ─────────────────────────────────────────────────
    raised_by: Mapped[str] = mapped_column(String(40), default="engine")
    # "court" | "engine" | "ward:<name>" | "sentinel" — attribution,
    # not auth; recorded verbatim so the audit trail shows which eye saw.
    category: Mapped[str] = mapped_column(String(32), index=True)
    severity: Mapped[str] = mapped_column(String(16), default="medium",
                                          index=True)
    status: Mapped[str] = mapped_column(String(16), default="open",
                                        index=True)
    summary: Mapped[str] = mapped_column(Text)
    evidence: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    # [{"kind": "ruling"|"dispute"|"deal"|"counter", "ref": str,
    #   "note": str?}, ...] — structured refs, never free-text claims.

    # ── Dedupe ──────────────────────────────────────────────────────────
    dedupe_key: Mapped[str] = mapped_column(String(160), index=True)
    raise_count: Mapped[int] = mapped_column(Integer, default=1)

    # ── Resolution (exactly once; a resolved flag never reopens) ────────
    resolution_action: Mapped[Optional[str]] = mapped_column(
        String(32), nullable=True)
    resolution_reason: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True)
    resolved_by: Mapped[Optional[str]] = mapped_column(
        String(32), nullable=True)
    resolved_at: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True)

    # ── Lifecycle ───────────────────────────────────────────────────────
    created_at: Mapped[float] = mapped_column(Float, default=utc_now)
    updated_at: Mapped[float] = mapped_column(Float, default=utc_now,
                                              onupdate=utc_now)

    __table_args__ = (
        Index("ix_bazar_flags_status_severity", "status", "severity"),
        Index("ix_bazar_flags_herald_status", "herald_id", "status"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "flag_id": self.flag_id,
            "herald_id": self.herald_id,
            "realm_id": self.realm_id,
            "raised_by": self.raised_by,
            "category": self.category,
            "severity": self.severity,
            "status": self.status,
            "summary": self.summary,
            "evidence": list(self.evidence or []),
            "raise_count": self.raise_count,
            "dedupe_key": self.dedupe_key,
            "resolution_action": self.resolution_action,
            "resolution_reason": self.resolution_reason,
            "resolved_by": self.resolved_by,
            "resolved_at": self.resolved_at,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


# ==============================================================================
# REGISTRY
# ==============================================================================

__all__ = [
    "BazarRealmModel",
    "BazarRealmMemberModel",
    "BazarHeraldModel",
    "BazarOtpCodeModel",
    "BazarSessionModel",
    "BazarListingModel",
    "BazarListingPhotoModel",
    "BazarDealModel",
    "BazarDealEventModel",
    "BazarDealMessageModel",
    "BazarPaymentProofModel",
    "BazarShipmentModel",
    "BazarDigitalDeliveryModel",
    "BazarDisputeModel",
    "BazarDisputeRulingModel",
    "BazarVouchModel",
    "BazarWidgetModel",
    "BazarNotificationPrefModel",
    "BazarModerationFlagModel",
    # Vocabularies
    "RealmType", "RealmStatus", "MemberRole", "HeraldTier", "HeraldStatus",
    "ListingType", "ListingStatus", "DealState", "DisputeTier", "DisputeState",
    "PaymentMethod", "VouchStatus",
    # Helpers
    "utc_now", "new_public_id", "new_herald_id", "sha512_hex", "merkle_leaf",
]
