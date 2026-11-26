# -*- coding: utf-8 -*-
"""S5-A2.1 — WithdrawalRequest seal coverage.

Positive: each transition emits exactly one leaf.
Negative: a mutation without a leaf raises UnsealedMutationError.
"""
from __future__ import annotations

import json
import secrets

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from harmos.database import Base
import harmos.models  # noqa: F401
from harmos.lib.bazar_event_seal import (
    BAZAR_EVENT_ALGORITHM, BAZAR_EVENT_DIGEST, BAZAR_EVENT_VERSION,
    sign_delegation,
)
from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.revocation import RevocationList
from harmos.lib.revocation_store import STORE
from harmos.lib.seal.exceptions import UnsealedMutationError
from harmos.lib.seal.models import SealEventModel
from harmos.models.bazar import BazarSignerModel, utc_now
from harmos.models.economy import CustodyCosigner, CustodyWallet
from harmos.services import custodian_service as cs
from harmos.services.bazar_deals import ChainWriter


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/seal.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        seed = secrets.token_hex(32)
        signer = PQCSigner(seed)
        monkeypatch.setenv(ChainWriter.SIGNER_SEED_ENV, seed)
        now = utc_now()
        key_class = declared_key_class()
        lst = RevocationList.issue(
            g3_genesis, key_class=key_class, plane="bazar", sequence=1,
            issued_at=int(now), expires_at=int(now) + 3600, entries=[])
        existing = {}
        for plane in ("receipts", "ask"):
            try:
                existing[plane] = STORE.get(plane)
            except Exception:
                pass
        STORE.reset_for_tests()
        existing["bazar"] = lst
        STORE.install(existing, genesis_public_key_hex=g3_genesis.public_key_hex)
        body = {
            "envelope_version": BAZAR_EVENT_VERSION,
            "algorithm_id": BAZAR_EVENT_ALGORITHM,
            "digest_algorithm": BAZAR_EVENT_DIGEST,
            "key_class": key_class,
            "key_id": signer.fingerprint,
            "public_key_hex": signer.public_key_hex,
            "plane": "bazar",
            "realm_scope": "*",
            "sequence": 1,
            "valid_from": str(now - 60),
            "valid_until": str(now + 3600),
        }
        signed = sign_delegation(g3_genesis, body)
        session.add(BazarSignerModel(
            key_id=signer.fingerprint, public_key_hex=signer.public_key_hex,
            key_class=key_class, realm_scope="*", sequence=1,
            valid_from=str(now - 60), valid_until=str(now + 3600),
            delegation_body_json=json.dumps(signed.body, sort_keys=True),
            delegation_signature_hex=signed.signature_hex, status="ACTIVE",
        ))
        await session.flush()
        yield session
    await engine.dispose()


async def _wallet(db: AsyncSession, balance: str, require_cosign: bool) -> CustodyWallet:
    w = CustodyWallet(
        wallet_id=f"WLT-{secrets.token_hex(4).upper()}", tenant_id="T1",
        owner="owner", label="seal-test", balance=0.0, held=0.0,
        status="ACTIVE", created_at="2026-11-18T00:00:00+00:00")
    db.add(w)
    await db.flush()
    await cs.fund_wallet(db, w, float(balance), "opening balance")
    await cs.set_policy(db, w, daily_cap=1000.0, per_tx_cap=1000.0,
                        require_cosign=require_cosign, changed_by="test")
    await db.flush()
    return w


async def _events(db: AsyncSession, object_id: str) -> list[str]:
    q = select(SealEventModel).where(
        SealEventModel.plane == "custody",
        SealEventModel.object_type == "WITHDRAWAL_REQUEST",
        SealEventModel.object_id == object_id,
    ).order_by(SealEventModel.event_sequence)
    return [e.event_type for e in (await db.execute(q)).scalars().all()]


@pytest.mark.asyncio
async def test_request_withdrawal_emits_leaf(db):
    w = await _wallet(db, "10.0", require_cosign=True)
    req = await cs.request_withdrawal(
        db, w, amount=4.0, destination="dest", reason="r", requested_by="u1")
    await db.flush()
    assert await _events(db, req.withdrawal_id) == ["WITHDRAWAL_REQUESTED"]


@pytest.mark.asyncio
async def test_auto_exec_emits_two_leaves(db):
    w = await _wallet(db, "10.0", require_cosign=False)
    req = await cs.request_withdrawal(
        db, w, amount=4.0, destination="dest", reason="r", requested_by="u1")
    await db.flush()
    assert await _events(db, req.withdrawal_id) == [
        "WITHDRAWAL_REQUESTED", "WITHDRAWAL_EXECUTED",
    ]


@pytest.mark.asyncio
async def test_cancel_withdrawal_emits_leaf(db):
    w = await _wallet(db, "10.0", require_cosign=True)
    req = await cs.request_withdrawal(
        db, w, amount=4.0, destination="dest", reason="r", requested_by="u1")
    await db.flush()
    await cs.cancel_withdrawal(db, req, actor="u1")
    await db.flush()
    assert await _events(db, req.withdrawal_id) == [
        "WITHDRAWAL_REQUESTED", "WITHDRAWAL_CANCELLED",
    ]


@pytest.mark.asyncio
async def test_withdrawal_mutation_without_leaf_raises(db):
    w = await _wallet(db, "10.0", require_cosign=True)
    req = await cs.request_withdrawal(
        db, w, amount=4.0, destination="dest", reason="r", requested_by="u1")
    await db.flush()
    req.status = "CANCELLED"
    with pytest.raises(UnsealedMutationError):
        await db.flush()


@pytest.mark.asyncio
async def test_approve_withdrawal_emits_three_leaves(db):
    w = await _wallet(db, "10.0", require_cosign=True)
    req = await cs.request_withdrawal(
        db, w, amount=4.0, destination="dest", reason="r", requested_by="u1")
    await db.flush()

    signer = PQCSigner.generate()
    cosigner = CustodyCosigner(
        signer_id="bob", tenant_id="T1",
        public_key_hex=signer.public_key_hex,
        status="ACTIVE", created_at="2026-11-18T00:00:00+00:00",
    )
    db.add(cosigner)
    await db.flush()

    message = cs.withdrawal_cosign_message(req, "bob")
    sig_hex = signer.sign(message, context=cs.WITHDRAWAL_COSIGN_CONTEXT)

    await cs.approve_withdrawal(db, req, cosigned_by="bob", signature_hex=sig_hex)
    await db.flush()
    assert await _events(db, req.withdrawal_id) == [
        "WITHDRAWAL_REQUESTED", "WITHDRAWAL_COSIGNED", "WITHDRAWAL_EXECUTED",
    ]
