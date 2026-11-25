# -*- coding: utf-8 -*-
"""harmos.cli.verify: exit codes are the contract.

Green is only allowed on a stream that recomputes. An empty run is not a
pass, and an unconfirmed live database is a refusal. Each test drives the
real CLI over a real SQLite file through its real entry point.
"""
from __future__ import annotations

import asyncio
import json
import secrets

import pytest
import pytest_asyncio
from sqlalchemy import String, Integer, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Mapped, mapped_column

from harmos.cli.verify import EXIT_OK, EXIT_RED, EXIT_REFUSED, EXIT_VACUOUS, main
from harmos.config import settings
from harmos.database import Base
import harmos.models  # noqa: F401
from harmos.lib.bazar_event_seal import (
    BAZAR_EVENT_ALGORITHM, BAZAR_EVENT_DIGEST, BAZAR_EVENT_VERSION, sign_delegation,
)
from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.revocation import RevocationList
from harmos.lib.revocation_store import STORE
from harmos.lib.seal import ActorContext, SealedEntityMixin, SealWriter
from harmos.models.bazar import BazarSignerModel, utc_now
from harmos.services.bazar_deals import ChainWriter

REALM = "rlm_cli_test"
ACTOR = ActorContext("system", "svc_cli", "b" * 128)


class CliDummy(Base, SealedEntityMixin):
    __tablename__ = "cli_dummy"
    __seal_plane__ = "custody"
    __seal_object_type__ = "cli_dummy"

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


@pytest.fixture()
def db_path(tmp_path_factory):
    path = tmp_path_factory.mktemp("cli") / "cli.db"
    eng = create_async_engine(f"sqlite+aiosqlite:///{path}")

    async def _create():
        async with eng.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(_create())
    asyncio.run(eng.dispose())
    return path


@pytest.fixture()
def signer_env(monkeypatch):
    seed = secrets.token_hex(32)
    signer = PQCSigner(seed)
    genesis = PQCSigner(secrets.token_hex(32))
    monkeypatch.setenv(ChainWriter.SIGNER_SEED_ENV, seed)
    now = utc_now()
    key_class = declared_key_class()
    lst = RevocationList.issue(
        genesis, key_class=key_class, plane="bazar", sequence=1,
        issued_at=int(now), expires_at=int(now) + 3600, entries=[])
    STORE.reset_for_tests()
    STORE.install({"bazar": lst}, genesis_public_key_hex=genesis.public_key_hex)
    yield signer, genesis, key_class, now
    STORE.reset_for_tests()


@pytest_asyncio.fixture()
async def sealed(db_path, signer_env):
    signer, genesis, key_class, now = signer_env
    eng = create_async_engine(f"sqlite+aiosqlite:///{db_path}")
    maker = async_sessionmaker(eng, class_=AsyncSession, expire_on_commit=False)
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
    async with maker() as session:
        session.add(BazarSignerModel(
            key_id=signer.fingerprint, public_key_hex=signer.public_key_hex,
            key_class=key_class, realm_scope="*", sequence=1,
            valid_from=str(now - 60), valid_until=str(now + 3600),
            delegation_body_json=json.dumps(signed.body, sort_keys=True),
            delegation_signature_hex=signed.signature_hex, status="ACTIVE"))
        await session.flush()
        dummy = CliDummy(id="CDU-1", amount_minor=500)
        session.add(dummy)
        await session.flush()
        await SealWriter(session).append(
            dummy, event_type="CLI_DUMMY_HELD", actor=ACTOR,
            payload={"state": "held", "amount_minor": 500})
        await session.flush()
        await session.commit()
    await eng.dispose()
    return db_path


def _run(capsys, *argv):
    code = main(list(argv))
    return code, capsys.readouterr()


def test_green_on_sealed_dump(sealed, capsys):
    code, out = _run(capsys, "--all", "--db", str(sealed))
    assert code == EXIT_OK, out.err
    assert "1 verified" in out.out


def test_json_shape(sealed, capsys):
    code, out = _run(capsys, "--all", "--db", str(sealed), "--json")
    assert code == EXIT_OK
    payload = json.loads(out.out)
    assert payload["summary"]["total"] == 1
    assert payload["streams"][0]["status"] == "VERIFIED"
    assert payload["streams"][0]["live_row"] is True


def test_out_of_band_tamper_is_red(sealed, capsys):
    async def _tamper():
        eng = create_async_engine(f"sqlite+aiosqlite:///{sealed}")
        async with eng.begin() as conn:
            await conn.execute(text(
                "UPDATE cli_dummy SET state='forged' WHERE id='CDU-1'"))
        await eng.dispose()

    asyncio.run(_tamper())
    code, out = _run(capsys, "--all", "--db", str(sealed))
    assert code == EXIT_RED, out.err
    assert "TAMPERED" in out.out


def test_empty_dump_is_vacuous(db_path, capsys):
    code, out = _run(capsys, "--all", "--db", str(db_path))
    assert code == EXIT_VACUOUS
    assert "VACUOUS" in out.err


def test_unknown_plane_is_vacuous(sealed, capsys):
    code, _ = _run(capsys, "--plane", "herald", "--db", str(sealed))
    assert code == EXIT_VACUOUS


def test_plane_filter_hits(sealed, capsys):
    code, out = _run(capsys, "--plane", "custody", "--db", str(sealed))
    assert code == EXIT_OK, out.err


def test_live_database_is_refused_unconfirmed(sealed, capsys, monkeypatch):
    monkeypatch.delenv("HARMOS_ALLOW_LIVE_DB", raising=False)
    monkeypatch.delenv("HARMOS_LIVE_DB_CONFIRM", raising=False)
    code, out = _run(capsys, "--all", "--db", str(settings.SQLITE_PATH))
    assert code == EXIT_REFUSED, out.err


def test_no_scope_is_usage_error(capsys):
    code, out = _run(capsys, "--db", "x.db")
    assert code == 4
    assert "usage" in out.err
