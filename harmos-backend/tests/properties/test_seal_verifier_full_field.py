# -*- coding: utf-8 -*-
"""Every body field, tampered individually, must yield TAMPERED.

The 7-case test in test_seal_verifier_tamper.py covers the high-risk
fields. This covers the rest. `object_id` (aka deal_id in the body) is
excluded because tampering it orphans the stream and produces
LEGACY_UNSEALED rather than TAMPERED — that path is covered by
test_legacy_unsealed_live.py.

Critical: capture wallet_id and event_id as plain strings BEFORE
db.expire_all(). After expire_all, accessing w.wallet_id triggers a
sync refresh -> MissingGreenlet.
"""
from __future__ import annotations
import secrets
import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from harmos.database import Base
import harmos.models  # noqa: F401
try:
    from _seal_helpers import provision_seal_signer
except ImportError:
    from tests._seal_helpers import provision_seal_signer
from harmos.lib.seal import ActorContext, SealVerifier, SealWriter, TAMPERED
from harmos.models.economy import CustodyWallet

_ACTOR = ActorContext("system", "full-field", "0" * 128)


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/ff.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


async def _sealed_one(db):
    w = CustodyWallet(
        wallet_id=f"WLT-{secrets.token_hex(4).upper()}", tenant_id="T1",
        owner="o", label="ff", balance=0.0, held=0.0,
        status="ACTIVE", created_at="2026-11-18T00:00:00+00:00")
    db.add(w)
    await db.flush()
    ev = await SealWriter(db).append(
        w, event_type="EVT", actor=_ACTOR, payload={"k": "v"})
    await db.flush()
    return w, ev


FIELDS = [
    ("envelope_version", "HARMOS-FAKE-V1"),
    ("algorithm_id", "FAKE"),
    ("digest_algorithm", "MD5"),
    ("key_class", "PROD"),
    ("key_id", "fake_key_0000"),
    ("plane", "bazar"),
    ("object_type", "FAKE_TYPE"),
    ("realm_id", "fake_realm_xyz"),
    ("event_type", "FORGED"),
    ("actor_type", "bogus"),
    ("actor_id", "forged_actor"),
    ("actor_assertion_digest", "f" * 128),
    ("payload_digest", "0" * 128),
    ("state_schema_version", 999),
    ("occurred_at", 1.0),
    ("recorded_at", 1.0),
]


@pytest.mark.parametrize("field,bad_value", FIELDS)
@pytest.mark.asyncio
async def test_field_tamper_yields_tampered(db, field, bad_value):
    w, ev = await _sealed_one(db)
    # Capture as plain strings BEFORE expire_all.
    wallet_id = w.wallet_id
    event_id = ev.event_id
    await db.execute(
        text(f"UPDATE seal_events SET {field} = :v WHERE event_id = :eid"),
        {"v": bad_value, "eid": event_id},
    )
    db.expire_all()
    result = await SealVerifier(db).verify_stream(
        "custody", "CUSTODY_WALLET", wallet_id)
    assert result.status == TAMPERED, f"field={field} bad={bad_value!r} -> {result}"
