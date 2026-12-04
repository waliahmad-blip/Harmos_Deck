#!/usr/bin/env python3
"""Scheduled RSS ingest for the oracle news plane.

A standalone process is not the gateway: it must load the revocation bundle
into the process STORE itself before any seal can resolve a signer. This
script does exactly what the gateway lifespan does, then runs
OracleNewsService.fetch_and_seal and commits.

Designed for a systemd timer (harmos-news-fetch.timer). Idempotent: the
service dedups by content_hash, so a re-run inserts nothing new.

Exit codes:
  0  success — including feed_mode="seed" (upstream failure is a graceful
     fallback by doctrine, not an error)
  1  configuration error (missing/invalid environment)
  2  seal or runtime failure
"""
from __future__ import annotations

import asyncio
import os
import pathlib
import sys
import traceback

BACKEND = pathlib.Path(__file__).resolve().parents[1]
for _p in (str(BACKEND), str(BACKEND / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

REQUIRED_ENV = (
    "DATABASE_URL",
    "HARMOS_REVOCATION_LIST_PATH",
    "HARMOS_REVOCATION_GENESIS_PUBKEY",
)
GENESIS_HEX_LEN = 5184


def require_env() -> dict[str, str]:
    """Collect and validate the required environment. Exit 1 on any gap."""
    values: dict[str, str] = {}
    missing = []
    for key in REQUIRED_ENV:
        v = os.environ.get(key, "").strip()
        if not v:
            missing.append(key)
        else:
            values[key] = v
    if missing:
        raise SystemExit(
            f"configuration missing: {', '.join(missing)} — "
            "the scheduler cannot run without the gateway's environment")
    if len(values["HARMOS_REVOCATION_GENESIS_PUBKEY"]) != GENESIS_HEX_LEN:
        raise SystemExit(
            f"HARMOS_REVOCATION_GENESIS_PUBKEY must be {GENESIS_HEX_LEN} hex chars, "
            f"got {len(values['HARMOS_REVOCATION_GENESIS_PUBKEY'])}")
    if not pathlib.Path(values["HARMOS_REVOCATION_LIST_PATH"]).is_file():
        raise SystemExit(
            f"revocation bundle not found: {values['HARMOS_REVOCATION_LIST_PATH']}")
    return values


def install_revocation_store(env: dict[str, str]) -> int:
    """Load the signed bundle and install it into the process STORE."""
    from harmos.lib import revocation_store as rs

    try:
        rs.STORE.get("bazar")
        print("revocation store: already initialized")
    except Exception:
        lists = rs.load_bundle_file(
            env["HARMOS_REVOCATION_LIST_PATH"],
            genesis_public_key_hex=env["HARMOS_REVOCATION_GENESIS_PUBKEY"],
        )
        rs.STORE.install(
            lists,
            genesis_public_key_hex=env["HARMOS_REVOCATION_GENESIS_PUBKEY"],
            bundle_path=env["HARMOS_REVOCATION_LIST_PATH"],
        )
        rs.STORE.get("bazar")
        print(f"revocation store: installed ({len(lists)} planes)")
    return len(lists) if lists else 0


async def fetch_and_commit() -> dict:
    """Run one fetch_and_seal cycle and commit. Returns a summary dict."""
    from harmos.database import AsyncSessionLocal
    from harmos.services.oracle_news_service import OracleNewsService
    from sqlalchemy import text

    session = AsyncSessionLocal()
    try:
        result = await OracleNewsService().fetch_and_seal(session)
        await session.commit()

        summary = {
            "feed_mode": result.get("feed_mode"),
            "reason": result.get("reason"),
            "fetched": len(result.get("items") or []),
        }
        for label, sql in (
            ("items_total", "SELECT count(*) FROM oracle_news_items"),
            ("items_live", "SELECT count(*) FROM oracle_news_items WHERE feed_mode='live'"),
            ("seal_events", "SELECT count(*) FROM seal_events WHERE plane='oracle'"),
        ):
            try:
                summary[label] = (await session.execute(text(sql))).scalar()
            except Exception as exc:
                summary[label] = f"error: {exc}"
        return summary
    finally:
        try:
            await session.close()
        except Exception:
            pass


def main() -> int:
    try:
        env = require_env()
    except SystemExit as exc:
        print(f"CONFIG ERROR: {exc}", file=sys.stderr)
        return 1

    try:
        install_revocation_store(env)
        summary = asyncio.run(fetch_and_commit())
    except Exception as exc:
        print(f"RUN FAILURE: {type(exc).__name__}: {exc}", file=sys.stderr)
        traceback.print_exc()
        return 2

    print("news fetch summary: " + " ".join(f"{k}={v}" for k, v in summary.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
