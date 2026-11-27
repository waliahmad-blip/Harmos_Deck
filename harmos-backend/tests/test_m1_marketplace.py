from __future__ import annotations
import secrets
import pytest, pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from harmos.database import Base
import harmos.models  # noqa: F401
try:
    from _seal_helpers import provision_seal_signer
except ImportError:
    from tests._seal_helpers import provision_seal_signer
from harmos.models.bazar import BazarHeraldModel, BazarRealmModel, BazarSignerModel, new_herald_id

@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/m1.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()

async def _herald(db):
    h = BazarHeraldModel(
        herald_id=new_herald_id(), phone_e164=f"+1{secrets.randbelow(10**10):010d}",
        phone_sha256=secrets.token_hex(32), display_name="m1 herald",
        verdict=50, tier=1, status="ACTIVE",
        created_at=1700000000.0, updated_at=1700000000.0)
    db.add(h); await db.flush(); return h

@pytest.mark.asyncio
async def test_register_marketplace(db):
    from harmos.api.v1.marketplace import register_marketplace
    from harmos.schemas.marketplace import MarketplaceRegisterRequest
    herald = await _herald(db)
    body = MarketplaceRegisterRequest(slug=f"mkt-{secrets.token_hex(4)}",
        name="Test", realm_type="B2B")
    resp = await register_marketplace(body=body, auth=(herald, None), db=db)
    assert resp.realm_id
    assert resp.signer.realm_scope == resp.realm_id
    assert len(resp.seed_hex) == 64
    signer_row = (await db.execute(select(BazarSignerModel).where(
        BazarSignerModel.key_id == resp.signer.key_id))).scalars().first()
    assert signer_row is not None and signer_row.status == "ACTIVE"

@pytest.mark.asyncio
async def test_duplicate_slug_409(db):
    from harmos.api.v1.marketplace import register_marketplace
    from harmos.schemas.marketplace import MarketplaceRegisterRequest
    from fastapi import HTTPException
    herald = await _herald(db)
    slug = f"mkt-{secrets.token_hex(4)}"
    await register_marketplace(body=MarketplaceRegisterRequest(slug=slug, name="AA"), auth=(herald, None), db=db)
    with pytest.raises(HTTPException) as exc:
        await register_marketplace(body=MarketplaceRegisterRequest(slug=slug, name="BB"), auth=(herald, None), db=db)
    assert exc.value.status_code == 409

@pytest.mark.asyncio
async def test_seed_signs_verifiable(db):
    from harmos.api.v1.marketplace import register_marketplace
    from harmos.schemas.marketplace import MarketplaceRegisterRequest
    from harmos.lib.merkle import PQCSigner
    herald = await _herald(db)
    resp = await register_marketplace(
        body=MarketplaceRegisterRequest(slug=f"mkt-{secrets.token_hex(4)}", name="SS"),
        auth=(herald, None), db=db)
    s = PQCSigner(resp.seed_hex)
    assert s.public_key_hex == resp.signer.public_key_hex
    sig = s.sign(b"hello")
    assert PQCSigner.verify_message(b"hello", sig, resp.signer.public_key_hex)
