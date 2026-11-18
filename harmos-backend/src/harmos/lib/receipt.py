# -*- coding: utf-8 -*-
# Size: ~200 lines, on purpose. This is the receipt object, not a module
# core — F13's fix is one real recomputation, and nothing beyond signing,
# sealing and verifying a receipt earns a line here.
"""Harmos Crypto Lib — Execution Receipt & Code Manifest
USPTO Patent #63/915,788

The receipt is the artefact everything else argues about: a verdict, the
action that produced it, the manifest of the code behind it, and a
post-quantum seal over the binding. verify_integrity reports only what it
actually computed — the manifest field is a real recomputation from carried
content, never a claimed pass (F13).
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import os
import secrets
import time
from typing import Any, Final

from harmos.lib.merkle import PQCSigner
from harmos.lib.revocation import RevocationList, check_receipt_key
from harmos.lib.receipt_v2 import (
    RECEIPT_CONTEXT_V2, AssuranceProfile, AttestationBacking, SignatureScheme,
    signed_message_v2, verify_receipt_v2,
)

DOMAIN_RECEIPT_BINDING: Final[bytes] = b"harmos/conclave/receipt-binding/v2-sha512\x00"


def receipt_attestation_digest(
    receipt_id: str,
    nonce: str,
    manifest_hash: str,
    merkle_root: str,
) -> str:
    """The 64-byte binding digest a receipt signature commits to.

    Must stay in lockstep with conclave_service.receipt_attestation_digest;
    a drift between the two fails closed rather than accepting a fake.
    """
    payload = f"{receipt_id}:{nonce}:{manifest_hash}:{merkle_root}"
    return hashlib.sha512(DOMAIN_RECEIPT_BINDING + payload.encode("utf-8")).hexdigest()

logger = logging.getLogger("harmos.lib.receipt")


class ConclaveVerdict:
    """The deliberation outcome a receipt seals."""

    def __init__(self, status: str, confidence_score: int, red_team_risk: int,
                 compliance_risk: int, reality_check_status: str, reasoning: str) -> None:
        self.status = status
        self.confidence_score = confidence_score
        self.red_team_risk = red_team_risk
        self.compliance_risk = compliance_risk
        self.reality_check_status = reality_check_status
        self.reasoning = reasoning

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "confidence_score": self.confidence_score,
            "red_team_risk": self.red_team_risk,
            "compliance_risk": self.compliance_risk,
            "reality_check_status": self.reality_check_status,
            "reasoning": self.reasoning,
        }


class ExecutionReceipt:
    assurance_profile: AssuranceProfile | None = None

    @property
    def format_version(self) -> int:
        return 2 if self.assurance_profile is not None else 1

    """One sealed receipt: verdict, action, manifest binding, real signature.

    A receipt may carry the code manifest content (``code_manifest``, the
    payload ``generate_code_manifest`` produces) so the manifest binding
    can be re-verified later. Without carried content the manifest check
    cannot run, and a check that cannot run reports failure with the
    reason — never a pass it did not compute.
    """

    def __init__(self, receipt_id: str, agent_id: str, action: dict[str, Any],
                 verdict: ConclaveVerdict, manifest_hash: str, merkle_root: str,
                 nonce: str, signature: str, public_key: str, timestamp: str,
                 code_manifest: dict[str, Any] | None = None) -> None:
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
        self.code_manifest = code_manifest

    @classmethod
    def create_and_sign(cls, receipt_id: str, agent_id: str, action: dict[str, Any],
                        verdict: ConclaveVerdict, manifest_hash: str, merkle_root: str,
                        signer: PQCSigner,
                        code_manifest: dict[str, Any] | None = None) -> ExecutionReceipt:
        """Sign the receipt binding with the one real signer.

        The signature commits to receipt_id, nonce, manifest_hash and
        merkle_root. Signing is randomized — two receipts over identical
        fields carry different, equally valid signatures — so identity
        lives in the committed fields, never in byte-comparing
        signatures. Pass the manifest payload to make the manifest
        binding verifiable later.
        """
        nonce = secrets.token_hex(12)
        timestamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        profile = AssuranceProfile(SignatureScheme.MLDSA87, AttestationBacking.SOFTWARE_MODELLED)
        message = signed_message_v2(receipt_id, nonce, manifest_hash, merkle_root, profile)
        signature = signer.sign(message, RECEIPT_CONTEXT_V2)
        receipt = cls(receipt_id, agent_id, action, verdict, manifest_hash, merkle_root,
                      nonce, signature, signer.public_key_hex, timestamp,
                      code_manifest=code_manifest)
        receipt.assurance_profile = profile
        return receipt

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "receipt_id": self.receipt_id,
            "agent_id": self.agent_id,
            "action": self.action,
            "conclave_verdict": self.verdict.to_dict(),
            "manifest_hash": self.manifest_hash,
            "merkle_root": self.merkle_root,
            "nonce": self.nonce,
            "timestamp": self.timestamp,
            "cryptographic_attestation": {
                "signature": self.signature,
                "public_key": self.public_key,
            },
        }
        if self.assurance_profile is not None:
            payload["format_version"] = 2
            payload["cryptographic_attestation"]["assurance_profile"] = self.assurance_profile.to_dict()
        if self.code_manifest is not None:
            # The payload rides with the receipt so the manifest binding
            # survives serialization and can be recomputed on the far side.
            payload["code_manifest"] = self.code_manifest
        return payload

    def _manifest_recomputation(self) -> tuple[str | None, str]:
        """Recompute the manifest digest from carried content, with a reason.

        The formula mirrors generate_code_manifest exactly — SHA-512 over
        the sorted per-file digests, joined with no separator — so a
        recomputed match means the same thing the generation meant.
        """
        # getattr rather than attribute access: receipts unpickled from
        # before this fix have no code_manifest slot, and they land on the
        # same honest "cannot recompute" path instead of crashing.
        manifest = getattr(self, "code_manifest", None)
        if manifest is None:
            return None, "the receipt carries no manifest content"
        if not isinstance(manifest, dict):
            return None, "the carried manifest content is not a mapping"
        digests = manifest.get("file_digests")
        if not isinstance(digests, (list, tuple)):
            return None, "the carried manifest lacks per-file digests to recompute from"
        joined = "".join(sorted(str(item) for item in digests))
        recomputed = hashlib.sha512(joined.encode("utf-8")).hexdigest()
        return recomputed, "recomputed from the carried file digests"

    def verify_integrity(self, *,
                         revocation_list: RevocationList | None = None,
                         expected_key_class: str = "DEV",
                         expected_plane: str = "receipts",
                         now: int | None = None) -> dict[str, Any]:
        """Verify the seal, the manifest binding and revocation — computed, never claimed.

        signature_valid is the real ML-DSA-87 verification through
        PQCSigner.verify_signature_static, which fails closed on every
        path. The manifest field is a recomputation from content the
        receipt carries: when there is nothing to recompute from, the
        comparison cannot run, so the field reports failure alongside the
        reason — a field that cannot be checked must not report a pass it
        did not compute. Revocation (G3) is checked against an explicitly
        supplied signed list; no list means the check did not run and
        ``revocation_clear`` is false. ``valid`` is the conjunction of all
        three checks, because an overall verdict must not overclaim past a
        check that did not pass.
        """
        if self.assurance_profile is not None:
            signature_valid = verify_receipt_v2({
                "format_version": 2, "receipt_id": self.receipt_id, "nonce": self.nonce,
                "manifest_hash": self.manifest_hash, "merkle_root": self.merkle_root,
                "assurance_profile": self.assurance_profile.to_dict(),
                "signature": self.signature, "public_key": self.public_key,
            })
        else:
            digest = receipt_attestation_digest(
                self.receipt_id, self.nonce, self.manifest_hash, self.merkle_root)
            signature_valid = PQCSigner.verify_signature_static(digest, self.signature, self.public_key)

        recomputed, reason = self._manifest_recomputation()
        if recomputed is None:
            logger.warning("receipt %s: manifest check cannot run — %s",
                           self.receipt_id, reason)
            manifest_ok = False
            manifest_reason = f"unverifiable: {reason}"
        else:
            recorded = str(self.manifest_hash)
            manifest_ok = hmac.compare_digest(
                recomputed.encode("ascii"), recorded.encode("utf-8"))
            manifest_reason = reason if manifest_ok else (
                f"mismatch: recorded {recorded[:16]}..., "
                f"recomputed {recomputed[:16]}...")
            if not manifest_ok:
                logger.warning("receipt %s: manifest mismatch — %s",
                               self.receipt_id, manifest_reason)

        revocation = check_receipt_key(
            self.public_key, revocation_list=revocation_list,
            expected_key_class=expected_key_class,
            expected_plane=expected_plane, now=now)

        return {
            "valid": signature_valid and manifest_ok and revocation.clear,
            "signature_valid": signature_valid,
            "manifest_matches": manifest_ok,
            "manifest_reason": manifest_reason,
            "revocation_checked": revocation.checked,
            "revocation_clear": revocation.clear,
            "revocation_reason": revocation.reason,
        }


def generate_code_manifest(root_dir: str) -> dict[str, Any]:
    """Digest every Python file under root_dir into a root manifest hash.

    The root is SHA-512 over the sorted per-file digests joined with no
    separator — a formula pinned by every manifest hash already recorded
    on sealed receipts, so it does not move. The per-file digests ride
    along in the result so a receipt carrying this payload can re-verify
    its binding later.
    """
    digests: list[str] = []
    for dirpath, _, filenames in os.walk(root_dir):
        for fn in filenames:
            if fn.endswith(".py"):
                path = os.path.join(dirpath, fn)
                with open(path, "rb") as handle:
                    digests.append(hashlib.sha512(handle.read()).hexdigest())
    combined = "".join(sorted(digests))
    return {
        "root_manifest_hash": hashlib.sha512(combined.encode()).hexdigest(),
        "files_analyzed_count": len(digests),
        "file_digests": sorted(digests),
    }
