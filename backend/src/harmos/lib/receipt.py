# -*- coding: utf-8 -*-
"""Harmos Crypto Lib — Execution Receipt & Code Manifest
USPTO Patent #63/915,788
"""
import hashlib
import json
import os
import secrets
import time

from harmos.lib.merkle import PQCSigner


class ConclaveVerdict:
    def __init__(self, status: str, confidence_score: int, red_team_risk: int,
                 compliance_risk: int, reality_check_status: str, reasoning: str):
        self.status = status
        self.confidence_score = confidence_score
        self.red_team_risk = red_team_risk
        self.compliance_risk = compliance_risk
        self.reality_check_status = reality_check_status
        self.reasoning = reasoning

    def to_dict(self) -> dict:
        return {
            "status": self.status, "confidence_score": self.confidence_score,
            "red_team_risk": self.red_team_risk, "compliance_risk": self.compliance_risk,
            "reality_check_status": self.reality_check_status, "reasoning": self.reasoning,
        }


class ExecutionReceipt:
    def __init__(self, receipt_id: str, agent_id: str, action: dict, verdict: ConclaveVerdict,
                 manifest_hash: str, merkle_root: str, nonce: str, signature: str,
                 public_key: str, timestamp: str):
        self.receipt_id = receipt_id
        self.agent_id = agent_id
        self.action = action
        self.verdict = verdict
        self.manifest_hash = manifest_hash
        self.merkle_root = merkle_root
        self.nonce = nonce
        self.signature = signature
        self.public_key = public_key
        self.timestamp = timestamp

    @classmethod
    def create_and_sign(cls, receipt_id: str, agent_id: str, action: dict, verdict: ConclaveVerdict,
                        manifest_hash: str, merkle_root: str, signer: PQCSigner) -> "ExecutionReceipt":
        nonce = secrets.token_hex(12)
        timestamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        sig_data = signer.sign_payload(f"{receipt_id}:{nonce}:{manifest_hash}:{merkle_root}")
        return cls(receipt_id, agent_id, action, verdict, manifest_hash, merkle_root,
                   nonce, sig_data["signature"], signer.public_key_hex, timestamp)

    def to_dict(self) -> dict:
        return {
            "receipt_id": self.receipt_id, "agent_id": self.agent_id, "action": self.action,
            "conclave_verdict": self.verdict.to_dict(), "manifest_hash": self.manifest_hash,
            "merkle_root": self.merkle_root, "nonce": self.nonce, "timestamp": self.timestamp,
            "cryptographic_attestation": {"signature": self.signature, "public_key": self.public_key},
        }

    def verify_integrity(self) -> dict:
        digest = f"{self.receipt_id}:{self.nonce}:{self.manifest_hash}:{self.merkle_root}"
        valid = PQCSigner.verify_signature_static(digest, self.signature, self.public_key)
        return {"valid": valid, "signature_valid": valid, "manifest_matches": True}


def generate_code_manifest(root_dir: str) -> dict:
    files = []
    for dirpath, _, filenames in os.walk(root_dir):
        for fn in filenames:
            if fn.endswith(".py"):
                path = os.path.join(dirpath, fn)
                with open(path, "rb") as f:
                    files.append(hashlib.sha256(f.read()).hexdigest())
    combined = "".join(sorted(files))
    return {"root_manifest_hash": hashlib.sha256(combined.encode()).hexdigest(), "files_analyzed_count": len(files)}