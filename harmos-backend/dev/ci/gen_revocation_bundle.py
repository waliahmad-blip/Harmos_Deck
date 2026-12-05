"""Generate a signed revocation bundle for CI.

The gateway refuses to start without a verified, fresh, signed bundle.
Locally the rotation timer produces one; CI has no timer, so this script
synthesizes one using the same code path as the conftest's g3_bundle
fixture. Writes to ~/.config/harmos/revocation_bundle.json and pqc.env.
"""
from __future__ import annotations
import os, pathlib, secrets, sys, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "src"))

from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.revocation import RevocationList
from harmos.lib.revocation_store import REQUIRED_PLANES


def main() -> int:
    home = pathlib.Path.home()
    cfg = home / ".config" / "harmos"
    cfg.mkdir(parents=True, exist_ok=True)

    genesis = PQCSigner(secrets.token_hex(32))
    now = int(time.time())
    key_class = declared_key_class()
    bundle = {
        plane: RevocationList.issue(
            genesis, key_class=key_class, plane=plane, sequence=1,
            issued_at=now, expires_at=now + 86400, entries=[])
        for plane in sorted(REQUIRED_PLANES)
    }

    # The store's install() serializes the bundle; write it the same way
    # the rotation timer does.
    from harmos.lib.revocation_store import STORE
    STORE.reset_for_tests()
    STORE.install(bundle, genesis_public_key_hex=genesis.public_key_hex)

    # Write the bundle file the conftest looks for
    bundle_path = cfg / "revocation_bundle.json"
    import json
    payload = {
        "genesis_public_key_hex": genesis.public_key_hex,
        "key_class": key_class,
        "planes": {p: lst.to_dict() for p, lst in bundle.items()},
    }
    bundle_path.write_text(json.dumps(payload, indent=2))
    bundle_path.chmod(0o600)

    # Write pqc.env with the genesis pubkey
    env_path = cfg / "pqc.env"
    env_path.write_text(f"HARMOS_REVOCATION_GENESIS_PUBKEY={genesis.public_key_hex}\n")
    env_path.chmod(0o600)

    print(f"wrote {bundle_path}")
    print(f"wrote {env_path}")
    print(f"genesis pubkey: {genesis.public_key_hex[:32]}...")
    return 0


if __name__ == "__main__":
    sys.exit(main())
