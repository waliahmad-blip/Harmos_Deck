# -*- coding: utf-8 -*-
"""Harmos API v1 — CUSTODIAN Schemas (Treasury & Custody Plane)
USPTO Patent #63/915,788

Contracts for wallets, holds, settlements, the hash-chained ledger, payout
schedules, withdrawal policies and the cosign withdrawal flow.
"""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

PayoutInterval = Literal["DAILY", "WEEKLY", "MONTHLY"]


# ── Wallets ──────────────────────────────────────────────────────────────────

class WalletCreateRequest(BaseModel):
    owner: str = Field(..., min_length=1, max_length=128)
    label: str = Field(..., min_length=1, max_length=128)
    currency: str = Field("HCR", max_length=16)


class WalletUpdateRequest(BaseModel):
    label: Optional[str] = Field(None, min_length=1, max_length=128)
    metadata: Optional[Dict[str, Any]] = None


class WalletFreezeRequest(BaseModel):
    reason: str = Field(..., min_length=1, max_length=256)


class WalletResponse(BaseModel):
    wallet_id: str
    owner: str
    label: str
    currency: str
    balance: float
    held: float
    available: float
    status: str
    frozen_reason: Optional[str] = None
    metadata: Dict[str, Any] = {}
    created_at: str
    closed_at: Optional[str] = None


class WalletListResponse(BaseModel):
    wallets: List[WalletResponse]
    total: int


class FundRequest(BaseModel):
    amount: float = Field(..., gt=0)
    note: str = Field("", max_length=256)


# ── Holds ────────────────────────────────────────────────────────────────────

class HoldCreateRequest(BaseModel):
    wallet_id: str
    amount: float = Field(..., gt=0)
    reason: str = Field(..., min_length=1, max_length=256)
    reference: Optional[str] = None
    expires_in_hours: Optional[float] = Field(None, gt=0, le=2160)


class HoldExtendRequest(BaseModel):
    hours: float = Field(..., gt=0, le=2160)


class HoldPartialReleaseRequest(BaseModel):
    amount: float = Field(..., gt=0)


class HoldResponse(BaseModel):
    hold_id: str
    wallet_id: str
    amount: float
    released_amount: float = 0.0
    outstanding: float = 0.0
    reason: str
    reference: Optional[str] = None
    status: str
    placed_at: str
    expires_at: Optional[str] = None
    extended_count: int = 0
    resolved_at: Optional[str] = None


class HoldListResponse(BaseModel):
    holds: List[HoldResponse]
    total: int


# ── Settlements ──────────────────────────────────────────────────────────────

class SettlementCreateRequest(BaseModel):
    from_wallet: str
    to_wallet: str
    amount: float = Field(..., gt=0)
    reference: Optional[str] = None
    hold_id: Optional[str] = None
    memo: str = Field("", max_length=256)


class SettlementQuoteRequest(BaseModel):
    amount: float = Field(..., gt=0)


class SettlementBatchExecuteRequest(BaseModel):
    batch_ids: List[str] = Field(..., min_length=1, max_length=25)


class SettlementResponse(BaseModel):
    batch_id: str
    created_at: str
    from_wallet: str
    to_wallet: str
    amount: float
    fee: float
    reference: Optional[str] = None
    hold_id: Optional[str] = None
    memo: str = ""
    status: str
    executed_at: Optional[str] = None
    cancelled_at: Optional[str] = None


class SettlementListResponse(BaseModel):
    settlements: List[SettlementResponse]
    total: int


# ── Ledger ───────────────────────────────────────────────────────────────────

class LedgerEntryResponse(BaseModel):
    entry_id: str
    wallet_id: str
    ts: str
    kind: str
    amount: float
    balance_after: float
    reference: Optional[str] = None
    note: str
    prev_entry_hash: str = ""
    entry_hash: str = ""


class LedgerListResponse(BaseModel):
    entries: List[LedgerEntryResponse]
    total: int


# ── Payouts ──────────────────────────────────────────────────────────────────

class PayoutScheduleRequest(BaseModel):
    wallet_id: str
    amount: float = Field(..., gt=0)
    destination: str = Field(..., min_length=1, max_length=256)
    interval: PayoutInterval = "WEEKLY"


class PayoutResponse(BaseModel):
    payout_id: str
    wallet_id: str
    amount: float
    destination: str
    interval: str
    status: str
    next_run: str
    last_run: Optional[str] = None
    runs_completed: int = 0
    created_at: str


class PayoutListResponse(BaseModel):
    payouts: List[PayoutResponse]
    total: int


# ── Withdrawal policies ──────────────────────────────────────────────────────

class WithdrawalPolicyRequest(BaseModel):
    wallet_id: str
    daily_cap: float = Field(..., gt=0)
    per_tx_cap: float = Field(..., gt=0)
    require_cosign: bool = True


class WithdrawalPolicyResponse(BaseModel):
    policy_id: str
    wallet_id: str
    daily_cap: float
    per_tx_cap: float
    require_cosign: bool
    updated_at: str


# ── Withdrawals (cosign flow) ────────────────────────────────────────────────

class WithdrawalCreateRequest(BaseModel):
    wallet_id: str
    amount: float = Field(..., gt=0)
    destination: str = Field(..., min_length=1, max_length=256)
    reason: str = Field("", max_length=256)
    requested_by: str = Field(..., min_length=1, max_length=128)


class WithdrawalApproveRequest(BaseModel):
    cosigned_by: str = Field(..., min_length=1, max_length=128)
    signature_hex: str = Field(..., min_length=9254, max_length=9254,
                               description="ML-DSA-87 signature, 9254 lowercase hex (FIPS 204)")

    @field_validator("signature_hex")
    @classmethod
    def _validate_signature_hex(cls, v: str) -> str:
        import re
        if re.fullmatch(r"[0-9a-f]{9254}", v) is None:
            raise ValueError("signature_hex must be exactly 9254 lowercase hex characters")
        return v


class WithdrawalResponse(BaseModel):
    withdrawal_id: str
    wallet_id: str
    amount: float
    destination: str
    reason: str
    status: str
    requested_by: str
    requested_at: str
    cosigned_by: Optional[str] = None
    cosigned_at: Optional[str] = None
    executed_at: Optional[str] = None
    cosign_signature_hex: Optional[str] = None


class CosignerOut(BaseModel):
    signer_id: str
    status: str
    key_fingerprint: str
    algorithm: str = "ML-DSA-87"


class CosignerListResponse(BaseModel):
    cosigners: List[CosignerOut]


class CosignTranscriptResponse(BaseModel):
    withdrawal_id: str
    context: str
    transcript_hex: str
    signature_scheme: str = "ML-DSA-87"


class WithdrawalListResponse(BaseModel):
    withdrawals: List[WithdrawalResponse]
    total: int


# ── Stats ────────────────────────────────────────────────────────────────────

class CustodyStatsResponse(BaseModel):
    wallets: int
    wallets_active: int = 0
    wallets_frozen: int = 0
    total_balance: float
    total_held: float
    active_holds: int
    settlements_queued: int
    settlements_executed: int
    fees_collected: float = 0.0
    payouts_scheduled: int
    withdrawals_pending_cosign: int = 0
    withdrawals_executed: int = 0
    custody_mode: str
