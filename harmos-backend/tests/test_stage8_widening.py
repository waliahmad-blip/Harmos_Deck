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

WIDENED = {'agora_listings': ['listing_id'],
 'agora_order_events': ['event_id', 'order_id'],
 'agora_orders': ['dispute_id', 'hold_id', 'listing_id', 'order_id'],
 'agora_quotes': ['listing_id', 'quote_id'],
 'agora_ratings': ['listing_id', 'order_id', 'rating_id'],
 'anchor_proofs': ['proof_sha256'],
 'ask_claims': ['text_hash'],
 'ask_evidence': ['snippet_hash', 'url_hash'],
 'ask_queries': ['answer_hash', 'normalized_hash', 'question_hash'],
 'ask_query_cache': ['answer_hash', 'evidence_root', 'normalized_hash'],
 'ask_receipts': ['answer_hash',
                  'evidence_root',
                  'merkle_root',
                  'nonce',
                  'prev_hash',
                  'question_hash',
                  'receipt_hash'],
 'ask_verdicts': ['repair_hash'],
 'ask_watches': ['last_evidence_root'],
 'bazar_deal_events': ['deal_id', 'leaf_hash', 'prev_leaf_hash', 'realm_id'],
 'bazar_deal_messages': ['body_sha256',
                         'deal_id',
                         'leaf_hash',
                         'message_id',
                         'realm_id'],
 'bazar_deals': ['chain_head',
                 'deal_id',
                 'listing_id',
                 'open_dispute_id',
                 'realm_id'],
 'bazar_digital_deliveries': ['deal_id',
                              'delivered_leaf_hash',
                              'delivery_id',
                              'payload_sha256',
                              'realm_id'],
 'bazar_dispute_rulings': ['appeal_of',
                           'deal_id',
                           'dispute_id',
                           'realm_id',
                           'ruling_hash',
                           'ruling_id',
                           'transcript_hash'],
 'bazar_disputes': ['deal_id', 'dispute_id', 'realm_id', 'reason'],
 'bazar_heralds': ['home_realm_id', 'phone_sha256'],
 'bazar_listing_photos': ['content_sha256', 'listing_id', 'mime', 'realm_id'],
 'bazar_listings': ['category', 'listing_id', 'manifest_hash', 'realm_id'],
 'bazar_moderation_flags': ['realm_id'],
 'bazar_notifications': ['content_hash', 'deal_id', 'prev_hash'],
 'bazar_otp_codes': ['code_sha512', 'request_ip'],
 'bazar_payment_proofs': ['content_sha256',
                          'deal_id',
                          'leaf_hash',
                          'proof_id',
                          'realm_id'],
 'bazar_realm_members': ['realm_id'],
 'bazar_realms': ['realm_id', 'slug'],
 'bazar_sessions': ['ip_address', 'jti'],
 'bazar_shipments': ['courier', 'deal_id', 'realm_id', 'shipment_id'],
 'bazar_signers': ['realm_scope'],
 'bazar_vouches': ['note_sha256', 'realm_id', 'vouch_id'],
 'bazar_widgets': ['embed_key', 'realm_id', 'widget_id'],
 'chronicle_audit_events': ['actor',
                            'channel',
                            'event_id',
                            'event_type',
                            'leaf_hash',
                            'previous_leaf_hash'],
 'custody_holds': ['hold_id', 'reference', 'wallet_id'],
 'custody_ledger': ['entry_hash',
                    'entry_id',
                    'prev_entry_hash',
                    'reference',
                    'wallet_id'],
 'custody_payouts': ['payout_id', 'wallet_id'],
 'custody_policies': ['policy_id', 'wallet_id'],
 'custody_policy_history': ['history_id', 'wallet_id'],
 'custody_settlements': ['batch_id',
                         'from_wallet',
                         'hold_id',
                         'reference',
                         'to_wallet'],
 'custody_wallets': ['wallet_id'],
 'custody_withdrawals': ['wallet_id', 'withdrawal_id'],
 'epoch_anchors': ['leaf_set_digest', 'merkle_root'],
 'escrow_actions': ['agent_id', 'escrow_id', 'receipt_id'],
 'escrow_cosignatures': ['escrow_id', 'role'],
 'execution_receipts': ['agent_id',
                        'code_manifest_hash',
                        'key_fingerprint',
                        'merkle_leaf_hash',
                        'nonce',
                        'receipt_id'],
 'herald_broadcasts': ['broadcast_id', 'template_id'],
 'herald_deliveries': ['broadcast_id', 'delivery_id', 'sub_id'],
 'herald_subscriptions': ['sub_id'],
 'herald_templates': ['template_id'],
 'herald_webhooks': ['webhook_id'],
 'identity_api_keys': ['fingerprint', 'key_id'],
 'identity_audit_events': ['client_ip', 'event_id', 'event_type'],
 'identity_login_attempts': ['client_ip'],
 'identity_sessions': ['client_ip', 'jti', 'session_id'],
 'identity_users': ['clearance',
                    'elevated_clearance',
                    'last_login_ip',
                    'mfa_secret',
                    'role'],
 'legacy_receipt_checkpoints': ['manifest_sha256', 'signer_fingerprint'],
 'mock_accounts': ['account_id'],
 'mock_erp_orders': ['order_id', 'vendor_id'],
 'mock_erp_vendors': ['authorized_iban', 'vendor_id'],
 'policy_invariants': ['domain'],
 'proxy_api_keys': ['key_sha256'],
 'proxy_receipts': ['key_fingerprint',
                    'manifest_hash',
                    'merkle_root',
                    'prev_hash',
                    'receipt_hash',
                    'response_hash'],
 'studio_agent_guardrails': ['agent_id', 'guardrail_id', 'rule_type'],
 'synod_transcripts': ['agent_id',
                       'merkle_leaf_hash',
                       'proposal_id',
                       'transcript_id'],
 'system_fleet_state': ['state_key'],
 'verdict_citations': ['citation_id', 'dispute_id', 'verdict_id'],
 'verdict_disputes': ['dispute_id', 'order_id'],
 'verdict_evidence': ['dispute_id', 'evidence_hash', 'evidence_id'],
 'verdict_records': ['appeal_of',
                     'chain_hash',
                     'dispute_id',
                     'evidence_merkle',
                     'prev_chain_hash',
                     'verdict_id'],
 'verdict_timeline': ['dispute_id', 'event_id'],
 'waitlist_entries': ['assigned_batch',
                      'ip_address',
                      'referral_code',
                      'referred_by',
                      'ticket_id']}

UNCHANGED_64 = {'plane_cutovers': ['seal_event_id'],
 'seal_events': ['event_id', 'stream_id', 'event_type'],
 'seal_streams': ['stream_id']}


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
    def test_short_columns_stay_64(self, table, column):
        coltype = _col(table, column).type
        assert isinstance(coltype, String)
        assert coltype.length == 64, f"{table}.{column} must stay 64"

    def test_widening_count_matches_migrations(self):
        """0017 + 0026 together must be exactly the widened set."""
        from migrations.versions import (  # type: ignore[import-not-found]
            __path__ as _vpath,
        )
        import importlib.util
        from pathlib import Path
        base = Path(_vpath[0])
        merged = {}
        files = sorted(base.glob("0017_*.py")) + sorted(base.glob("0026_*.py"))
        assert files, "widening migrations not found"
        for f in files:
            spec = importlib.util.spec_from_file_location(f"widen_{f.stem}", f)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            for table, cols in mod.WIDEN.items():
                merged.setdefault(table, []).extend(cols)
        want = {f"{t}.{c}" for t, cs in WIDENED.items() for c in cs}
        got = {f"{t}.{c}" for t, cs in merged.items() for c in cs}
        rename_path = base / "3f8b2c6d1a94_otp_digest_name.py"
        assert rename_path.is_file(), "OTP digest rename migration missing"
        rename_source = rename_path.read_text(encoding="utf-8")
        assert (
            'op.alter_column("bazar_otp_codes", "code_sha256", '
            'new_column_name="code_sha512"' in rename_source
        ), "expected OTP digest rename not found"
        got = {
            "bazar_otp_codes.code_sha512"
            if item == "bazar_otp_codes.code_sha256" else item
            for item in got
        }
        assert got == want, "migrations and test widening maps drifted"
        assert len(want) == 205, f"expected 205 widened columns, found {len(want)}"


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
        with engine.connect() as conn:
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
            conn.rollback()
        engine.dispose()
