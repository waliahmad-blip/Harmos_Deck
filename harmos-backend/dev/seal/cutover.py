#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Cut a plane over to sealing.

Records the current row counts as the legacy bound, appends a PLANE_CUTOVER
event to the plane's stream, then flips plane_cutovers.sealed_enabled.

    .venv/bin/python dev/seal/cutover.py identity --db /tmp/dump.db
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import harmos.models  # noqa: F401
from harmos.lib.seal import ActorContext, SealWriter
from harmos.lib.seal.envelope import PLANES
from harmos.lib.seal.models import PlaneCutoverModel, SealStreamModel
from harmos.lib.seal.mixin import sealed_classes
from harmos.lib.revocation_store import (
    REVOCATION_GENESIS_ENV,
    STORE,
    load_bundle_file,
)
from harmos.models.bazar import utc_now
from harmos.services.bazar_deals import ChainWriter

ACTOR = ActorContext("system", "svc_cutover", "d" * 128)


def _url(db: str) -> str:
    return db if "://" in db else "sqlite+aiosqlite:///" + str(Path(db).resolve())


async def run(plane: str, url: str) -> int:
    if plane not in PLANES:
        print(f"unknown plane {plane!r}", file=sys.stderr)
        return 4
    models = [m for m in sealed_classes() if m.__seal_plane__ == plane]
    if not models:
        print(f"plane {plane!r} has no sealed model", file=sys.stderr)
        return 4

    engine = create_async_engine(url)
    try:
        maker = async_sessionmaker(bind=engine, expire_on_commit=False)
        async with maker() as db:
            bounds = {}
            for model in models:
                bounds[model.__tablename__] = int((await db.execute(
                    select(func.count()).select_from(model))).scalar() or 0)
            at = utc_now()
            entity = None
            rejections: list[str] = []
            for model in sorted(models, key=lambda m: m.__tablename__):
                for cand in (await db.execute(select(model).limit(25))).scalars():
                    oid = str(cand.seal_object_id() or "")
                    rid = str(cand.seal_realm_id() or "")
                    if oid and rid:
                        entity = cand
                        break
                    rejections.append(f"{model.__tablename__}:oid={oid[:24]!r}:realm={rid[:24]!r}")
                if entity is not None:
                    break
            if entity is None:
                print(f"plane {plane!r} has no row with a usable object id and realm",
                      file=sys.stderr)
                for r in rejections[:10]:
                    print(f"  rejected {r}", file=sys.stderr)
                return 4
            event = await SealWriter(db).append(
                entity, event_type="PLANE_CUTOVER", actor=ACTOR,
                payload={"plane": plane, "cutover_at": at,
                         "legacy_max_ids_by_table": bounds})
            row = await db.get(PlaneCutoverModel, plane)
            if row is None:
                db.add(PlaneCutoverModel(plane=plane, cutover_at=str(at),
                                         legacy_bounds_json=json.dumps(bounds, sort_keys=True),
                                         sealed_enabled=True, seal_event_id=event.event_id))
            else:
                row.cutover_at = str(at)
                row.legacy_bounds_json = json.dumps(bounds, sort_keys=True)
                row.sealed_enabled = True
                row.seal_event_id = event.event_id
            await db.commit()
            streams = (await db.execute(select(SealStreamModel).where(
                SealStreamModel.plane == plane))).scalars().all()
            print(f"cut over {plane}: bounds={bounds} streams={len(streams)}")
        return 0
    finally:
        await engine.dispose()


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="cutover.py", description=__doc__)
    ap.add_argument("plane")
    ap.add_argument("--db", required=True)
    ap.add_argument("--seed", help="signer seed; defaults to the environment")
    ap.add_argument("--revocation", help="serialized revocation bundle sidecar")
    a = ap.parse_args(argv)
    if a.seed:
        os.environ[ChainWriter.SIGNER_SEED_ENV] = a.seed
    if a.revocation:
        root = os.environ[REVOCATION_GENESIS_ENV]
        lists = load_bundle_file(a.revocation, genesis_public_key_hex=root)
        STORE.reset_for_tests()
        STORE.install(lists, genesis_public_key_hex=root, bundle_path=a.revocation)
    return asyncio.run(run(a.plane, _url(a.db)))


if __name__ == "__main__":
    raise SystemExit(main())
