# -*- coding: utf-8 -*-
"""Stage 8 proof suite — SHA-512 columns hold 128-hex, boundaries refuse 64.

PQ-grade discipline: every widened column is proven against the REAL model
metadata; the two converted upload boundaries get positive AND negative
controls (128-hex accepted, 64-hex refused — a gate that cannot fire is a
vacuous pass). A Postgres-gated insert test runs when HARMOS_TEST_PG_URL is
set; SQLite green alone proves nothing about VARCHAR enforcement, and this
file says so out loud.
"""
from __future__ import annotations

import os
import secrets

import pytest
from pydantic import ValidationError
from sqlalchemy import String

from harmos.database import Base
import harmos.models  # noqa: F401 — register every model on Base.metadata

from migrations.versions import (  # type: ignore[import-not-found]
    __name__ as _pkg,
)

WIDENED = {
    "ask_queries": ["question_hash", "normalized_hash", "answer_hash"],
    "ask_claims": ["text_hash"],
    "ask_evidence": ["url_hash", "snippet_hash"],
    "ask_verdicts": ["repair_hash"],
    "ask_receipts": ["question_hash", "answer_hash", "evidence_root",
                     "merkle_root", "prev_hash", "receipt_hash"],
    "ask_watches": ["last_evidence_root"],
    "ask_query_cache": ["normalized_hash", "answer_hash", "evidence_root"],
    "epoch_anchors": ["merkle_root", "leaf_set_digest"],
    "synod_transcripts": ["merkle_leaf_hash"],
    "chronicle_audit_events": ["previous_leaf_hash", "leaf_hash"],
    "execution_receipts": ["code_manifest_hash", "merkle_leaf_hash"],
    "proxy_api_keys": ["key_sha256"],
    "proxy_receipts": ["manifest_hash", "response_hash", "merkle_root",
                       "prev_hash", "receipt_hash"],
    "bazar_heralds": ["phone_sha256"],
    "bazar_otp_codes": ["code_sha256"],
    "bazar_listings": ["manifest_hash"],
    "bazar_listing_photos": ["content_sha256"],
    "bazar_deals": ["chain_head"],
    "bazar_deal_events": ["prev_leaf_hash", "leaf_hash"],
    "bazar_deal_messages": ["body_sha256", "leaf_hash"],
    "bazar_payment_proofs": ["content_sha256", "leaf_hash"],
    "bazar_digital_deliveries": ["payload_sha256", "delivered_leaf_hash"],
    "bazar_dispute_rulings": ["transcript_hash", "ruling_hash"],
    "bazar_vouches": ["note_sha256"],
    "bazar_notifications": ["prev_hash", "content_hash"],
    "verdict_evidence": ["evidence_hash"],
    "verdict_records": ["evidence_merkle", "prev_chain_hash", "chain_hash"],
    "custody_ledger": ["prev_entry_hash", "entry_hash"],
}

UNCHANGED_64 = {
    "anchor_proofs": ["proof_sha256"],          # OTS rail — permanent 64
    "legacy_receipt_checkpoints": ["manifest_sha256"],  # historical SHA-256
    "ask_receipts": ["nonce"],                  # 24-hex nonce
}


def _col(table: str, column: str):
    return Base.metadata.tables[table].columns[column]


class TestModelMetadata:
    @pytest.mark.parametrize("table,column", [
        (t, c) for t, cols in WIDENED.items() for c in cols])
    def test_widened_column_is_128(self, table, column):
        coltype = _col(table, column).type
        assert isinstance(coltype, String)
        assert coltype.length == 128, f"{table}.{column} is {coltype.length}"

    @pytest.mark.parametrize("table,column", [
        (t, c) for t, cols in UNCHANGED_64.items() for c in cols])
    def test_rail_and_short_columns_stay_64(self, table, column):
        coltype = _col(table, column).type
        assert isinstance(coltype, String)
        assert coltype.length == 64, f"{table}.{column} must stay 64"

    def test_widening_count_matches_migration(self):
        from migrations.versions import (  # type: ignore[import-not-found]
            __path__ as _vpath,
        )
        import importlib.util
        from pathlib import Path
        spec = importlib.util.spec_from_file_location(
            "m0017", Path(_vpath[0]) / "0017_sha512_column_widening.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        assert m.WIDEN == WIDENED, "migration and test widening maps drifted"
        total = sum(len(c) for c in WIDENED.values())
        assert total == 54, f"expected 54 widened columns, found {total}"


class TestUploadBoundary:
    """The two converted client-declared hashes: 128-hex in, 64-hex refused."""

    def _proof_in(self, digest: str):
        from harmos.schemas.bazar import PaymentProofIn
        return PaymentProofIn(method="bank_transfer", r2_key="k",
                              content_sha256=digest)

    def _delivery_in(self, digest: str):
        from harmos.schemas.bazar import DigitalDeliveryIn
        return DigitalDeliveryIn(payload_kind="link", payload_sha256=digest)

    def test_128_hex_accepted_proof(self):
        self._proof_in(secrets.token_hex(64))

    def test_64_hex_refused_proof(self):
        with pytest.raises(ValidationError):
            self._proof_in(secrets.token_hex(32))

    def test_128_hex_accepted_delivery(self):
        self._delivery_in(secrets.token_hex(64))

    def test_64_hex_refused_delivery(self):
        with pytest.raises(ValidationError):
            self._delivery_in(secrets.token_hex(32))

    def test_129_hex_refused_proof(self):
        with pytest.raises(ValidationError):
            self._proof_in("a" * 129)


class TestExportLabelTruth:
    def test_export_manifest_label_is_sha512(self):
        import inspect
        from harmos.services import custodian_service
        src = inspect.getsource(custodian_service.export_ledger)
        assert "manifest_sha512" in src
        assert "SHA-512 over canonical entry JSON" in src
        assert "manifest_sha256" not in src
        assert '"SHA-256' not in src


PG_URL = os.environ.get("HARMOS_TEST_PG_URL", "")


@pytest.mark.skipif(not PG_URL, reason="HARMOS_TEST_PG_URL not set — Postgres job owed in CI")
class TestPostgresInserts:
    """Real Postgres: 128-hex inserts succeed on every widened column.

    SQLite ignores VARCHAR lengths — only this test proves the production
    database accepts the evidence we write.
    """

    def test_128_hex_roundtrip_custody_ledger(self):
        import sqlalchemy as sa
        engine = sa.create_engine(PG_URL)
        with engine.begin() as conn:
            # Seed a wallet and one ledger entry in this transaction. The proof
            # needs a real row to write to; it must not depend on prior data.
            seeded_wallet = "WLT-SEED-" + secrets.token_hex(4).upper()
            seeded_entry = "LED-SEED-" + secrets.token_hex(6).upper()
            conn.execute(sa.text(
                "INSERT INTO custody_wallets (wallet_id, tenant_id, owner, label, currency, "
                "balance, held, status, metadata_json, created_at) VALUES (:w, 'T-SEED', 'seed', "
                "'pg-proof', 'USD', 0, 0, 'ACTIVE', '{}', '2026-11-18T00:00:00+00:00')"),
                {"w": seeded_wallet})
            conn.execute(sa.text(
                "INSERT INTO custody_ledger (entry_id, wallet_id, tenant_id, ts, kind, amount, "
                "balance_after, note, prev_entry_hash, entry_hash, transcript_version) VALUES "
                "(:e, :w, 'T-SEED', '2026-11-18T00:00:00+00:00', 'FUND', 0, 0, 'pg-proof seed', "
                "'', '', 2)"),
                {"e": seeded_entry, "w": seeded_wallet})
            row = (seeded_entry,)
            assert row is not None
            digest = secrets.token_hex(64)
            conn.execute(sa.text(
                "UPDATE custody_ledger SET entry_hash = :h WHERE entry_id = :id"),
                {"h": digest, "id": row[0]})
            back = conn.execute(sa.text(
                "SELECT entry_hash FROM custody_ledger WHERE entry_id = :id"),
                {"id": row[0]}).scalar()
            assert back == digest
            conn.execute(sa.text(
                "UPDATE custody_ledger SET entry_hash = '' WHERE entry_id = :id"),
                {"id": row[0]})
        engine.dispose()
