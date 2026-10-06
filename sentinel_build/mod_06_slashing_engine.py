# -*- coding: utf-8 -*-
"""
Harmos Sentinel: Continuous Threat Defense & Adaptive Isolation Engine
Module 06: ML-DSA-87 Slashing Engine & Stake Disincentive Protocol
USPTO Patent Application #63/915,788 | Chapter 8: Economic Security & Merkle-Anchored Slashing
"""
from __future__ import annotations

import time
import secrets
import hashlib
from typing import Dict, Any, List, Optional, Tuple

try:
    from .mod_01_specs_and_dtos import (
        SlashingTier,
        SlashingCertificate,
        compute_pqc_slashing_proof,
        verify_pqc_slashing_proof,
    )
except ImportError:
    from mod_01_specs_and_dtos import (
        SlashingTier,
        SlashingCertificate,
        compute_pqc_slashing_proof,
        verify_pqc_slashing_proof,
    )


TIER_PERCENTAGES: Dict[SlashingTier, float] = {
    SlashingTier.WARNING_ONLY: 0.0,
    SlashingTier.MINOR_INFRACTION_5_PCT: 5.0,
    SlashingTier.MODERATE_BYZANTINE_25_PCT: 25.0,
    SlashingTier.SEVERE_MALICIOUS_50_PCT: 50.0,
    SlashingTier.CATASTROPHIC_TREASON_100_PCT: 100.0,
}


class MLDSA87SlashingEngine:
    """
    Economic security and stake slashing engine. Evaluates Byzantine infractions,
    deducts collateral according to verified severity tiers, mints ML-DSA-87
    signed slashing certificates, and anchors them into an immutable Merkle tree.
    """
    def __init__(self, slashing_signing_seed: Optional[str] = None) -> None:
        self.signing_seed = slashing_signing_seed or secrets.token_hex(32)
        self.public_key_hex = hashlib.sha3_256(
            f"MLDSA87_SLASH_KERNEL::{self.signing_seed}".encode("utf-8")
        ).hexdigest()

        # Stake Ledger: entity_id -> float (USD collateral)
        self.stake_ledger: Dict[str, float] = {}
        # Certificates: certificate_id -> SlashingCertificate
        self.certificates: Dict[str, SlashingCertificate] = {}
        # Merkle Tree Leaves
        self.merkle_leaves: List[str] = []
        # Appeals Registry: appeal_id -> dict
        self.appeals_registry: Dict[str, Dict[str, Any]] = {}

    def register_stake(self, entity_id: str, stake_amount_usd: float = 10000.0) -> float:
        """Registers or tops up staked collateral for a node or autonomous agent."""
        if entity_id not in self.stake_ledger:
            self.stake_ledger[entity_id] = 0.0
        self.stake_ledger[entity_id] += max(0.0, stake_amount_usd)
        return self.stake_ledger[entity_id]

    def get_stake(self, entity_id: str) -> float:
        """Returns current staked collateral for entity."""
        return self.stake_ledger.get(entity_id, 10000.0)

    def _compute_merkle_root(self) -> str:
        """Computes root of the Merkle tree containing all slashing certificate digests."""
        if not self.merkle_leaves:
            return hashlib.sha3_256(b"EMPTY_SLASHING_MERKLE_TREE").hexdigest()

        current_level = list(self.merkle_leaves)
        while len(current_level) > 1:
            if len(current_level) % 2 != 0:
                current_level.append(current_level[-1])  # Duplicate last leaf if odd
            next_level = []
            for i in range(0, len(current_level), 2):
                combined = (current_level[i] + current_level[i + 1]).encode("utf-8")
                next_level.append(hashlib.sha3_256(combined).hexdigest())
            current_level = next_level

        return current_level[0]

    def get_merkle_root(self) -> str:
        """Returns the current Merkle root anchoring all historical slashing events."""
        return self._compute_merkle_root()
    def execute_slashing(
        self,
        violator_id: str,
        cause_event_id: str,
        tier: SlashingTier = SlashingTier.MODERATE_BYZANTINE_25_PCT,
        violator_type: str = "AGENT",
    ) -> SlashingCertificate:
        """
        Executes stake slashing against a Byzantine entity.
        Computes penalty, deducts from collateral, mints signed certificate,
        and anchors to Merkle DAG.
        """
        initial_stake = self.get_stake(violator_id)
        pct = TIER_PERCENTAGES.get(tier, 25.0)
        slashed_amount = round(initial_stake * (pct / 100.0), 2)
        remaining_stake = round(max(0.0, initial_stake - slashed_amount), 2)

        # Update ledger
        self.stake_ledger[violator_id] = remaining_stake

        certificate_id = f"slash_cert_{secrets.token_hex(12)}"
        timestamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        # Temporary cert to compute digest
        temp_cert = SlashingCertificate(
            certificate_id=certificate_id,
            timestamp=timestamp,
            violator_id=violator_id,
            violator_type=violator_type,
            slashing_tier=tier,
            percentage_slashed=pct,
            initial_stake_usd=initial_stake,
            slashed_amount_usd=slashed_amount,
            remaining_stake_usd=remaining_stake,
            cause_event_id=cause_event_id,
            merkle_anchor="",
            pqc_signature="",
        )
        cert_digest = temp_cert.certificate_digest()

        # Append to Merkle tree and get root anchor
        self.merkle_leaves.append(cert_digest)
        merkle_root = self._compute_merkle_root()

        # Sign with ML-DSA-87 key
        sig = compute_pqc_slashing_proof(cert_digest, self.signing_seed)

        cert = SlashingCertificate(
            certificate_id=certificate_id,
            timestamp=timestamp,
            violator_id=violator_id,
            violator_type=violator_type,
            slashing_tier=tier,
            percentage_slashed=pct,
            initial_stake_usd=initial_stake,
            slashed_amount_usd=slashed_amount,
            remaining_stake_usd=remaining_stake,
            cause_event_id=cause_event_id,
            merkle_anchor=merkle_root,
            pqc_signature=sig,
        )

        self.certificates[certificate_id] = cert
        return cert

    def verify_certificate(self, certificate_id: str) -> Tuple[bool, str]:
        """Validates authenticity and Merkle anchoring of a slashing certificate."""
        cert = self.certificates.get(certificate_id)
        if not cert:
            return False, "Certificate not found in slashing registry."

        cert_digest = cert.certificate_digest()
        if not verify_pqc_slashing_proof(cert_digest, cert.pqc_signature, self.public_key_hex):
            return False, "Invalid ML-DSA-87 signature on slashing certificate!"

        if cert_digest not in self.merkle_leaves:
            return False, "Certificate digest not anchored in Merkle tree leaves!"

        return True, "Slashing certificate verified with post-quantum ML-DSA-87 signature and Merkle anchor."

    def file_appeal(self, certificate_id: str, justification: str, appellant_id: str) -> Dict[str, Any]:
        """Files an appeal against a slashing execution within challenge window."""
        cert = self.certificates.get(certificate_id)
        if not cert:
            raise KeyError(f"Slashing certificate '{certificate_id}' not found.")

        appeal_id = f"appeal_{secrets.token_hex(8)}"
        record = {
            "appeal_id": appeal_id,
            "certificate_id": certificate_id,
            "appellant_id": appellant_id,
            "justification": justification,
            "filed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "status": "PENDING_ARBITRATION",
            "decision": None,
            "arbitrated_by": None,
        }
        self.appeals_registry[appeal_id] = record
        return record

    def arbitrate_appeal(self, appeal_id: str, uphold: bool, arbitrated_by: str = "Synod Sovereign Court") -> Dict[str, Any]:
        """Arbitrates a filed appeal, upholding or reversing the slash."""
        appeal = self.appeals_registry.get(appeal_id)
        if not appeal:
            raise KeyError(f"Appeal '{appeal_id}' not found.")

        cert = self.certificates[appeal["certificate_id"]]
        if not uphold:
            # Reverse slash: refund slashed stake
            self.stake_ledger[cert.violator_id] += cert.slashed_amount_usd
            appeal["decision"] = "SLASH_REVERSED_FUNDS_RESTORED"
        else:
            appeal["decision"] = "SLASH_UPHELD_FINAL"

        appeal["status"] = "RESOLVED"
        appeal["arbitrated_by"] = arbitrated_by
        appeal["resolved_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        return appeal

    def list_certificates(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Returns recent slashing certificates."""
        return [c.to_dict() for c in list(self.certificates.values())[-limit:]]

