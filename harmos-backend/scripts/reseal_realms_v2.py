#!/usr/bin/env python3
"""Re-seal every realm under the current state schema version.

WHY THIS EXISTS
    seal_state_snapshot() is generated from the mapper, so adding a column
    changes the sealed shape of every row of that model. The verifier compares
    the live row's digest to the stream head's new_state_hash; when the shape
    changed, that comparison fails and the realm reads TAMPERED — correctly,
    because the bytes that were signed are no longer the bytes the row produces.

    The row did not change. The encoding did. This script records that fact as a
    sealed event, which moves the head to the new digest without pretending the
    old one was wrong.

WHAT IT DOES NOT DO
    It does not touch any column. It does not re-sign history. It appends one
    event per realm whose head no longer matches its live row, and nothing to a
    realm that already matches.

USAGE
    python scripts/reseal_realms_v2.py            # dry-run, reports only
    python scripts/reseal_realms_v2.py --apply    # writes the events

    HARMOS_DB_URL selects the database. Unset means the application's own.
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys

from sqlalchemy import select

from harmos.lib.seal.canonical import state_digest
from harmos.lib.seal.models import SealEventModel, SealStreamModel
from harmos.models.bazar import BazarRealmModel

EVENT_TYPE = "BAZAR_REALM_SCHEMA_RESEALED"
PLANE = "bazar"
OBJECT_TYPE = "BAZAR_REALM"


async def _session():
    """A session on HARMOS_DB_URL when set, else the application's own."""
    url = os.environ.get("HARMOS_DB_URL")
    if not url:
        from harmos.database import AsyncSessionLocal
        return AsyncSessionLocal(), None

    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    # A bare sqlite:// URL names the sync pysqlite driver, which the asyncio
    # extension refuses. The async spelling is sqlite+aiosqlite://. Normalizing
    # here rather than asking the caller to remember keeps one URL working for
    # both alembic (sync) and this script (async).
    if url.startswith("sqlite://") and not url.startswith("sqlite+aiosqlite://"):
        url = "sqlite+aiosqlite://" + url[len("sqlite://"):]

    engine = create_async_engine(url)
    maker = async_sessionmaker(bind=engine, expire_on_commit=False)
    return maker(), engine


async def _head_hash(session, realm_id: str):
    """The stream head's new_state_hash, or None when there is no stream."""
    stream = (await session.execute(
        select(SealStreamModel).where(
            SealStreamModel.plane == PLANE,
            SealStreamModel.object_type == OBJECT_TYPE,
            SealStreamModel.object_id == realm_id,
        )
    )).scalars().first()
    if stream is None:
        return None, None

    last = (await session.execute(
        select(SealEventModel)
        .where(SealEventModel.stream_id == stream.stream_id)
        .order_by(SealEventModel.event_sequence.desc())
        .limit(1)
    )).scalars().first()
    if last is None:
        return stream.stream_id, None
    return stream.stream_id, last.new_state_hash


async def main(apply: bool) -> int:
    from harmos.services.bazar_realm import _SEAL_ACTOR
    from harmos.lib.seal.writer import SealWriter

    session, engine = await _session()
    try:
        realms = (await session.execute(
            select(BazarRealmModel).order_by(BazarRealmModel.realm_id)
        )).scalars().all()

        print(f"realms: {len(realms)}")
        print(f"mode:   {'APPLY' if apply else 'DRY-RUN'}")
        print()

        need: list[tuple[str, str, str]] = []
        for realm in realms:
            live = state_digest(realm.seal_state_snapshot())
            stream_id, head = await _head_hash(session, realm.realm_id)

            if stream_id is None:
                print(f"  {realm.realm_id}: no stream (never sealed) — skip")
                continue
            if head is None:
                print(f"  {realm.realm_id}: stream with no leaves — skip")
                continue
            if live == head:
                print(f"  {realm.realm_id}: head matches live row — ok")
                continue

            print(f"  {realm.realm_id}: head {head[:16]}… != live {live[:16]}… — RE-SEAL")
            need.append((realm.realm_id, stream_id, head))

        print()
        print(f"needing re-seal: {len(need)}")

        if not apply:
            print()
            print("dry-run: nothing written. Pass --apply to write.")
            return 0

        if not need:
            print("nothing to do.")
            return 0

        print()
        for realm_id, _stream_id, _head in need:
            realm = (await session.execute(
                select(BazarRealmModel).where(BazarRealmModel.realm_id == realm_id)
            )).scalars().first()
            if realm is None:
                print(f"  {realm_id}: vanished mid-run — skip")
                continue

            snapshot = realm.seal_state_snapshot()
            await SealWriter(session).append(
                realm,
                event_type=EVENT_TYPE,
                actor=_SEAL_ACTOR,
                payload={
                    "reason": "state_schema_version 1 -> 2",
                    "from_version": "1",
                    "to_version": "2",
                    "realm_id": realm_id,
                },
                old_state=snapshot,
            )
            await session.commit()
            print(f"  {realm_id}: re-sealed")

        print()
        print(f"re-sealed: {len(need)}")
        return 0
    finally:
        await session.close()
        if engine is not None:
            await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true",
                        help="write the re-seal events (default: dry-run)")
    args = parser.parse_args()
    sys.exit(asyncio.run(main(args.apply)))
