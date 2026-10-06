# -*- coding: utf-8 -*-
"""
Harmos Stamp: Physical & Digital Asset Twin Registry
Module 03: Digital Twin Lifecycle, Merkle Provenance & Asset State Machine
USPTO Patent Application #63/915,788 | Chapter 4: Pillar 1 & Universal Global Trust
MLTA Layer 1: Cryptographic Provenance Chains & Post-Quantum Seals
"""
import time
import json
import secrets
import hashlib
from typing import Dict, Any, List, Optional, Set, Tuple

from .mod_01_specs_and_dtos import (
    AssetType,
    TwinStatus,
    DigitalTwinRecord,
)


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

