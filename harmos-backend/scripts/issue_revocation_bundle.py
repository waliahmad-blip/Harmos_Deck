# -*- coding: utf-8 -*-
"""Issue a signed revocation bundle — the G3 operator tool.

Signs one RevocationList per required plane with the Genesis root key
(HARMOS_PQC_PRIVATE_KEY, the same sovereign identity genesis.py uses) and
writes the bundle JSON plus a ready-to-export env snippet.

Usage (secrets sourced first):
    set -a && . ~/.config/harmos/pqc.env && set +a
    .venv/bin/python scripts/issue_revocation_bundle.py \
        --out ~/.config/harmos/revocation_bundle.json \
        --days 30 --sequence 1

Re-issuance after a compromise:
    --revoke <5184-hex public key> --reason "compromised YYYY-MM-DD"
    --sequence N+1   (must strictly exceed the previous bundle's sequence)

Supersede safety: when --previous points at the prior bundle, every new
list is checked against it (monotonic sequence, one-way revocation) BEFORE
anything is written. A bundle that would silently un-revoke a key is
refused here, at issuance, not discovered at startup.

Evidence honesty: an empty bundle is a real signed statement — "as of
issued_at, no key on these planes is revoked" — not a stub. It expires;
re-issue before expiry or the gateway refuses to start / verify.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.revocation import RevocationEntry, RevocationList
from harmos.lib.revocation_store import (
    REQUIRED_PLANES,
    REVOCATION_GENESIS_ENV,
    REVOCATION_PATH_ENV,
    load_bundle_file,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, help="bundle output path")
    parser.add_argument("--days", type=int, default=30,
                        help="list lifetime in days (max 90)")
    parser.add_argument("--sequence", type=int, required=True,
                        help="bundle sequence; must exceed the previous bundle's")
    parser.add_argument("--previous", default="",
                        help="prior bundle path for supersede checks")
    parser.add_argument("--revoke", action="append", default=[],
                        help="public key hex to revoke (repeatable)")
    parser.add_argument("--reason", default="operator revocation",
                        help="reason recorded for --revoke entries")
    parser.add_argument("--reinstated", action="append", default=[],
                        help="public key hex to explicitly reinstate (repeatable)")
    args = parser.parse_args()

    if args.days < 1 or args.days > 90:
        print("REFUSED: --days must be 1..90", file=sys.stderr)
        return 1
    if args.revoke and args.reinstated:
        print("REFUSED: --revoke and --reinstated are mutually exclusive per issuance",
              file=sys.stderr)
        return 1

    try:
        genesis = PQCSigner()  # HARMOS_PQC_PRIVATE_KEY, no default
    except Exception as exc:
        print(f"REFUSED: genesis key unavailable: {type(exc).__name__}: {exc}",
              file=sys.stderr)
        return 1

    key_class = declared_key_class()
    now = int(time.time())
    expires = now + args.days * 24 * 3600

    previous_lists: dict[str, RevocationList] = {}
    if args.previous:
        import json as _json
        _prev_doc = _json.loads(Path(args.previous).read_text(encoding="utf-8"))
        _prev_planes = frozenset(_prev_doc.get("planes", {}).keys())
        previous_lists = load_bundle_file(
            args.previous, genesis_public_key_hex=genesis.public_key_hex,
            required_planes=_prev_planes)

    entries: list[RevocationEntry] = []
    for pk in args.revoke:
        entries.append(RevocationEntry(public_key_hex=pk.strip().lower(),
                                       revoked_at=now, reason=args.reason))
    for pk in args.reinstated:
        entries.append(RevocationEntry(public_key_hex=pk.strip().lower(),
                                       revoked_at=now, reason=args.reason,
                                       reinstated=True))
    # Carry forward every prior revocation the operator did not reinstate.
    reinstated_keys = {e.public_key_hex for e in entries if e.reinstated}
    explicit_keys = {e.public_key_hex for e in entries}
    for prior in previous_lists.values():
        for old in prior.entries:
            if old.reinstated or old.public_key_hex in explicit_keys:
                continue
            if old.public_key_hex in reinstated_keys:
                continue
            entries.append(old)

    planes: dict[str, object] = {}
    for plane in sorted(REQUIRED_PLANES):
        lst = RevocationList.issue(
            genesis, key_class=key_class, plane=plane,
            sequence=args.sequence, issued_at=now, expires_at=expires,
            entries=entries)
        lst.assert_supersedes(previous_lists.get(plane),
                              expected_key_class=key_class, expected_plane=plane)
        planes[plane] = lst.to_dict()
        print(f"signed plane={plane} sequence={args.sequence} "
              f"entries={len(entries)} digest={lst.body_digest_hex()[:16]}...")

    out = Path(args.out).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"planes": planes}, indent=2, sort_keys=True) + "\n",
                   encoding="utf-8")
    os.chmod(out, 0o600)

    print(f"\nbundle written: {out}")
    print("add to ~/.config/harmos/pqc.env (single quotes, exact values):")
    print(f"export {REVOCATION_PATH_ENV}='{out}'")
    print(f"export {REVOCATION_GENESIS_ENV}='{genesis.public_key_hex}'")
    return 0


if __name__ == "__main__":
    sys.exit(main())
