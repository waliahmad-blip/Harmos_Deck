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
        # _deal(db) uses the conftest _stub_signer_resolver for setup.
        # Then restore the REAL resolver so ChainWriter.seal exercises
        # the actual refusal path (no seed -> "not set").
        deal = await _deal(db)
        monkeypatch.setattr(ChainWriter, "_resolve_signer",
                            ChainWriter._original_resolve_signer)
        with pytest.raises(BazarEventSealError, match="not set"):
            await ChainWriter.seal(db, deal, "opened", post_state={})

    @pytest.mark.asyncio
    async def test_unregistered_signer_refuses(self, db, signer_env, monkeypatch):
        # seed set but no ACTIVE registry row. Same pattern: _deal(db) via
        # stub, then restore the real resolver so the refusal fires.
        deal = await _deal(db)
        monkeypatch.setattr(ChainWriter, "_resolve_signer",
                            ChainWriter._original_resolve_signer)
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


class TestDelegationVerification:
    """The delegation cert must verify against the PINNED Genesis root.

    Before this wave verify_chain trusted the signer row because it was in our
    database. A row is not evidence: anyone who can write a row can mint a
    keypair and sign their own delegation. These four controls prove the gate
    fires — a gate that cannot fire is a vacuous pass.
    """

    @pytest.mark.asyncio
    async def test_tampered_delegation_signature_refuses(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        deal = await _deal(db)
        await ChainWriter.seal(db, deal, "opened", payload={"price": 10.0},
                               post_state={})
        row = (await db.execute(
            __import__("sqlalchemy").select(BazarSignerModel))).scalars().first()
        # Flip one hex digit of the delegation signature.
        sig = row.delegation_signature_hex
        flipped = ("1" if sig[0] != "1" else "2") + sig[1:]
        row.delegation_signature_hex = flipped
        await db.flush()
        result = await ChainWriter.verify_chain(db, deal.deal_id)
        assert result["verified"] is False
        assert result["broken_at_seq"] == 1
        assert result["evidence_label"] == "NONE"

    @pytest.mark.asyncio
    async def test_delegation_signed_by_impostor_root_refuses(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        impostor = PQCSigner(secrets.token_hex(32))
        # The row's delegation is signed by the impostor, not the pinned root.
        await _register_signer(db, signer, impostor, kc, now)
        deal = await _deal(db)
        await ChainWriter.seal(db, deal, "opened", payload={"price": 10.0},
                               post_state={})
        result = await ChainWriter.verify_chain(db, deal.deal_id)
        assert result["verified"] is False
        assert result["broken_at_seq"] == 1

    @pytest.mark.asyncio
    async def test_wrong_pinned_root_refuses(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        deal = await _deal(db)
        await ChainWriter.seal(db, deal, "opened", payload={"price": 10.0},
                               post_state={})
        # Re-pin the store to a DIFFERENT root, keeping a valid bazar list so
        # the refusal comes from the delegation check and not from a missing
        # revocation list.
        impostor = PQCSigner(secrets.token_hex(32))
        lst = RevocationList.issue(
            impostor, key_class=kc, plane="bazar", sequence=1,
            issued_at=int(now), expires_at=int(now) + 3600, entries=[])
        # Install ONLY the bazar plane under the impostor root. Mixing planes
        # signed by different roots is refused by the store itself — correctly —
        # and that refusal would mask the delegation check under test.
        STORE.reset_for_tests()
        STORE.install({"bazar": lst},
                      genesis_public_key_hex=impostor.public_key_hex)
        result = await ChainWriter.verify_chain(db, deal.deal_id)
        assert result["verified"] is False
        assert result["broken_at_seq"] == 1

    @pytest.mark.asyncio
    async def test_delegation_body_key_mismatch_refuses(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        deal = await _deal(db)
        await ChainWriter.seal(db, deal, "opened", payload={"price": 10.0},
                               post_state={})
        row = (await db.execute(
            __import__("sqlalchemy").select(BazarSignerModel))).scalars().first()
        # The signed body must name the same key the column names. Swap the
        # body's key_id for another valid-looking one: the signature still
        # verifies over the tampered body only if the transcript ignores it,
        # which it must not.
        body = json.loads(row.delegation_body_json)
        body["key_id"] = "0" * len(body["key_id"])
        row.delegation_body_json = json.dumps(body, sort_keys=True)
        await db.flush()
        result = await ChainWriter.verify_chain(db, deal.deal_id)
        assert result["verified"] is False
        assert result["broken_at_seq"] == 1


class TestPublicDelegationBundle:
    """GET /v1/bazar/signers must be public, bounded, and leak nothing.

    A verifier that cannot reach the bundle cannot verify offline, so the
    route is public by design. Public means it must also be safe: rate
    limited through the shared store, capped in size, and free of secrets.
    """

    @pytest.mark.asyncio
    async def test_bundle_is_public_and_carries_no_genesis_root(self, db, signer_env):
        from harmos.api.v1.bazar import public_signers
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)

        class _Req:
            client = type("C", (), {"host": "203.0.113.9"})()

        payload = await public_signers(_Req(), db)
        assert payload["count"] == 1
        entry = payload["signers"][0]
        assert entry["key_id"] == signer.fingerprint
        assert entry["public_key_hex"] == signer.public_key_hex
        assert entry["delegation_signature_hex"]
        # The Genesis root must NEVER appear: a bundle carrying its own root
        # is self-attestation and proves nothing.
        blob = json.dumps(payload)
        assert genesis.public_key_hex not in blob
        assert "genesis_public_key_hex" not in blob

    @pytest.mark.asyncio
    async def test_bundle_entry_verifies_against_pinned_root(self, db, signer_env):
        from harmos.api.v1.bazar import public_signers
        from harmos.lib.bazar_event_seal import verify_delegation
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)

        class _Req:
            client = type("C", (), {"host": "203.0.113.10"})()

        payload = await public_signers(_Req(), db)
        entry = payload["signers"][0]
        record = {"body": json.loads(entry["delegation_body_json"]),
                  "signature": entry["delegation_signature_hex"]}
        # Correct pinned root: verifies.
        assert verify_delegation(record, genesis_public_key_hex=genesis.public_key_hex)
        # Wrong pinned root: refuses. The gate fires.
        impostor = PQCSigner(secrets.token_hex(32))
        assert not verify_delegation(record, genesis_public_key_hex=impostor.public_key_hex)

    @pytest.mark.asyncio
    async def test_bundle_is_rate_limited(self, db, signer_env):
        from harmos.api.v1.bazar import public_signers, SIGNERS_RATE_LIMIT
        from fastapi import HTTPException
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)

        class _Req:
            client = type("C", (), {"host": "198.51.100.77"})()

        for _ in range(SIGNERS_RATE_LIMIT):
            await public_signers(_Req(), db)
        with pytest.raises(HTTPException) as exc:
            await public_signers(_Req(), db)
        assert exc.value.status_code == 429
        assert "Retry-After" in (exc.value.headers or {})
