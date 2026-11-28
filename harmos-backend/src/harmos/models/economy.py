# -*- coding: utf-8 -*-
"""Harmos Economy ORM Models — VERDICT / CUSTODIAN / HERALD / AGORA (Phase 3).
USPTO Patent #63/915,788

Phase 3 module tables. Timestamps are ISO strings, matching the convention
established in models/core.py. All monetary values are float credits in the
SIMULATED custody ledger — see services/custodian_service.py docstring for
the Phase 4 real-money gate.

Table inventory (24):
  VERDICT   : verdict_disputes, verdict_evidence, verdict_records,
              verdict_timeline, verdict_citations
  CUSTODIAN : custody_wallets, custody_holds, custody_settlements,
              custody_payouts, custody_ledger, custody_policies,
              custody_policy_history, custody_withdrawals
  HERALD    : herald_broadcasts, herald_subscriptions, herald_deliveries,
              herald_webhooks, herald_templates
  AGORA     : agora_listings, agora_orders, agora_ratings, agora_quotes,
              agora_order_events
"""
from __future__ import annotations

from sqlalchemy import BigInteger, Boolean, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from harmos.database import Base
from harmos.lib.seal.mixin import SealedEntityMixin
from typing import Optional


# ─────────────────────────────────────────────────────────────────────────────
# VERDICT — dispute adjudication
# ─────────────────────────────────────────────────────────────────────────────

class DisputeCase(Base, SealedEntityMixin):
    __seal_plane__ = "custody"
    __seal_object_type__ = "DISPUTE_CASE"

    """A dispute opened by an agent/operator against a counterparty."""

    __tablename__ = "verdict_disputes"

    dispute_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True)
    opened_at: Mapped[str] = mapped_column(String(40))
    updated_at: Mapped[str] = mapped_column(String(40), default="")
    claimant: Mapped[str] = mapped_column(String(128), index=True)
    respondent: Mapped[str] = mapped_column(String(128), index=True)
    category: Mapped[str] = mapped_column(String(48))  # ESCROW | SLA | SLASHING_APPEAL | SERVICE | OTHER
    claim: Mapped[str] = mapped_column(Text)
    amount: Mapped[float] = mapped_column(Float, default=0.0)
    priority: Mapped[str] = mapped_column(String(16), default="NORMAL")  # LOW | NORMAL | HIGH | CRITICAL
    arbiter: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(32), index=True)  # OPEN | EVIDENCE | RULED | APPEALED | CLOSED
    order_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    ruling: Mapped[str | None] = mapped_column(String(48), nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    closed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class EvidencePacket(Base, SealedEntityMixin):
    __seal_plane__ = "custody"
    __seal_object_type__ = "EVIDENCE_PACKET"

    """A single evidence submission attached to a dispute."""

    __tablename__ = "verdict_evidence"

    evidence_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    dispute_id: Mapped[str] = mapped_column(String(128), index=True)
    submitted_by: Mapped[str] = mapped_column(String(128))  # claimant | respondent | arbiter
    side: Mapped[str] = mapped_column(String(16))  # CLAIMANT | RESPONDENT
    kind: Mapped[str] = mapped_column(String(48))  # RECEIPT | LOG | ATTESTATION | TESTIMONY | METRIC
    content: Mapped[str] = mapped_column(Text)
    weight: Mapped[float] = mapped_column(Float, default=1.0)
    evidence_hash: Mapped[str] = mapped_column(String(128))
    submitted_at: Mapped[str] = mapped_column(String(40))
    retracted: Mapped[bool] = mapped_column(Boolean, default=False)
    def seal_realm_id(self) -> str:
        """No tenant column; the plane is the realm."""
        return "custody"



class VerdictRecord(Base, SealedEntityMixin):
    __seal_plane__ = "custody"
    __seal_object_type__ = "VERDICT_RECORD"

    """An immutable, hash-chained ruling issued for a dispute."""

    __tablename__ = "verdict_records"

    verdict_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    dispute_id: Mapped[str] = mapped_column(String(128), index=True)
    ruled_at: Mapped[str] = mapped_column(String(40))
    ruling: Mapped[str] = mapped_column(String(48))  # CLAIMANT_FAVORED | RESPONDENT_FAVORED | SPLIT | DISMISSED
    confidence: Mapped[float] = mapped_column(Float)
    reasoning: Mapped[str] = mapped_column(Text)
    claimant_weight: Mapped[float] = mapped_column(Float, default=0.0)
    respondent_weight: Mapped[float] = mapped_column(Float, default=0.0)
    evidence_merkle: Mapped[str] = mapped_column(String(128))
    def seal_realm_id(self) -> str:
        """No tenant column; the plane is the realm."""
        return "custody"

    prev_chain_hash: Mapped[str] = mapped_column(String(128))
    chain_hash: Mapped[str] = mapped_column(String(128), index=True)
    zkml_status: Mapped[str] = mapped_column(String(32), default="API_PLACEHOLDER")
    appeal_of: Mapped[str | None] = mapped_column(String(128), nullable=True)


class DisputeTimelineEvent(Base):  # SEAL_EXCLUDE: event log; not authoritative domain state.
    """An audit event on a dispute: opened, evidence, assigned, ruled, appealed..."""

    __tablename__ = "verdict_timeline"

    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    dispute_id: Mapped[str] = mapped_column(String(128), index=True)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True)
    ts: Mapped[str] = mapped_column(String(40), index=True)
    kind: Mapped[str] = mapped_column(String(48))  # OPENED | EVIDENCE | RETRACT | ASSIGNED | SIMULATED | RULED | APPEALED | CITED | CLOSED
    actor: Mapped[str] = mapped_column(String(128), default="system")
    detail: Mapped[str] = mapped_column(Text, default="")


class PrecedentCitation(Base):  # SEAL_EXCLUDE: citation ref; not authoritative domain state.
    """A citation linking a closed verdict to an open dispute as precedent."""

    __tablename__ = "verdict_citations"

    citation_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    dispute_id: Mapped[str] = mapped_column(String(128), index=True)
    verdict_id: Mapped[str] = mapped_column(String(128), index=True)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True)
    relevance: Mapped[float] = mapped_column(Float, default=0.0)
    note: Mapped[str] = mapped_column(Text, default="")
    cited_at: Mapped[str] = mapped_column(String(40))


# ─────────────────────────────────────────────────────────────────────────────
# CUSTODIAN — treasury & custody (SIMULATED until Phase 4 hardening)
# ─────────────────────────────────────────────────────────────────────────────

class CustodyWallet(Base, SealedEntityMixin):
    """A custody wallet held by a tenant or agent."""

    __seal_plane__ = "custody"
    __seal_object_type__ = "CUSTODY_WALLET"

    __tablename__ = "custody_wallets"

    wallet_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True)
    owner: Mapped[str] = mapped_column(String(128), index=True)
    label: Mapped[str] = mapped_column(String(128))
    currency: Mapped[str] = mapped_column(String(16), default="HCR")
    balance: Mapped[float] = mapped_column(Float, default=0.0)
    held: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE")  # ACTIVE | FROZEN | CLOSED
    frozen_reason: Mapped[str | None] = mapped_column(String(256), nullable=True)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[str] = mapped_column(String(40))
    closed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class CustodyHold(Base, SealedEntityMixin):
    """A funds hold placed against a wallet (escrow-style)."""

    __tablename__ = "custody_holds"
    __seal_plane__ = "custody"
    __seal_object_type__ = "custody_hold"

    hold_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    wallet_id: Mapped[str] = mapped_column(String(128), index=True)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True)
    amount: Mapped[float] = mapped_column(Float)
    released_amount: Mapped[float] = mapped_column(Float, default=0.0)
    reason: Mapped[str] = mapped_column(String(256))
    reference: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(32), index=True, default="ACTIVE")  # ACTIVE | RELEASED | SETTLED
    placed_at: Mapped[str] = mapped_column(String(40))
    expires_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    extended_count: Mapped[int] = mapped_column(Integer, default=0)
    resolved_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class CustodySettlement(Base, SealedEntityMixin):
    """A settlement batch moving funds between wallets."""

    __tablename__ = "custody_settlements"
    __seal_plane__ = "custody"
    __seal_object_type__ = "custody_settlement"

    batch_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True)
    created_at: Mapped[str] = mapped_column(String(40))
    from_wallet: Mapped[str] = mapped_column(String(128))
    to_wallet: Mapped[str] = mapped_column(String(128))
    amount: Mapped[float] = mapped_column(Float)
    fee: Mapped[float] = mapped_column(Float, default=0.0)
    reference: Mapped[str | None] = mapped_column(String(128), nullable=True)
    hold_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    memo: Mapped[str] = mapped_column(String(256), default="")
    status: Mapped[str] = mapped_column(String(32), index=True, default="QUEUED")  # QUEUED | EXECUTED | FAILED | CANCELLED
    executed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    cancelled_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class CustodyPayout(Base, SealedEntityMixin):
    """A scheduled payout from a wallet to an external destination."""

    __tablename__ = "custody_payouts"
    __seal_plane__ = "custody"
    __seal_object_type__ = "custody_payout"

    payout_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    wallet_id: Mapped[str] = mapped_column(String(128), index=True)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True)
    amount: Mapped[float] = mapped_column(Float)
    destination: Mapped[str] = mapped_column(String(256))
    interval: Mapped[str] = mapped_column(String(32), default="WEEKLY")  # DAILY | WEEKLY | MONTHLY
    status: Mapped[str] = mapped_column(String(32), default="SCHEDULED")  # SCHEDULED | PAUSED | CANCELLED
    next_run: Mapped[str] = mapped_column(String(40))
    last_run: Mapped[str | None] = mapped_column(String(40), nullable=True)
    runs_completed: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[str] = mapped_column(String(40))


class CustodyLedgerEntry(Base, SealedEntityMixin):
    __seal_plane__ = "custody"
    __seal_object_type__ = "CUSTODY_LEDGER_ENTRY"

    """Append-only, hash-chained ledger — every balance mutation leaves an entry.

    entry_hash = sha512(prev_entry_hash | wallet_id | kind | amount | balance_after | ts)
    making the ledger tamper-evident per wallet. Verified by the audit endpoint.
    """

    __tablename__ = "custody_ledger"

    entry_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    wallet_id: Mapped[str] = mapped_column(String(128), index=True)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True)
    ts: Mapped[str] = mapped_column(String(40), index=True)
    kind: Mapped[str] = mapped_column(String(32))  # FUND | HOLD | RELEASE | SETTLE_OUT | SETTLE_IN | FEE | PAYOUT | WITHDRAW
    amount: Mapped[float] = mapped_column(Float)
    balance_after: Mapped[float] = mapped_column(Float)
    reference: Mapped[str | None] = mapped_column(String(128), nullable=True)
    note: Mapped[str] = mapped_column(String(256), default="")
    prev_entry_hash: Mapped[str] = mapped_column(String(128), default="")
    entry_hash: Mapped[str] = mapped_column(String(128), default="", index=True)
    # Stage 7: exact-arithmetic columns. v2 rows carry int64 minor units
    # (10^6 per HCR) and verify under the domain-tagged v2 transcript.
    # Legacy rows (transcript_version=1) keep float-era verification,
    # labelled LEGACY_FLOAT_TRANSCRIPT — never re-labelled as v2.
    amount_minor: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    balance_minor: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    transcript_version: Mapped[int] = mapped_column(Integer, default=1)


class WithdrawalPolicy(Base, SealedEntityMixin):
    """Per-wallet withdrawal guardrails."""

    __seal_plane__ = "custody"
    __seal_object_type__ = "WITHDRAWAL_POLICY"

    __tablename__ = "custody_policies"

    policy_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    wallet_id: Mapped[str] = mapped_column(String(128), index=True, unique=True)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True)
    daily_cap: Mapped[float] = mapped_column(Float, default=1000.0)
    per_tx_cap: Mapped[float] = mapped_column(Float, default=250.0)
    require_cosign: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[str] = mapped_column(String(40))


class PolicyHistoryEntry(Base):  # SEAL_EXCLUDE: derived audit log; not authoritative domain state.
    """Every policy mutation, kept for audit."""

    __tablename__ = "custody_policy_history"

    history_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    wallet_id: Mapped[str] = mapped_column(String(128), index=True)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True)
    changed_at: Mapped[str] = mapped_column(String(40))
    changed_by: Mapped[str] = mapped_column(String(128), default="operator")
    daily_cap: Mapped[float] = mapped_column(Float)
    per_tx_cap: Mapped[float] = mapped_column(Float)
    require_cosign: Mapped[bool] = mapped_column(Boolean)


class WithdrawalRequest(Base, SealedEntityMixin):
    __seal_plane__ = "custody"
    __seal_object_type__ = "WITHDRAWAL_REQUEST"
    """A cosigned withdrawal request against a wallet.

    Flow: request → (policy checks) → PENDING_COSIGN → approve → APPROVED →
    executed inline (simulated) with a WITHDRAW ledger entry. If the wallet
    policy does not require cosign, requests execute immediately.
    """

    __tablename__ = "custody_withdrawals"

    withdrawal_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    wallet_id: Mapped[str] = mapped_column(String(128), index=True)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True)
    amount: Mapped[float] = mapped_column(Float)
    destination: Mapped[str] = mapped_column(String(256))
    reason: Mapped[str] = mapped_column(String(256), default="")
    status: Mapped[str] = mapped_column(String(32), index=True, default="PENDING_COSIGN")
    # PENDING_COSIGN | APPROVED | EXECUTED | REJECTED | CANCELLED
    requested_by: Mapped[str] = mapped_column(String(128))
    requested_at: Mapped[str] = mapped_column(String(40))
    cosigned_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    cosigned_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    executed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    cosign_signature_hex: Mapped[str | None] = mapped_column(String(9254), nullable=True)


class CustodyCosigner(Base, SealedEntityMixin):
    __seal_plane__ = "custody"
    __seal_object_type__ = "CUSTODY_COSIGNER"

    """Registered ML-DSA-87 cosigner for custody withdrawals."""

    __tablename__ = "custody_cosigners"

    signer_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True)
    public_key_hex: Mapped[str] = mapped_column(String(5184), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE")
    created_at: Mapped[str] = mapped_column(String(40))
    revoked_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


# ─────────────────────────────────────────────────────────────────────────────
# HERALD — announcement & notification plane
# ─────────────────────────────────────────────────────────────────────────────

class HeraldBroadcast(Base):
    """A published announcement fanned out to matching subscriptions."""

    __tablename__ = "herald_broadcasts"

    broadcast_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True)
    published_at: Mapped[str] = mapped_column(String(40), index=True)
    channel: Mapped[str] = mapped_column(String(48), index=True)  # SYSTEM | VERDICT | CUSTODY | AGORA | SENTINEL | OPS
    severity: Mapped[str] = mapped_column(String(16), default="INFO")  # INFO | WARN | CRITICAL
    title: Mapped[str] = mapped_column(String(256))
    body: Mapped[str] = mapped_column(Text)
    publisher: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(16), index=True, default="PUBLISHED")  # PUBLISHED | SCHEDULED | CANCELLED
    scheduled_for: Mapped[str | None] = mapped_column(String(40), nullable=True)
    template_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    deliveries: Mapped[int] = mapped_column(Integer, default=0)


class HeraldSubscription(Base):
    """A subscriber: webhook endpoint or internal channel listener."""

    __tablename__ = "herald_subscriptions"

    sub_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True)
    subscriber: Mapped[str] = mapped_column(String(128))
    kind: Mapped[str] = mapped_column(String(16), default="CHANNEL")  # WEBHOOK | CHANNEL
    target: Mapped[str] = mapped_column(String(512))  # url or channel name
    channels_json: Mapped[str] = mapped_column(Text, default='["*"]')
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    paused: Mapped[bool] = mapped_column(Boolean, default=False)
    deliveries_total: Mapped[int] = mapped_column(Integer, default=0)
    failures_total: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[str] = mapped_column(String(40))
    updated_at: Mapped[str] = mapped_column(String(40), default="")


class HeraldDelivery(Base):
    """One delivery attempt record per broadcast per subscription."""

    __tablename__ = "herald_deliveries"

    delivery_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    broadcast_id: Mapped[str] = mapped_column(String(128), index=True)
    sub_id: Mapped[str] = mapped_column(String(128), index=True)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True)
    status: Mapped[str] = mapped_column(String(16), index=True, default="PENDING")  # PENDING | DELIVERED | FAILED
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    response_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    last_error: Mapped[str | None] = mapped_column(String(256), nullable=True)
    dead_lettered: Mapped[bool] = mapped_column(Boolean, default=False)
    delivered_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class HeraldWebhook(Base):
    """A registered outbound webhook endpoint (egress SIMULATED)."""

    __tablename__ = "herald_webhooks"

    webhook_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True)
    url: Mapped[str] = mapped_column(String(512))
    secret: Mapped[str] = mapped_column(String(128))
    label: Mapped[str] = mapped_column(String(128), default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[str] = mapped_column(String(40))
    rotated_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class HeraldTemplate(Base):
    """A reusable broadcast template."""

    __tablename__ = "herald_templates"

    template_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True)
    name: Mapped[str] = mapped_column(String(128), index=True)
    channel: Mapped[str] = mapped_column(String(48))
    severity: Mapped[str] = mapped_column(String(16), default="INFO")
    title_template: Mapped[str] = mapped_column(String(256))
    body_template: Mapped[str] = mapped_column(Text)
    uses: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[str] = mapped_column(String(40))


# ─────────────────────────────────────────────────────────────────────────────
# AGORA — agent service marketplace
# ─────────────────────────────────────────────────────────────────────────────

class AgoraListing(Base, SealedEntityMixin):
    __seal_plane__ = "agora"
    __seal_object_type__ = "AGORA_LISTING"
    """A service listing published by an agent."""

    __tablename__ = "agora_listings"

    listing_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True)
    seller: Mapped[str] = mapped_column(String(128), index=True)
    title: Mapped[str] = mapped_column(String(256))
    category: Mapped[str] = mapped_column(String(48), index=True)  # ROUTE | COMPUTE | AUDIT | DATA | ATTEST | CUSTOM
    description: Mapped[str] = mapped_column(Text, default="")
    price: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(32), default="per-call")  # per-call | per-hour | per-gb | flat
    status: Mapped[str] = mapped_column(String(16), index=True, default="ACTIVE")  # ACTIVE | PAUSED | DELISTED
    featured: Mapped[bool] = mapped_column(Boolean, default=False)
    views: Mapped[int] = mapped_column(Integer, default=0)
    tags_json: Mapped[str] = mapped_column(Text, default="[]")
    rating: Mapped[float] = mapped_column(Float, default=0.0)
    ratings_count: Mapped[int] = mapped_column(Integer, default=0)
    orders_completed: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[str] = mapped_column(String(40))
    updated_at: Mapped[str] = mapped_column(String(40), default="")


class AgoraOrder(Base, SealedEntityMixin):
    __seal_plane__ = "agora"
    __seal_object_type__ = "AGORA_ORDER"
    """An order placed against a listing, settled via custody escrow."""

    __tablename__ = "agora_orders"

    order_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True)
    listing_id: Mapped[str] = mapped_column(String(128), index=True)
    buyer: Mapped[str] = mapped_column(String(128), index=True)
    seller: Mapped[str] = mapped_column(String(128), index=True)
    qty: Mapped[float] = mapped_column(Float, default=1.0)
    unit_price: Mapped[float] = mapped_column(Float)
    total: Mapped[float] = mapped_column(Float)
    fee: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(16), index=True, default="PLACED")
    # PLACED | ACCEPTED | COMPLETED | CANCELLED | DISPUTED
    hold_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    dispute_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[str] = mapped_column(String(40))
    updated_at: Mapped[str] = mapped_column(String(40))


class AgoraOrderEvent(Base):  # SEAL_EXCLUDE: order timeline; not authoritative state
    """Timeline event for an order (placed/accepted/completed/...)."""

    __tablename__ = "agora_order_events"

    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    order_id: Mapped[str] = mapped_column(String(128), index=True)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True)
    ts: Mapped[str] = mapped_column(String(40), index=True)
    kind: Mapped[str] = mapped_column(String(48))  # PLACED | ACCEPTED | COMPLETED | CANCELLED | DISPUTED | RATED | ESCROW
    actor: Mapped[str] = mapped_column(String(128), default="system")
    detail: Mapped[str] = mapped_column(Text, default="")


class AgoraRating(Base, SealedEntityMixin):
    __seal_plane__ = "agora"
    __seal_object_type__ = "AGORA_RATING"
    """A completion rating left on an order."""

    __tablename__ = "agora_ratings"

    rating_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    order_id: Mapped[str] = mapped_column(String(128), index=True)
    listing_id: Mapped[str] = mapped_column(String(128), index=True)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True, default="")
    rater: Mapped[str] = mapped_column(String(128))
    score: Mapped[int] = mapped_column(Integer)  # 1..5
    comment: Mapped[str] = mapped_column(Text, default="")
    response: Mapped[str | None] = mapped_column(Text, nullable=True)
    responded_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[str] = mapped_column(String(40))


class AgoraQuote(Base, SealedEntityMixin):
    __seal_plane__ = "agora"
    __seal_object_type__ = "AGORA_QUOTE"
    """A price quote issued for a listing (persisted for history)."""

    __tablename__ = "agora_quotes"

    quote_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True)
    listing_id: Mapped[str] = mapped_column(String(128), index=True)
    qty: Mapped[float] = mapped_column(Float)
    unit_price: Mapped[float] = mapped_column(Float)
    subtotal: Mapped[float] = mapped_column(Float)
    fee: Mapped[float] = mapped_column(Float)
    total: Mapped[float] = mapped_column(Float)
    issued_at: Mapped[str] = mapped_column(String(40))
    expires_at: Mapped[str] = mapped_column(String(40))
    used: Mapped[bool] = mapped_column(Boolean, default=False)
