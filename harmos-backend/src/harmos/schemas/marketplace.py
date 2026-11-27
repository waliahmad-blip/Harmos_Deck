# -*- coding: utf-8 -*-
from __future__ import annotations
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field

class MarketplaceRegisterRequest(BaseModel):
    slug: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=128)
    realm_type: str = Field("P2P")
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
