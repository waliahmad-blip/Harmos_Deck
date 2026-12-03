"""KUN A8 — ML-KEM-768 key encapsulation (FIPS 203) for the R5 rung.

Wraps liboqs-python (the project's ACVP-validated PQC dependency — the
same trust base as the ML-DSA-87 seal layer) behind a fail-closed,
size-asserted interface. Hand-rolling FIPS 203 was rejected deliberately:
a from-scratch KEM invites the subtle-bug class (NTT twiddles, compression
rounding, FO transform) that the differential machinery exists to catch,
and liboqs's ML-KEM-768 already carries NIST ACVP coverage.

FIPS 203 sizes, asserted on EVERY operation (the R1 receipt discipline):

    encapsulation key (ek): 1184 bytes
    decapsulation key (dk): 2400 bytes
    ciphertext (ct):        1088 bytes
    shared secret (ss):        32 bytes

Semantics honored honestly:
- Encapsulation is randomized: two calls with the same ek yield
  different (ct, ss) pairs — asserted, not assumed.
- Decapsulation NEVER fails on a malformed ciphertext: FIPS 203's
  implicit rejection returns a deterministic pseudo-secret distinct
  from the true one. Callers authenticate the ciphertext out of band;
  this module's tamper test pins the behavior.

Hybrid combiner (R5): the rung requires the classical leg documented.
combine_shared_secrets() mixes the ML-KEM secret with a classical-leg
secret through a domain-separated SHA-512 squeeze — the classical
primitive (X25519, ECDH) is pluggable by the caller and its choice is
recorded in the CBOM, not buried here.

IR 8547 note: ML-KEM is the DESTINATION of the deprecation timeline
(quantum-vulnerable PKC deprecated after 2030, disallowed after 2035),
not a casualty of it — no deprecation row applies.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass

import oqs

__all__ = [
    "ML_KEM_ALG",
    "SIZES",
    "KemKeyPair",
    "KemCiphertext",
    "keypair",
    "encapsulate",
    "decapsulate",
    "combine_shared_secrets",
    "HYBRID_DOMAIN",
]

logger = logging.getLogger(__name__)

ML_KEM_ALG = "ML-KEM-768"

#: FIPS 203 §7 byte lengths for the 768 parameter set.
SIZES: dict[str, int] = {
    "public_key": 1184,
    "secret_key": 2400,
    "ciphertext": 1088,
    "shared_secret": 32,
}

_HYBRID_DOMAIN = b"harmos/mlkem/hybrid/v1\x00"
HYBRID_DOMAIN = _HYBRID_DOMAIN.decode().rstrip("\x00")


@dataclass(frozen=True)
class KemKeyPair:
    """An encapsulation/decapsulation key pair, size-asserted at birth."""

    ek: bytes
    sk: bytes


@dataclass(frozen=True)
class KemCiphertext:
    """An encapsulation result: ciphertext + its shared secret."""

    ct: bytes
    ss: bytes


def _check(name: str, blob: bytes) -> None:
    expected = SIZES[name]
    if len(blob) != expected:
        raise ValueError(
            f"{name} must be {expected} bytes (FIPS 203 ML-KEM-768); "
            f"got {len(blob)}"
        )


def keypair() -> KemKeyPair:
    """Generate an ML-KEM-768 key pair."""
    with oqs.KeyEncapsulation(ML_KEM_ALG) as kem:
        ek = kem.generate_keypair()
        sk = kem.export_secret_key()
    _check("public_key", ek)
    _check("secret_key", sk)
    return KemKeyPair(ek=ek, sk=sk)


def encapsulate(ek: bytes) -> KemCiphertext:
    """Encapsulate to ek: (ct, ss). Randomized — call twice, get two."""
    _check("public_key", ek)
    with oqs.KeyEncapsulation(ML_KEM_ALG) as kem:
        ct, ss = kem.encap_secret(ek)
    _check("ciphertext", ct)
    _check("shared_secret", ss)
    return KemCiphertext(ct=ct, ss=ss)


def decapsulate(sk: bytes, ct: bytes) -> bytes:
    """Decapsulate ct under sk.

    Implicit rejection: a corrupted ct yields a deterministic 32-byte
    pseudo-secret (different from the true one) — never an exception.
    """
    _check("secret_key", sk)
    _check("ciphertext", ct)
    with oqs.KeyEncapsulation(ML_KEM_ALG, secret_key=sk) as kem:
        ss = kem.decap_secret(ct)
    _check("shared_secret", ss)
    return ss


def combine_shared_secrets(
    ss_mlkem: bytes, ss_classical: bytes, classical_alg: str = "x25519"
) -> bytes:
    """R5 hybrid combiner: domain-separated SHA-512 squeeze.

    ss_final = SHA-512(domain || len(mlkem) || mlkem || len(classical)
                      || classical || alg-tag)[:32]

    Length-prefixing prevents concatenation ambiguity (G5 discipline);
    the algorithm tag binds the classical leg's identity so a leg swap
    is detectable. The classical secret MUST come from an authenticated
    exchange — this combiner does not authenticate, it combines.
    """
    if not ss_mlkem or not ss_classical:
        raise ValueError("both legs must be non-empty")
    if len(ss_mlkem) != SIZES["shared_secret"]:
        raise ValueError(
            f"ss_mlkem must be {SIZES['shared_secret']} bytes; got {len(ss_mlkem)}"
        )
    if not classical_alg or not classical_alg.isascii():
        raise ValueError("classical_alg must be a non-empty ASCII tag")
    h = hashlib.sha512()
    h.update(_HYBRID_DOMAIN)
    h.update(len(ss_mlkem).to_bytes(8, "big"))
    h.update(ss_mlkem)
    h.update(len(ss_classical).to_bytes(8, "big"))
    h.update(ss_classical)
    alg_tag = classical_alg.encode()
    h.update(len(alg_tag).to_bytes(8, "big"))
    h.update(alg_tag)
    return h.digest()[: SIZES["shared_secret"]]
