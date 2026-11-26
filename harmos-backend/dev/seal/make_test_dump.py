#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Build a small SEALED SQLite dump for exercising the L2 gate.

One real identity tenant, sealed through the real writer with a real
delegation, so live-row resolution works in verify_full_dump.py. Not a mock.

    .venv/bin/python dev/seal/make_test_dump.py /tmp/l2-synth.db
"""
from __future__ import annotations

import asyncio
import json
import os
import secrets
import sys
from pathlib import Path

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import harmos.models  # noqa: F401
from harmos.database import Base
from harmos.lib.bazar_event_seal import (
    BAZAR_EVENT_ALGORITHM, BAZAR_EVENT_DIGEST, BAZAR_EVENT_VERSION, sign_delegation,
)
from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.revocation import RevocationList
from harmos.lib.revocation_store import STORE
from harmos.lib.seal import ActorContext, SealWriter
from harmos.models.bazar import BazarSignerModel, utc_now
from harmos.models.identity import IdentityUserModel
from harmos.services import custodian_service
from harmos.services.bazar_deals import ChainWriter

TENANT = "tnt_l2_synth"
ACTOR = ActorContext("system", "svc_l2_dump", "c" * 128)


async def build(target: Path) -> int:
    target.unlink(missing_ok=True)
    seed = secrets.token_hex(32)
    signer = PQCSigner(seed)
    if "--genesis" in sys.argv:
        genesis = PQCSigner(sys.argv[sys.argv.index("--genesis") + 1])
    else:
        genesis = PQCSigner(secrets.token_hex(32))
    os.environ[ChainWriter.SIGNER_SEED_ENV] = seed
    Path(str(target) + ".seed").write_text(seed, encoding="utf-8")
    now = utc_now()
    key_class = declared_key_class()
    lst = RevocationList.issue(
        genesis, key_class=key_class, plane="bazar", sequence=1,
        issued_at=int(now), expires_at=int(now) + 3600, entries=[])
    STORE.reset_for_tests()
    STORE.install({"bazar": lst}, genesis_public_key_hex=genesis.public_key_hex)
    Path(str(target) + ".revocation.json").write_text(
        json.dumps({"genesis_public_key_hex": genesis.public_key_hex,
                    "list": lst.to_dict()}, sort_keys=True), encoding="utf-8")

    eng = create_async_engine(f"sqlite+aiosqlite:///{target}")
    try:
        async with eng.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        maker = async_sessionmaker(bind=eng, expire_on_commit=False)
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
            user = IdentityUserModel(
                tenant_id=TENANT, email=f"{TENANT}@example.test",
                password_hash="argon2-placeholder")
            session.add(user)
            await session.flush()
            await SealWriter(session).append(
                user, event_type="TENANT_CREATED", actor=ACTOR,
                payload={"tenant_id": TENANT, "email": user.email})
            await session.flush()
            # A custody wallet so plane cutover has a live entity to hang
            # PLANE_CUTOVER on and a real row for the live-row verifier.
            wallet = await custodian_service.create_wallet(
                session, TENANT, owner="svc_l2_dump", label="l2 treasury",
                currency="HCR")
            await custodian_service.fund_wallet(session, wallet, 100.0, "l2 seed")
            await session.flush()
            await session.commit()
    finally:
        await eng.dispose()
    print(f"built {target} ({target.stat().st_size} bytes, 1 sealed tenant, 1 sealed wallet)")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(build(Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/l2-synth.db"))))
