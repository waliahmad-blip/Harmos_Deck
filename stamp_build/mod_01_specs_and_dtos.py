# -*- coding: utf-8 -*-
"""
Harmos Stamp: Universal Global Trust & Zero-Custody Verification Protocol
Module 01: Specifications, Enums, and Cryptographic Data Transfer Objects (DTOs)
USPTO Patent Application #63/915,788 | Chapter 4: Universal Global Trust Stamp
MLTA Layer 1 (Provenance & Commitments) & Layer 2 (Silicon PUF Binding)
"""
import enum
import time
import json
import hashlib
from typing import Dict, Any, List, Optional, Set, Tuple
from dataclasses import dataclass, field, asdict


class AssetType(str, enum.Enum):
    PHYSICAL_COMMODITY = "PHYSICAL_COMMODITY"
    LUXURY_COLLECTIBLE = "LUXURY_COLLECTIBLE"
    REAL_ESTATE_DEED = "REAL_ESTATE_DEED"
    SOVEREIGN_IP = "SOVEREIGN_IP"
    AI_DATASET_MODEL = "AI_DATASET_MODEL"
    AEROSPACE_COMPONENT = "AEROSPACE_COMPONENT"


class TwinStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    IN_ESCROW = "IN_ESCROW"
    TRANSFERRED = "TRANSFERRED"
    REVOKED = "REVOKED"
    DISPUTED = "DISPUTED"


class EscrowStatus(str, enum.Enum):
    INITIALIZED = "INITIALIZED"
    COLLATERAL_LOCKED = "COLLATERAL_LOCKED"
    ZK_PROVED = "ZK_PROVED"
    RELEASED_TO_SELLER = "RELEASED_TO_SELLER"
    REFUNDED_TO_BUYER = "REFUNDED_TO_BUYER"
    ARBITRATED_SPLIT = "ARBITRATED_SPLIT"
    DISPUTED = "DISPUTED"


class EscrowRole(str, enum.Enum):
    BUYER = "BUYER"
    SELLER = "SELLER"
    ATTESTOR = "ATTESTOR"
    ARBITRATOR = "ARBITRATOR"


class PUFTamperStatus(str, enum.Enum):
    VERIFIED = "VERIFIED"
    TAMPERED_REVOKED = "TAMPERED_REVOKED"
    IMPEDANCE_DRIFT = "IMPEDANCE_DRIFT"
    EXPIRED = "EXPIRED"


class SanctionsClearanceStatus(str, enum.Enum):
    CLEARED = "CLEARED"
    SANCTIONED_BLOCKED = "SANCTIONED_BLOCKED"
    RESTRICTED_REVIEW = "RESTRICTED_REVIEW"


class ForfeitureStatus(str, enum.Enum):
    IN_GOOD_STANDING = "IN_GOOD_STANDING"
    FORFEITED = "FORFEITED"
    DISPUTED = "DISPUTED"


class RateLockStatus(str, enum.Enum):
    LOCKED = "LOCKED"
    EXECUTED = "EXECUTED"
    EXPIRED = "EXPIRED"
    SLIPPAGE_BREACH = "SLIPPAGE_BREACH"


@dataclass
class ImpedanceVector:
    resistance_ohms: float
    reactance_ohms: float
    resonance_mhz: float
    q_factor: float

    def magnitude(self) -> float:
        return (self.resistance_ohms ** 2 + self.reactance_ohms ** 2) ** 0.5


@dataclass
class PUFChallengeResponse:
    challenge_hex: str
    response_hex: str
    helper_data_hex: str
    impedance: ImpedanceVector
    measured_temperature_c: float
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "challenge_hex": self.challenge_hex,
            "response_hex": self.response_hex,
            "helper_data_hex": self.helper_data_hex,
            "impedance_magnitude_ohms": self.impedance.magnitude(),
            "resonance_mhz": self.impedance.resonance_mhz,
            "measured_temperature_c": self.measured_temperature_c,
            "timestamp": self.timestamp,
        }


@dataclass
class PUFBindingCertificate:
    certificate_id: str
    tag_id: str
    twin_id: str
    asset_serial: str
    nominal_impedance_ohms: float
    impedance_tolerance_pct: float
    nominal_resonance_mhz: float
    enrolled_at: str
    status: str
    certificate_digest: str
    attestor_signature: str
    attestor_public_key: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def canonical_digest(self) -> str:
        payload = {
            "certificate_id": self.certificate_id,
            "tag_id": self.tag_id,
            "twin_id": self.twin_id,
            "asset_serial": self.asset_serial,
            "nominal_impedance_ohms": round(self.nominal_impedance_ohms, 4),
            "impedance_tolerance_pct": round(self.impedance_tolerance_pct, 4),
            "nominal_resonance_mhz": round(self.nominal_resonance_mhz, 4),
            "enrolled_at": self.enrolled_at,
            "status": self.status,
            "attestor_public_key": self.attestor_public_key,
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha3_256(canonical.encode("utf-8")).hexdigest()


@dataclass
class DigitalTwinRecord:
    twin_id: str
    asset_name: str
    asset_type: str
    puf_fingerprint: str
    owner_public_key: str
    registered_at: str
    status: str
    metadata_hash: str
    jurisdiction: str
    attestation_signature: str
    puf_certificate_id: Optional[str] = None
    provenance_chain: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def canonical_digest(self) -> str:
        payload = {
            "twin_id": self.twin_id,
            "asset_name": self.asset_name,
            "asset_type": self.asset_type,
            "puf_fingerprint": self.puf_fingerprint,
            "owner_public_key": self.owner_public_key,
            "registered_at": self.registered_at,
            "status": self.status,
            "metadata_hash": self.metadata_hash,
            "jurisdiction": self.jurisdiction,
            "puf_certificate_id": self.puf_certificate_id or "",
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha3_256(canonical.encode("utf-8")).hexdigest()
@dataclass
class MultisigEscrowContract:
    escrow_id: str
    twin_id: str
    amount_usd: float
    currency: str
    buyer_pubkey: str
    seller_pubkey: str
    attestor_pubkey: str
    arbitrator_pubkey: str
    signatures: Dict[str, str] = field(default_factory=dict)
    status: str = EscrowStatus.INITIALIZED.value
    created_at: str = ""
    resolved_at: Optional[str] = None
    lock_hash: str = ""
    dispute_reason: Optional[str] = None
    arbitration_award: Optional[Dict[str, float]] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def contract_digest(self) -> str:
        payload = {
            "escrow_id": self.escrow_id,
            "twin_id": self.twin_id,
            "amount_usd": round(self.amount_usd, 4),
            "currency": self.currency,
            "buyer_pubkey": self.buyer_pubkey,
            "seller_pubkey": self.seller_pubkey,
            "attestor_pubkey": self.attestor_pubkey,
            "arbitrator_pubkey": self.arbitrator_pubkey,
            "status": self.status,
            "created_at": self.created_at,
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha3_256(canonical.encode("utf-8")).hexdigest()


@dataclass
class AssetDisclosureItem:
    item_category: str
    declared_state: str
    epistemic_confidence: float
    known_defects: List[str]
    supporting_document_hashes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class MirrorStatementRecord:
    statement_id: str
    twin_id: str
    declarant_pubkey: str
    timestamp: str
    disclosures: List[Dict[str, Any]]
    reputation_stake_amount_usd: float
    reputation_stake_locked: bool
    forfeiture_status: str
    forfeiture_reason: Optional[str]
    statement_digest: str
    declarant_signature: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def canonical_digest(self) -> str:
        payload = {
            "statement_id": self.statement_id,
            "twin_id": self.twin_id,
            "declarant_pubkey": self.declarant_pubkey,
            "timestamp": self.timestamp,
            "disclosures": self.disclosures,
            "reputation_stake_amount_usd": round(self.reputation_stake_amount_usd, 2),
            "forfeiture_status": self.forfeiture_status,
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha3_256(canonical.encode("utf-8")).hexdigest()


@dataclass
class CustomsComplianceManifest:
    manifest_id: str
    export_jurisdiction: str
    import_jurisdiction: str
    commodity_code_hs: str
    asset_valuation_usd: float
    sanctions_clearance: bool
    tariff_schedule_hash: str
    compliance_certificate_hash: str
    timestamp: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class FXRateQuote:
    pair: str
    rate: float
    bid: float
    ask: float
    oracle_id: str
    confidence_score: float
    ttl_seconds: int
    oracle_signature: str
    quoted_at: float = field(default_factory=time.time)

    def canonical_digest(self) -> str:
        s = f"{self.pair}:{self.rate:.6f}:{self.bid:.6f}:{self.ask:.6f}:{self.oracle_id}:{self.quoted_at:.0f}"
        return hashlib.sha3_256(s.encode("utf-8")).hexdigest()

    def is_expired(self) -> bool:
        return time.time() > (self.quoted_at + self.ttl_seconds)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class RateLockAgreement:
    lock_id: str
    escrow_id: str
    base_currency: str
    target_currency: str
    locked_rate: float
    max_slippage_bps: int
    base_amount: float
    target_amount: float
    expires_at: float
    status: str
    lock_signature: str
    created_at: float = field(default_factory=time.time)

    def canonical_digest(self) -> str:
        s = f"{self.lock_id}:{self.escrow_id}:{self.base_currency}:{self.target_currency}:{self.locked_rate:.6f}:{self.base_amount:.2f}:{self.target_amount:.2f}:{self.expires_at:.0f}"
        return hashlib.sha3_256(s.encode("utf-8")).hexdigest()

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class AtomicSettlementAgreement:
    agreement_id: str
    twin_id: str
    amount_usd: float
    buyer_pubkey: str
    seller_pubkey: str
    attestor_pubkey: str
    arbitrator_pubkey: str
    state: str
    zk_delivery_proof_id: Optional[str]
    customs_manifest_id: Optional[str]
    signatures: Dict[str, str] = field(default_factory=dict)
    created_at: str = ""
    settled_at: Optional[str] = None
    agreement_digest: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def canonical_digest(self) -> str:
        payload = {
            "agreement_id": self.agreement_id,
            "twin_id": self.twin_id,
            "amount_usd": round(self.amount_usd, 4),
            "buyer_pubkey": self.buyer_pubkey,
            "seller_pubkey": self.seller_pubkey,
            "attestor_pubkey": self.attestor_pubkey,
            "arbitrator_pubkey": self.arbitrator_pubkey,
            "state": self.state,
            "zk_delivery_proof_id": self.zk_delivery_proof_id or "",
            "customs_manifest_id": self.customs_manifest_id or "",
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha3_256(canonical.encode("utf-8")).hexdigest()

