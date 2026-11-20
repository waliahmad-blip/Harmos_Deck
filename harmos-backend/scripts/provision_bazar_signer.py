# -*- coding: utf-8 -*-
"""Provision a delegated Bazar event signer — the Stage 7c operator tool.

Creates (or supersedes) one row in ``bazar_signers``: a Genesis-signed
delegation cert binding a DELEGATED ML-DSA-87 public key to a realm scope
and validity window. Until such a row exists AND ``HARMOS_BAZAR_SIGNER_SEED``
is exported, every Bazar deal mutation fails closed by design.

Two modes:

  generate-seed   Create a fresh 32-byte ML-DSA-87 seed at a 0600 path.
                  The seed is NEVER printed. Only the public key is shown.

  provision       Sign the delegation with the Genesis root key
                  (HARMOS_PQC_PRIVATE_KEY), self-verify the signature,
                  then write the registry row.

Usage (secrets sourced first):
    set -a && . ~/.config/harmos/pqc.env && set +a

    # 1. one-time: create the delegated seed
    .venv/bin/python scripts/provision_bazar_signer.py generate-seed \
        --seed-out ~/.config/harmos/bazar_signer.seed

    # 2. append to pqc.env (single-quoted, no expansion):
    #    HARMOS_BAZAR_SIGNER_SEED='<contents of the seed file>'

    # 3. dry run, then write
    .venv/bin/python scripts/provision_bazar_signer.py provision \
        --seed-file ~/.config/harmos/bazar_signer.seed \
        --realm-scope '*' --days 365 --sequence 1
    .venv/bin/python scripts/provision_bazar_signer.py provision \
        --seed-file ~/.config/harmos/bazar_signer.seed \
        --realm-scope '*' --days 365 --sequence 1 --confirm-write

Fail-closed rules enforced here, at issuance, not discovered at runtime:
  * the seed must be exactly 64 hex chars (32 bytes) — no sniffing;
  * the derived public key must be exactly 5184 hex chars;
  * the delegation body must match the schema field-for-field;
  * the signature is re-verified against the Genesis public key BEFORE write;
  * a key revoked on the bazar plane is refused;
  * an existing key_id with a DIFFERENT public key is refused outright;
  * supersede requires a strictly greater sequence and an explicit flag;
  * valid_from/valid_until are epoch-second strings (the resolver floats them).

Evidence honesty: this tool writes a delegation cert. It does NOT make the
signer trusted — the verifier must pin the Genesis root out-of-band and
re-check the delegation signature. That re-verification is follow-up work
in Stage 7c and is not claimed by this script.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import secrets
import sys
import time
from pathlib import Path
from typing import Any, Dict, NoReturn, Optional

from sqlalchemy import select

from harmos.database import AsyncSessionLocal
from harmos.lib.bazar_event_seal import (
    BAZAR_DELEGATION_CONTEXT,
    BAZAR_EVENT_ALGORITHM,
    BAZAR_EVENT_DIGEST,
    BAZAR_EVENT_VERSION,
    BazarEventSealError,
    delegation_transcript_bytes,
    sign_delegation,
)
from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.revocation import RevocationError
from harmos.lib.revocation_store import (
    STORE,
    RevocationStoreError,
    load_from_env,
)
from harmos.models.bazar import BazarSignerModel

SEED_ENV: str = "HARMOS_BAZAR_SIGNER_SEED"
SEED_HEX_LEN: int = 64
PUBLIC_KEY_HEX_LEN: int = 5184
SIGNATURE_HEX_LEN: int = 9254
MAX_VALIDITY_DAYS: int = 3650
MIN_VALIDITY_DAYS: int = 1


class ProvisionError(RuntimeError):
    """A provisioning precondition failed. Nothing was written."""


def _fail(message: str) -> NoReturn:
    raise ProvisionError(message)


def _canonical_json(payload: Dict[str, Any]) -> str:
    """Deterministic JSON for storage. Sorted keys, no whitespace drift."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _epoch_string(epoch_seconds: float) -> str:
    """Epoch seconds as a fixed 6-decimal string.

    ``_resolve_signer`` parses these columns with ``float()``, so an ISO-8601
    timestamp here would make every signer invisible at runtime. The format
    is pinned and asserted, never assumed.
    """
    text = f"{epoch_seconds:.6f}"
    try:
        float(text)
    except ValueError:
        _fail(f"internal: epoch string {text!r} is not float-parseable")
    return text


def _read_seed(seed_file: Optional[str]) -> str:
    """Load the delegated seed from a file or the environment. Never log it."""
    raw = ""
    if seed_file:
        path = Path(seed_file).expanduser()
        if not path.is_file():
            _fail(f"seed file not found: {path}")
        mode = path.stat().st_mode & 0o777
        if mode & 0o077:
            _fail(
                f"seed file {path} is mode {oct(mode)} — refuse; chmod 600 it first"
            )
        raw = path.read_text(encoding="utf-8").strip()
    else:
        raw = os.environ.get(SEED_ENV, "").strip()
        if not raw:
            _fail(f"no seed supplied: pass --seed-file or export {SEED_ENV}")
    if len(raw) != SEED_HEX_LEN:
        _fail(
            f"seed must be exactly {SEED_HEX_LEN} hex chars (32 bytes), got {len(raw)}"
        )
    try:
        bytes.fromhex(raw)
    except ValueError:
        _fail("seed is not valid hexadecimal")
    return raw


def _signer_fingerprint(signer: PQCSigner) -> str:
    """The interim key_id: PQCSigner.fingerprint.

    HARMOS-KEYID-V2 (full SHA-512(pk) 128-hex key IDs) is planned, not built.
    This tool does not invent a scheme — it uses the existing fingerprint and
    refuses if the attribute is absent rather than fabricating one.
    """
    fingerprint = getattr(signer, "fingerprint", None)
    if not isinstance(fingerprint, str) or not fingerprint:
        _fail(
            "PQCSigner exposes no fingerprint — refusing to invent a key_id "
            "(HARMOS-KEYID-V2 is unbuilt)"
        )
    if len(fingerprint) > 128:
        _fail(f"fingerprint {len(fingerprint)} chars exceeds key_id String(128)")
    return fingerprint


def _assert_public_key(signer: PQCSigner) -> str:
    public_key_hex = getattr(signer, "public_key_hex", "")
    if not isinstance(public_key_hex, str) or len(public_key_hex) != PUBLIC_KEY_HEX_LEN:
        _fail(
            f"derived public key must be {PUBLIC_KEY_HEX_LEN} hex chars, "
            f"got {len(public_key_hex) if isinstance(public_key_hex, str) else 'non-str'}"
        )
    return public_key_hex


def _ensure_store_loaded() -> None:
    """Load the signed revocation bundle into this process.

    The store is process-local: the gateway installs it during lifespan
    startup, so a standalone operator script begins with an empty store.
    Skipping the check would silently delegate a revoked key, so a missing
    or unverifiable bundle refuses the operation outright.
    """
    try:
        STORE.get("bazar")
        return
    except (RevocationStoreError, RevocationError):
        pass
    try:
        load_from_env()
    except (RevocationStoreError, RevocationError) as exc:
        _fail(
            "bazar revocation list unavailable and the bundle could not be "
            f"loaded — refusing to delegate: {exc}"
        )
    try:
        STORE.get("bazar")
    except (RevocationStoreError, RevocationError) as exc:
        _fail(f"bazar revocation list still unavailable after load: {exc}")


def _assert_not_revoked(public_key_hex: str) -> None:
    """Refuse to delegate a key already revoked on the bazar plane."""
    _ensure_store_loaded()
    try:
        revocation_list = STORE.get("bazar")
    except (RevocationStoreError, RevocationError) as exc:
        _fail(f"bazar revocation list unavailable — refusing to delegate: {exc}")
    if revocation_list.is_revoked(public_key_hex):
        _fail("delegated key is already revoked on the bazar plane")


def _build_body(
    *,
    key_id: str,
    public_key_hex: str,
    key_class: str,
    realm_scope: str,
    sequence: int,
    valid_from: str,
    valid_until: str,
) -> Dict[str, Any]:
    """The delegation body. Field set must match the schema EXACTLY."""
    body: Dict[str, Any] = {
        "envelope_version": BAZAR_EVENT_VERSION,
        "algorithm_id": BAZAR_EVENT_ALGORITHM,
        "digest_algorithm": BAZAR_EVENT_DIGEST,
        "key_class": key_class,
        "key_id": key_id,
        "public_key_hex": public_key_hex,
        "plane": "bazar",
        "realm_scope": realm_scope,
        "sequence": sequence,
        "valid_from": valid_from,
        "valid_until": valid_until,
    }
    delegation_transcript_bytes(body)
    return body


def _generate_seed(seed_out: str) -> int:
    path = Path(seed_out).expanduser()
    if path.exists():
        print(
            f"REFUSED: {path} already exists — refusing to overwrite a seed",
            file=sys.stderr,
        )
        return 1
    path.parent.mkdir(parents=True, exist_ok=True)
    seed_hex = secrets.token_hex(32)
    if len(seed_hex) != SEED_HEX_LEN:
        print("REFUSED: generated seed has the wrong length", file=sys.stderr)
        return 1
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.write(fd, (seed_hex + "\n").encode("utf-8"))
        os.fsync(fd)
    finally:
        os.close(fd)
    os.chmod(str(path), 0o600)

    signer = PQCSigner(seed_hex)
    public_key_hex = _assert_public_key(signer)
    key_id = _signer_fingerprint(signer)

    print(f"seed written:  {path}  (mode 0600, contents NOT printed)")
    print(f"key_id:        {key_id}")
    print(f"public_key:    {public_key_hex}")
    print("")
    print("Next: append this line to ~/.config/harmos/pqc.env, single-quoted:")
    print(f"  {SEED_ENV}='<contents of {path}>'")
    print("")
    print("Then run: provision --seed-file <path> ... --confirm-write")
    return 0


async def _provision(args: argparse.Namespace) -> int:
    if args.days < MIN_VALIDITY_DAYS or args.days > MAX_VALIDITY_DAYS:
        _fail(f"--days must be {MIN_VALIDITY_DAYS}..{MAX_VALIDITY_DAYS}")
    if args.sequence < 1:
        _fail("--sequence must be a positive integer")
    if not args.realm_scope:
        _fail("--realm-scope must be non-empty ('*' for all realms)")
    if len(args.realm_scope) > 64:
        _fail("--realm-scope exceeds String(64)")

    seed_hex = _read_seed(args.seed_file)
    signer = PQCSigner(seed_hex)
    public_key_hex = _assert_public_key(signer)
    key_id = _signer_fingerprint(signer)
    key_class = declared_key_class()

    if key_class not in ("PROD", "DEV"):
        _fail(f"declared key class {key_class!r} is not PROD or DEV")
    if key_class == "DEV" and args.require_prod:
        _fail("--require-prod set but the environment declares a DEV key class")

    _assert_not_revoked(public_key_hex)

    now = time.time()
    valid_from = _epoch_string(now)
    valid_until = _epoch_string(now + args.days * 86400.0)

    body = _build_body(
        key_id=key_id,
        public_key_hex=public_key_hex,
        key_class=key_class,
        realm_scope=args.realm_scope,
        sequence=args.sequence,
        valid_from=valid_from,
        valid_until=valid_until,
    )

    genesis = PQCSigner()
    genesis_public_key_hex = _assert_public_key(genesis)
    if genesis_public_key_hex == public_key_hex:
        _fail(
            "the delegated key equals the Genesis root — a delegation must "
            "name a DIFFERENT key"
        )

    signed = sign_delegation(genesis, body)
    if len(signed.signature_hex) != SIGNATURE_HEX_LEN:
        _fail(
            f"delegation signature must be {SIGNATURE_HEX_LEN} hex chars, "
            f"got {len(signed.signature_hex)}"
        )

    message = delegation_transcript_bytes(signed.body)
    if not PQCSigner.verify_message(
        message,
        signed.signature_hex,
        genesis_public_key_hex,
        context=BAZAR_DELEGATION_CONTEXT,
    ):
        _fail("delegation signature failed self-verification — refusing to write")

    tampered = bytearray(message)
    tampered[0] ^= 0x01
    if PQCSigner.verify_message(
        bytes(tampered),
        signed.signature_hex,
        genesis_public_key_hex,
        context=BAZAR_DELEGATION_CONTEXT,
    ):
        _fail("negative control failed: tampered transcript verified — aborting")

    delegation_body_json = _canonical_json(signed.body)

    print("=== delegation to write ===")
    print(f"key_id:        {key_id}")
    print(f"key_class:     {key_class}")
    print(f"realm_scope:   {args.realm_scope}")
    print(f"sequence:      {args.sequence}")
    print(f"valid_from:    {valid_from}")
    print(f"valid_until:   {valid_until}")
    print(f"public_key:    {public_key_hex}")
    print(f"genesis_root:  {genesis_public_key_hex}")
    print(f"signature:     {signed.signature_hex[:32]}... ({len(signed.signature_hex)} hex)")
    print("")

    if not args.confirm_write:
        print("DRY RUN — nothing written. Re-run with --confirm-write to persist.")
        return 0

    try:
        async with AsyncSessionLocal() as session:
            existing = (await session.execute(
                select(BazarSignerModel).where(BazarSignerModel.key_id == key_id)
            )).scalar_one_or_none()

            if existing is not None:
                if existing.public_key_hex != public_key_hex:
                    _fail(
                        f"key_id {key_id} already registered with a DIFFERENT "
                        "public key — refusing (key_id collision)"
                    )
                if not args.supersede:
                    _fail(
                        f"key_id {key_id} already registered at sequence "
                        f"{existing.sequence} — pass --supersede to replace"
                    )
                if args.sequence <= int(existing.sequence):
                    _fail(
                        f"supersede sequence {args.sequence} must strictly exceed "
                        f"existing sequence {existing.sequence}"
                    )
                existing.public_key_hex = public_key_hex
                existing.key_class = key_class
                existing.realm_scope = args.realm_scope
                existing.sequence = args.sequence
                existing.valid_from = valid_from
                existing.valid_until = valid_until
                existing.delegation_body_json = delegation_body_json
                existing.delegation_signature_hex = signed.signature_hex
                existing.status = "ACTIVE"
                existing.created_at = now
                action = "SUPERSEDED"
            else:
                session.add(
                    BazarSignerModel(
                        key_id=key_id,
                        public_key_hex=public_key_hex,
                        key_class=key_class,
                        realm_scope=args.realm_scope,
                        sequence=args.sequence,
                        valid_from=valid_from,
                        valid_until=valid_until,
                        delegation_body_json=delegation_body_json,
                        delegation_signature_hex=signed.signature_hex,
                        status="ACTIVE",
                        created_at=now,
                    )
                )
                action = "CREATED"

            await session.commit()

            written = (await session.execute(
                select(BazarSignerModel).where(BazarSignerModel.key_id == key_id)
            )).scalar_one()
            if written.public_key_hex != public_key_hex:
                _fail("read-back public key mismatch — registry write is corrupt")
            if written.delegation_signature_hex != signed.signature_hex:
                _fail("read-back signature mismatch — registry write is corrupt")
            try:
                float(written.valid_from)
                float(written.valid_until)
            except ValueError:
                _fail(
                    "read-back validity window is not float-parseable — the "
                    "resolver would never see this signer"
                )
    except ProvisionError:
        raise
    except Exception as exc:
        _fail(
            f"registry write failed: {type(exc).__name__}: {exc}\n"
            "If the table is missing, the live dev DB has not had Alembic 0023 "
            "applied. Run the guarded migration deliberately (additive)."
        )

    print(f"{action}: bazar_signers row for key_id {key_id}")
    print("")
    print("Reminder: the verifier must pin the Genesis root out-of-band and")
    print("re-check this delegation signature. That re-verification is")
    print("follow-up work in Stage 7c and is NOT claimed by this tool.")
    return 0


async def _verify(args: argparse.Namespace) -> int:
    """Re-verify stored delegation rows against the pinned Genesis root."""
    genesis = PQCSigner()
    genesis_public_key_hex = _assert_public_key(genesis)
    _ensure_store_loaded()

    async with AsyncSessionLocal() as session:
        rows = (await session.execute(
            select(BazarSignerModel).order_by(BazarSignerModel.sequence.desc())
        )).scalars().all()

    if not rows:
        print("no bazar_signers rows — deal writes are fail-closed (expected pre-launch)")
        return 0

    failures = 0
    for row in rows:
        try:
            body = json.loads(row.delegation_body_json)
            message = delegation_transcript_bytes(body)
        except (json.JSONDecodeError, BazarEventSealError) as exc:
            print(f"FAIL {row.key_id}: body unparseable ({exc})")
            failures += 1
            continue
        if body.get("public_key_hex") != row.public_key_hex:
            print(f"FAIL {row.key_id}: body public key != column public key")
            failures += 1
            continue
        if body.get("key_id") != row.key_id:
            print(f"FAIL {row.key_id}: body key_id != column key_id")
            failures += 1
            continue
        ok = PQCSigner.verify_message(
            message,
            row.delegation_signature_hex,
            genesis_public_key_hex,
            context=BAZAR_DELEGATION_CONTEXT,
        )
        if not ok:
            print(
                f"FAIL {row.key_id}: delegation signature does not verify "
                f"against the pinned Genesis root"
            )
            failures += 1
            continue
        try:
            revoked = STORE.get("bazar").is_revoked(row.public_key_hex)
        except (RevocationStoreError, RevocationError) as exc:
            print(f"FAIL {row.key_id}: revocation list unavailable ({exc})")
            failures += 1
            continue
        state = "REVOKED" if revoked else row.status
        print(
            f"OK   {row.key_id}: seq={row.sequence} class={row.key_class} "
            f"realm={row.realm_scope} status={state}"
        )

    if failures:
        print(f"\n{failures} delegation row(s) FAILED verification", file=sys.stderr)
        return 1
    print("\nall delegation rows verify against the pinned Genesis root")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    gen = sub.add_parser("generate-seed", help="create a fresh 0600 seed file")
    gen.add_argument("--seed-out", required=True, help="path for the new seed")

    prov = sub.add_parser("provision", help="sign and write the delegation row")
    prov.add_argument(
        "--seed-file", default="", help=f"delegated seed file (else ${SEED_ENV})"
    )
    prov.add_argument(
        "--realm-scope", default="*", help="realm id this signer covers, or '*' for all"
    )
    prov.add_argument(
        "--days", type=int, default=365, help="validity window in days (1..3650)"
    )
    prov.add_argument(
        "--sequence",
        type=int,
        required=True,
        help="delegation sequence; strictly increases on supersede",
    )
    prov.add_argument(
        "--supersede", action="store_true", help="replace an existing row for the same key_id"
    )
    prov.add_argument(
        "--require-prod",
        action="store_true",
        help="refuse if the environment declares a DEV key class",
    )
    prov.add_argument(
        "--confirm-write",
        action="store_true",
        help="actually write; without it this is a dry run",
    )

    ver = sub.add_parser("verify", help="re-verify stored delegation rows")
    ver.add_argument("--seed-file", default="", help="unused; kept for symmetry")

    args = parser.parse_args()

    try:
        if args.command == "generate-seed":
            return _generate_seed(args.seed_out)
        if args.command == "provision":
            return asyncio.run(_provision(args))
        if args.command == "verify":
            return asyncio.run(_verify(args))
        parser.error(f"unknown command {args.command!r}")
        return 2
    except ProvisionError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 1
    except BazarEventSealError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
