# -*- coding: utf-8 -*-
"""C3 handshake: post-quantum key exchange and authentication.

Post-quantum public-key layer: ML-KEM-1024 (FIPS 203) performs the key exchange
and ML-DSA-87 (FIPS 204) signs identities and transcripts.

Symmetric layer, quantum-resistant at 256-bit security (about 128 bits under
Grover's algorithm): HKDF-SHA512 with an empty salt, HMAC-SHA512 for the Finished
values, and AES-256-GCM for record protection.

No classical public-key algorithm is used, and there is no combined component.

Scope of this build: certificates are identity-bound public keys. Genesis-signed
certificates, the membership table and signed rekey are later waves, and the flip
gate stays closed until they and the specialist review are complete.
"""
from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass, field
from typing import Any, Optional

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import mlkem
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from harmos.lib.merkle import PQCSigner

VERSION: bytes = b"\x01"
ALGO: bytes = b"ML-KEM-1024|ML-DSA-87|HKDF-SHA512|HMAC-SHA512|AES-256-GCM"
EK_LEN: int = 1568
CTX_F2: bytes = b"HARMOS-SIG-V2:conduit:c3-responder"
CTX_F3: bytes = b"HARMOS-SIG-V2:conduit:c3-initiator"
DOMAIN: bytes = b"HARMOS-C3-V1\x00"


class C3Error(RuntimeError):
    """A C3 input is refused. Fail closed: no partial state is kept."""


@dataclass
class C3Identity:
    identity_id: str
    signer: PQCSigner
    key_class: str


@dataclass
class C3Initiator:
    identity: C3Identity
    expected_responder_pk: str


@dataclass
class C3Responder:
    identity: C3Identity
    registry: dict
    revocation: Any = None
    seen: set = field(default_factory=set)


@dataclass
class C3InitState:
    kem_private: Any
    identity: C3Identity
    flight1: bytes
    expected_responder_pk: str
    ss: Optional[bytes] = None
    traffic_keys: Optional[bytes] = None


@dataclass
class C3RespState:
    ss: bytes
    t2: str
    hs_key: bytes
    fin_key_i: bytes
    init_id: str
    init_pk: str
    traffic_keys: Optional[bytes] = None


@dataclass
class C3Session:
    traffic_keys: bytes
    epoch: int = 0

    def rekey(self, epoch: int) -> None:
        if epoch <= self.epoch:
            raise C3Error("epoch regression refused")
        self.epoch = epoch


def _public_key_hex(signer: PQCSigner) -> str:
    return signer.public_key_hex


def _tlv(tag: bytes, value: bytes) -> bytes:
    return tag + len(value).to_bytes(4, "big") + value


def _parse(data: bytes) -> dict:
    fields: dict = {}
    i = 0
    while i < len(data):
        if len(data) - i < 5:
            raise C3Error("trailing bytes after the last field")
        tag = data[i:i + 1]
        n = int.from_bytes(data[i + 1:i + 5], "big")
        end = i + 5 + n
        if end > len(data):
            raise C3Error("truncated field")
        if tag in fields:
            raise C3Error(f"duplicate field {tag!r}")
        fields[tag] = data[i + 5:end]
        i = end
    return fields


def _sha512_hex(data: bytes) -> str:
    return hashlib.sha512(data).hexdigest()


def _hkdf(ikm: bytes, info: bytes, length: int) -> bytes:
    return HKDF(algorithm=hashes.SHA512(), length=length, salt=b"",
                info=DOMAIN + info).derive(ikm)


def _nonce(index: int) -> bytes:
    return bytes(11) + bytes([index])


def initiate(init: C3Initiator) -> tuple[C3InitState, bytes]:
    priv = mlkem.MLKEM1024PrivateKey.generate()
    ek = priv.public_key().public_bytes_raw()
    flight1 = (_tlv(b"V", VERSION) + _tlv(b"A", ALGO)
               + _tlv(b"I", init.identity.identity_id.encode("utf-8"))
               + _tlv(b"K", init.identity.key_class.encode("utf-8"))
               + _tlv(b"E", ek))
    state = C3InitState(kem_private=priv, identity=init.identity, flight1=flight1,
                        expected_responder_pk=init.expected_responder_pk)
    return state, flight1


def respond(resp: C3Responder, flight1: bytes, registry: dict,
            _sign_context=CTX_F2) -> tuple[C3RespState, bytes]:
    if not flight1.startswith(_tlv(b"V", VERSION)):
        raise C3Error("version mismatch: the first field must be version 1")
    f = _parse(flight1)
    if f.get(b"V") != VERSION:
        raise C3Error("version mismatch")
    if f.get(b"A") != ALGO:
        raise C3Error("algorithm mismatch: no fallback is permitted")
    ek = f.get(b"E", b"")
    if len(ek) != EK_LEN:
        raise C3Error(f"length mismatch: ek must be {EK_LEN} bytes")
    if b"I" not in f or b"K" not in f:
        raise C3Error("missing identity or key_class field")
    init_id = f[b"I"].decode("utf-8")
    claimed_class = f[b"K"].decode("utf-8")
    digest = _sha512_hex(flight1)
    if digest in resp.seen:
        raise C3Error("replay: this handshake was already answered")
    if resp.revocation is not None and getattr(resp.revocation, "expired", False):
        raise C3Error("revocation list is stale; refusing the handshake")
    entry = registry.get(init_id)
    if entry is None:
        raise C3Error("unknown identity")
    init_pk, registry_class = entry
    if registry_class != claimed_class:
        raise C3Error("key_class mismatch between the transcript and the registry")
    resp.seen.add(digest)
    pub = mlkem.MLKEM1024PublicKey.from_public_bytes(ek)
    ss, ct = pub.encapsulate()
    t2 = _sha512_hex(bytes.fromhex(digest) + ct)
    sig = resp.identity.signer.sign(t2, context=_sign_context)
    hs_key = _hkdf(ss, b"handshake", 32)
    finished_r = hmac.new(_hkdf(ss, b"finished-r", 64), t2.encode("utf-8"), hashlib.sha512).digest()
    payload = (_tlv(b"R", resp.identity.identity_id.encode("utf-8"))
               + _tlv(b"P", resp.identity.signer.public_key_hex.encode("utf-8"))
               + _tlv(b"S", sig.encode("utf-8"))
               + _tlv(b"F", finished_r))
    enc = AESGCM(hs_key).encrypt(_nonce(0), payload, bytes.fromhex(digest))
    flight2 = _tlv(b"C", ct) + _tlv(b"X", enc)
    state = C3RespState(ss=ss, t2=t2, hs_key=hs_key,
                        fin_key_i=_hkdf(ss, b"finished-i", 64),
                        init_id=init_id, init_pk=init_pk)
    return state, flight2


def finish(state: C3InitState, flight2: bytes) -> tuple[C3InitState, bytes]:
    f = _parse(flight2)
    if b"C" not in f or b"X" not in f:
        raise C3Error("missing field in flight 2")
    try:
        ss = state.kem_private.decapsulate(f[b"C"])
    except Exception as exc:
        raise C3Error("ciphertext rejected") from exc
    t1 = _sha512_hex(state.flight1)
    t2 = _sha512_hex(bytes.fromhex(t1) + f[b"C"])
    hs_key = _hkdf(ss, b"handshake", 32)
    try:
        payload = AESGCM(hs_key).decrypt(_nonce(0), f[b"X"], bytes.fromhex(t1))
    except InvalidTag as exc:
        raise C3Error("tag verification failed on flight 2") from exc
    p = _parse(payload)
    if p.get(b"P", b"").decode("utf-8") != state.expected_responder_pk:
        raise C3Error("responder key does not match the pinned key")
    if not PQCSigner.verify_message(t2, p.get(b"S", b"").decode("utf-8"),
                                    state.expected_responder_pk, context=CTX_F2):
        raise C3Error("signature does not verify under the pinned responder key")
    expected_finished_r = hmac.new(_hkdf(ss, b"finished-r", 64), t2.encode("utf-8"),
                                   hashlib.sha512).digest()
    if not hmac.compare_digest(expected_finished_r, p.get(b"F", b"")):
        raise C3Error("Finished (responder) does not verify")
    t2b = bytes.fromhex(t2)
    t3 = _sha512_hex(t2b + b"F3")
    sig3 = state.identity.signer.sign(t3, context=CTX_F3)
    finished_i = hmac.new(_hkdf(ss, b"finished-i", 64), t3.encode("utf-8"), hashlib.sha512).digest()
    payload3 = (_tlv(b"I", state.identity.identity_id.encode("utf-8"))
                + _tlv(b"P", state.identity.signer.public_key_hex.encode("utf-8"))
                + _tlv(b"S", sig3.encode("utf-8"))
                + _tlv(b"F", finished_i))
    enc3 = AESGCM(hs_key).encrypt(_nonce(1), payload3, t2b)
    state.ss = ss
    state.traffic_keys = _hkdf(ss, b"traffic" + t3.encode("utf-8"), 32)
    return state, _tlv(b"X", enc3)


def accept(rstate: C3RespState, flight3: bytes) -> C3Session:
    f = _parse(flight3)
    if b"X" not in f:
        raise C3Error("missing field in flight 3")
    t2b = bytes.fromhex(rstate.t2)
    try:
        payload = AESGCM(rstate.hs_key).decrypt(_nonce(1), f[b"X"], t2b)
    except InvalidTag as exc:
        raise C3Error("tag verification failed on flight 3") from exc
    p = _parse(payload)
    if p.get(b"I", b"").decode("utf-8") != rstate.init_id:
        raise C3Error("identity mismatch")
    if p.get(b"P", b"").decode("utf-8") != rstate.init_pk:
        raise C3Error("initiator key does not match the registry")
    t3 = _sha512_hex(t2b + b"F3")
    if not PQCSigner.verify_message(t3, p.get(b"S", b"").decode("utf-8"), rstate.init_pk,
                                    context=CTX_F3):
        raise C3Error("signature does not verify under the registered initiator key")
    expected_finished_i = hmac.new(rstate.fin_key_i, t3.encode("utf-8"), hashlib.sha512).digest()
    if not hmac.compare_digest(expected_finished_i, p.get(b"F", b"")):
        raise C3Error("Finished (initiator) does not verify")
    traffic = _hkdf(rstate.ss, b"traffic" + t3.encode("utf-8"), 32)
    rstate.traffic_keys = traffic
    return C3Session(traffic_keys=traffic)
