# -*- coding: utf-8 -*-
"""B8 — cross-tenant verification: Marketplace A verifies Marketplace B."""
from __future__ import annotations
import base64
import secrets
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from harmos.database import Base
import harmos.models  # noqa: F401
try:
    from _seal_helpers import provision_seal_signer
except ImportError:
    from tests._seal_helpers import provision_seal_signer
from harmos.lib.merkle import PQCSigner
from harmos.models.bazar import BazarHeraldModel, new_herald_id


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/b8.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


async def _register_marketplace(db, slug_prefix):
    from harmos.api.v1.marketplace import register_marketplace
    from harmos.schemas.marketplace import MarketplaceRegisterRequest
    h = BazarHeraldModel(
        herald_id=new_herald_id(),
        phone_e164=f"+1{secrets.randbelow(10**10):010d}",
        phone_sha256=secrets.token_hex(32),
        display_name="b8", verdict=50, tier=1, status="ACTIVE",
        created_at=1700000000.0, updated_at=1700000000.0)
    db.add(h); await db.flush()
    body = MarketplaceRegisterRequest(
        slug=f"{slug_prefix}-{secrets.token_hex(4)}",
        name=f"{slug_prefix} Test", realm_type="B2B")
    return await register_marketplace(body=body, auth=(h, None), db=db)


@pytest.mark.asyncio
async def test_cross_tenant_verification(db):
    """Marketplace A signs; Marketplace B's realm can verify it.

    The verify endpoint is realm-agnostic — it looks up by key_id, not
    by realm. This is the cross-tenant contract: any marketplace's
    signature verifies for any party.
    """
    from harmos.api.v1.marketplace import verify_marketplace_signature
    from harmos.schemas.marketplace import MarketplaceVerifyRequest

    # Marketplace A registers
    market_a = await _register_marketplace(db, "market-a")
    # Marketplace B registers (different realm, different signer)
    market_b = await _register_marketplace(db, "market-b")
    assert market_a.realm_id != market_b.realm_id
    assert market_a.signer.key_id != market_b.signer.key_id

    # A signs a payload with A's seed
    signer_a = PQCSigner(market_a.seed_hex)
    payload = b'{"order":"12345","buyer":"x","seller":"y"}'
    context = b"HARMOS-SIG-V2:marketplace:verify"
    sig = signer_a.sign(payload, context=context)

    # B verifies A's signature (cross-tenant)
    body = MarketplaceVerifyRequest(
        key_id=market_a.signer.key_id,
        payload_b64=base64.b64encode(payload).decode(),
        signature_hex=sig,
        context=context.decode())
    resp = await verify_marketplace_signature(body=body, db=db)

    assert resp.verified is True, f"A's signature failed to verify: {resp.reason}"
    assert resp.realm_id == market_a.realm_id  # reports A's realm, not B's

    # Cross-tenant isolation: A's signature does NOT verify under B's key
    body_wrong = MarketplaceVerifyRequest(
        key_id=market_b.signer.key_id,  # B's key, A's signature
        payload_b64=base64.b64encode(payload).decode(),
        signature_hex=sig,
        context=context.decode())
    resp_wrong = await verify_marketplace_signature(body=body_wrong, db=db)
    assert resp_wrong.verified is False, "cross-tenant leak: A's sig verified under B's key"
