#!/usr/bin/env python3
"""Rotate revocation bundles before expiry."""
import json, os, sys, time
from pathlib import Path
from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.revocation import RevocationList

BUNDLE_PATH = Path.home() / ".config/harmos/revocation_bundle.json"
ROTATE_BEFORE_SECONDS = 7 * 24 * 3600
NEW_TTL_SECONDS = 30 * 24 * 3600


def main() -> int:
    if not BUNDLE_PATH.exists():
        print(f"FATAL: {BUNDLE_PATH} missing")
        return 1
    bundle = json.loads(BUNDLE_PATH.read_text())
    seed = os.environ.get("HARMOS_GENESIS_SEED")
    if not seed:
        # Load from pqc.env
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
    for plane, lst in bundle.items():
        exp = int(lst.get("expires_at", 0))
        if exp - now > ROTATE_BEFORE_SECONDS:
            print(f"  {plane}: {exp - now}s remaining, skip")
            continue
        new_seq = int(lst.get("sequence", 1)) + 1
        new_lst = RevocationList.issue(
            genesis, key_class=kc, plane=plane, sequence=new_seq,
            issued_at=now, expires_at=now + NEW_TTL_SECONDS,
            entries=lst.get("entries", []))
        bundle[plane] = new_lst.to_dict()
        rotated += 1
        print(f"  {plane}: rotated to seq {new_seq}")
    if rotated:
        tmp = BUNDLE_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(bundle, indent=2, sort_keys=True))
        tmp.replace(BUNDLE_PATH)
        print(f"rotated {rotated} bundles")
    else:
        print("no rotation needed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
