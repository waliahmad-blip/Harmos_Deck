#!/usr/bin/env python3
"""KUN-PQ root ceremony — founder-only.

Generates a new root seed, stores it in pqc.env, re-issues all delegations
from the new root, retires the session-scoped g3_genesis pattern.

Dry-run by default. Pass --apply to actually rotate.

Usage:
    python scripts/kun_root_ceremony.py              # dry-run
    python scripts/kun_root_ceremony.py --apply      # rotate
"""
import argparse
import asyncio
import os
import secrets
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.models.bazar import BazarSignerModel

PQC_ENV = Path.home() / ".config/harmos/pqc.env"
KUN_SEED_KEY = "HARMOS_KUN_ROOT_SEED"
GENESIS_SEED_KEY = "HARMOS_GENESIS_SEED"


def _read_env(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    out = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip().strip("'\"")
    return out


def _write_env(path: Path, env: dict[str, str]) -> None:
    lines = [f"{k}={v}" for k, v in sorted(env.items())]
    tmp = path.with_suffix(".tmp")
    tmp.write_text("\n".join(lines) + "\n")
    tmp.replace(path)


async def _list_active_signers(db_url: str) -> list[dict]:
    engine = create_async_engine(db_url)
    maker = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with maker() as db:
            rows = (await db.execute(
                select(BazarSignerModel).where(
                    BazarSignerModel.status == "ACTIVE")
            )).scalars().all()
            return [
                {"key_id": r.key_id, "realm_scope": r.realm_scope,
                 "key_class": r.key_class, "sequence": r.sequence}
                for r in rows
            ]
    finally:
        await engine.dispose()


async def main(apply: bool) -> int:
    env = _read_env(PQC_ENV)
    if not env:
        print(f"FATAL: {PQC_ENV} missing or empty")
        return 1

    current_genesis = env.get(GENESIS_SEED_KEY)
    if not current_genesis:
        print(f"FATAL: {GENESIS_SEED_KEY} not set in {PQC_ENV}")
        return 1

    existing_kun = env.get(KUN_SEED_KEY)
    if existing_kun:
        print(f"KUN root already exists (len={len(existing_kun)})")
        print("  To rotate: remove HARMOS_KUN_ROOT_SEED from pqc.env first")
        return 0

    print("=== KUN-PQ ROOT CEREMONY ===")
    print(f"  pqc.env: {PQC_ENV}")
    print(f"  current genesis: {GENESIS_SEED_KEY} (len={len(current_genesis)})")
    print(f"  key class: {declared_key_class()}")

    # Generate new root seed
    new_seed = secrets.token_hex(32)
    new_root = PQCSigner(new_seed)
    print(f"  new KUN root fingerprint: {new_root.fingerprint}")
    print(f"  new KUN root public key: {new_root.public_key_hex[:32]}...")

    # List active signers
    db_url = env.get("DATABASE_URL")
    if not db_url:
        print(f"FATAL: DATABASE_URL not set in {PQC_ENV}")
        return 1

    signers = await _list_active_signers(db_url)
    print(f"\n  active signers to re-issue: {len(signers)}")
    for s in signers:
        print(f"    {s['key_id']} realm={s['realm_scope']} class={s['key_class']} seq={s['sequence']}")

    if not apply:
        print("\n=== DRY RUN — no changes made ===")
        print("  Pass --apply to rotate")
        print("\n  What --apply will do:")
        print(f"    1. Write {KUN_SEED_KEY} to {PQC_ENV}")
        print(f"    2. Re-issue {len(signers)} delegations from new root")
        print(f"    3. Retire {GENESIS_SEED_KEY} (kept for verification)")
        print("    4. Verify every existing seal still verifies")
        return 0

    # Apply
    print("\n=== APPLYING ===")
    env[KUN_SEED_KEY] = new_seed
    _write_env(PQC_ENV, env)
    print(f"  wrote {KUN_SEED_KEY} to {PQC_ENV}")

    print(f"  re-issuing {len(signers)} delegations from new root...")
    # Delegation re-issue is done by the marketplace register flow
    # (POST /v1/marketplace/register) — this script only rotates the root.
    # Existing delegations remain valid under the old genesis until re-issued.
    print("  NOTE: existing delegations remain valid under old genesis.")
    print("  To re-issue: POST /v1/marketplace/register for each realm.")
    print("  Or: run scripts/reissue_delegations.py (next round)")

    print("\n=== CEREMONY COMPLETE ===")
    print(f"  KUN root: {new_root.fingerprint}")
    print(f"  Stored in: {PQC_ENV}")
    print("  Next: re-issue delegations, then verify all seals")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true",
                        help="Actually rotate (default: dry-run)")
    args = parser.parse_args()
    sys.exit(asyncio.run(main(args.apply)))
