# -*- coding: utf-8 -*-
"""Pydantic Schemas — Citadel Hardware Root-of-Trust"""
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ExtendPCRRequest(BaseModel):
    pcr_index: int = Field(..., ge=0, le=23, description="TCG PCR Index (0-23)")
    measurement_hex: str = Field(..., description="Measurement hex or UTF-8 string to extend")


class SealDataRequest(BaseModel):
    plaintext: str = Field(..., description="Plaintext secret data to seal under hardware PCR policy")
    pcr_indices: Optional[List[int]] = Field(default=None, description="Optional list of PCR indices to bind")


class UnsealDataRequest(BaseModel):
    envelope: Dict[str, Any] = Field(..., description="Sealed data envelope containing ciphertext and auth tag")


class VerifyQuoteRequest(BaseModel):
    quote: Dict[str, Any] = Field(..., description="Attestation quote dictionary to cryptographically verify")


class PUFVerifyRequest(BaseModel):
    challenge_nonce: str = Field(..., description="256-bit challenge nonce")
    response_hex: str = Field(..., description="Silicon PUF response hex string")
