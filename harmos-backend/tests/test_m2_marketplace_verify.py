# -*- coding: utf-8 -*-
"""M2 — POST /v1/marketplace/verify: client-side signing verification."""
from __future__ import annotations
import base64
import secrets
import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from harmos.database import Base
import harmos.models  # noqa: F401
try:
    from _seal_helpers import provision_seal_signer
except ImportError:
    from tests._seal_helpers import provision_seal_signer
from harmos.lib.merkle import PQCSigner
from harmos.models.bazar import BazarHeraldModel, BazarSignerModel, new_herald_id


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/m2.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


async def _herald(db):
    h = BazarHeraldModel(
        herald_id=new_herald_id(),
        phone_e164=f"+1{secrets.randbelow(10**10):010d}",
        phone_sha256=secrets.token_hex(32),
        display_name="m2 herald", verdict=50, tier=1, status="ACTIVE",
        created_at=1700000000.0, updated_at=1700000000.0)
    db.add(h); await db.flush(); return h


async def _register(db):
    from harmos.api.v1.marketplace import register_marketplace
    from harmos.schemas.marketplace import MarketplaceRegisterRequest
    herald = await _herald(db)
    body = MarketplaceRegisterRequest(
        slug=f"mkt-{secrets.token_hex(4)}", name="M2 Test", realm_type="B2B")
    return await register_marketplace(body=body, auth=(herald, None), db=db)


@pytest.mark.asyncio
async def test_verify_valid_signature(db):
    from harmos.api.v1.marketplace import verify_marketplace_signature
    from harmos.schemas.marketplace import MarketplaceVerifyRequest

    reg = await _register(db)
    signer = PQCSigner(reg.seed_hex)
    payload = b'{"order":"12345","amount":"10.50"}'
    context = b"HARMOS-SIG-V2:marketplace:verify"
    sig = signer.sign(payload, context=context)

    body = MarketplaceVerifyRequest(
        key_id=reg.signer.key_id,
        payload_b64=base64.b64encode(payload).decode(),
        signature_hex=sig,
        context=context.decode(),
    )
    resp = await verify_marketplace_signature(body=body, db=db)
    assert resp.verified is True, f"reason: {resp.reason}"
    assert resp.key_id == reg.signer.key_id
    assert resp.public_key_hex == reg.signer.public_key_hex
    assert resp.realm_id == reg.realm_id


@pytest.mark.asyncio
async def test_verify_wrong_signature(db):
    from harmos.api.v1.marketplace import verify_marketplace_signature
    from harmos.schemas.marketplace import MarketplaceVerifyRequest

    reg = await _register(db)
    signer = PQCSigner(reg.seed_hex)
    payload = b"hello"
    context = b"HARMOS-SIG-V2:marketplace:verify"
    sig = signer.sign(payload, context=context)

    # Tamper payload
    body = MarketplaceVerifyRequest(
        key_id=reg.signer.key_id,
        payload_b64=base64.b64encode(b"tampered").decode(),
        signature_hex=sig,
        context=context.decode(),
    )
    resp = await verify_marketplace_signature(body=body, db=db)
    assert resp.verified is False
    assert "does not verify" in resp.reason


@pytest.mark.asyncio
async def test_verify_wrong_context(db):
    from harmos.api.v1.marketplace import verify_marketplace_signature
    from harmos.schemas.marketplace import MarketplaceVerifyRequest

    reg = await _register(db)
    signer = PQCSigner(reg.seed_hex)
    payload = b"hello"
    sig = signer.sign(payload, context=b"HARMOS-SIG-V2:marketplace:verify")

    # Verify under wrong context
    body = MarketplaceVerifyRequest(
        key_id=reg.signer.key_id,
        payload_b64=base64.b64encode(payload).decode(),
        signature_hex=sig,
        context="HARMOS-SIG-V2:seal:event",  # wrong context
    )
    resp = await verify_marketplace_signature(body=body, db=db)
    assert resp.verified is False


@pytest.mark.asyncio
async def test_verify_unregistered_key(db):
    from harmos.api.v1.marketplace import verify_marketplace_signature
    from harmos.schemas.marketplace import MarketplaceVerifyRequest

    body = MarketplaceVerifyRequest(
        key_id="nonexistent-key",
        payload_b64=base64.b64encode(b"x").decode(),
        signature_hex="0" * 9254,
    )
    resp = await verify_marketplace_signature(body=body, db=db)
    assert resp.verified is False
    assert "not registered" in resp.reason


@pytest.mark.asyncio
async def test_verify_revoked_key(db):
    from harmos.api.v1.marketplace import verify_marketplace_signature
    from harmos.schemas.marketplace import MarketplaceVerifyRequest

    reg = await _register(db)
    signer = PQCSigner(reg.seed_hex)
    payload = b"hello"
    sig = signer.sign(payload, context=b"HARMOS-SIG-V2:marketplace:verify")

    # Revoke the signer
    row = (await db.execute(
        select(BazarSignerModel).where(BazarSignerModel.key_id == reg.signer.key_id)
    )).scalars().first()
    row.status = "REVOKED"
    await db.flush()

    body = MarketplaceVerifyRequest(
        key_id=reg.signer.key_id,
        payload_b64=base64.b64encode(payload).decode(),
        signature_hex=sig,
    )
    resp = await verify_marketplace_signature(body=body, db=db)
    assert resp.verified is False
    assert "REVOKED" in resp.reason


@pytest.mark.asyncio
async def test_verify_malformed_payload_b64(db):
    from harmos.api.v1.marketplace import verify_marketplace_signature
    from harmos.schemas.marketplace import MarketplaceVerifyRequest

    reg = await _register(db)
    body = MarketplaceVerifyRequest(
        key_id=reg.signer.key_id,
        payload_b64="!!!not-base64!!!",
        signature_hex="0" * 9254,
    )
    resp = await verify_marketplace_signature(body=body, db=db)
    assert resp.verified is False
    assert "decode failed" in resp.reason
