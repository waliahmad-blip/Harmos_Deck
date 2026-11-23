# -*- coding: utf-8 -*-
"""Dual-sign checkpoints: ML-DSA-87 AND SLH-DSA-SHA2-256s.

A checkpoint is valid only when both signatures verify. The SLH-DSA key is
separate custody (offline/HSM) and is carried on the record so a third party can
check it from public fields alone; a caller that holds the expected key can pin
it, and a mismatch is refused. Until a checkpoint exists, freshness is
"unestablished".
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Mapping

from harmos.lib.merkle import PQCSigner

CTX_MLDSA: bytes = b"HARMOS-SIG-V2:checkpoint:mldsa"
CTX_SLH: bytes = b"HARMOS-SIG-V2:checkpoint:slhdsa"
SLH_ALGORITHM: str = "SLH_DSA_PURE_SHA2_256S"


class SlhSigner:
    """SLH-DSA-SHA2-256s signer for checkpoint custody.

    Holds its own keypair so the key is stable across checkpoints instead of
    being regenerated per call, which is what makes the public key pinnable.
    """

    def __init__(self) -> None:
        import oqs
        self._signer = oqs.Signature(SLH_ALGORITHM)
        self.public_key: bytes = self._signer.generate_keypair()

    def sign(self, message: bytes) -> bytes:
        return self._signer.sign(message)

    def close(self) -> None:
        self._signer.__exit__(None, None, None)


def _digest(fields: Mapping[str, Any]) -> str:
    canonical = json.dumps(dict(fields), sort_keys=True, separators=(",", ":"))
    return hashlib.sha512(canonical.encode("utf-8")).hexdigest()


def _verify_slh(message: bytes, signature: bytes, public_key: bytes) -> bool:
    try:
        import oqs
        with oqs.Signature(SLH_ALGORITHM) as verifier:
            return bool(verifier.verify(message, signature, public_key))
    except Exception:  # noqa: BLE001 - verification must fail closed
        return False


def build_checkpoint(*, epoch_day: int, day_root: str,
                     mldsa_signer: PQCSigner, slh_signer: SlhSigner | None) -> dict[str, Any]:
    """Sign the fields with both schemes and carry the SLH public key.

    The SLH key comes from the caller's custody; nothing is generated here, so
    the same key signs every checkpoint and can be pinned out of band.
    """
    fields = {"epoch_day": epoch_day, "day_root": day_root}
    digest = _digest(fields)
    mldsa_sig = mldsa_signer.sign(digest, context=CTX_MLDSA)
    slh_sig = None
    slh_public_key = None
    if slh_signer is not None:
        slh_sig = slh_signer.sign(digest.encode("utf-8")).hex()
        slh_public_key = bytes(slh_signer.public_key).hex()
    return {"fields": fields, "digest": digest,
            "mldsa_signature": mldsa_sig, "slh_signature": slh_sig,
            "slh_public_key": slh_public_key}


def verify_checkpoint(cp: Mapping[str, Any], mldsa_public_key_hex: str,
                      slh_public_key_hex: str | None = None) -> bool:
    """Verify both signatures. Both must pass; every failure is False.

    The SLH signature is checked against the key the record carries. When the
    caller supplies an expected key, the carried one must equal it, so a record
    cannot substitute its own key and self-attest.
    """
    try:
        fields = cp["fields"]
        digest = cp["digest"]
        mldsa_sig = cp["mldsa_signature"]
        slh_sig = cp["slh_signature"]
        slh_public_key = cp["slh_public_key"]
    except (KeyError, TypeError):
        return False
    if _digest(fields) != digest:
        return False
    if slh_sig is None or not slh_public_key:
        return False
    if slh_public_key_hex is not None and slh_public_key_hex != slh_public_key:
        return False
    if not PQCSigner.verify_message(digest, mldsa_sig, mldsa_public_key_hex, context=CTX_MLDSA):
        return False
    try:
        signature = bytes.fromhex(slh_sig)
        public_key = bytes.fromhex(slh_public_key)
    except (TypeError, ValueError):
        return False
    return _verify_slh(digest.encode("utf-8"), signature, public_key)
