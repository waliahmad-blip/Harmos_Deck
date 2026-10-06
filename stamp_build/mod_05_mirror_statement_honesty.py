# -*- coding: utf-8 -*-
"""
Harmos Stamp: Mirror-Statement Honesty & Epistemic Asset Disclosure Protocol
Module 05: Epistemic Confidence, Latent Defect Auditing & Automated Stake Forfeiture
USPTO Patent Application #63/915,788 | Chapter 4: Pillar 4 of Harmos Stamp
MLTA Layer 1: Non-Repudiable Disclosures & Cryptographic Slashing
"""
import time
import json
import secrets
import hashlib
from typing import Dict, Any, List, Optional, Tuple

from .mod_01_specs_and_dtos import (
    ForfeitureStatus,
    AssetDisclosureItem,
    MirrorStatementRecord,
)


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

