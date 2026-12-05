# -*- coding: utf-8 -*-
"""Harmos Core ORM Models — Conclave receipts/escrow/policies, Waitlist, Mock ERP ground truth.
USPTO Patent #63/915,788

Columns are anchored to real constructor call-sites in:
  - services/conclave_service.py (EscrowAction, ExecutionReceiptModel)
  - api/v1/conclave.py          (ExecutionReceiptModel queries, PolicyInvariant insert)
  - api/v1/waitlist.py          (WaitlistEntry insert)
  - services/conclave_service.py RealityCheckAgent (MockERPOrder / MockERPVendor reads)
Timestamps are stored as ISO strings because every call site passes str(...).
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy import JSON, Boolean, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from harmos.lib.seal.mixin import SealedEntityMixin
from harmos.database import Base


class ExecutionReceiptModel(Base):
    """Post-quantum signed execution receipts anchored to the Merkle DAG."""

    __tablename__ = "execution_receipts"

    receipt_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    timestamp: Mapped[str] = mapped_column(String(40), index=True)
    agent_id: Mapped[str] = mapped_column(String(128), index=True)
    tool_name: Mapped[str] = mapped_column(String(128))
    arguments_json: Mapped[str] = mapped_column(Text)
    verdict: Mapped[str] = mapped_column(String(32), index=True)
    confidence_score: Mapped[float] = mapped_column(Float)
    red_team_risk: Mapped[float | None] = mapped_column(Float, nullable=True)
    compliance_risk: Mapped[float | None] = mapped_column(Float, nullable=True)
    reality_check_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    nonce: Mapped[str] = mapped_column(String(128))
    code_manifest_hash: Mapped[str] = mapped_column(String(128))
    merkle_leaf_hash: Mapped[str] = mapped_column(String(128))
    pqc_signature_hex: Mapped[str] = mapped_column(Text)
    key_fingerprint: Mapped[str] = mapped_column(String(128), default="")
    full_receipt_json: Mapped[str] = mapped_column(Text)


class EscrowAction(Base, SealedEntityMixin):
    """Human-in-the-loop escrow holds for PAUSED verdicts pending cryptographic sign-off."""

    __seal_plane__ = "conclave"
    __seal_object_type__ = "ESCROW_ACTION"
    __tablename__ = "escrow_actions"

    def seal_realm_id(self) -> str:
        """No tenant/realm column; the plane is the realm."""
        return "conclave"

    escrow_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    receipt_id: Mapped[str] = mapped_column(String(128), index=True)
    created_at: Mapped[str] = mapped_column(String(40))
    agent_id: Mapped[str] = mapped_column(String(128), index=True)
    tool_name: Mapped[str] = mapped_column(String(128))
    parameters_json: Mapped[str] = mapped_column(Text)
    confidence_score: Mapped[float] = mapped_column(Float)
    reasoning: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32), index=True)
    resolved_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    resolved_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class EscrowCosignature(Base, SealedEntityMixin):
    """Persistent ML-DSA-87 cosignature on a human-in-the-loop escrow action."""

    __seal_plane__ = "conclave"
    __seal_object_type__ = "ESCROW_COSIGNATURE"
    __tablename__ = "escrow_cosignatures"

    def seal_realm_id(self) -> str:
        return "conclave"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    escrow_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    signer_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    role: Mapped[str] = mapped_column(String(128), nullable=False)
    signature_hex: Mapped[str] = mapped_column(String(9254), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(String(40), nullable=False)


class PolicyInvariant(Base):
    """Enterprise sovereign policy rules evaluated by the ComplianceAgent."""

    __tablename__ = "policy_invariants"

    policy_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    domain: Mapped[str] = mapped_column(String(128), index=True)
    rule_name: Mapped[str] = mapped_column(String(128))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    max_amount_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    allowed_endpoints: Mapped[list | None] = mapped_column(JSON, nullable=True)
    rate_limit_per_minute: Mapped[int | None] = mapped_column(Integer, nullable=True)
    risk_penalty: Mapped[float | None] = mapped_column(Float, nullable=True)


class WaitlistEntry(Base):
    """Early-access waitlist candidates."""

    __tablename__ = "waitlist_entries"

    ticket_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    email: Mapped[str] = mapped_column(String(256), index=True)
    organization: Mapped[str | None] = mapped_column(String(256), nullable=True)
    created_at: Mapped[str] = mapped_column(String(40))
    ip_address: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(32), index=True)
    priority_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    referral_code: Mapped[str | None] = mapped_column(String(128), nullable=True)
    referred_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    referral_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ticket_mac: Mapped[str | None] = mapped_column(Text, nullable=True)
    assigned_batch: Mapped[str | None] = mapped_column(String(128), nullable=True)
    invited_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    onboarding_token: Mapped[str | None] = mapped_column(String(128), nullable=True)
    enterprise_survey: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at_epoch: Mapped[float | None] = mapped_column(Float, nullable=True)


class MockAccount(Base):
    """Mock ledger account for sandboxed financial drills."""

    __tablename__ = "mock_accounts"

    account_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    holder_name: Mapped[str] = mapped_column(String(128))
    balance_usd: Mapped[float] = mapped_column(Float, default=0.0)
    currency: Mapped[str] = mapped_column(String(8), default="USD")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class MockERPOrder(Base):
    """ERP ground-truth orders used for refund reconciliation drills."""

    __tablename__ = "mock_erp_orders"

    order_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    vendor_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    amount_usd: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class MockERPVendor(Base):
    """ERP ground-truth vendors used for wire-transfer reconciliation drills."""

    __tablename__ = "mock_erp_vendors"

    vendor_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    vendor_name: Mapped[str] = mapped_column(String(128))
    authorized_iban: Mapped[str] = mapped_column(String(128))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class GenesisEpochModel(Base):
    """Epoch 0 — the genesis key fingerprint and algorithm.

    Read by main.py at startup to log the root. Written once, by the
    ceremony, never updated.
    """

    __tablename__ = "genesis_epoch"

    epoch: Mapped[int] = mapped_column(Integer, primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(16))
    algorithm: Mapped[str] = mapped_column(String(32))
    public_key_hex: Mapped[str] = mapped_column(Text)
    recorded_at: Mapped[str] = mapped_column(String(32))
    receipts_at_genesis: Mapped[int] = mapped_column(Integer)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class CitadelKeyModel(Base):
    """A signing key in the registry — active or retired.

    Read by lib/merkle.py by raw SQL. The columns are exactly what migration
    0007 declares; lib/merkle.py:3353 asserts that parity.
    """

    __tablename__ = "citadel_keys"

    key_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(128), index=True)
    public_key_hex: Mapped[str] = mapped_column(Text)
    algorithm: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[float] = mapped_column(Float)
    retired_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, index=True)
