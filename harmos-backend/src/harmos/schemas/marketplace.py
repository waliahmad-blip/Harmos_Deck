# -*- coding: utf-8 -*-
"""Marketplace registration (M1) + verification (M2) schemas."""
from __future__ import annotations

from typing import Any, Dict, Literal, Optional
from pydantic import BaseModel, Field


class MarketplaceRegisterRequest(BaseModel):
    slug: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=128)
    realm_type: Literal["P2P", "B2B", "B2C", "C2C", "B2B2C"] = Field("P2P")
    tagline: Optional[str] = Field(None, max_length=256)
    accent: str = Field("#00E5FF", max_length=8)


class SignerInfo(BaseModel):
    key_id: str
    public_key_hex: str
    key_class: str
    realm_scope: str


class DelegationInfo(BaseModel):
    body: Dict[str, Any]
    signature_hex: str


class MarketplaceRegisterResponse(BaseModel):
    realm_id: str
    slug: str
    realm_type: str
    signer: SignerInfo
    delegation: DelegationInfo
    seed_hex: str
    created_at: float


class MarketplaceVerifyRequest(BaseModel):
    key_id: str = Field(..., description="Signer key_id from M1 registration")
    payload_b64: str = Field(..., description="Base64-encoded canonical payload")
    signature_hex: str = Field(..., description="Hex ML-DSA-87 signature")
    context: str = Field(
        "HARMOS-SIG-V2:marketplace:verify",
        description="Context string; must match what the signer used")


class MarketplaceVerifyResponse(BaseModel):
    verified: bool
    key_id: str
    public_key_hex: str = ""
    realm_id: str = ""
    checked_at: float
    reason: str = ""
    reason_code: Literal[
        "", "key_not_registered", "signer_not_active",
        "payload_malformed", "signature_mismatch", "verify_error"
    ] = ""
