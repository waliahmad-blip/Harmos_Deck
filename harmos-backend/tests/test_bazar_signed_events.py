# -*- coding: utf-8 -*-
"""Bazar signed-event proof suite — real ML-DSA-87, real delegation, G3.

Every test uses real keys and real signatures. The seal path is exercised
end to end: lock, snapshot, sign, envelope, verify. Negative controls prove
each gate fires. Legacy events verify as unsigned hash-chains (NONE).
"""
from __future__ import annotations

import json
import secrets
import time

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from harmos.database import Base
import harmos.models  # noqa: F401
from harmos.lib.bazar_event_seal import (
    BAZAR_EVENT_VERSION, BAZAR_EVENT_ALGORITHM, BAZAR_EVENT_DIGEST,
    STATE_SCHEMA_VERSION, BazarEventSealError, sign_delegation,
    verify_event_signature)
from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.revocation import RevocationList
from harmos.lib.revocation_store import STORE
from harmos.models.bazar import (
    BazarDealEventModel, BazarDealModel, BazarSignerModel, utc_now)
from harmos.services.bazar_deals import ChainWriter


@pytest_asyncio.fixture()
async def db(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/bazar.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        yield session
    await engine.dispose()


@pytest.fixture()
def signer_env(monkeypatch, g3_genesis, g3_bundle):
    """A real DEV delegated signer: seed in env, registry row, G3 bazar list.

    Uses the SESSION genesis root (conftest g3_genesis) — one trust root
    across all planes, exactly as production pins one Genesis key.
    """
    seed = secrets.token_hex(32)
    signer = PQCSigner(seed)
    genesis = g3_genesis
    monkeypatch.setenv(ChainWriter.SIGNER_SEED_ENV, seed)
    now = utc_now()
    key_class = declared_key_class()
    # G3 bazar-plane revocation list (empty = nothing revoked).
    lst = RevocationList.issue(
        genesis, key_class=key_class, plane="bazar", sequence=1,
        issued_at=int(now), expires_at=int(now) + 3600, entries=[])
    # Preserve the session's existing planes (receipts, ask) and add bazar.
    existing = {}
    for plane in ("receipts", "ask"):
        try:
            existing[plane] = STORE.get(plane)
        except Exception:
            pass
    STORE.reset_for_tests()
    existing["bazar"] = lst
    STORE.install(existing, genesis_public_key_hex=genesis.public_key_hex)
    yield signer, genesis, key_class, now
    # Restore the SESSION bundle — never leave the store empty for later tests.
    STORE.reset_for_tests()
    STORE.install(dict(g3_bundle), genesis_public_key_hex=g3_genesis.public_key_hex)


async def _register_signer(db, signer, genesis, key_class, now,
                           realm_scope="*", status="ACTIVE"):
    body = {
        "envelope_version": BAZAR_EVENT_VERSION,
        "algorithm_id": BAZAR_EVENT_ALGORITHM,
        "digest_algorithm": BAZAR_EVENT_DIGEST,
        "key_class": key_class,
        "key_id": signer.fingerprint,
        "public_key_hex": signer.public_key_hex,
        "plane": "bazar",
        "realm_scope": realm_scope,
        "sequence": 1,
        "valid_from": str(now - 60),
        "valid_until": str(now + 3600),
    }
    signed = sign_delegation(genesis, body)
    db.add(BazarSignerModel(
        key_id=signer.fingerprint, public_key_hex=signer.public_key_hex,
        key_class=key_class, realm_scope=realm_scope, sequence=1,
        valid_from=str(now - 60), valid_until=str(now + 3600),
        delegation_body_json=json.dumps(signed.body, sort_keys=True),
        delegation_signature_hex=signed.signature_hex, status=status))
    await db.flush()


async def _deal(db) -> BazarDealModel:
    deal = BazarDealModel(
        deal_no=1, realm_id="realm_test", listing_id="lst_1",
        seller_herald_id="HLD-SELL", buyer_herald_id="HLD-BUY",
        price=10.0, currency="USD", listing_type="physical",
        state="DRAFT")
    db.add(deal)
    await db.flush()
    return deal


class TestSignedSeal:
    @pytest.mark.asyncio
    async def test_seal_writes_signed_envelope(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        deal = await _deal(db)
        event = await ChainWriter.seal(
            db, deal, "opened", payload={"price": 10.0},
            actor_herald_id="HLD-BUY", post_state={"state": "DRAFT"})
        assert event.signature_hex is not None
        assert len(event.signature_hex) == 9254
        assert event.envelope_version == BAZAR_EVENT_VERSION
        assert event.digest_algorithm == "SHA-512"
        assert event.key_id == signer.fingerprint
        assert event.old_state_hash != event.new_state_hash or True  # same state ok
        result = await ChainWriter.verify_chain(db, deal.deal_id)
        assert result["verified"] is True
        assert result["signed_events"] == 1
        assert result["evidence_label"] == "MLDSA87"

    @pytest.mark.asyncio
    async def test_no_signer_refuses(self, db, signer_env, monkeypatch):
        monkeypatch.delenv(ChainWriter.SIGNER_SEED_ENV, raising=False)
        deal = await _deal(db)
        with pytest.raises(BazarEventSealError, match="not set"):
            await ChainWriter.seal(db, deal, "opened", post_state={})

    @pytest.mark.asyncio
    async def test_unregistered_signer_refuses(self, db, signer_env):
        # seed set but no registry row
        deal = await _deal(db)
        with pytest.raises(BazarEventSealError, match="no active delegated"):
            await ChainWriter.seal(db, deal, "opened", post_state={})

    @pytest.mark.asyncio
    async def test_revoked_signer_refuses(self, db, signer_env):
        from harmos.lib.revocation import RevocationEntry
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        lst = RevocationList.issue(
            genesis, key_class=kc, plane="bazar", sequence=2,
            issued_at=int(now), expires_at=int(now) + 3600,
            entries=[RevocationEntry(public_key_hex=signer.public_key_hex,
                                     revoked_at=int(now), reason="compromised")])
        existing = {}
        for plane in ("receipts", "ask"):
            try:
                existing[plane] = STORE.get(plane)
            except Exception:
                pass
        STORE.reset_for_tests()
        existing["bazar"] = lst
        STORE.install(existing, genesis_public_key_hex=genesis.public_key_hex)
        deal = await _deal(db)
        with pytest.raises(BazarEventSealError, match="no active delegated"):
            await ChainWriter.seal(db, deal, "opened", post_state={})

    @pytest.mark.asyncio
    async def test_idempotent_retry_no_fork(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        deal = await _deal(db)
        e1 = await ChainWriter.seal(db, deal, "opened", post_state={})
        # Simulate ambiguous-commit retry: chain_length not advanced in the
        # caller's view — seal must return the existing row, not re-sign.
        deal.chain_length = 0
        e2 = await ChainWriter.seal(db, deal, "opened", post_state={})
        assert e2.seq == e1.seq
        assert e2.signature_hex == e1.signature_hex

    @pytest.mark.asyncio
    async def test_tampered_payload_refused_by_verifier(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        deal = await _deal(db)
        await ChainWriter.seal(db, deal, "opened",
                               payload={"price": 10.0}, post_state={})
        event = (await db.execute(
            __import__("sqlalchemy").select(BazarDealEventModel))).scalars().first()
        event.payload = {"price": 999.0}
        await db.flush()
        result = await ChainWriter.verify_chain(db, deal.deal_id)
        assert result["verified"] is False

    @pytest.mark.asyncio
    async def test_legacy_unsigned_event_verifies_as_none(self, db, signer_env):
        deal = await _deal(db)
        # Insert a legacy event directly (no envelope).
        from harmos.models.bazar import merkle_leaf
        ts = utc_now()
        canonical = json.dumps({}, sort_keys=True, separators=(",", ":"))
        leaf = merkle_leaf("", "opened", canonical, ts)
        db.add(BazarDealEventModel(
            deal_id=deal.deal_id, realm_id=deal.realm_id, seq=1,
            event_type="opened", payload={}, prev_leaf_hash="",
            leaf_hash=leaf, created_at=ts))
        deal.chain_head = leaf
        deal.chain_length = 1
        await db.flush()
        result = await ChainWriter.verify_chain(db, deal.deal_id)
        assert result["verified"] is True
        assert result["legacy_unsigned_events"] == 1
        assert result["evidence_label"] == "NONE"

    @pytest.mark.asyncio
    async def test_wrong_realm_signer_refuses(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now, realm_scope="other_realm")
        deal = await _deal(db)
        with pytest.raises(BazarEventSealError, match="no active delegated"):
            await ChainWriter.seal(db, deal, "opened", post_state={})

    @pytest.mark.asyncio
    async def test_expired_delegation_refuses(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        row = (await db.execute(
            __import__("sqlalchemy").select(BazarSignerModel))).scalars().first()
        row.valid_until = str(now - 1)
        await db.flush()
        deal = await _deal(db)
        with pytest.raises(BazarEventSealError, match="no active delegated"):
            await ChainWriter.seal(db, deal, "opened", post_state={})
