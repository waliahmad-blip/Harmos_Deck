# -*- coding: utf-8 -*-
"""Harmos Bazar API Schemas — Request/Response Contracts (Phases 1-6).

Pydantic v2 contracts for every Bazar endpoint. Conventions:

* ``*In`` models validate and normalise inbound payloads (strict, defensive).
* ``*Out`` models shape outbound responses (never leak PII or secrets).
* Money floats are normalised to 2dp at the boundary; USD reference values
  carry ``*_usd_ref`` suffixes and are computed server-side from Frankfurter
  rates — clients never supply them.
* Every response that represents sealed state carries the seal metadata
  (leaf_hash / chain_head) so clients can render the seal honestly.

Phone numbers are E.164. Currencies are ISO-4217 (or "USDT"/"USDC" for the
crypto rail). Country codes are ISO-3166 alpha-2. Timestamps are epoch
seconds floats everywhere (identity-plane convention).

USPTO Patent #63/915,788
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

# ------------------------------------------------------------------------------
# Shared primitives
# ------------------------------------------------------------------------------

E164_RE = re.compile(r"^\+[1-9]\d{7,14}$")
HERALD_ID_RE = re.compile(r"^HLD-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z]{2}$")
CURRENCIES = {
    # 20 fiat — ISO-4217 (PKR locked in by founder decree, phase 17)
    "USD", "EUR", "GBP", "PKR", "AED", "SAR", "INR", "BDT", "TRY", "NGN",
    "BRL", "JPY", "KRW", "CAD", "AUD", "CHF", "CNY", "EGP", "MYR", "IDR",
    # 10 crypto tokens — ticker symbols, not ISO codes
    "USDT", "USDC", "BTC", "ETH", "BNB", "SOL", "XRP", "ADA", "DOGE", "TRX",
}
PAYMENT_METHODS = {
    # Unified 17-rail global set (phase 17). Harmos never touches money —
    # these are labels the parties agree on, sealed into the deal terms.
    "bank_transfer", "cash", "card", "paypal", "wise", "payoneer",
    "crypto", "jazzcash", "easypaisa", "upi", "alipay", "wechat_pay",
    "venmo", "zelle", "revolut", "western_union", "other",
}
# Legacy spellings accepted at the boundary and normalised to the canonical
# rail above, so sealed history ("bank") stays readable while new writes use
# the unified vocabulary. The chain is never rewritten — aliases only shape
# NEW input.
_METHOD_ALIASES = {
    "bank": "bank_transfer",
    "wire": "bank_transfer",
    "bank-wire": "bank_transfer",
    "westernunion": "western_union",
    "wechat": "wechat_pay",
}
LISTING_TYPES = {"physical", "digital", "service"}
REALM_TYPES = {"p2p", "b2c", "b2b"}
DISPUTE_REASONS = {
    "not_received", "not_as_described", "payment_missing", "dead_payload",
    "seller_silent", "buyer_silent", "other",
}

# OFAC comprehensively-sanctioned regions — excluded at signup and listing
# time (Phase-0 lock: the ONLY hard exclusion in a country-agnostic design).
OFAC_BLOCKED = {"IR", "KP", "CU", "SY", "RU", "BY"}


def _norm_currency(v: str) -> str:
    v = v.strip().upper()
    if v not in CURRENCIES:
        raise ValueError(f"unsupported currency: {v}")
    return v


def _norm_method(v: str) -> str:
    """Normalise a payment rail label against the unified 17-method set."""
    v = v.strip().lower().replace(" ", "_")
    v = _METHOD_ALIASES.get(v, v)
    if v not in PAYMENT_METHODS:
        raise ValueError(f"unknown payment method: {v}")
    return v


# Country display names → ISO-3166 alpha-2. The column is String(2), so the
# boundary translates names; unknown names are rejected with a clear error
# instead of being truncated into a lie. OFAC-blocked names resolve to their
# blocked code and are refused by the same ``region_not_supported`` path.
COUNTRY_NAME_TO_ISO = {
    "AFGHANISTAN": "AF", "ALBANIA": "AL", "ALGERIA": "DZ", "ARGENTINA": "AR",
    "ARMENIA": "AM", "AUSTRALIA": "AU", "AUSTRIA": "AT", "AZERBAIJAN": "AZ",
    "BAHRAIN": "BH", "BANGLADESH": "BD", "BELARUS": "BY", "BELGIUM": "BE",
    "BOLIVIA": "BO", "BOSNIA": "BA", "BOSNIA AND HERZEGOVINA": "BA",
    "BRAZIL": "BR", "BRUNEI": "BN", "BULGARIA": "BG", "CAMBODIA": "KH",
    "CAMEROON": "CM", "CANADA": "CA", "CHILE": "CL", "CHINA": "CN",
    "COLOMBIA": "CO", "COSTA RICA": "CR", "CROATIA": "HR", "CUBA": "CU",
    "CYPRUS": "CY", "CZECHIA": "CZ", "CZECH REPUBLIC": "CZ",
    "DENMARK": "DK", "DOMINICAN REPUBLIC": "DO", "ECUADOR": "EC",
    "EGYPT": "EG", "EL SALVADOR": "SV", "ESTONIA": "EE", "ETHIOPIA": "ET",
    "FINLAND": "FI", "FRANCE": "FR", "GEORGIA": "GE", "GERMANY": "DE",
    "GHANA": "GH", "GREECE": "GR", "GUATEMALA": "GT", "HONDURAS": "HN",
    "HONG KONG": "HK", "HUNGARY": "HU", "ICELAND": "IS", "INDIA": "IN",
    "INDONESIA": "ID", "IRAN": "IR", "IRAQ": "IQ", "IRELAND": "IE",
    "ISRAEL": "IL", "ITALY": "IT", "JAMAICA": "JM", "JAPAN": "JP",
    "JORDAN": "JO", "KAZAKHSTAN": "KZ", "KENYA": "KE", "KUWAIT": "KW",
    "KYRGYZSTAN": "KG", "LAOS": "LA", "LATVIA": "LV", "LEBANON": "LB",
    "LIBYA": "LY", "LITHUANIA": "LT", "LUXEMBOURG": "LU", "MALAYSIA": "MY",
    "MALDIVES": "MV", "MEXICO": "MX", "MOROCCO": "MA", "MOZAMBIQUE": "MZ",
    "MYANMAR": "MM", "NEPAL": "NP", "NETHERLANDS": "NL", "NEW ZEALAND": "NZ",
    "NIGERIA": "NG", "NORTH KOREA": "KP", "NORTH MACEDONIA": "MK",
    "NORWAY": "NO", "OMAN": "OM", "PAKISTAN": "PK", "PALESTINE": "PS",
    "PANAMA": "PA", "PARAGUAY": "PY", "PERU": "PE", "PHILIPPINES": "PH",
    "POLAND": "PL", "PORTUGAL": "PT", "QATAR": "QA", "ROMANIA": "RO",
    "RUSSIA": "RU", "RUSSIAN FEDERATION": "RU", "SAUDI ARABIA": "SA",
    "SENEGAL": "SN", "SERBIA": "RS", "SINGAPORE": "SG", "SLOVAKIA": "SK",
    "SLOVENIA": "SI", "SOMALIA": "SO", "SOUTH AFRICA": "ZA",
    "SOUTH KOREA": "KR", "KOREA": "KR", "SPAIN": "ES", "SRI LANKA": "LK",
    "SUDAN": "SD", "SWEDEN": "SE", "SWITZERLAND": "CH", "SYRIA": "SY",
    "TAIWAN": "TW", "TAJIKISTAN": "TJ", "TANZANIA": "TZ", "THAILAND": "TH",
    "TUNISIA": "TN", "TURKEY": "TR", "TURKIYE": "TR", "TURKMENISTAN": "TM",
    "UGANDA": "UG", "UKRAINE": "UA", "UNITED ARAB EMIRATES": "AE",
    "UAE": "AE", "UNITED KINGDOM": "GB", "UK": "GB", "GREAT BRITAIN": "GB",
    "UNITED STATES": "US", "USA": "US", "US": "US", "AMERICA": "US",
    "URUGUAY": "UY", "UZBEKISTAN": "UZ", "VENEZUELA": "VE",
    "VIETNAM": "VN", "VIET NAM": "VN", "YEMEN": "YE", "ZAMBIA": "ZM",
    "ZIMBABWE": "ZW",
}


def _norm_country(v: str) -> str:
    """Accept an ISO-3166 alpha-2 code OR a common country display name;
    always return the alpha-2 code. OFAC-blocked regions refused either way."""
    v = (v or "").strip()
    if not v:
        return "XX"
    if len(v) == 2 and v.isalpha():
        code = v.upper()
    else:
        code = COUNTRY_NAME_TO_ISO.get(v.upper())
        if code is None:
            raise ValueError(
                "unknown country — use an ISO-3166 alpha-2 code (e.g. PK)")
    if code in OFAC_BLOCKED:
        raise ValueError("region_not_supported")
    return code


# ------------------------------------------------------------------------------
# Auth — WhatsApp OTP (m02 / m03)
# ------------------------------------------------------------------------------

class OtpRequestIn(BaseModel):
    """POST /v1/bazar/auth/otp — send a seal code via WhatsApp."""
    phone_e164: str = Field(..., min_length=8, max_length=16)
    country_hint: str = Field(default="XX", min_length=2, max_length=2)

    @field_validator("phone_e164")
    @classmethod
    def _e164(cls, v: str) -> str:
        v = v.replace(" ", "").replace("-", "")
        if not E164_RE.match(v):
            raise ValueError("phone must be E.164 (e.g. +923001234567)")
        return v

    @field_validator("country_hint")
    @classmethod
    def _country(cls, v: str) -> str:
        v = v.strip().upper()
        if v in OFAC_BLOCKED:
            raise ValueError("region_not_supported")
        return v


class OtpRequestOut(BaseModel):
    challenge_id: int
    channel: str = "whatsapp"
    expires_in_s: int = 300
    resend_after_s: int = 30
    dev_note: Optional[str] = None  # test-number hints in dev only


class OtpVerifyIn(BaseModel):
    """POST /v1/bazar/auth/otp/verify — redeem a code for a session."""
    phone_e164: str
    code: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")


class SessionOut(BaseModel):
    """Returned on successful verify — the Herald's session token."""
    access_token: str
    token_type: str = "bearer"
    expires_in_s: int
    herald: "HeraldOut"
    is_new_herald: bool = False  # True → client routes to m04 profile setup


# ------------------------------------------------------------------------------
# Herald identity (m04 / m13 / m14)
# ------------------------------------------------------------------------------

class HeraldProfileIn(BaseModel):
    """PUT /v1/bazar/herald/profile — forge or update the public persona."""
    display_name: str = Field(..., min_length=2, max_length=64)
    trade_focus: Optional[List[str]] = Field(default=None, max_length=6)
    bio: Optional[str] = Field(default=None, max_length=500)
    display_currency: str = "USD"
    locale: str = Field(default="en", max_length=8)

    @field_validator("display_currency")
    @classmethod
    def _cur(cls, v: str) -> str:
        return _norm_currency(v)

    @field_validator("trade_focus")
    @classmethod
    def _focus(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is None:
            return v
        return [t.strip().lower()[:32] for t in v if t.strip()][:6]


class HeraldOut(BaseModel):
    """The public passport projection — what counterparties see."""
    herald_id: str
    display_name: str
    verdict: int
    tier: int
    sealed_deals: int
    disputes_lost: int
    kept_word_pct: float
    vouches_received: int
    country_hint: str
    display_currency: str
    member_since: float
    avatar_url: Optional[str] = None
    realm_stamps: List[Dict[str, Any]] = Field(default_factory=list)
    # [{"realm": "Harmos Bazar", "slug": "bazar", "deals": 61}] — m13 stamps


class HeraldMeOut(HeraldOut):
    """Own profile — adds private fields the passport never shows."""
    phone_e164: str
    seals_used_this_month: int = 0
    free_seals_per_month: int = 5
    notification_channel: str = "whatsapp"


class VouchIn(BaseModel):
    """POST /v1/bazar/heralds/{id}/vouch — stake your Verdict (m14)."""
    vouchee_herald_id: str
    note: Optional[str] = Field(default=None, max_length=500)


class VouchOut(BaseModel):
    vouch_id: str
    voucher_herald_id: str
    vouchee_herald_id: str
    status: str
    window_deals: int
    deals_observed: int
    staked_at: float
    outcome_delta: Optional[int] = None


# ------------------------------------------------------------------------------
# Listings (m05 / m06 / m07)
# ------------------------------------------------------------------------------

class ListingCreateIn(BaseModel):
    """POST /v1/bazar/listings — create (draft) then publish."""
    title: str = Field(..., min_length=4, max_length=200)
    description: Optional[str] = Field(default=None, max_length=5000)
    category: Optional[str] = Field(default=None, max_length=64)
    listing_type: Literal["physical", "digital", "service"] = "physical"
    price: float = Field(..., gt=0)
    currency: str = "USD"
    country: str = Field(default="XX", min_length=2, max_length=56)
    city: Optional[str] = Field(default=None, max_length=128)
    ships_worldwide: bool = True
    inspection_hours: Optional[int] = Field(default=None, ge=24, le=720)
    accepted_methods: Optional[List[str]] = None

    @field_validator("currency")
    @classmethod
    def _cur(cls, v: str) -> str:
        return _norm_currency(v)

    @field_validator("country")
    @classmethod
    def _country(cls, v: str) -> str:
        return _norm_country(v)

    @field_validator("accepted_methods")
    @classmethod
    def _methods(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is None:
            return v
        return sorted({_norm_method(m) for m in v})


class PolishListingIn(BaseModel):
    """POST /v1/bazar/listings/polish — paste raw marketplace text, receive
    a reviewed draft. The model proposes; the seller disposes. Nothing in
    the response is published or sealed until the seller submits the real
    listing form."""
    raw_text: str = Field(..., min_length=4, max_length=8000)


class PolishListingOut(BaseModel):
    """The reviewed-draft projection — fields the model proposed, plus the
    model's own name so the UI labels the draft honestly."""
    ok: bool = True
    title: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    listing_type: Optional[str] = None
    model: str
    polished_at: float


class ListingUpdateIn(BaseModel):
    """PATCH /v1/bazar/listings/{id} — bumps version + reseals manifest."""
    title: Optional[str] = Field(default=None, min_length=4, max_length=200)
    description: Optional[str] = Field(default=None, max_length=5000)
    category: Optional[str] = None
    price: Optional[float] = Field(default=None, gt=0)
    currency: Optional[str] = None
    inspection_hours: Optional[int] = Field(default=None, ge=24, le=720)
    accepted_methods: Optional[List[str]] = None

    @field_validator("currency")
    @classmethod
    def _cur(cls, v: Optional[str]) -> Optional[str]:
        return _norm_currency(v) if v else v

    @field_validator("accepted_methods")
    @classmethod
    def _methods(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        # phase 17 deep-audit catch: PATCH seals edits into the manifest,
        # so the edit boundary validates rails exactly like create does.
        if v is None:
            return v
        return sorted({_norm_method(m) for m in v})


class PhotoOut(BaseModel):
    r2_key: str
    content_sha256: str
    byte_size: int
    mime: str
    width: Optional[int] = None
    height: Optional[int] = None
    position: int = 0
    url: Optional[str] = None  # signed URL minted at response time


class ListingOut(BaseModel):
    listing_id: str
    realm_id: str
    seller_herald_id: str
    title: str
    description: Optional[str]
    category: Optional[str]
    listing_type: str
    price: float
    currency: str
    fx_ref: Optional[Dict[str, Any]] = None
    country: str
    city: Optional[str]
    ships_worldwide: bool
    inspection_hours: Optional[int]
    accepted_methods: Optional[List[str]]
    version: int
    manifest_hash: Optional[str]
    status: str
    photos: List[PhotoOut] = Field(default_factory=list)
    created_at: float
    published_at: Optional[float] = None


class ListingCardOut(BaseModel):
    """Compact projection for browse grids / conveyor (m05)."""
    listing_id: str
    title: str
    price: float
    currency: str
    listing_type: str
    country: str
    status: str
    cover_photo: Optional[PhotoOut] = None
    seller_verdict: int
    seller_display_name: str


class ListingSearchIn(BaseModel):
    """GET /v1/bazar/listings query params."""
    q: Optional[str] = Field(default=None, max_length=200)
    category: Optional[str] = None
    listing_type: Optional[Literal["physical", "digital", "service"]] = None
    currency: Optional[str] = None
    min_price: Optional[float] = Field(default=None, ge=0)
    max_price: Optional[float] = Field(default=None, ge=0)
    realm_slug: Optional[str] = None
    cursor: Optional[str] = None
    limit: int = Field(default=24, ge=1, le=100)


class ListingSearchOut(BaseModel):
    items: List[ListingCardOut]
    next_cursor: Optional[str] = None
    total_estimate: Optional[int] = None


# ------------------------------------------------------------------------------
# Deals (m00 / m08 / m09 / m10 / m11)
# ------------------------------------------------------------------------------

class DealOpenIn(BaseModel):
    """POST /v1/bazar/deals — open a sealed deal room against a listing.

    The buyer opens; the seller agrees. Terms snapshot is taken from the
    listing at open time; any seller edit afterwards bumps the listing
    version without touching this deal's sealed terms.
    """
    listing_id: str
    payment_method: Optional[str] = None
    terms_notes: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("payment_method")
    @classmethod
    def _method(cls, v: Optional[str]) -> Optional[str]:
        return _norm_method(v) if v else v


class DealTermsIn(BaseModel):
    """POST /v1/bazar/deals/{id}/terms — counter-proposal BEFORE agree.

    Either party may propose; both must explicitly agree for the deal to
    leave DRAFT. Each proposal is a sealed event (negotiation is evidence).
    """
    price: Optional[float] = Field(default=None, gt=0)
    currency: Optional[str] = None
    inspection_hours: Optional[int] = Field(default=None, ge=24, le=720)
    ship_within_hours: Optional[int] = Field(default=None, ge=12, le=336)
    notes: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("currency")
    @classmethod
    def _cur(cls, v: Optional[str]) -> Optional[str]:
        return _norm_currency(v) if v else v


class DealEventOut(BaseModel):
    seq: int
    event_type: str
    actor_herald_id: Optional[str]
    actor_kind: str
    payload: Optional[Dict[str, Any]]
    prev_leaf_hash: str
    leaf_hash: str
    created_at: float


class DealOut(BaseModel):
    deal_id: str
    deal_no: int
    realm_id: str
    listing_id: str
    seller_herald_id: str
    buyer_herald_id: str
    price: float
    currency: str
    price_usd_ref: Optional[float]
    listing_type: str
    inspection_hours: int
    state: str
    is_terminal: bool
    chain_head: Optional[str]
    chain_length: int
    public_link: str
    agreed_at: Optional[float] = None
    proof_sealed_at: Optional[float] = None
    shipped_at: Optional[float] = None
    delivered_at: Optional[float] = None
    inspection_ends_at: Optional[float] = None
    inspection_remaining_s: Optional[float] = None
    completed_at: Optional[float] = None
    created_at: float
    # Hydrated relations (optional at the router's discretion)
    listing: Optional[ListingCardOut] = None
    seller: Optional[HeraldOut] = None
    buyer: Optional[HeraldOut] = None
    events: List[DealEventOut] = Field(default_factory=list)


class DealCardOut(BaseModel):
    """Compact projection for My Deals (m11)."""
    deal_id: str
    deal_no: int
    title: str
    price: float
    currency: str
    state: str
    state_label: str           # "AWAITING SHIPMENT", "IN TRANSIT · 71H LEFT"
    counterparty_name: str
    counterparty_verdict: int
    my_role: Literal["buyer", "seller"]
    updated_at: float


class DealLinkPreviewOut(BaseModel):
    """GET /v1/bazar/d/{deal_id}/preview — the m00 funnel payload.

    Public, unauthenticated, deliberately minimal: enough for a stranger to
    trust the invite, nothing that leaks either party's PII.
    """
    deal_id: str
    title: str
    price: float
    currency: str
    listing_type: str
    realm_name: str
    realm_slug: str
    seller_display_name: str
    seller_verdict: int
    seller_sealed_deals: int
    seller_disputes_lost: int
    state: str  # only "draft"/"agreed" links are joinable


class PaymentProofIn(BaseModel):
    """POST /v1/bazar/deals/{id}/proof — seal a payment proof (m09).

    The file upload itself is a two-step R2 flow: client requests a signed
    PUT URL (``UploadUrlIn``), uploads bytes, then seals with the returned
    ``content_sha256`` so the server never proxies the bytes.
    """
    method: str
    amount: Optional[float] = Field(default=None, gt=0)
    currency: Optional[str] = None
    r2_key: str = Field(..., max_length=256)
    content_sha256: str = Field(..., min_length=64, max_length=64)
    masked_meta: Optional[Dict[str, str]] = None
    # {"sender_hint": "A*** M***", "ref_last4": "8249"} — client-masked,
    # server re-validates the masking shape before persisting.

    @field_validator("method")
    @classmethod
    def _method(cls, v: str) -> str:
        return _norm_method(v)

    @field_validator("currency")
    @classmethod
    def _cur(cls, v: Optional[str]) -> Optional[str]:
        return _norm_currency(v) if v else v


class PaymentProofOut(BaseModel):
    proof_id: str
    deal_id: str
    method: str
    amount: Optional[float]
    currency: Optional[str]
    content_sha256: str
    masked_meta: Optional[Dict[str, str]]
    leaf_hash: Optional[str]
    verified_at: Optional[float]
    created_at: float


class UploadUrlIn(BaseModel):
    """POST /v1/bazar/uploads/sign — mint a signed R2 PUT URL."""
    filename: str = Field(..., max_length=200)
    mime: str = Field(..., max_length=64)
    byte_size: int = Field(..., gt=0, le=25 * 1024 * 1024)  # 25MB ceiling
    purpose: Literal["listing_photo", "payment_proof", "avatar", "digital_payload"]


class UploadUrlOut(BaseModel):
    upload_url: str
    r2_key: str
    expires_in_s: int = 900
    required_headers: Dict[str, str] = Field(default_factory=dict)


class ShipmentIn(BaseModel):
    """POST /v1/bazar/deals/{id}/shipment — seller adds tracking (m10)."""
    courier: str = Field(..., min_length=2, max_length=64)
    tracking_no: str = Field(..., min_length=4, max_length=128)


class ShipmentOut(BaseModel):
    shipment_id: str
    deal_id: str
    courier: str
    tracking_no: str
    status: str
    checkpoints: List[Dict[str, Any]] = Field(default_factory=list)
    eta: Optional[float] = None
    delivered_at: Optional[float] = None
    delivered_source: Optional[str] = None


class DigitalDeliveryIn(BaseModel):
    """POST /v1/bazar/deals/{id}/deliver-digital — seller seals payload."""
    payload_kind: Literal["file", "link"]
    payload_sha256: str = Field(..., min_length=64, max_length=64)
    payload_r2_key: Optional[str] = Field(default=None, max_length=256)
    payload_label: Optional[str] = Field(default=None, max_length=200)
    payload_bytes: Optional[int] = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _file_needs_key(self) -> "DigitalDeliveryIn":
        if self.payload_kind == "file" and not self.payload_r2_key:
            raise ValueError("file payloads require payload_r2_key")
        return self


class DigitalDeliveryOut(BaseModel):
    delivery_id: str
    deal_id: str
    payload_kind: str
    payload_sha256: str
    payload_label: Optional[str]
    delivered_at: Optional[float]
    delivered_leaf_hash: Optional[str]
    confirmed_at: Optional[float]
    auto_completed: bool


class DealMessageIn(BaseModel):
    """POST /v1/bazar/deals/{id}/messages — sealed chat."""
    body: str = Field(..., min_length=1, max_length=4000)


class DealMessageOut(BaseModel):
    message_id: str
    deal_id: str
    sender_herald_id: str
    body: str
    body_sha256: str
    leaf_hash: Optional[str]
    created_at: float


# ------------------------------------------------------------------------------
# Disputes (m12) + rulings
# ------------------------------------------------------------------------------

class DisputeOpenIn(BaseModel):
    """POST /v1/bazar/deals/{id}/dispute — open a case (m12)."""
    reason: str
    statement: Optional[str] = Field(default=None, max_length=4000)
    bond_staked: bool = False  # client attests the bond step was acknowledged

    @field_validator("reason")
    @classmethod
    def _reason(cls, v: str) -> str:
        if v not in DISPUTE_REASONS:
            raise ValueError(f"unknown dispute reason: {v}")
        return v


class DisputeOut(BaseModel):
    dispute_id: str
    deal_id: str
    opened_by_herald_id: str
    reason: str
    tier: int
    state: str
    rules_outcome: Optional[str]
    evidence_leaves: List[Dict[str, Any]] = Field(default_factory=list)
    bond_amount: float
    within_auto_cap: bool
    opened_at: float
    ruled_at: Optional[float] = None


class WardVoteOut(BaseModel):
    """One ward's vote — public with evidence citations (m12 ward arcs)."""
    ward: str
    vote: str
    cites: List[str] = Field(default_factory=list)


class RulingOut(BaseModel):
    ruling_id: str
    dispute_id: str
    tier: int
    outcome: str
    confidence: Optional[float]
    quorum_size: Optional[int]
    ward_votes: List[WardVoteOut] = Field(default_factory=list)
    transcript_hash: Optional[str]
    verdict_deltas: Optional[Dict[str, int]]
    bond_disposition: Optional[str]
    appeal_of: Optional[str]
    is_final: bool
    ruling_hash: Optional[str]
    created_at: float


class AppealIn(BaseModel):
    """POST /v1/bazar/disputes/{id}/appeal — fresh ward draw, once."""
    grounds: str = Field(..., min_length=20, max_length=4000)


# ------------------------------------------------------------------------------
# Realms (owner console o16-o21) + widgets
# ------------------------------------------------------------------------------

class RealmCreateIn(BaseModel):
    """POST /v1/bazar/realms — spin up a realm (Agora onboarding)."""
    slug: str = Field(..., min_length=3, max_length=48, pattern=r"^[a-z0-9-]+$")
    name: str = Field(..., min_length=2, max_length=128)
    tagline: Optional[str] = Field(default=None, max_length=256)
    realm_type: Literal["p2p", "b2c", "b2b"] = "p2p"
    accent: str = Field(default="#00E5FF", pattern=r"^#[0-9A-Fa-f]{6}$")


class RealmRulesIn(BaseModel):
    """PATCH /v1/bazar/realms/{slug}/rules — o17 rule engine config."""
    inspection_hours: Optional[int] = Field(default=None, ge=24, le=720)
    ship_within_hours: Optional[int] = Field(default=None, ge=12, le=336)
    tier2_escalation_usd: Optional[float] = Field(default=None, ge=0)
    dispute_bond_usd: Optional[float] = Field(default=None, ge=0)
    digital_auto_complete: Optional[bool] = None


class FeeFlipIn(BaseModel):
    """POST /v1/bazar/realms/{slug}/fees/arm — arm the sealed 30-day notice.

    Arming publishes the pricing notice (a sealed event visible to every
    member). Fees may only ENABLE at notice_at + 30 days — enforced
    server-side; the Covenant made mechanical.
    """
    fee_seal_usd: float = Field(default=0.10, ge=0)
    free_seals_per_month: int = Field(default=5, ge=0)
    fee_escrow_pct: float = Field(default=1.5, ge=0, le=5)


class RealmOut(BaseModel):
    realm_id: str
    slug: str
    name: str
    tagline: Optional[str]
    realm_type: str
    status: str
    accent: str
    public_url: str
    inspection_hours: int
    ship_within_hours: int
    tier2_escalation_usd: float
    dispute_bond_usd: float
    fees_enabled: bool
    fee_split: Dict[str, float]
    realm_score: int
    member_count: int
    sealed_deal_count: int
    dispute_rate_bps: int
    created_at: float


class RealmMemberOut(BaseModel):
    herald_id: str
    display_name: str
    verdict: int
    tier: int
    role: str
    realm_deal_count: int
    realm_vouch_count: int
    is_active: bool
    joined_at: float


class RealmDashboardOut(BaseModel):
    """GET /v1/bazar/realms/{slug}/dashboard — o16 command deck payload."""
    realm: RealmOut
    sealed_deals_30d: int
    volume_sealed_usd_30d: float
    dispute_rate_bps: int
    active_members: int
    herald_90_plus: int
    median_verdict: float
    new_heralds_7d: int
    vouches_staked: int
    ofac_blocks_30d: int
    deal_flow: List[DealCardOut] = Field(default_factory=list)  # live tape


class WidgetCreateIn(BaseModel):
    """POST /v1/bazar/realms/{slug}/widgets — mint an embed key (o21)."""
    kind: Literal["verdict", "seal", "realm"] = "verdict"
    theme: Literal["dark", "light"] = "dark"
    size: Literal["compact", "full"] = "compact"
    herald_id: Optional[str] = None  # None = realm badge


class WidgetOut(BaseModel):
    widget_id: str
    kind: str
    theme: str
    size: str
    embed_key: str
    embed_snippet: str
    click_count: int
    view_count: int
    is_active: bool


class WidgetBadgeOut(BaseModel):
    """GET /v1/bazar/w/{embed_key} — public badge render payload."""
    label: str            # "HARMOS VERDICT 91 · REALM: BAZAR"
    verdict: Optional[int]
    realm_name: str
    realm_slug: str
    theme: str
    size: str
    seal_hash_prefix: str  # first 8 chars of the realm's latest chain head


# ------------------------------------------------------------------------------
# Platform sentinel (p22-p25) — sovereign-only projections
# ------------------------------------------------------------------------------

class RealmSummaryOut(BaseModel):
    realm_id: str
    slug: str
    name: str
    realm_type: str
    member_count: int
    sealed_deals_30d: int
    dispute_rate_bps: int
    healthy: bool


class ModerationFlagOut(BaseModel):
    flag_id: str
    realm_slug: str
    subject: str            # listing_id | herald_id | deal_id
    kind: str               # counterfeit_pattern | vouch_ring | off_platform | ofac
    raised_by: str          # ward id | "member_report" | "sanctions_list"
    evidence_leaves: List[str] = Field(default_factory=list)
    status: str
    created_at: float


class TreasuryOut(BaseModel):
    """p24 — the 70/20/10 river (projection while fees are disabled)."""
    fees_enabled: bool = False
    monthly_sealed_volume_usd: float
    projected_owner_usd: float
    projected_treasury_usd: float
    projected_network_usd: float
    streams: List[Dict[str, Any]] = Field(default_factory=list)


class WardHealthOut(BaseModel):
    """p25 — court heartbeat."""
    wards: List[Dict[str, Any]]      # [{ward, specialty, status, p50_ms}]
    rulings_30d: int
    median_ruling_hours: float
    appeal_flip_rate_pct: float
    quorum_failures_30d: int
    model_drift_flags: int
    noorix_model: str
    uplink: str                       # "sealed" | "degraded" | "offline"


# ------------------------------------------------------------------------------
# Settings (m15) + generic envelopes
# ------------------------------------------------------------------------------

class NotificationPrefsIn(BaseModel):
    channel: Optional[Literal["whatsapp", "email", "none"]] = None
    events: Optional[Dict[str, bool]] = None
    quiet_hours: Optional[Dict[str, str]] = None
    display_currency: Optional[str] = None
    locale: Optional[str] = Field(default=None, max_length=8)

    @field_validator("display_currency")
    @classmethod
    def _cur(cls, v: Optional[str]) -> Optional[str]:
        return _norm_currency(v) if v else v


class NotificationPrefsOut(BaseModel):
    herald_id: str
    channel: str
    events: Dict[str, bool]
    quiet_hours: Optional[Dict[str, str]]
    display_currency: str
    locale: str


class ApiOk(BaseModel):
    """Generic success envelope — state-changing endpoints return this plus
    the fresh projection so the client can render the seal immediately."""
    ok: bool = True
    leaf_hash: Optional[str] = None   # the seal created by this action
    chain_head: Optional[str] = None
    state: Optional[str] = None


class ApiError(BaseModel):
    ok: bool = False
    error: str
    detail: Optional[str] = None


# Rebuild models with forward refs (SessionOut embeds HeraldOut).
SessionOut.model_rebuild()
DealOut.model_rebuild()

__all__ = [name for name in dir() if name.endswith(("In", "Out"))]


# ------------------------------------------------------------------------------
# Owner-console actions (o17 / o18 / o20) — write-side contracts
# ------------------------------------------------------------------------------

class BrandingUpdateIn(BaseModel):
    """PATCH /v1/bazar/realms/{slug}/branding — o20.

    Accent is free-choice from any hex, but the protocol glyphs (merkle
    seals, chain heads) always render cyan regardless — protocol is not
    branding. The banner is an R2 key from the signed-upload flow.
    """
    name: Optional[str] = Field(default=None, min_length=2, max_length=128)
    tagline: Optional[str] = Field(default=None, max_length=256)
    accent: Optional[str] = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    banner_r2_key: Optional[str] = Field(default=None, max_length=256)


class MemberModerateIn(BaseModel):
    """POST /v1/bazar/realms/{slug}/members/{herald_id}/action — o18.

    Owner/moderator actions are ACCESS actions only. Nobody — owner,
    moderator, or platform — can edit a Verdict, a seal, or a ruling; those
    belong to the chain. ``note`` is sealed into the realm's audit events.
    """
    action: Literal["verify_note", "remove", "reinstate", "set_role"]
    note: Optional[str] = Field(default=None, max_length=500)
    role: Optional[Literal["moderator", "member"]] = None

    @model_validator(mode="after")
    def _role_required(self) -> "MemberModerateIn":
        if self.action == "set_role" and not self.role:
            raise ValueError("set_role requires role")
        return self


class RosterQueryIn(BaseModel):
    """GET /v1/bazar/realms/{slug}/members query params (o18 table)."""
    q: Optional[str] = Field(default=None, max_length=120)
    tier: Optional[int] = Field(default=None, ge=1, le=2)
    min_verdict: Optional[int] = Field(default=None, ge=0, le=100)
    status: Optional[Literal["active", "removed"]] = "active"
    sort: Literal["verdict", "deals", "joined", "vouches"] = "verdict"
    cursor: Optional[str] = None
    limit: int = Field(default=50, ge=1, le=200)


class RosterOut(BaseModel):
    items: List[RealmMemberOut]
    next_cursor: Optional[str] = None


class DisputeMonitorQueryIn(BaseModel):
    """GET /v1/bazar/realms/{slug}/disputes query params (o19, watch-only).

    The monitor exposes STATUS, never votes-in-progress. Ward identities
    stay sealed until the ruling is final; in-flight confidence is shown as
    a quorum fraction (5/8) only. Interference is architecturally absent:
    there is no endpoint through which an owner could nudge a deliberation.
    """
    state: Optional[str] = None
    tier: Optional[int] = Field(default=None, ge=1, le=3)
    cursor: Optional[str] = None
    limit: int = Field(default=50, ge=1, le=200)


class DisputeMonitorRowOut(BaseModel):
    dispute_id: str
    deal_id: str
    deal_no: int
    deal_title: str
    value: float
    currency: str
    tier: int
    state: str
    quorum: Optional[str] = None       # "5/8" while deliberating, else None
    eta_hours: Optional[float] = None  # engine estimate from median history
    opened_at: float


class DisputeMonitorOut(BaseModel):
    items: List[DisputeMonitorRowOut]
    next_cursor: Optional[str] = None
    auto_resolved_pct_30d: float       # Tier-1 share of closures
    median_ruling_hours_30d: float
    appeal_flip_rate_pct_30d: float


# ------------------------------------------------------------------------------
# Platform write-side (p23 moderation) — the one human hammer
# ------------------------------------------------------------------------------

class ModerationActionIn(BaseModel):
    """POST /v1/bazar/sentinel/moderation/{flag_id}/action — p23.

    Suspension touches ACCESS only — never a Verdict, seal, or ruling
    (Phase-0 lock, restated as a mechanical constraint in the service).
    """
    action: Literal["dismiss", "suspend_herald", "remove_listing", "suspend_realm"]
    reason: str = Field(..., min_length=10, max_length=1000)


class TreasuryStreamIn(BaseModel):
    """POST /v1/bazar/sentinel/treasury/streams — configure a fee stream
    (armed at flip time; inert while fees_enabled is False)."""
    stream: Literal["seal", "escrow", "herald_pro", "agora"]
    rate: float = Field(..., ge=0)
    unit: str = Field(..., max_length=32)   # "per_seal" | "pct" | "per_month"
    enabled: bool = False


# ------------------------------------------------------------------------------
# Funnel telemetry (m00 / o21) — badge + link analytics
# ------------------------------------------------------------------------------

class FunnelEventIn(BaseModel):
    """POST /v1/bazar/telemetry — public, rate-limited, no PII.

    The growth loop in numbers: deal-link opens → joins → first seals;
    badge views → clicks → joins. Powers o16 trust weather and o21 panels.
    """
    event: Literal[
        "deal_link_open", "deal_link_join", "badge_view", "badge_click",
        "listing_view", "search",
    ]
    ref: Optional[str] = Field(default=None, max_length=128)  # deal_id|widget key
    realm_slug: Optional[str] = Field(default=None, max_length=48)
    meta: Optional[Dict[str, Any]] = None    # client tz, locale — never PII


class FunnelStatsOut(BaseModel):
    deal_link_opens_7d: int
    deal_link_joins_7d: int
    join_conversion_pct: float
    badge_views_7d: int
    badge_clicks_7d: int
    badge_ctr_pct: float


# ------------------------------------------------------------------------------
# Chain verification — the court's and the auditor's read API
# ------------------------------------------------------------------------------

class ChainVerifyOut(BaseModel):
    """GET /v1/bazar/deals/{id}/verify-chain — recompute every leaf.

    Any member can ask the engine to prove a chain. The endpoint walks all
    leaves, recomputes hashes, and reports the first broken link if any.
    This is the transparency surface that makes "trust, proven" literal.
    """
    deal_id: str
    chain_length: int
    verified: bool
    first_broken_seq: Optional[int] = None
    chain_head: Optional[str] = None
    recomputed_head: Optional[str] = None
    checked_at: float


class EvidencePackOut(BaseModel):
    """GET /v1/bazar/deals/{id}/evidence — export (m15 "Export my evidence").

    The full chain as portable JSON: every leaf, every proof hash, every
    ruling hash, plus the recomputation recipe. A member's evidence belongs
    to the member; export is free, always available, and a precondition of
    leave-and-burn (export first, then erase).
    """
    deal_id: str
    exported_at: float
    exporter_herald_id: str
    chain: List[DealEventOut]
    proofs: List[PaymentProofOut]
    rulings: List[RulingOut]
    verify_recipe: str = "sha256(prev_leaf | event_type | canonical_json(payload) | ts)"


# ------------------------------------------------------------------------------
# Pagination envelope used by every list endpoint
# ------------------------------------------------------------------------------

class Page(BaseModel):
    """Cursor pagination envelope — stable under concurrent inserts."""
    next_cursor: Optional[str] = None
    limit: int = 24
    total_estimate: Optional[int] = None


# ------------------------------------------------------------------------------
# Schema registry — endpoint ↔ contract map (audit surface)
# ------------------------------------------------------------------------------
# Kept as data (not comments) so /v1/bazar/meta/schema-report can expose the
# full contract map to the Sentinel console and to contract tests that walk
# every route and assert its In/Out models still match this registry.

SCHEMA_REGISTRY: Dict[str, Dict[str, Optional[str]]] = {
    "POST   /v1/bazar/auth/otp":                    {"in": "OtpRequestIn",        "out": "OtpRequestOut"},
    "POST   /v1/bazar/auth/otp/verify":             {"in": "OtpVerifyIn",         "out": "SessionOut"},
    "GET    /v1/bazar/herald/me":                   {"in": None,                  "out": "HeraldMeOut"},
    "PUT    /v1/bazar/herald/profile":              {"in": "HeraldProfileIn",     "out": "HeraldOut"},
    "GET    /v1/bazar/heralds/{herald_id}":         {"in": None,                  "out": "HeraldOut"},
    "POST   /v1/bazar/heralds/{herald_id}/vouch":   {"in": "VouchIn",             "out": "VouchOut"},
    "GET    /v1/bazar/listings":                    {"in": "ListingSearchIn",     "out": "ListingSearchOut"},
    "POST   /v1/bazar/listings":                    {"in": "ListingCreateIn",     "out": "ListingOut"},
    "POST   /v1/bazar/listings/polish":             {"in": "PolishListingIn",     "out": "PolishListingOut"},
    "GET    /v1/bazar/listings/{listing_id}":       {"in": None,                  "out": "ListingOut"},
    "PATCH  /v1/bazar/listings/{listing_id}":       {"in": "ListingUpdateIn",     "out": "ListingOut"},
    "POST   /v1/bazar/uploads/sign":                {"in": "UploadUrlIn",         "out": "UploadUrlOut"},
    "GET    /v1/bazar/d/{deal_id}/preview":         {"in": None,                  "out": "DealLinkPreviewOut"},
    "POST   /v1/bazar/deals":                       {"in": "DealOpenIn",          "out": "DealOut"},
    "GET    /v1/bazar/deals/{deal_id}":             {"in": None,                  "out": "DealOut"},
    "POST   /v1/bazar/deals/{deal_id}/terms":       {"in": "DealTermsIn",         "out": "DealOut"},
    "POST   /v1/bazar/deals/{deal_id}/agree":       {"in": None,                  "out": "ApiOk"},
    "POST   /v1/bazar/deals/{deal_id}/proof":       {"in": "PaymentProofIn",      "out": "PaymentProofOut"},
    "POST   /v1/bazar/deals/{deal_id}/shipment":    {"in": "ShipmentIn",          "out": "ShipmentOut"},
    "POST   /v1/bazar/deals/{deal_id}/deliver-digital": {"in": "DigitalDeliveryIn", "out": "DigitalDeliveryOut"},
    "POST   /v1/bazar/deals/{deal_id}/confirm":     {"in": None,                  "out": "ApiOk"},
    "POST   /v1/bazar/deals/{deal_id}/cancel":      {"in": None,                  "out": "ApiOk"},
    "POST   /v1/bazar/deals/{deal_id}/messages":    {"in": "DealMessageIn",       "out": "DealMessageOut"},
    "GET    /v1/bazar/deals/{deal_id}/verify-chain":{"in": None,                  "out": "ChainVerifyOut"},
    "GET    /v1/bazar/deals/{deal_id}/evidence":    {"in": None,                  "out": "EvidencePackOut"},
    "POST   /v1/bazar/deals/{deal_id}/dispute":     {"in": "DisputeOpenIn",       "out": "DisputeOut"},
    "GET    /v1/bazar/disputes/{dispute_id}":       {"in": None,                  "out": "DisputeOut"},
    "POST   /v1/bazar/disputes/{dispute_id}/appeal":{"in": "AppealIn",            "out": "DisputeOut"},
    "GET    /v1/bazar/realms/{slug}":               {"in": None,                  "out": "RealmOut"},
    "POST   /v1/bazar/realms":                      {"in": "RealmCreateIn",       "out": "RealmOut"},
    "PATCH  /v1/bazar/realms/{slug}/rules":         {"in": "RealmRulesIn",        "out": "RealmOut"},
    "PATCH  /v1/bazar/realms/{slug}/branding":      {"in": "BrandingUpdateIn",    "out": "RealmOut"},
    "POST   /v1/bazar/realms/{slug}/fees/arm":      {"in": "FeeFlipIn",           "out": "ApiOk"},
    "GET    /v1/bazar/realms/{slug}/dashboard":     {"in": None,                  "out": "RealmDashboardOut"},
    "GET    /v1/bazar/realms/{slug}/members":       {"in": "RosterQueryIn",       "out": "RosterOut"},
    "POST   /v1/bazar/realms/{slug}/members/{herald_id}/action": {"in": "MemberModerateIn", "out": "ApiOk"},
    "GET    /v1/bazar/realms/{slug}/disputes":      {"in": "DisputeMonitorQueryIn", "out": "DisputeMonitorOut"},
    "POST   /v1/bazar/realms/{slug}/widgets":       {"in": "WidgetCreateIn",      "out": "WidgetOut"},
    "GET    /v1/bazar/w/{embed_key}":               {"in": None,                  "out": "WidgetBadgeOut"},
    "PUT    /v1/bazar/settings/notifications":      {"in": "NotificationPrefsIn", "out": "NotificationPrefsOut"},
    "POST   /v1/bazar/telemetry":                   {"in": "FunnelEventIn",       "out": "ApiOk"},
    "GET    /v1/bazar/sentinel/realms":             {"in": None,                  "out": "list[RealmSummaryOut]"},
    "GET    /v1/bazar/sentinel/treasury":           {"in": None,                  "out": "TreasuryOut"},
    "GET    /v1/bazar/sentinel/wards":              {"in": None,                  "out": "WardHealthOut"},
    "POST   /v1/bazar/sentinel/moderation/{flag_id}/action": {"in": "ModerationActionIn", "out": "ApiOk"},
}
