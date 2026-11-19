# -*- coding: utf-8 -*-
"""Pydantic Schemas — Machina"""
from typing import Any, Optional
from pydantic import BaseModel, Field, field_validator


class PassportRegisterRequest(BaseModel):
    agent_id: str
    operator_entity: str
    public_key_hex: str = Field(..., min_length=5184, max_length=5184,
                                description="ML-DSA-87 public key, 5184 lowercase hex (FIPS 204)")
    capabilities: list[str] = Field(default_factory=lambda: ["*"])

    @field_validator("public_key_hex")
    @classmethod
    def _validate_public_key_hex(cls, v: str) -> str:
        import re
        if re.fullmatch(r"[0-9a-f]{5184}", v) is None:
            raise ValueError(
                "public_key_hex must be exactly 5184 lowercase hex characters "
                "(ML-DSA-87, FIPS 204) — classical or malformed keys refused")
        return v
    validity_days: int = 365
    initial_reputation: int = 500
    hardware_attestation: Optional[dict[str, Any]] = None

class ChannelOpenRequest(BaseModel):
    agent_a_did: str
    agent_b_did: str
    agent_a_pubkey: str
    agent_b_pubkey: str
    deposit_a: float
    deposit_b: float = 0.0
    currency: str = "USDC"
    dispute_window_seconds: int = 3600

class ChannelTransferRequest(BaseModel):
    sender_did: str
    amount: float
    memo: str = "m2m_inference_payment"

class SLANegotiateRequest(BaseModel):
    consumer_did: str
    provider_did: str
    service_type: str = "INFERENCE_API"
    max_latency_ms: float = 50.0
    min_throughput_tps: float = 100.0
    min_uptime_pct: float = 99.95
    max_error_rate_pct: float = 0.05
    stake_deposit_usd: float = 5000.0
    duration_hours: int = 24
    slashing_penalty_pct: float = 20.0

class SLAVerifyBreachRequest(BaseModel):
    observed_latency_ms: float
    observed_tps: float
    observed_error_rate_pct: float
    sample_count: int = 1000

class ExchangeOrderRequest(BaseModel):
    agent_did: str
    resource_type: str = "GPU_A100_HR"
    side: str = "BID"
    price: float
    quantity: float

class StandardCertifyRequest(BaseModel):
    agent_did: str
    agent_id: str
    public_key_hex: str
    hardware_attested: bool = True
    has_post_quantum_keys: bool = True
    reality_grounded: bool = True
    reputation_score: int = 500
    sla_slashing_agreed: bool = True
    validity_days: int = 180