"""Generate a signed revocation bundle for CI — the exact wire format.

ROOT CAUSE (run 47522027671, census §3): the first landing wrote
{genesis_public_key_hex, key_class, planes} — but the store's loader
requires an object holding EXACTLY 'planes'
(RevocationStoreError: bundle must be an object holding exactly 'planes').
The genesis pubkey travels in pqc.env (HARMOS_REVOCATION_GENESIS_PUBKEY),
NOT in the bundle file. Each plane is serialized with RevocationList's
own serializer — the same code path the rotation timer uses — so the
format cannot drift from production.
"""
from __future__ import annotations

import json
import pathlib
import secrets
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "src"))

from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.revocation import RevocationList
from harmos.lib.revocation_store import REQUIRED_PLANES


def _serialize(lst: RevocationList) -> dict:
    """Use the store's own serialization; refuse to guess."""
    for name in ("to_dict", "serialize", "as_dict"):
        fn = getattr(lst, name, None)
        if callable(fn):
            out = fn()
            if isinstance(out, dict):
                return out
            if isinstance(out, str):
                return json.loads(out)
    raise RuntimeError(
        "RevocationList has no known serializer — inspect the class and "
        "extend this function; do NOT hand-roll the format")


def main() -> int:
    # Output dir parametrized. The first landing wrote straight into
    # ~/.config/harmos/ and CLOBBERED the production bundle with a
    # sequence-1 DEV list — the lifespan's supersede check then refused
    # it (1 <= 1). CI passes the target explicitly; a dev box never
    # runs this against production state.
    import os
    out_dir = pathlib.Path(
        os.environ.get("HARMOS_CI_BUNDLE_DIR", "/tmp/harmos-ci-bundle"))
    cfg = out_dir
    cfg.mkdir(parents=True, exist_ok=True)

    # Accept a fixed seed from env (the rotation timer needs the SAME
    # genesis key across runs). Fall back to random for CI.
    seed = os.environ.get("HARMOS_GENESIS_SEED", "").strip()
    if not seed:
        seed = secrets.token_hex(32)
    genesis = PQCSigner(seed)
    now = int(time.time())
    key_class = declared_key_class()
    bundle = {
        plane: RevocationList.issue(
            genesis, key_class=key_class, plane=plane, sequence=1_000_000,  # supersede anything the conftest installs
            issued_at=now,
            # TTL from env (default 30 days). The timer rotates daily;
            # a 30-day TTL gives 29 days of margin if a rotation fails.
            expires_at=now + int(os.environ.get("HARMOS_BUNDLE_TTL_DAYS", "30")) * 86400,
            entries=[])
        for plane in sorted(REQUIRED_PLANES)
    }

    # Sanity: the store must accept what we are about to write.
    from harmos.lib.revocation_store import STORE
    STORE.reset_for_tests()
    STORE.install(bundle, genesis_public_key_hex=genesis.public_key_hex)

    # EXACTLY 'planes' — nothing else at the top level.
    payload = {"planes": {p: _serialize(lst) for p, lst in bundle.items()}}
    bundle_path = cfg / "revocation_bundle.json"
    bundle_path.write_text(json.dumps(payload, indent=2))
    bundle_path.chmod(0o600)

    env_path = cfg / "pqc.env"
    env_path.write_text(
        f"HARMOS_REVOCATION_GENESIS_PUBKEY={genesis.public_key_hex}\n")
    env_path.chmod(0o600)

    print(f"wrote {bundle_path} (top-level keys: {list(payload)})")
    print(f"wrote {env_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
