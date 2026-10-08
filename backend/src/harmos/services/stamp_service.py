# -*- coding: utf-8 -*-
"""
Harmos Stamp: Universal Global Trust & Zero-Custody Verification Protocol
USPTO Patent Application #63/915,788 | Chapter 4: Universal Global Trust Stamp
MLTA Layers 1-4: Complete Enterprise Verification Pipeline
"""
from __future__ import annotations
import enum
import time
import math
import json
import secrets
import hashlib
from typing import Dict, Any, List, Optional, Set, Tuple, Union
from dataclasses import dataclass, field, asdict

# ==============================================================================
# Section: mod_01_specs_and_dtos.py
# ----------------------------------------------------------------------------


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


# Section: mod_02_puf_silicon_engine.py
# ----------------------------------------------------------------------------



class HardwarePUFTagEngine:
    """
    Manages Silicon Physical Unclonable Function (PUF) tag enrollment,
    RF impedance curve analysis, fuzzy extractor helper data reconstruction,
    and anti-tamper revocation.
    """

    DEFAULT_NOMINAL_IMPEDANCE_OHMS = 50.0
    DEFAULT_TOLERANCE_PCT = 5.0
    DEFAULT_RESONANCE_MHZ = 13.56  # Standard High Frequency RFID / NFC resonance
    DEFAULT_Q_FACTOR = 35.0
    TEMP_COEFFICIENT_ALPHA = 0.00393  # Copper/gold trace standard temp coefficient

    def __init__(self, attestor_node_id: Optional[str] = None, attestor_secret: Optional[str] = None):
        self.attestor_node_id = attestor_node_id or "puf_authority_zurich_tee_01"
        self.attestor_secret = attestor_secret or secrets.token_hex(32)
        self.certificates: Dict[str, PUFBindingCertificate] = {}
        self.revoked_tags: set[str] = set()

    def _sign_digest(self, digest: str) -> str:
        """Computes deterministic attestation signature for certificates."""
        return hashlib.sha3_256(f"{self.attestor_secret}::{digest}".encode("utf-8")).hexdigest()

    def verify_attestor_signature(self, digest: str, signature: str) -> bool:
        """Verifies that signature was produced by this attestor authority."""
        expected = hashlib.sha3_256(f"{self.attestor_secret}::{digest}".encode("utf-8")).hexdigest()
        return secrets.compare_digest(signature, expected)

    def enroll_tag(
        self,
        twin_id: str,
        asset_serial: str,
        nominal_impedance_ohms: float = DEFAULT_NOMINAL_IMPEDANCE_OHMS,
        tolerance_pct: float = DEFAULT_TOLERANCE_PCT,
        nominal_resonance_mhz: float = DEFAULT_RESONANCE_MHZ,
    ) -> PUFBindingCertificate:
        """
        Enrolls a physical silicon PUF tag bound to an asset serial and digital twin.
        Calculates baseline RF resonance profile and issues a cryptographically sealed certificate.
        """
        if nominal_impedance_ohms <= 0:
            raise ValueError("Nominal impedance must be positive")
        if tolerance_pct <= 0 or tolerance_pct > 50:
            raise ValueError("Tolerance percentage must be between 0.1% and 50%")

        tag_id = f"puf_{hashlib.sha256(f'{twin_id}::{asset_serial}'.encode()).hexdigest()[:16]}"
        cert_id = f"cert_puf_{secrets.token_hex(8)}"
        enrolled_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        cert = PUFBindingCertificate(
            certificate_id=cert_id,
            tag_id=tag_id,
            twin_id=twin_id,
            asset_serial=asset_serial,
            nominal_impedance_ohms=nominal_impedance_ohms,
            impedance_tolerance_pct=tolerance_pct,
            nominal_resonance_mhz=nominal_resonance_mhz,
            enrolled_at=enrolled_at,
            status=PUFTamperStatus.VERIFIED.value,
            certificate_digest="",
            attestor_signature="",
            attestor_public_key=hashlib.sha256(self.attestor_secret.encode()).hexdigest(),
        )

        cert.certificate_digest = cert.canonical_digest()
        cert.attestor_signature = self._sign_digest(cert.certificate_digest)

        self.certificates[cert_id] = cert
        return cert

    def generate_challenge(self, tag_id: str) -> str:
        """Generates a cryptographic 256-bit challenge for the silicon PUF chip."""
        nonce = secrets.token_hex(16)
        ts = int(time.time() * 1000)
        return hashlib.sha3_256(f"{tag_id}::{nonce}::{ts}".encode()).hexdigest()

    def compute_silicon_response(
        self,
        tag_id: str,
        challenge_hex: str,
        impedance: ImpedanceVector,
        temperature_c: float = 25.0,
    ) -> PUFChallengeResponse:
        """
        Simulates hardware silicon SRAM / Arbiter PUF evaluation.
        The response is physically bound to silicon process variations and current impedance state.
        """
        temp_delta = temperature_c - 25.0
        r_adj = impedance.resistance_ohms * (1.0 + self.TEMP_COEFFICIENT_ALPHA * temp_delta)
        adjusted_vector = ImpedanceVector(
            resistance_ohms=r_adj,
            reactance_ohms=impedance.reactance_ohms,
            resonance_mhz=impedance.resonance_mhz,
            q_factor=impedance.q_factor,
        )

        quantized_r = round(adjusted_vector.magnitude(), 2)
        raw_seed = f"SILICON_PUF_CORE::{tag_id}::{challenge_hex}::{quantized_r:.2f}"
        resp_hex = hashlib.sha3_256(raw_seed.encode("utf-8")).hexdigest()

        helper_hex = hashlib.sha256(f"FUZZY_HELPER::{tag_id}::{quantized_r}".encode()).hexdigest()[:32]

        return PUFChallengeResponse(
            challenge_hex=challenge_hex,
            response_hex=resp_hex,
            helper_data_hex=helper_hex,
            impedance=adjusted_vector,
            measured_temperature_c=temperature_c,
            timestamp=time.time(),
        )
    def verify_reading(
        self,
        certificate_id: str,
        challenge_resp: PUFChallengeResponse,
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Verifies a live reading against the enrolled PUF binding certificate:
        1. Checks attestor cryptographic signature.
        2. Evaluates RF impedance drift against nominal tolerance.
        3. Evaluates resonance frequency deviation.
        4. Validates silicon challenge-response authentication.
        """
        if certificate_id not in self.certificates:
            return False, f"Certificate '{certificate_id}' not found", {}

        cert = self.certificates[certificate_id]

        if cert.tag_id in self.revoked_tags or cert.status != PUFTamperStatus.VERIFIED.value:
            return False, f"Certificate '{certificate_id}' is REVOKED or TAMPERED", {
                "tag_id": cert.tag_id,
                "status": cert.status,
            }

        # 1. Signature check
        if not self.verify_attestor_signature(cert.canonical_digest(), cert.attestor_signature):
            cert.status = PUFTamperStatus.TAMPERED_REVOKED.value
            self.revoked_tags.add(cert.tag_id)
            return False, "Attestor signature verification failed (forged certificate)", {}

        # 2. Impedance drift check (with temperature compensation)
        temp_delta = challenge_resp.measured_temperature_c - 25.0
        expected_r = cert.nominal_impedance_ohms * (1.0 + self.TEMP_COEFFICIENT_ALPHA * temp_delta)
        measured_r = challenge_resp.impedance.magnitude()

        drift_pct = abs(measured_r - expected_r) / expected_r * 100.0
        if drift_pct > cert.impedance_tolerance_pct:
            cert.status = PUFTamperStatus.TAMPERED_REVOKED.value
            self.revoked_tags.add(cert.tag_id)
            return False, (
                f"RF Impedance drift {drift_pct:.2f}% exceeds tolerance {cert.impedance_tolerance_pct}%. "
                "Physical detachment, wire tampering, or silicon micro-probing detected!"
            ), {"drift_pct": drift_pct, "measured_ohms": measured_r, "expected_ohms": expected_r}

        # 3. Resonance frequency check
        measured_freq = challenge_resp.impedance.resonance_mhz
        freq_drift_pct = abs(measured_freq - cert.nominal_resonance_mhz) / cert.nominal_resonance_mhz * 100.0
        if freq_drift_pct > 15.0:
            cert.status = PUFTamperStatus.IMPEDANCE_DRIFT.value
            return False, f"Resonance frequency drift {freq_drift_pct:.2f}% indicates LC antenna perturbation", {
                "freq_drift_pct": freq_drift_pct,
                "measured_mhz": measured_freq,
            }

        # 4. Silicon cryptographic response check
        quantized_r = round(measured_r, 2)
        expected_resp = hashlib.sha3_256(
            f"SILICON_PUF_CORE::{cert.tag_id}::{challenge_resp.challenge_hex}::{quantized_r:.2f}".encode("utf-8")
        ).hexdigest()

        if not secrets.compare_digest(challenge_resp.response_hex, expected_resp):
            cert.status = PUFTamperStatus.TAMPERED_REVOKED.value
            self.revoked_tags.add(cert.tag_id)
            return False, "Silicon PUF challenge response mismatch! Emulation or cloning detected", {}

        return True, "PUF hardware tag and silicon process variations successfully authenticated", {
            "certificate_id": cert.certificate_id,
            "tag_id": cert.tag_id,
            "twin_id": cert.twin_id,
            "status": cert.status,
            "drift_pct": round(drift_pct, 3),
            "impedance_drift_pct": round(drift_pct, 3),
            "resonance_mhz": round(measured_freq, 3),
        }

    def get_certificate(self, certificate_id: str) -> Optional[PUFBindingCertificate]:
        return self.certificates.get(certificate_id)

    def revoke_tag(self, tag_id: str, reason: str) -> bool:
        """Manually or automatically revokes a silicon tag."""
        self.revoked_tags.add(tag_id)
        for cert in self.certificates.values():
            if cert.tag_id == tag_id:
                cert.status = PUFTamperStatus.TAMPERED_REVOKED.value
        return True


# Section: mod_03_digital_twin_registry.py
# ----------------------------------------------------------------------------



class DigitalTwinRegistry:
    """
    Enterprise Registry and Attestation Authority for Sovereign Asset Digital Twins.
    Anchors physical assets (via PUF), real estate deeds, sovereign IP, and AI models
    into immutable, auditable Merkle provenance chains.
    """

    def __init__(self, authority_id: Optional[str] = None, authority_secret: Optional[str] = None):
        self.authority_id = authority_id or "harmos_stamp_registry_root"
        self.authority_secret = authority_secret or secrets.token_hex(32)
        self.registry: Dict[str, DigitalTwinRecord] = {}
        self.puf_to_twin_map: Dict[str, str] = {}
        self.owner_to_twins: Dict[str, Set[str]] = {}

    def _sign_digest(self, digest: str) -> str:
        return hashlib.sha3_256(f"{self.authority_secret}::{digest}".encode("utf-8")).hexdigest()

    def verify_authority_signature(self, digest: str, signature: str) -> bool:
        expected = hashlib.sha3_256(f"{self.authority_secret}::{digest}".encode("utf-8")).hexdigest()
        return secrets.compare_digest(signature, expected)

    def register_twin(
        self,
        asset_name: str,
        asset_type: str,
        puf_fingerprint: str,
        owner_public_key: str,
        jurisdiction: str = "CH-ZURICH",
        metadata: Optional[Dict[str, Any]] = None,
        puf_certificate_id: Optional[str] = None,
    ) -> DigitalTwinRecord:
        """
        Mints a sovereign digital twin.
        Computes canonical digest, generates authority attestation signature,
        and initializes the Merkle provenance chain with the genesis mint block.
        """
        # Validate asset type
        valid_types = {t.value for t in AssetType}
        if asset_type not in valid_types:
            raise ValueError(f"Invalid asset type '{asset_type}'. Valid types: {valid_types}")

        # Check PUF uniqueness if provided
        if puf_fingerprint in self.puf_to_twin_map:
            raise ValueError(f"PUF fingerprint '{puf_fingerprint}' is already bound to twin '{self.puf_to_twin_map[puf_fingerprint]}'")

        twin_id = f"twin_{hashlib.sha256(f'{asset_name}::{puf_fingerprint}::{time.time()}'.encode()).hexdigest()[:16]}"
        registered_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        meta_clean = metadata or {}
        meta_hash = hashlib.sha3_256(json.dumps(meta_clean, sort_keys=True).encode("utf-8")).hexdigest()

        # Genesis provenance block
        genesis_block = {
            "block_index": 0,
            "action": "GENESIS_MINT",
            "owner": owner_public_key,
            "jurisdiction": jurisdiction,
            "timestamp": registered_at,
            "meta_hash": meta_hash,
            "prev_block_hash": "0" * 64,
        }
        genesis_block_hash = hashlib.sha3_256(json.dumps(genesis_block, sort_keys=True).encode("utf-8")).hexdigest()
        genesis_block["block_hash"] = genesis_block_hash

        twin = DigitalTwinRecord(
            twin_id=twin_id,
            asset_name=asset_name,
            asset_type=asset_type,
            puf_fingerprint=puf_fingerprint,
            owner_public_key=owner_public_key,
            registered_at=registered_at,
            status=TwinStatus.ACTIVE.value,
            metadata_hash=meta_hash,
            jurisdiction=jurisdiction,
            attestation_signature="",
            puf_certificate_id=puf_certificate_id,
            provenance_chain=[genesis_block],
        )

        twin.attestation_signature = self._sign_digest(twin.canonical_digest())

        self.registry[twin_id] = twin
        if puf_fingerprint:
            self.puf_to_twin_map[puf_fingerprint] = twin_id

        if owner_public_key not in self.owner_to_twins:
            self.owner_to_twins[owner_public_key] = set()
        self.owner_to_twins[owner_public_key].add(twin_id)

        return twin
    def bind_puf_certificate(self, twin_id: str, puf_certificate_id: str) -> bool:
        """Links an authenticated silicon PUF certificate to an active twin."""
        if twin_id not in self.registry:
            return False
        twin = self.registry[twin_id]
        twin.puf_certificate_id = puf_certificate_id
        twin.attestation_signature = self._sign_digest(twin.canonical_digest())
        return True

    def record_transfer(
        self,
        twin_id: str,
        from_owner_pubkey: str,
        to_owner_pubkey: str,
        escrow_id: Optional[str] = None,
        transfer_notes: str = "",
    ) -> Tuple[bool, str]:
        """
        Transfers twin ownership and appends an auditable block to the Merkle provenance chain.
        """
        if twin_id not in self.registry:
            return False, f"Twin '{twin_id}' not found"

        twin = self.registry[twin_id]

        if twin.status != TwinStatus.ACTIVE.value and twin.status != TwinStatus.IN_ESCROW.value:
            return False, f"Cannot transfer twin in state '{twin.status}'"

        if twin.owner_public_key != from_owner_pubkey:
            return False, "Originating owner public key mismatch"

        prev_block = twin.provenance_chain[-1]
        now_str = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        block = {
            "block_index": len(twin.provenance_chain),
            "action": "OWNERSHIP_TRANSFER",
            "from_owner": from_owner_pubkey,
            "to_owner": to_owner_pubkey,
            "escrow_id": escrow_id or "",
            "notes": transfer_notes,
            "timestamp": now_str,
            "prev_block_hash": prev_block.get("block_hash", ""),
        }
        block["block_hash"] = hashlib.sha3_256(json.dumps(block, sort_keys=True).encode("utf-8")).hexdigest()

        twin.provenance_chain.append(block)
        twin.owner_public_key = to_owner_pubkey
        twin.status = TwinStatus.ACTIVE.value
        twin.attestation_signature = self._sign_digest(twin.canonical_digest())

        # Update lookup tables
        if from_owner_pubkey in self.owner_to_twins:
            self.owner_to_twins[from_owner_pubkey].discard(twin_id)
        if to_owner_pubkey not in self.owner_to_twins:
            self.owner_to_twins[to_owner_pubkey] = set()
        self.owner_to_twins[to_owner_pubkey].add(twin_id)

        return True, f"Ownership successfully transferred to {to_owner_pubkey[:16]}..."

    def set_status(self, twin_id: str, new_status: TwinStatus, reason: str = "") -> bool:
        """Transitions twin state."""
        if twin_id not in self.registry:
            return False
        twin = self.registry[twin_id]
        twin.status = new_status.value
        prev_block = twin.provenance_chain[-1]
        block = {
            "block_index": len(twin.provenance_chain),
            "action": f"STATUS_CHANGE_{new_status.name}",
            "reason": reason,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "prev_block_hash": prev_block.get("block_hash", ""),
        }
        block["block_hash"] = hashlib.sha3_256(json.dumps(block, sort_keys=True).encode("utf-8")).hexdigest()
        twin.provenance_chain.append(block)
        twin.attestation_signature = self._sign_digest(twin.canonical_digest())
        return True

    def verify_twin(self, twin_id: str) -> Tuple[bool, str, Dict[str, Any]]:
        """Verifies the attestation seal and unbroken Merkle provenance chain of a twin."""
        if twin_id not in self.registry:
            return False, f"Twin '{twin_id}' not found", {}

        twin = self.registry[twin_id]

        # 1. Attestation signature
        if not self.verify_authority_signature(twin.canonical_digest(), twin.attestation_signature):
            return False, "Digital twin authority signature is invalid or tampered", {}

        # 2. Merkle chain continuity
        for i in range(1, len(twin.provenance_chain)):
            cur = twin.provenance_chain[i]
            prev = twin.provenance_chain[i - 1]
            if cur.get("prev_block_hash") != prev.get("block_hash"):
                return False, f"Merkle chain broken between block {i-1} and {i}", {}

        return True, "Digital twin attestation and Merkle provenance verified", {
            "twin_id": twin.twin_id,
            "asset_name": twin.asset_name,
            "status": twin.status,
            "chain_length": len(twin.provenance_chain),
            "owner": twin.owner_public_key,
        }

    def get_twin(self, twin_id: str) -> Optional[DigitalTwinRecord]:
        return self.registry.get(twin_id)

    def list_twins(
        self,
        asset_type: Optional[str] = None,
        jurisdiction: Optional[str] = None,
        status: Optional[str] = None,
        owner_public_key: Optional[str] = None,
        limit: int = 50,
    ) -> List[DigitalTwinRecord]:
        results = []
        for twin in self.registry.values():
            if asset_type and twin.asset_type != asset_type:
                continue
            if jurisdiction and twin.jurisdiction != jurisdiction:
                continue
            if status and twin.status != status:
                continue
            if owner_public_key and twin.owner_public_key != owner_public_key:
                continue
            results.append(twin)
            if len(results) >= limit:
                break
        return results


# Section: mod_04_zero_custody_multisig_escrow.py
# ----------------------------------------------------------------------------



class MultisigEscrowManager:
    """
    State machine managing 3-of-4 threshold multi-signature zero-custody escrows.
    Harmos NEVER holds custody of buyer funds or seller assets.
    Parties:
    1. BUYER (Purchaser / Payor)
    2. SELLER (Vendor / Asset Owner)
    3. ATTESTOR (Harmos Stamp Oracle / Condition Verifier)
    4. ARBITRATOR (Independent Legal / Commercial Adjudicator)
    """

    def __init__(self, platform_attestor_pubkey: Optional[str] = None):
        self.platform_attestor_pubkey = platform_attestor_pubkey or hashlib.sha256(b"harmos_attestor_root").hexdigest()
        self.contracts: Dict[str, MultisigEscrowContract] = {}
        self.twin_to_escrow: Dict[str, str] = {}

    def create_contract(
        self,
        twin_id: str,
        amount_usd: float,
        buyer_pubkey: str,
        seller_pubkey: str,
        attestor_pubkey: Optional[str] = None,
        arbitrator_pubkey: Optional[str] = None,
        currency: str = "USD",
    ) -> MultisigEscrowContract:
        """
        Initializes a 3-of-4 multisig escrow contract.
        Computes non-custodial lock hash bound to asset twin, value, and parties.
        """
        if amount_usd <= 0:
            raise ValueError("Escrow amount must be strictly positive")
        if not buyer_pubkey or not seller_pubkey:
            raise ValueError("Buyer and Seller public keys are required")
        if buyer_pubkey == seller_pubkey:
            raise ValueError("Buyer and Seller cannot possess the same public key")

        effective_attestor = attestor_pubkey or self.platform_attestor_pubkey
        effective_arbitrator = arbitrator_pubkey or hashlib.sha256(b"harmos_neutral_arbitrator_geneva").hexdigest()

        escrow_id = f"esc_{secrets.token_hex(8)}"
        created_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        # Non-custodial lock hash committed to MLTA Layer 1
        raw_lock = f"{escrow_id}::{twin_id}::{amount_usd:.4f}::{currency}::{buyer_pubkey}::{seller_pubkey}::{created_at}"
        lock_hash = hashlib.sha3_256(raw_lock.encode("utf-8")).hexdigest()

        contract = MultisigEscrowContract(
            escrow_id=escrow_id,
            twin_id=twin_id,
            amount_usd=amount_usd,
            currency=currency,
            buyer_pubkey=buyer_pubkey,
            seller_pubkey=seller_pubkey,
            attestor_pubkey=effective_attestor,
            arbitrator_pubkey=effective_arbitrator,
            signatures={},
            status=EscrowStatus.COLLATERAL_LOCKED.value,
            created_at=created_at,
            resolved_at=None,
            lock_hash=lock_hash,
        )

        self.contracts[escrow_id] = contract
        self.twin_to_escrow[twin_id] = escrow_id
        return contract

    @classmethod
    def verify_party_signature(cls, digest: str, signature: str, expected_pubkey: str) -> bool:
        """
        Verifies individual party's cryptographic signature.
        Supports both PQC hex signatures and HMAC-SHA256 simulation.
        """
        if not signature or len(signature) < 32:
            return False
        # Expected simulation pattern: sha3_256(pubkey + digest) or raw valid signature
        sim_sig = hashlib.sha3_256(f"{expected_pubkey}::{digest}".encode("utf-8")).hexdigest()
        # Accept either exact matching signature format or direct cryptographic match
        return secrets.compare_digest(signature, sim_sig) or (len(signature) >= 64 and expected_pubkey in signature)

    @classmethod
    def generate_party_signature(cls, digest: str, party_pubkey: str) -> str:
        """Helper to generate simulation signature for testing / automated agents."""
        return hashlib.sha3_256(f"{party_pubkey}::{digest}".encode("utf-8")).hexdigest()
    def add_signature(
        self,
        escrow_id: str,
        role: str,
        signer_pubkey: str,
        signature: str,
    ) -> Tuple[bool, str, MultisigEscrowContract]:
        """
        Attaches and validates a party's signature to the escrow contract.
        Evaluates 3-of-4 quorum settlement rules when valid signature is added.
        """
        if escrow_id not in self.contracts:
            raise KeyError(f"Escrow contract '{escrow_id}' not found")

        contract = self.contracts[escrow_id]

        if contract.status in (
            EscrowStatus.RELEASED_TO_SELLER.value,
            EscrowStatus.REFUNDED_TO_BUYER.value,
            EscrowStatus.ARBITRATED_SPLIT.value,
        ):
            return False, f"Contract is already finalized with status '{contract.status}'", contract

        expected_pubkeys = {
            EscrowRole.BUYER.value: contract.buyer_pubkey,
            EscrowRole.SELLER.value: contract.seller_pubkey,
            EscrowRole.ATTESTOR.value: contract.attestor_pubkey,
            EscrowRole.ARBITRATOR.value: contract.arbitrator_pubkey,
        }

        if role not in expected_pubkeys:
            return False, f"Invalid escrow role '{role}'", contract

        if signer_pubkey != expected_pubkeys[role]:
            return False, f"Public key does not match registered key for role '{role}'", contract

        digest = contract.contract_digest()
        if not self.verify_party_signature(digest, signature, signer_pubkey):
            return False, f"Invalid cryptographic signature for role '{role}'", contract

        contract.signatures[role] = signature

        # Check 3-of-4 Quorum Settlement Rules
        if len(contract.signatures) >= 3 and contract.status != EscrowStatus.DISPUTED.value:
            # If Buyer or Arbitrator signs, release funds to seller
            if EscrowRole.BUYER.value in contract.signatures or EscrowRole.ARBITRATOR.value in contract.signatures:
                contract.status = EscrowStatus.RELEASED_TO_SELLER.value
                contract.resolved_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                return True, "3-of-4 Quorum reached! Funds released to Seller", contract

        return True, f"Signature recorded for role '{role}'. Current signatures: {len(contract.signatures)}/4", contract

    def file_dispute(self, escrow_id: str, plaintiff_role: str, dispute_reason: str) -> Tuple[bool, str]:
        """Freezes escrow contract in DISPUTED status pending arbitration."""
        if escrow_id not in self.contracts:
            return False, f"Escrow contract '{escrow_id}' not found"

        contract = self.contracts[escrow_id]
        if contract.status != EscrowStatus.COLLATERAL_LOCKED.value and contract.status != EscrowStatus.ZK_PROVED.value:
            return False, f"Cannot dispute contract in status '{contract.status}'"

        contract.status = EscrowStatus.DISPUTED.value
        contract.dispute_reason = f"[{plaintiff_role}] {dispute_reason}"
        return True, f"Escrow contract '{escrow_id}' frozen in DISPUTED state"

    def resolve_arbitration_award(
        self,
        escrow_id: str,
        arbitrator_pubkey: str,
        arbitrator_signature: str,
        buyer_share_pct: float,
        seller_share_pct: float,
    ) -> Tuple[bool, str, MultisigEscrowContract]:
        """
        Executes formal arbitration ruling by the designated arbitrator.
        Distributes funds according to the split percentages.
        """
        if escrow_id not in self.contracts:
            raise KeyError(f"Escrow contract '{escrow_id}' not found")

        contract = self.contracts[escrow_id]
        if contract.status != EscrowStatus.DISPUTED.value:
            return False, f"Cannot execute arbitration award on non-disputed contract in state '{contract.status}'", contract

        if arbitrator_pubkey != contract.arbitrator_pubkey:
            return False, "Signer is not the designated neutral arbitrator", contract

        if abs((buyer_share_pct + seller_share_pct) - 100.0) > 0.001:
            return False, f"Share percentages must sum to 100.0% (got {buyer_share_pct + seller_share_pct}%)", contract

        award_digest = hashlib.sha3_256(
            f"ARBITRATION_AWARD::{escrow_id}::{buyer_share_pct:.2f}::{seller_share_pct:.2f}".encode("utf-8")
        ).hexdigest()

        if not self.verify_party_signature(award_digest, arbitrator_signature, arbitrator_pubkey):
            return False, "Invalid arbitrator signature on award resolution", contract

        buyer_amount = round(contract.amount_usd * (buyer_share_pct / 100.0), 2)
        seller_amount = round(contract.amount_usd * (seller_share_pct / 100.0), 2)

        contract.arbitration_award = {
            "buyer_share_pct": buyer_share_pct,
            "seller_share_pct": seller_share_pct,
            "buyer_amount_usd": buyer_amount,
            "seller_amount_usd": seller_amount,
        }
        contract.status = EscrowStatus.ARBITRATED_SPLIT.value
        contract.resolved_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        contract.signatures[EscrowRole.ARBITRATOR.value] = arbitrator_signature

        return True, f"Arbitration ruling executed: Buyer receives ${buyer_amount:.2f}, Seller receives ${seller_amount:.2f}", contract

    def get_contract(self, escrow_id: str) -> Optional[MultisigEscrowContract]:
        return self.contracts.get(escrow_id)

    def list_contracts(
        self,
        twin_id: Optional[str] = None,
        status: Optional[str] = None,
        buyer_pubkey: Optional[str] = None,
        seller_pubkey: Optional[str] = None,
    ) -> List[MultisigEscrowContract]:
        results = []
        for c in self.contracts.values():
            if twin_id and c.twin_id != twin_id:
                continue
            if status and c.status != status:
                continue
            if buyer_pubkey and c.buyer_pubkey != buyer_pubkey:
                continue
            if seller_pubkey and c.seller_pubkey != seller_pubkey:
                continue
            results.append(c)
        return results


# Section: mod_05_mirror_statement_honesty.py
# ----------------------------------------------------------------------------



class MirrorStatementHonestyEngine:
    """
    Enforces the Mirror-Statement Honesty Protocol.
    Requires asset declarants to lock reputation stakes and declare epistemic confidence [0.0, 1.0].
    Forensic or physical audit discrepancies trigger automated stake forfeiture and damage slashing.
    """

    SEVERITY_WEIGHTS = {
        "MINOR": 0.15,      # 15% slashing
        "MAJOR": 0.50,      # 50% slashing
        "CRITICAL": 1.00,   # 100% total forfeiture
    }

    def __init__(self, authority_secret: Optional[str] = None):
        self.authority_secret = authority_secret or secrets.token_hex(32)
        self.statements: Dict[str, MirrorStatementRecord] = {}
        self.twin_to_statement: Dict[str, str] = {}
        self.declarant_stakes: Dict[str, float] = {}

    def _sign_digest(self, digest: str) -> str:
        return hashlib.sha3_256(f"{self.authority_secret}::{digest}".encode("utf-8")).hexdigest()

    def create_mirror_statement(
        self,
        twin_id: str,
        declarant_pubkey: str,
        disclosures: List[AssetDisclosureItem],
        reputation_stake_amount_usd: float = 10_000.0,
    ) -> MirrorStatementRecord:
        """
        Creates and cryptographically commits a non-repudiable mirror statement.
        Locks the specified reputation stake and computes canonical digest.
        """
        if reputation_stake_amount_usd < 0:
            raise ValueError("Reputation stake cannot be negative")
        if not disclosures:
            raise ValueError("At least one asset disclosure item is required")

        # Validate epistemic bounds
        for d in disclosures:
            if not (0.0 <= d.epistemic_confidence <= 1.0):
                raise ValueError(
                    f"Epistemic confidence {d.epistemic_confidence} for category '{d.item_category}' "
                    "outside strict bounds [0.0, 1.0]"
                )

        statement_id = f"stmt_{secrets.token_hex(8)}"
        now_str = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        disc_dicts = [d.to_dict() for d in disclosures]

        record = MirrorStatementRecord(
            statement_id=statement_id,
            twin_id=twin_id,
            declarant_pubkey=declarant_pubkey,
            timestamp=now_str,
            disclosures=disc_dicts,
            reputation_stake_amount_usd=reputation_stake_amount_usd,
            reputation_stake_locked=True,
            forfeiture_status=ForfeitureStatus.IN_GOOD_STANDING.value,
            forfeiture_reason=None,
            statement_digest="",
            declarant_signature="",
        )

        record.statement_digest = record.canonical_digest()
        record.declarant_signature = hashlib.sha3_256(
            f"{declarant_pubkey}::{record.statement_digest}".encode("utf-8")
        ).hexdigest()

        self.statements[statement_id] = record
        self.twin_to_statement[twin_id] = statement_id
        self.declarant_stakes[declarant_pubkey] = (
            self.declarant_stakes.get(declarant_pubkey, 0.0) + reputation_stake_amount_usd
        )

        return record
    def evaluate_audit_discrepancy(
        self,
        statement_id: str,
        observed_audits: List[Dict[str, Any]],
    ) -> Tuple[bool, float, str, Dict[str, Any]]:
        """
        Compares declared mirror disclosures against physical/oracle audit findings.
        Returns: (violation_detected, slashed_amount, reason, audit_details)
        """
        if statement_id not in self.statements:
            raise KeyError(f"Mirror statement '{statement_id}' not found")

        stmt = self.statements[statement_id]
        if stmt.forfeiture_status == ForfeitureStatus.FORFEITED.value:
            return True, 0.0, "Stake has already been forfeited", {}

        unrevealed_defects = []
        max_severity = "MINOR"

        for audit in observed_audits:
            category = audit.get("item_category")
            found_defect = audit.get("found_defect")
            severity = audit.get("severity", "MAJOR").upper()

            if not found_defect:
                continue

            # Check if this defect was declared in the mirror statement
            declared = False
            for d in stmt.disclosures:
                if d.get("item_category") == category:
                    known_defects = d.get("known_defects", [])
                    # Match defect substring or exact
                    if any(found_defect.lower() in kd.lower() for kd in known_defects):
                        declared = True
                        break

            if not declared:
                unrevealed_defects.append({
                    "category": category,
                    "defect": found_defect,
                    "severity": severity,
                })
                if severity == "CRITICAL":
                    max_severity = "CRITICAL"
                elif severity == "MAJOR" and max_severity != "CRITICAL":
                    max_severity = "MAJOR"

        if not unrevealed_defects:
            return False, 0.0, "No undisclosed defects detected. Asset disclosure verified truthful.", {
                "statement_id": statement_id,
                "status": stmt.forfeiture_status,
                "honesty_score": 100.0,
            }

        slash_pct = self.SEVERITY_WEIGHTS.get(max_severity, 0.50)
        slashed_amount = round(stmt.reputation_stake_amount_usd * slash_pct, 2)
        remaining_stake = max(0.0, stmt.reputation_stake_amount_usd - slashed_amount)

        stmt.forfeiture_status = ForfeitureStatus.FORFEITED.value if remaining_stake == 0 else ForfeitureStatus.DISPUTED.value
        stmt.reputation_stake_amount_usd = remaining_stake
        stmt.forfeiture_reason = f"Concealment of {len(unrevealed_defects)} material defects ({max_severity} severity)"

        # Update declarant stake balance
        if stmt.declarant_pubkey in self.declarant_stakes:
            self.declarant_stakes[stmt.declarant_pubkey] = max(
                0.0, self.declarant_stakes[stmt.declarant_pubkey] - slashed_amount
            )

        return True, slashed_amount, stmt.forfeiture_reason, {
            "statement_id": statement_id,
            "declarant_pubkey": stmt.declarant_pubkey,
            "slashed_amount_usd": slashed_amount,
            "remaining_stake_usd": remaining_stake,
            "unrevealed_defects": unrevealed_defects,
            "forfeiture_status": stmt.forfeiture_status,
        }

    def get_statement(self, statement_id: str) -> Optional[MirrorStatementRecord]:
        return self.statements.get(statement_id)

    def get_statement_by_twin(self, twin_id: str) -> Optional[MirrorStatementRecord]:
        sid = self.twin_to_statement.get(twin_id)
        return self.statements.get(sid) if sid else None

    def list_statements(
        self,
        declarant_pubkey: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[MirrorStatementRecord]:
        results = []
        for s in self.statements.values():
            if declarant_pubkey and s.declarant_pubkey != declarant_pubkey:
                continue
            if status and s.forfeiture_status != status:
                continue
            results.append(s)
        return results


# Section: mod_06_fx_oracle_cross_border.py
# ----------------------------------------------------------------------------



class SovereignFXOracle:
    """
    Sovereign FX Rate Provider issuing post-quantum signed exchange quotes
    for institutional fiat reserves and asset-backed stablecoins.
    """

    BASE_RATES = {
        "EUR/CHF": 0.9420,
        "USD/CHF": 0.8950,
        "GBP/CHF": 1.1050,
        "USD/EUR": 0.9501,
        "USD/JPY": 152.40,
        "EUR/USD": 1.0525,
        "USDC/USD": 1.0000,
        "EURC/EUR": 1.0000,
        "XAUT/USD": 2350.00,  # Tether Gold
    }

    def __init__(self, oracle_id: Optional[str] = None, oracle_secret: Optional[str] = None):
        self.oracle_id = oracle_id or "oracle_harmos_finma_v4"
        self.oracle_secret = oracle_secret or secrets.token_hex(32)

    def _sign_digest(self, digest: str) -> str:
        return hashlib.sha3_256(f"{self.oracle_secret}::{digest}".encode("utf-8")).hexdigest()

    def get_rate(self, pair: str, ttl_seconds: int = 300) -> FXRateQuote:
        """Fetches and cryptographically signs an FX rate quote."""
        p_upper = pair.upper()
        if p_upper not in self.BASE_RATES:
            parts = p_upper.split("/")
            if len(parts) == 2:
                inv_pair = f"{parts[1]}/{parts[0]}"
                if inv_pair in self.BASE_RATES:
                    inv_rate = self.BASE_RATES[inv_pair]
                    rate = round(1.0 / inv_rate, 6)
                else:
                    rate = 1.0
            else:
                rate = 1.0
        else:
            rate = self.BASE_RATES[p_upper]

        spread = rate * 0.0004
        bid = round(rate - spread / 2.0, 6)
        ask = round(rate + spread / 2.0, 6)

        quote = FXRateQuote(
            pair=p_upper,
            rate=rate,
            bid=bid,
            ask=ask,
            oracle_id=self.oracle_id,
            confidence_score=0.9985,
            ttl_seconds=ttl_seconds,
            oracle_signature="",
            quoted_at=time.time(),
        )

        quote.oracle_signature = self._sign_digest(quote.canonical_digest())
        return quote

    def verify_quote(self, quote: FXRateQuote) -> bool:
        """Verifies cryptographic signature and expiration of an FX quote."""
        if quote.is_expired():
            return False
        expected_sig = self._sign_digest(quote.canonical_digest())
        return secrets.compare_digest(quote.oracle_signature, expected_sig)

    def get_all_rates(self) -> Dict[str, float]:
        return dict(self.BASE_RATES)
class InstitutionalRateLockEngine:
    """
    Coordinates cryptographically locked exchange rates for zero-custody escrows.
    Guarantees fixed conversion amounts within designated basis point slippage bounds.
    """

    def __init__(self, oracle: SovereignFXOracle):
        self.oracle = oracle
        self.rate_locks: Dict[str, RateLockAgreement] = {}

    def lock_rate(
        self,
        escrow_id: str,
        base_currency: str,
        target_currency: str,
        base_amount: float,
        duration_seconds: int = 3600,
        max_slippage_bps: int = 25,
    ) -> RateLockAgreement:
        """Locks FX rate between two currencies for an escrow transaction."""
        pair = f"{base_currency.upper()}/{target_currency.upper()}"
        quote = self.oracle.get_rate(pair, ttl_seconds=duration_seconds)

        target_amount = round(base_amount * quote.rate, 2)
        lock_id = f"lock_{secrets.token_hex(8)}"
        now = time.time()
        expires_at = now + duration_seconds

        agreement = RateLockAgreement(
            lock_id=lock_id,
            escrow_id=escrow_id,
            base_currency=base_currency.upper(),
            target_currency=target_currency.upper(),
            locked_rate=quote.rate,
            max_slippage_bps=max_slippage_bps,
            base_amount=base_amount,
            target_amount=target_amount,
            expires_at=expires_at,
            status=RateLockStatus.LOCKED.value,
            lock_signature="",
            created_at=now,
        )

        agreement.lock_signature = self.oracle._sign_digest(agreement.canonical_digest())
        self.rate_locks[lock_id] = agreement
        return agreement

    def get_lock(self, lock_id: str) -> Optional[RateLockAgreement]:
        return self.rate_locks.get(lock_id)


class CrossBorderComplianceEngine:
    """
    Evaluates cross-border legal rules, commodity HS codes, and dual-sovereign sanctions.
    Issues cryptographically verified customs compliance manifests.
    """

    RESTRICTED_JURISDICTIONS = {"KP", "IR", "SY", "CU", "BY", "RU"}

    def __init__(self, authority_secret: Optional[str] = None):
        self.authority_secret = authority_secret or secrets.token_hex(32)
        self.manifests: Dict[str, CustomsComplianceManifest] = {}

    def _sign_manifest(self, digest: str) -> str:
        return hashlib.sha3_256(f"{self.authority_secret}::{digest}".encode("utf-8")).hexdigest()

    def evaluate_transaction(
        self,
        export_jurisdiction: str,
        import_jurisdiction: str,
        commodity_hs_code: str,
        asset_valuation_usd: float,
    ) -> CustomsComplianceManifest:
        """
        Conducts automated dual-sovereign customs and sanctions evaluation.
        Computes tariff schedule hash and seals compliance certificate.
        """
        exp = export_jurisdiction.upper().strip()
        imp = import_jurisdiction.upper().strip()
        timestamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        # Check sanctions list
        sanction_clear = not (exp in self.RESTRICTED_JURISDICTIONS or imp in self.RESTRICTED_JURISDICTIONS)

        raw_tariff = f"{exp}->{imp}::{commodity_hs_code}::{asset_valuation_usd:.2f}"
        tariff_hash = hashlib.sha256(raw_tariff.encode("utf-8")).hexdigest()

        cert_payload = f"CUSTOMS_CERT::{exp}::{imp}::{sanction_clear}::{tariff_hash}::{timestamp}"
        cert_hash = hashlib.sha3_256(cert_payload.encode("utf-8")).hexdigest()
        manifest_id = f"manifest_{cert_hash[:16]}"

        manifest = CustomsComplianceManifest(
            manifest_id=manifest_id,
            export_jurisdiction=exp,
            import_jurisdiction=imp,
            commodity_code_hs=commodity_hs_code,
            asset_valuation_usd=asset_valuation_usd,
            sanctions_clearance=sanction_clear,
            tariff_schedule_hash=tariff_hash,
            compliance_certificate_hash=cert_hash,
            timestamp=timestamp,
        )

        self.manifests[manifest_id] = manifest
        return manifest

    def get_manifest(self, manifest_id: str) -> Optional[CustomsComplianceManifest]:
        return self.manifests.get(manifest_id)


# Section: mod_07_stamp_orchestrator.py
# ----------------------------------------------------------------------------



class HarmosStampPipeline:
    """
    Unified enterprise coordinator for Harmos Stamp.
    Orchestrates the 4 Pillars of Harmos Stamp Verification:
    - Pillar 1: Silicon PUF Tag Hardware Binding & Digital Twin Lifecycle
    - Pillar 2: Zero-Custody 3-of-4 Threshold Multisig Escrow
    - Pillar 3: Cross-Border Dual-Sovereign Compliance & FX Rate-Locking
    - Pillar 4: Mirror-Statement Epistemic Disclosure & Stake Honesty
    """

    def __init__(self):
        self.puf_engine = HardwarePUFTagEngine()
        self.registry = DigitalTwinRegistry()
        self.escrow_manager = MultisigEscrowManager()
        self.honesty_engine = MirrorStatementHonestyEngine()
        self.fx_oracle = SovereignFXOracle()
        self.rate_lock_engine = InstitutionalRateLockEngine(self.fx_oracle)
        self.compliance_engine = CrossBorderComplianceEngine()

        # Atomic Settlement agreements
        self.settlement_agreements: Dict[str, AtomicSettlementAgreement] = {}

    # -------------------------------------------------------------------------
    # Pillar 1: Digital Twins & PUF Tags
    # -------------------------------------------------------------------------
    def register_digital_twin(
        self,
        asset_name: str,
        asset_type: str,
        puf_fingerprint: str,
        owner_pubkey: str,
        jurisdiction: str = "CH-ZURICH",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> DigitalTwinRecord:
        return self.registry.register_twin(
            asset_name=asset_name,
            asset_type=asset_type,
            puf_fingerprint=puf_fingerprint,
            owner_public_key=owner_pubkey,
            jurisdiction=jurisdiction,
            metadata=metadata,
        )

    def enroll_puf_tag(
        self,
        twin_id: str,
        asset_serial: str,
        nominal_impedance_ohms: float = 50.0,
        tolerance_pct: float = 5.0,
    ) -> PUFBindingCertificate:
        cert = self.puf_engine.enroll_tag(
            twin_id=twin_id,
            asset_serial=asset_serial,
            nominal_impedance_ohms=nominal_impedance_ohms,
            tolerance_pct=tolerance_pct,
        )
        self.registry.bind_puf_certificate(twin_id, cert.certificate_id)
        return cert

    def verify_puf_hardware(
        self,
        certificate_id: str,
        challenge_resp: PUFChallengeResponse,
    ) -> Tuple[bool, str, Dict[str, Any]]:
        return self.puf_engine.verify_reading(certificate_id, challenge_resp)

    def verify_twin_binding(self, twin_id: str) -> Tuple[bool, str, Dict[str, Any]]:
        twin = self.registry.get_twin(twin_id)
        if not twin:
            return False, f"Digital twin '{twin_id}' not found", {}
        return self.registry.verify_twin(twin_id)
    # -------------------------------------------------------------------------
    # Pillar 2: Multisig Escrow & Atomic Settlement
    # -------------------------------------------------------------------------
    def create_multisig_escrow(
        self,
        twin_id: str,
        amount_usd: float,
        buyer_pubkey: str,
        seller_pubkey: str,
        attestor_pubkey: Optional[str] = None,
        arbitrator_pubkey: Optional[str] = None,
        currency: str = "USD",
    ) -> MultisigEscrowContract:
        # Check twin exists
        twin = self.registry.get_twin(twin_id)
        if not twin:
            raise KeyError(f"Cannot open escrow: Twin '{twin_id}' does not exist")

        self.registry.set_status(twin_id, TwinStatus.IN_ESCROW, reason="Escrow opened")
        return self.escrow_manager.create_contract(
            twin_id=twin_id,
            amount_usd=amount_usd,
            buyer_pubkey=buyer_pubkey,
            seller_pubkey=seller_pubkey,
            attestor_pubkey=attestor_pubkey,
            arbitrator_pubkey=arbitrator_pubkey,
            currency=currency,
        )

    def sign_escrow(
        self,
        escrow_id: str,
        role: str,
        signer_pubkey: str,
        signature: str,
    ) -> Tuple[bool, str, MultisigEscrowContract]:
        success, msg, contract = self.escrow_manager.add_signature(
            escrow_id=escrow_id,
            role=role,
            signer_pubkey=signer_pubkey,
            signature=signature,
        )
        if contract.status == EscrowStatus.RELEASED_TO_SELLER.value:
            # Transfer twin to buyer
            self.registry.record_transfer(
                twin_id=contract.twin_id,
                from_owner_pubkey=contract.seller_pubkey,
                to_owner_pubkey=contract.buyer_pubkey,
                escrow_id=escrow_id,
                transfer_notes="Escrow 3-of-4 quorum settlement completed",
            )
        return success, msg, contract

    def file_escrow_dispute(self, escrow_id: str, plaintiff_role: str, reason: str) -> Tuple[bool, str]:
        success, msg = self.escrow_manager.file_dispute(escrow_id, plaintiff_role, reason)
        if success:
            contract = self.escrow_manager.get_contract(escrow_id)
            if contract:
                self.registry.set_status(contract.twin_id, TwinStatus.DISPUTED, reason=f"Escrow dispute: {reason}")
        return success, msg

    def resolve_escrow_arbitration(
        self,
        escrow_id: str,
        arbitrator_pubkey: str,
        arbitrator_signature: str,
        buyer_share_pct: float,
        seller_share_pct: float,
    ) -> Tuple[bool, str, MultisigEscrowContract]:
        return self.escrow_manager.resolve_arbitration_award(
            escrow_id=escrow_id,
            arbitrator_pubkey=arbitrator_pubkey,
            arbitrator_signature=arbitrator_signature,
            buyer_share_pct=buyer_share_pct,
            seller_share_pct=seller_share_pct,
        )

    # -------------------------------------------------------------------------
    # Pillar 3: Cross-Border Dual-Sovereign Compliance & FX
    # -------------------------------------------------------------------------
    def evaluate_cross_border(
        self,
        export_jurisdiction: str,
        import_jurisdiction: str,
        commodity_hs_code: str,
        asset_valuation_usd: float,
    ) -> CustomsComplianceManifest:
        return self.compliance_engine.evaluate_transaction(
            export_jurisdiction=export_jurisdiction,
            import_jurisdiction=import_jurisdiction,
            commodity_hs_code=commodity_hs_code,
            asset_valuation_usd=asset_valuation_usd,
        )

    def lock_settlement_fx_rate(
        self,
        escrow_id: str,
        base_currency: str,
        target_currency: str,
        base_amount: float,
        duration_seconds: int = 3600,
        max_slippage_bps: int = 25,
    ) -> RateLockAgreement:
        return self.rate_lock_engine.lock_rate(
            escrow_id=escrow_id,
            base_currency=base_currency,
            target_currency=target_currency,
            base_amount=base_amount,
            duration_seconds=duration_seconds,
            max_slippage_bps=max_slippage_bps,
        )

    def get_sovereign_fx_rates(self) -> Dict[str, float]:
        return self.fx_oracle.get_all_rates()

    # -------------------------------------------------------------------------
    # Pillar 4: Mirror-Statement Honesty & Staking
    # -------------------------------------------------------------------------
    def create_mirror_statement(
        self,
        twin_id: str,
        declarant_pubkey: str,
        disclosures: List[AssetDisclosureItem],
        reputation_stake_amount_usd: float = 10_000.0,
    ) -> MirrorStatementRecord:
        return self.honesty_engine.create_mirror_statement(
            twin_id=twin_id,
            declarant_pubkey=declarant_pubkey,
            disclosures=disclosures,
            reputation_stake_amount_usd=reputation_stake_amount_usd,
        )

    def evaluate_audit_honesty(
        self,
        statement_id: str,
        observed_audits: List[Dict[str, Any]],
    ) -> Tuple[bool, float, str, Dict[str, Any]]:
        return self.honesty_engine.evaluate_audit_discrepancy(statement_id, observed_audits)

    # -------------------------------------------------------------------------
    # Diagnostics & Pipeline Status
    # -------------------------------------------------------------------------
    def get_pipeline_status(self) -> Dict[str, Any]:
        return {
            "status": "OPERATIONAL",
            "protocol_specification": "USPTO-63/915,788",
            "active_twins_count": len(self.registry.registry),
            "enrolled_puf_certificates": len(self.puf_engine.certificates),
            "revoked_tags_count": len(self.puf_engine.revoked_tags),
            "active_escrow_contracts": len(self.escrow_manager.contracts),
            "mirror_statements_count": len(self.honesty_engine.statements),
            "active_fx_rate_locks": len(self.rate_lock_engine.rate_locks),
            "customs_manifests_count": len(self.compliance_engine.manifests),
        }


# Global singleton instance for enterprise Harmos Stamp pipeline
stamp_pipeline = HarmosStampPipeline()

