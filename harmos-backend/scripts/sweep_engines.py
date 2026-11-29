#!/usr/bin/env python3
"""Run engine sweeps: auto-complete delivered deals."""
import asyncio, os, sys
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from harmos.services.bazar_deals import deal_service


async def main() -> int:
    url = os.environ.get("HARMOS_DB_URL")
    if not url:
        # Load from pqc.env
        from pathlib import Path
        env_path = Path.home() / ".config/harmos/pqc.env"
        if env_path.exists():
            for line in env_path.read_text().splitlines():
                if line.startswith("DATABASE_URL="):
                    url = line.split("=", 1)[1].strip().strip("'\"")
                    break
    if not url:
        print("FATAL: HARMOS_DB_URL not set")
        return 1
    engine = create_async_engine(url)
    maker = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with maker() as db:
            result = await deal_service.sweep_auto_complete(db=db)
            print(f"auto_complete: {result}")
    finally:
        await engine.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
