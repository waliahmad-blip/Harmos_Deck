"""Wire models for the Harmos marketplace API.

These mirror the backend's Pydantic schemas exactly. A field added on the
server without a matching field here is a version skew the SDK reports rather
than silently drops.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

RealmType = Literal["P2P", "B2B", "B2C", "C2C", "B2B2C"]


class Signer(BaseModel):
    key_id: str
    public_key_hex: str
    key_class: str
    realm_scope: str


class Delegation(BaseModel):
    body: str
    signature_hex: str


class RegisterRequest(BaseModel):
    slug: str = Field(..., min_length=1, max_length=128)
    name: str = Field(..., min_length=1, max_length=128)
    realm_type: RealmType
    tagline: Optional[str] = None
    accent: Optional[str] = None


class RegisterResponse(BaseModel):
    realm_id: str
    signer: Signer
    delegation: Delegation
    seed_hex: str
    created_at: float


class VerifyRequest(BaseModel):
    key_id: str
    payload_b64: str
    signature_hex: str
    context: Optional[str] = None


class VerifyResponse(BaseModel):
    verified: bool
    key_id: str
    public_key_hex: str
    realm_id: Optional[str] = None
    checked_at: float
    reason: str = ""
    reason_code: str = ""
