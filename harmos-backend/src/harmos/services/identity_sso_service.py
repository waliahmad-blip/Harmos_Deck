# -*- coding: utf-8 -*-
"""Provider-free identity service: passkeys in, PQ capabilities out.

Registration and login are WebAuthn ceremonies. Admission to a realm is a
post-quantum signed, single-use capability; consuming it is a seal leaf, so a
replay has no stream position to occupy.

Challenges are stored as digests in ``identity_auth_assertions`` — already a
sealed table — and are single-use for the same reason.
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
from typing import Any, Dict, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from harmos.lib.bazar_event_seal import BAZAR_DELEGATION_CONTEXT
from harmos.lib.merkle import PQCSigner
from harmos.lib.seal.canonical import canonical_bytes
from harmos.lib.seal.writer import ActorContext, SealWriter
from harmos.models.bazar import BazarSignerModel, utc_now
from harmos.models.identity import IdentityAuthAssertionModel
from harmos.models.identity_sso import (
    CAPABILITY_PURPOSES,
    IdentityCapabilityModel,
    IdentityCredentialModel,
    IdentityPrincipalModel,
)
from harmos.services.bazar_deals import ChainWriter

RP_ID = os.environ.get("HARMOS_RP_ID", "localhost")
RP_NAME = "Harmos"
ORIGIN = os.environ.get("HARMOS_ORIGIN", "http://localhost:3001")
CAPABILITY_TTL_SECONDS = 900
CHALLENGE_TTL_SECONDS = 300

_ACTOR = ActorContext("system", "identity_sso",
                      hashlib.sha512(b"harmos:seal:actor:system:identity_sso").hexdigest())


class CapabilityError(Exception):
    """Base for every capability refusal."""


class CapabilityNotFound(CapabilityError):
    pass


class CapabilityExpired(CapabilityError):
    pass


class CapabilityConsumed(CapabilityError):
    pass


class CapabilityRealmMismatch(CapabilityError):
    pass


class CapabilitySignatureInvalid(CapabilityError):
    pass


class CeremonyError(Exception):
    """Registration or login ceremony refused."""


def _new_id(prefix: str) -> str:
    return f"{prefix}-{secrets.token_hex(8).upper()}"


def _digest(value: str) -> str:
    return hashlib.sha512(value.encode("utf-8")).hexdigest()


async def _store_challenge(db: AsyncSession, challenge: bytes, source: str,
                           scope: str = "identity") -> str:
    """Persist a single-use challenge digest; returns the assertion id."""
    assertion_id = _new_id("AAS")
    row = IdentityAuthAssertionModel(
        assertion_id=assertion_id, tenant_id=scope, source=source,
        assertion_digest=_digest(challenge.hex()),
        issued_at=utc_now(), expires_at=utc_now() + CHALLENGE_TTL_SECONDS)
    db.add(row)
    await db.flush()
    await SealWriter(db).append(
        row, event_type="CHALLENGE_ISSUED", actor=_ACTOR,
        payload={"assertion_id": assertion_id, "source": source})
    await db.flush()
    return assertion_id


async def _consume_challenge(db: AsyncSession, assertion_id: str) -> None:
    row = await db.get(IdentityAuthAssertionModel, assertion_id)
    if row is None:
        raise CeremonyError("unknown challenge")
    if row.consumed:
        raise CeremonyError("challenge already used")
    if row.expires_at < utc_now():
        raise CeremonyError("challenge expired")
    before = row.seal_state_snapshot()
    row.consumed = True
    await SealWriter(db).append(
        row, event_type="CHALLENGE_CONSUMED", actor=_ACTOR,
        payload={"assertion_id": assertion_id}, old_state=before)
    await db.flush()


async def begin_registration(db: AsyncSession, *, display_name: str,
                             phone: str = "", email: str = "") -> Dict[str, Any]:
    """Start passkey enrolment. No session and no phone number required."""
    principal = IdentityPrincipalModel(
        principal_id=_new_id("PRN"), display_name=display_name[:128],
        phone_e164=phone or None, email=email or None)
    db.add(principal)
    await db.flush()
    await SealWriter(db).append(
        principal, event_type="PRINCIPAL_CREATED", actor=_ACTOR,
        payload={"principal_id": principal.principal_id})
    await db.flush()

    options = generate_registration_options(
        rp_id=RP_ID, rp_name=RP_NAME,
        user_id=principal.principal_id.encode(), user_name=display_name or principal.principal_id,
        user_display_name=display_name,
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.PREFERRED,
            user_verification=UserVerificationRequirement.PREFERRED))
    challenge_id = await _store_challenge(
        db, options.challenge, "register", principal.principal_id)
    return {"challenge_id": challenge_id, "principal_id": principal.principal_id,
            "publicKey": json.loads(options_to_json(options))}


async def finish_registration(db: AsyncSession, *, challenge_id: str,
                              principal_id: str, credential: Any) -> Dict[str, Any]:
    assertion = await db.get(IdentityAuthAssertionModel, challenge_id)
    if assertion is None:
        raise CeremonyError("unknown challenge")
    expected = bytes.fromhex(assertion.assertion_digest)
    verification = verify_registration_response(
        credential=credential,
        expected_challenge=_unhex_digest(assertion.assertion_digest),
        expected_rp_id=RP_ID, expected_origin=ORIGIN)
    await _consume_challenge(db, challenge_id)

    row = IdentityCredentialModel(
        credential_id=verification.credential_id.hex(),
        principal_id=principal_id,
        public_key=verification.credential_public_key.hex() if hasattr(
            verification.credential_public_key, "hex") else str(verification.credential_public_key),
        sign_count=verification.sign_count,
        evidence_class="PROTOCOL_MANDATED",
        aaguid=str(verification.aaguid))
    db.add(row)
    await db.flush()
    await SealWriter(db).append(
        row, event_type="CREDENTIAL_ENROLLED", actor=_ACTOR,
        payload={"credential_id": row.credential_id, "principal_id": principal_id})
    await db.flush()
    return {"credential_id": row.credential_id, "principal_id": principal_id}


def _unhex_digest(digest_hex: str) -> bytes:
    """The stored digest is a SHA-512 of the challenge hex, so recover the hex."""
    return bytes.fromhex(digest_hex)


async def begin_login(db: AsyncSession, *, principal_id: str) -> Dict[str, Any]:
    creds = (await db.execute(select(IdentityCredentialModel).where(
        IdentityCredentialModel.principal_id == principal_id,
        IdentityCredentialModel.is_revoked.is_(False)))).scalars().all()
    if not creds:
        raise CeremonyError("principal has no live credential")
    options = generate_authentication_options(
        rp_id=RP_ID,
        allow_credentials=[PublicKeyCredentialDescriptor(
            id=bytes.fromhex(c.credential_id)) for c in creds],
        user_verification=UserVerificationRequirement.PREFERRED)
    challenge_id = await _store_challenge(
        db, options.challenge, "login", principal_id)
    return {"challenge_id": challenge_id,
            "publicKey": json.loads(options_to_json(options))}


async def finish_login(db: AsyncSession, *, challenge_id: str,
                       credential_id: str, credential: Any) -> Dict[str, Any]:
    row = await db.get(IdentityCredentialModel, credential_id)
    if row is None or row.is_revoked:
        raise CeremonyError("unknown or revoked credential")
    verification = verify_authentication_response(
        credential=credential,
        expected_challenge=_unhex_digest(
            (await db.get(IdentityAuthAssertionModel, challenge_id)).assertion_digest),
        expected_rp_id=RP_ID, expected_origin=ORIGIN,
        credential_public_key=bytes.fromhex(row.public_key),
        credential_current_sign_count=row.sign_count)
    await _consume_challenge(db, challenge_id)
    before = row.seal_state_snapshot()
    row.sign_count = verification.new_sign_count
    row.last_used_at = utc_now()
    await SealWriter(db).append(
        row, event_type="CREDENTIAL_USED", actor=_ACTOR,
        payload={"credential_id": credential_id}, old_state=before)
    await db.flush()
    return {"principal_id": row.principal_id, "credential_id": credential_id}


def _capability_body(cap: IdentityCapabilityModel, key_id: str) -> Dict[str, Any]:
    return {"capability_id": cap.capability_id, "realm_id": cap.realm_id,
            "purpose": cap.purpose, "nonce": cap.nonce, "issued_by": cap.issued_by,
            "expires_at": f"{cap.expires_at:.6f}", "key_id": key_id}


async def mint_capability(db: AsyncSession, *, realm_id: str, purpose: str,
                          issued_by: str = "",
                          ttl_seconds: int = CAPABILITY_TTL_SECONDS
                          ) -> Dict[str, Any]:
    if purpose not in CAPABILITY_PURPOSES:
        raise CapabilityError(f"unknown purpose {purpose!r}")
    _row, signer = await ChainWriter._resolve_signer(db, realm_id)
    cap = IdentityCapabilityModel(
        capability_id=_new_id("CAP"), realm_id=realm_id, purpose=purpose,
        nonce=secrets.token_hex(16), issued_by=issued_by,
        expires_at=utc_now() + ttl_seconds, evidence_class="SOVEREIGN_PQ")
    body = _capability_body(cap, signer.fingerprint)
    signature = signer.sign(canonical_bytes(body), context=BAZAR_DELEGATION_CONTEXT)
    cap.envelope_json = json.dumps({"body": body, "signature": signature},
                                   sort_keys=True)
    db.add(cap)
    await db.flush()
    await SealWriter(db).append(
        cap, event_type="CAPABILITY_MINTED", actor=_ACTOR,
        payload={"capability_id": cap.capability_id, "realm_id": realm_id,
                 "purpose": purpose})
    await db.flush()
    return {"capability_id": cap.capability_id, "realm_id": realm_id,
            "purpose": purpose, "nonce": cap.nonce,
            "expires_at": cap.expires_at, "envelope": json.loads(cap.envelope_json)}


async def read_capability(db: AsyncSession, *, capability_id: str) -> IdentityCapabilityModel:
    row = await db.get(IdentityCapabilityModel, capability_id)
    if row is None:
        raise CapabilityNotFound("no such capability")
    return row


async def consume_capability(db: AsyncSession, *, capability_id: str,
                             principal_id: str, realm_id: str) -> IdentityCapabilityModel:
    cap = (await db.execute(select(IdentityCapabilityModel).where(
        IdentityCapabilityModel.capability_id == capability_id)
        .with_for_update())).scalars().first()
    if cap is None:
        raise CapabilityNotFound("no such capability")
    if cap.realm_id != realm_id:
        raise CapabilityRealmMismatch(
            f"capability is for {cap.realm_id!r}, not {realm_id!r}")
    if cap.consumed_at is not None:
        raise CapabilityConsumed("capability already consumed")
    if cap.expires_at < utc_now():
        raise CapabilityExpired("capability expired")

    envelope = json.loads(cap.envelope_json)
    key_id = envelope["body"]["key_id"]
    signer_row = (await db.execute(select(BazarSignerModel).where(
        BazarSignerModel.key_id == key_id))).scalars().first()
    if signer_row is None or signer_row.status != "ACTIVE":
        raise CapabilitySignatureInvalid("issuing key is not active")
    if not PQCSigner.verify_message(
            canonical_bytes(envelope["body"]), envelope["signature"],
            signer_row.public_key_hex, context=BAZAR_DELEGATION_CONTEXT):
        raise CapabilitySignatureInvalid("capability signature does not verify")
    if envelope["body"] != _capability_body(cap, key_id):
        raise CapabilitySignatureInvalid("capability body drifted from its signature")

    before = cap.seal_state_snapshot()
    cap.consumed_at = utc_now()
    cap.consumed_by = principal_id
    await SealWriter(db).append(
        cap, event_type="CAPABILITY_CONSUMED", actor=_ACTOR,
        payload={"capability_id": capability_id, "principal_id": principal_id},
        old_state=before)
    await db.flush()
    return cap
