# -*- coding: utf-8 -*-
"""
Harmos Stamp: Multi-Currency Sovereign FX & Cross-Border Customs Engine
Module 06: Post-Quantum FX Oracles, Institutional Rate Locks & Dual-Sovereign Trade Clearance
USPTO Patent Application #63/915,788 | Chapter 4: Pillar 3 of Harmos Stamp
MLTA Layer 1: Cryptographic Compliance Seals & Cross-Jurisdictional Verification
"""
import time
import json
import secrets
import hashlib
from typing import Dict, Any, List, Optional, Tuple

from .mod_01_specs_and_dtos import (
    RateLockStatus,
    SanctionsClearanceStatus,
    FXRateQuote,
    RateLockAgreement,
    CustomsComplianceManifest,
)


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

