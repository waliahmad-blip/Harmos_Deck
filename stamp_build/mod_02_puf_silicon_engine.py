# -*- coding: utf-8 -*-
"""
Harmos Stamp: Silicon PUF Tag Hardware Binding & Tamper Impedance Engine
Module 02: Silicon Root of Trust & RF Resonance Profiling
USPTO Patent Application #63/915,788 | Chapter 4: Pillar 1 of Harmos Stamp
MLTA Layer 2: Silicon-Bound Cryptographic Trust
"""
import time
import math
import json
import secrets
import hashlib
from typing import Dict, Any, List, Optional, Tuple

from .mod_01_specs_and_dtos import (
    PUFBindingCertificate,
    PUFChallengeResponse,
    ImpedanceVector,
    PUFTamperStatus,
)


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

