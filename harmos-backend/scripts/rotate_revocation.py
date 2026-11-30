#!/usr/bin/env python3
"""Rotate revocation bundles before expiry.

The bundle is {"planes": {plane: wire}}. Iterating the top-level document
instead of its "planes" mapping treats the whole wire dict as one plane named
"planes" and writes {"planes": <one wire>} — a bundle no loader accepts, and
the gateway refuses to start. This script unwraps, iterates plane→wire, and
re-wraps on write.
"""
import json, os, sys, time
from pathlib import Path
from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.revocation import RevocationList
from harmos.lib.revocation_store import REQUIRED_PLANES

BUNDLE_PATH = Path.home() / ".config/harmos/revocation_bundle.json"
ROTATE_BEFORE_SECONDS = 7 * 24 * 3600
NEW_TTL_SECONDS = 30 * 24 * 3600


def main() -> int:
    if not BUNDLE_PATH.exists():
        print(f"FATAL: {BUNDLE_PATH} missing")
        return 1

    doc = json.loads(BUNDLE_PATH.read_text())
    if not isinstance(doc, dict) or set(doc) != {"planes"}:
        print("FATAL: bundle must be an object holding exactly 'planes'")
        return 1
    planes = doc["planes"]
    if not isinstance(planes, dict) or not planes:
        print("FATAL: bundle 'planes' must be a non-empty object")
        return 1

    seed = os.environ.get("HARMOS_GENESIS_SEED")
    if not seed:
        env_path = Path.home() / ".config/harmos/pqc.env"
        if env_path.exists():
            for line in env_path.read_text().splitlines():
                if line.startswith("HARMOS_PQC_PRIVATE_KEY="):
                    seed = line.split("=", 1)[1].strip().strip("'\"")
                    break
    if not seed:
        print("FATAL: HARMOS_GENESIS_SEED not set")
        return 1

    genesis = PQCSigner(seed)
    kc = declared_key_class()
    now = int(time.time())
    rotated = 0

    for plane, wire in planes.items():
        exp = int(wire.get("expires_at", 0))
        if exp - now > ROTATE_BEFORE_SECONDS:
            print(f"  {plane}: {exp - now}s remaining, skip")
            continue
        new_seq = int(wire.get("sequence", 1)) + 1
        new_lst = RevocationList.issue(
            genesis, key_class=kc, plane=plane, sequence=new_seq,
            issued_at=now, expires_at=now + NEW_TTL_SECONDS,
            entries=wire.get("entries", []))
        planes[plane] = new_lst.to_dict()
        rotated += 1
        print(f"  {plane}: rotated to seq {new_seq}")

    # A rotation must never drop a required plane. If the bundle was already
    # missing one, rotating it would preserve the defect silently.
    missing = REQUIRED_PLANES - set(planes)
    if missing:
        print(f"FATAL: bundle is missing required plane(s): {sorted(missing)}")
        return 1

    if rotated:
        tmp = BUNDLE_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps({"planes": planes}, indent=2, sort_keys=True))
        tmp.replace(BUNDLE_PATH)
        print(f"rotated {rotated} bundles")
    else:
        print("no rotation needed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
