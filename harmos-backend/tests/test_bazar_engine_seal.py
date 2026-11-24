# -*- coding: utf-8 -*-
"""The engine's pass over real sealed deals — ML-DSA-87, not a recorder.

The unit suite proves the loop with stubs. This proves the thing the loop
exists for: a delivered deal whose inspection window closed is completed by the
engine itself, the seal records actor_kind="engine", the chain verifies, and a
second pass changes nothing. The deadline sweep is proved read-only.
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
    sign_delegation)
from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.revocation import RevocationList
from harmos.lib.revocation_store import STORE
from harmos.models.bazar import (
    BazarDealEventModel, BazarDealModel, BazarHeraldModel, BazarRealmModel,
    DealState, utc_now)
from harmos.services import bazar_deals
from harmos.services.bazar_deals import ChainWriter
from harmos.services.bazar_engine import BazarEngine

SHIP_GRACE_HOURS = 24


@pytest_asyncio.fixture()
async def db(tmp_path, monkeypatch):
    """A tmp database AND a redirected session factory.

    The engine's pass calls both sweeps with no session, so _OwnedSession opens
    AsyncSessionLocal() — the app's database. Without this redirect the sweep
    reads a different file than the one the test seeded.
    """
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/eng.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    monkeypatch.setattr(bazar_deals, "AsyncSessionLocal", maker)
    async with maker() as session:
        yield session
    await engine.dispose()


@pytest.fixture()
def signer_env(monkeypatch, g3_genesis, g3_bundle):
    seed = secrets.token_hex(32)
    signer = PQCSigner(seed)
    genesis = g3_genesis
    monkeypatch.setenv(ChainWriter.SIGNER_SEED_ENV, seed)
    now = utc_now()
    key_class = declared_key_class()
    lst = RevocationList.issue(
        genesis, key_class=key_class, plane="bazar", sequence=1,
        issued_at=int(now), expires_at=int(now) + 3600, entries=[])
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
    STORE.reset_for_tests()
    STORE.install(dict(g3_bundle), genesis_public_key_hex=g3_genesis.public_key_hex)


async def _register_signer(db, signer, genesis, key_class, now):
    from harmos.models.bazar import BazarSignerModel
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
    signed = sign_delegation(genesis, body)
    db.add(BazarSignerModel(
        key_id=signer.fingerprint, public_key_hex=signer.public_key_hex,
        key_class=key_class, realm_scope="*", sequence=1,
        valid_from=str(now - 60), valid_until=str(now + 3600),
        delegation_body_json=json.dumps(signed.body, sort_keys=True),
        delegation_signature_hex=signed.signature_hex, status="ACTIVE"))
    await db.commit()


async def _heralds(db):
    for hid in ("HLD-SELL", "HLD-BUY"):
        db.add(BazarHeraldModel(
            herald_id=hid, phone_e164=f"+1555{hid[-4:]}",
            phone_sha256=hid.ljust(16, "0"), display_name=hid))
    await db.commit()


async def _realm(db, realm_id="realm_test", digital_auto_complete=True):
    db.add(BazarRealmModel(
        realm_id=realm_id, slug=realm_id, name=realm_id,
        owner_herald_id="HLD-SELL", digital_auto_complete=digital_auto_complete))
    await db.commit()


async def _deal(db, n=1, *, state=DealState.DELIVERED, listing_type="physical",
                inspection_ends_at=None, ship_deadline_at=None,
                realm_id="realm_test"):
    deal = BazarDealModel(
        deal_no=n, realm_id=realm_id, listing_id=f"lst_{n}",
        seller_herald_id="HLD-SELL", buyer_herald_id="HLD-BUY",
        price=10.0, currency="USD", listing_type=listing_type,
        state=state, inspection_ends_at=inspection_ends_at,
        ship_deadline_at=ship_deadline_at)
    db.add(deal)
    await db.commit()
    return deal


async def _events(db, deal):
    return (await db.execute(
        select(BazarDealEventModel)
        .where(BazarDealEventModel.deal_id == deal.deal_id))).scalars().all()


@pytest.mark.asyncio
async def test_1_a_closed_window_completes_with_an_engine_seal(db, signer_env):
    signer, genesis, kc, now = signer_env
    await _register_signer(db, signer, genesis, kc, now)
    await _heralds(db)
    await _realm(db)
    deal = await _deal(db, inspection_ends_at=utc_now() - 120)

    result = await BazarEngine()._pass()

    assert result is None
    db.expire_all()
    await db.refresh(deal)
    assert deal.state == DealState.COMPLETED
    events = await _events(db, deal)
    assert [e.event_type for e in events] == ["auto_completed"]
    assert events[0].actor_kind == "engine"
    assert events[0].actor_herald_id is None
    chain = await ChainWriter.verify_chain(db, deal.deal_id)
    assert chain["verified"] is True, chain
    assert chain["signed_events"] == 1


@pytest.mark.asyncio
async def test_2_both_heralds_gain_a_sealed_deal(db, signer_env):
    signer, genesis, kc, now = signer_env
    await _register_signer(db, signer, genesis, kc, now)
    await _heralds(db)
    await _realm(db)
    await _deal(db, inspection_ends_at=utc_now() - 120)

    await BazarEngine()._pass()

    for hid in ("HLD-SELL", "HLD-BUY"):
        herald = await db.get(BazarHeraldModel, hid)
        assert herald.sealed_deals == 1


@pytest.mark.asyncio
async def test_3_a_second_pass_is_idempotent(db, signer_env):
    signer, genesis, kc, now = signer_env
    await _register_signer(db, signer, genesis, kc, now)
    await _heralds(db)
    await _realm(db)
    deal = await _deal(db, inspection_ends_at=utc_now() - 120)

    engine = BazarEngine()
    await engine._pass()
    await engine._pass()

    events = await _events(db, deal)
    assert len(events) == 1
    db.expire_all()
    await db.refresh(deal)
    chain = await ChainWriter.verify_chain(db, deal.deal_id)
    assert chain["verified"] is True, chain
    assert chain["signed_events"] == 1


@pytest.mark.asyncio
async def test_4_an_open_window_is_left_alone(db, signer_env):
    signer, genesis, kc, now = signer_env
    await _register_signer(db, signer, genesis, kc, now)
    await _heralds(db)
    await _realm(db)
    deal = await _deal(db, inspection_ends_at=utc_now() + 3600)

    await BazarEngine()._pass()

    db.expire_all()
    await db.refresh(deal)
    assert deal.state == DealState.DELIVERED
    assert await _events(db, deal) == []


@pytest.mark.asyncio
async def test_5_a_realm_that_opted_out_is_skipped(db, signer_env):
    signer, genesis, kc, now = signer_env
    await _register_signer(db, signer, genesis, kc, now)
    await _heralds(db)
    await _realm(db, digital_auto_complete=False)
    deal = await _deal(db, listing_type="digital",
                       inspection_ends_at=utc_now() - 120)

    await BazarEngine()._pass()

    db.expire_all()
    await db.refresh(deal)
    assert deal.state == DealState.DELIVERED


@pytest.mark.asyncio
async def test_6_the_deadline_report_finds_a_breach(db, signer_env):
    signer, genesis, kc, now = signer_env
    await _register_signer(db, signer, genesis, kc, now)
    await _heralds(db)
    await _realm(db)
    deal = await _deal(db, state=DealState.PROOF_SEALED,
                       ship_deadline_at=utc_now() - (SHIP_GRACE_HOURS + 1) * 3600)

    engine = BazarEngine()
    await engine._pass()

    assert engine.engine_status()["last_deadline_hits"] == 1
    db.expire_all()
    await db.refresh(deal)
    assert deal.state == DealState.PROOF_SEALED
    assert await _events(db, deal) == []


@pytest.mark.asyncio
async def test_7_a_deadline_inside_the_grace_window_is_not_a_breach(db, signer_env):
    signer, genesis, kc, now = signer_env
    await _register_signer(db, signer, genesis, kc, now)
    await _heralds(db)
    await _realm(db)
    await _deal(db, state=DealState.PROOF_SEALED,
                ship_deadline_at=utc_now() - 3600)

    engine = BazarEngine()
    await engine._pass()

    assert engine.engine_status()["last_deadline_hits"] == 0
