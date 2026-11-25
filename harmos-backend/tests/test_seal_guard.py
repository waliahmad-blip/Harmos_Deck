# -*- coding: utf-8 -*-
"""The guard must make an unsealed mutation impossible.

The bypass cases are the deliverable: each one mutates a sealed model
WITHOUT a leaf and must raise. test_guard_is_what_blocks disables the
guard and asserts the same mutation then succeeds, so a guard that has
become a no-op turns the suite red.
"""
from __future__ import annotations

import os
import secrets

import pytest
import pytest_asyncio
from sqlalchemy import String, Integer, delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Mapped, mapped_column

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
from harmos.lib.seal import (
    ActorContext, CausalRef, SealEventModel, SealStreamModel, SealVerifier,
    SealWriter, SignerUnavailableError, UnsealedMutationError, GENESIS_PREV,
    LEGACY_UNSEALED, TAMPERED, VERIFIED, PlaneCutoverModel, SealedEntityMixin,
)
from harmos.models.bazar import BazarSignerModel, utc_now
from harmos.services.bazar_deals import ChainWriter

REALM = "rlm_seal_test"
ACTOR = ActorContext("system", "svc_test", "a" * 128)


class SealDummy(Base, SealedEntityMixin):
    __tablename__ = "seal_dummy"
    __seal_plane__ = "custody"
    __seal_object_type__ = "seal_dummy"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    realm_id: Mapped[str] = mapped_column(String(128), default=REALM)
    state: Mapped[str] = mapped_column(String(16), default="held")
    amount_minor: Mapped[int] = mapped_column(Integer, default=0)

    def seal_object_id(self) -> str:
        return self.id

    def seal_realm_id(self) -> str:
        return self.realm_id

    def seal_state_snapshot(self):
        return {"state": self.state, "amount_minor": self.amount_minor}


@pytest.fixture(scope="module")
def engine(tmp_path_factory):
    import asyncio
    path = tmp_path_factory.mktemp("seal") / "seal.db"
    eng = create_async_engine(f"sqlite+aiosqlite:///{path}")

    async def _create():
        async with eng.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(_create())
    yield eng
    asyncio.run(eng.dispose())


@pytest_asyncio.fixture()
async def db(engine):
    maker = async_sessionmaker(engine, class_=AsyncSession,
                               expire_on_commit=False)
    async with maker() as session:
        yield session
        # restore, do not pop: popping resets a caller-supplied value and
        # the next test would silently run with the guard back on
        prev_guard = os.environ.get("HARMOS_SEAL_GUARD")
        os.environ["HARMOS_SEAL_GUARD"] = "off"
        try:
            for table in reversed(Base.metadata.sorted_tables):
                await session.execute(delete(table))
            await session.commit()
        finally:
            if prev_guard is None:
                os.environ.pop("HARMOS_SEAL_GUARD", None)
            else:
                os.environ["HARMOS_SEAL_GUARD"] = prev_guard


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
    STORE.install(dict(g3_bundle),
                  genesis_public_key_hex=g3_genesis.public_key_hex)


async def _register_signer(db, signer, genesis, key_class, now):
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
        delegation_body_json=__import__("json").dumps(signed.body,
                                                      sort_keys=True),
        delegation_signature_hex=signed.signature_hex, status="ACTIVE"))
    await db.flush()


@pytest_asyncio.fixture()
async def sealed(db, signer_env):
    """A registered delegation plus a writer, and one sealed row."""
    signer, genesis, key_class, now = signer_env
    await _register_signer(db, signer, genesis, key_class, now)
    writer = SealWriter(db)
    row = SealDummy(id="D1")
    db.add(row)
    await db.flush()
    await writer.append(row, event_type="CREATED", actor=ACTOR,
                        payload={"amount_minor": 0})
    await db.flush()
    return row, writer


# ══════════════════════════════════════════════════════════════════════════
class TestBypass:
    @pytest.mark.asyncio
    async def test_create_without_leaf_fails_at_commit(self, db, signer_env):
        signer, genesis, key_class, now = signer_env
        await _register_signer(db, signer, genesis, key_class, now)
        db.add(SealDummy(id="D9"))
        await db.flush()
        with pytest.raises(UnsealedMutationError):
            await db.commit()

    @pytest.mark.asyncio
    async def test_create_with_leaf_succeeds(self, db, sealed):
        row, _ = sealed
        await db.commit()
        assert row.id == "D1"

    @pytest.mark.asyncio
    async def test_mutate_without_leaf_raises(self, db, sealed):
        row, _ = sealed
        row.state = "settled"
        with pytest.raises(UnsealedMutationError):
            await db.flush()

    @pytest.mark.asyncio
    async def test_mutate_with_leaf_succeeds(self, db, sealed):
        row, writer = sealed
        row.state = "settled"
        await writer.append(row, event_type="SETTLED", actor=ACTOR,
                            payload={"amount_minor": 0})
        await db.flush()
        assert row.state == "settled"

    @pytest.mark.asyncio
    async def test_delete_without_leaf_raises(self, db, sealed):
        row, _ = sealed
        await db.delete(row)
        with pytest.raises(UnsealedMutationError):
            await db.flush()

    @pytest.mark.asyncio
    async def test_delete_with_leaf_succeeds(self, db, sealed):
        row, writer = sealed
        await writer.append(row, event_type="DELETED", actor=ACTOR,
                            payload={})
        await db.delete(row)
        await db.flush()

    @pytest.mark.asyncio
    async def test_bulk_update_raises(self, db, sealed):
        with pytest.raises(UnsealedMutationError):
            await db.execute(update(SealDummy).where(SealDummy.id == "D1")
                             .values(state="x"))

    @pytest.mark.asyncio
    async def test_bulk_delete_raises(self, db, sealed):
        with pytest.raises(UnsealedMutationError):
            await db.execute(delete(SealDummy).where(SealDummy.id == "D1"))

    @pytest.mark.asyncio
    async def test_guard_off_permits_bare_write(self, db, sealed,
                                                monkeypatch):
        row, _ = sealed
        monkeypatch.setenv("HARMOS_SEAL_GUARD", "off")
        row.state = "settled"
        await db.flush()
        assert row.state == "settled"

    @pytest.mark.asyncio
    async def test_guard_is_what_blocks(self, db, sealed, monkeypatch):
        """The meta-test: with the guard off the same mutation passes,
        so a silently no-op guard turns this red."""
        row, _ = sealed
        row.state = "settled"
        with pytest.raises(UnsealedMutationError):
            await db.flush()
        monkeypatch.setenv("HARMOS_SEAL_GUARD", "off")
        await db.flush()


# ══════════════════════════════════════════════════════════════════════════
class TestWriter:
    @pytest.mark.asyncio
    async def test_first_leaf_is_genesis(self, db, sealed):
        row, _ = sealed
        ev = (await db.execute(select(SealEventModel))).scalars().first()
        assert ev.event_sequence == 0
        assert ev.prev_leaf_hash == GENESIS_PREV

    @pytest.mark.asyncio
    async def test_second_leaf_links_to_first(self, db, sealed):
        row, writer = sealed
        first = (await db.execute(select(SealEventModel))).scalars().first()
        second = await writer.append(row, event_type="AGAIN", actor=ACTOR,
                                     payload={})
        assert second.event_sequence == 1
        assert second.prev_leaf_hash == first.leaf_hash

    @pytest.mark.asyncio
    async def test_stream_head_advances(self, db, sealed):
        row, writer = sealed
        await writer.append(row, event_type="AGAIN", actor=ACTOR, payload={})
        stream = (await db.execute(select(SealStreamModel))).scalars().first()
        assert stream.chain_length == 2

    @pytest.mark.asyncio
    async def test_signature_present(self, db, sealed):
        ev = (await db.execute(select(SealEventModel))).scalars().first()
        assert len(ev.signature_hex) > 4000

    @pytest.mark.asyncio
    async def test_unknown_causal_ref_refused(self, db, sealed):
        row, writer = sealed
        with pytest.raises(Exception, match="unknown"):
            await writer.append(row, event_type="X", actor=ACTOR, payload={},
                                causal_refs=[CausalRef("NOPE", 0, "b" * 128)])

    @pytest.mark.asyncio
    async def test_causal_ref_leaf_mismatch_refused(self, db, sealed):
        row, writer = sealed
        ev = (await db.execute(select(SealEventModel))).scalars().first()
        with pytest.raises(Exception, match="mismatch"):
            await writer.append(
                row, event_type="X", actor=ACTOR, payload={},
                causal_refs=[CausalRef(ev.stream_id, 0, "b" * 128)])

    @pytest.mark.asyncio
    async def test_valid_causal_ref_accepted(self, db, sealed):
        row, writer = sealed
        ev = (await db.execute(select(SealEventModel))).scalars().first()
        out = await writer.append(
            row, event_type="X", actor=ACTOR, payload={},
            causal_refs=[CausalRef(ev.stream_id, 0, ev.leaf_hash)])
        assert out.event_sequence == 1

    @pytest.mark.asyncio
    async def test_missing_signer_refuses(self, db, sealed, monkeypatch):
        row, writer = sealed
        monkeypatch.delenv(ChainWriter.SIGNER_SEED_ENV)
        with pytest.raises(SignerUnavailableError):
            await writer.append(row, event_type="X", actor=ACTOR, payload={})


# ══════════════════════════════════════════════════════════════════════════
class TestVerifier:
    @pytest.mark.asyncio
    async def test_clean_chain_verifies(self, db, sealed):
        row, _ = sealed
        res = await SealVerifier(db).verify_stream(
            "custody", "seal_dummy", "D1", live_entity=row)
        assert res.status == VERIFIED and res.events_checked == 1, res.reason

    @pytest.mark.asyncio
    async def test_tampered_leaf_detected(self, db, sealed):
        row, _ = sealed
        ev = (await db.execute(select(SealEventModel))).scalars().first()
        ev.leaf_hash = "c" * 128
        await db.flush()
        res = await SealVerifier(db).verify_stream("custody", "seal_dummy", "D1")
        assert res.status == TAMPERED

    @pytest.mark.asyncio
    async def test_live_divergence_detected(self, db, sealed, monkeypatch):
        row, _ = sealed
        monkeypatch.setenv("HARMOS_SEAL_GUARD", "off")
        row.amount_minor = 999
        await db.flush()
        res = await SealVerifier(db).verify_stream(
            "custody", "seal_dummy", "D1", live_entity=row)
        assert res.status == TAMPERED, res.reason
        assert "diverges" in res.reason

    @pytest.mark.asyncio
    async def test_no_stream_without_cutover_is_legacy(self, db):
        res = await SealVerifier(db).verify_stream("custody", "seal_dummy", "NOPE")
        assert res.status == LEGACY_UNSEALED

    @pytest.mark.asyncio
    async def test_no_stream_after_cutover_is_tampered(self, db):
        db.add(PlaneCutoverModel(plane="custody", cutover_at=utc_now(),
                                 sealed_enabled=True))
        await db.flush()
        res = await SealVerifier(db).verify_stream("custody", "seal_dummy", "NOPE")
        assert res.status == TAMPERED


# ── the WHERE-less exemption, pinned so it cannot drift silently ──────────
@pytest.mark.asyncio
async def test_where_less_delete_is_exempt(db, sealed):
    """A bare wipe is a teardown pattern; it is allowed and leaves streams."""
    row, _writer = sealed
    await db.commit()
    await db.execute(delete(SealDummy))
    await db.commit()
    assert row.id == "D1"


@pytest.mark.asyncio
async def test_scoped_bulk_delete_is_refused(db, sealed):
    row, _writer = sealed
    await db.commit()
    with pytest.raises(UnsealedMutationError):
        await db.execute(delete(SealDummy).where(SealDummy.id == "D1"))
