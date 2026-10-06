# -*- coding: utf-8 -*-
"""Pydantic Schemas — Stamp (Digital Twins, Escrow, FX, PUF)"""
from typing import Any, Optional, List, Dict
from pydantic import BaseModel, Field


class RegisterTwinRequest(BaseModel):
    asset_name: str
    asset_type: str = "PHYSICAL_COMMODITY"
    puf_fingerprint: str = ""
    owner_pubkey: str
    jurisdiction: str = "CH-ZURICH"
    metadata: Dict[str, Any] = Field(default_factory=dict)


class CreateMultisigEscrowRequest(BaseModel):
    twin_id: str
    amount_usd: float
    buyer_pubkey: str
    seller_pubkey: str
    attestor_pubkey: Optional[str] = None
    arbitrator_pubkey: Optional[str] = None
    currency: str = "USD"


class SignEscrowRequest(BaseModel):
    role: str
    signer_pubkey: str
    signature: str


class CrossBorderManifestRequest(BaseModel):
    export_jurisdiction: str
    import_jurisdiction: str
    commodity_hs_code: str = "8542.31.00"
    asset_valuation_usd: float = 45000.0


class CreateMirrorStatementRequest(BaseModel):
    twin_id: str
    declarant_pubkey: str
    disclosures: List[Dict[str, Any]]
    reputation_stake_amount_usd: float = 10_000.0


class EvaluateHonestyRequest(BaseModel):
    statement_id: str
    observed_audits: List[Dict[str, Any]]


class EnrollPUFTagRequest(BaseModel):
    twin_id: str
    asset_serial: str
    nominal_impedance_ohms: float = 50.0
    tolerance_pct: float = 5.0


class FXRateLockRequest(BaseModel):
    escrow_id: str
    base_currency: str
    target_currency: str
    base_amount: float
    duration_seconds: int = 3600
    max_slippage_bps: int = 25


class FileDisputeRequest(BaseModel):
    plaintiff_role: str
    reason: str


class ResolveArbitrationRequest(BaseModel):
    arbitrator_pubkey: str
    arbitrator_signature: str
    buyer_share_pct: float
    seller_share_pct: float
