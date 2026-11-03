"""Fetch KZG parameters, wait for the file, then record its hash."""
import asyncio
import hashlib
import time
from pathlib import Path

import ezkl

SETTINGS = "circuits/settings.json"
SRS = Path("circuits/kzg.srs")


async def main() -> None:
    ezkl.get_srs(SETTINGS, srs_path=str(SRS))
    deadline = time.time() + 180
    while time.time() < deadline:
        if SRS.exists() and SRS.stat().st_size > 0:
            break
        await asyncio.sleep(1)
    if not SRS.exists():
        print("srs NOT written within 180s")
        return
    print("size:", SRS.stat().st_size)
    print("sha256:", hashlib.sha256(SRS.read_bytes()).hexdigest())


asyncio.run(main())
