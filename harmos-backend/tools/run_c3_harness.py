#!/usr/bin/env python3
"""
run_c3_harness.py - standalone conformance harness for the C3 handshake module.

Loads harmos/services/c3_handshake.py by absolute path and runs the 13 controls
from the specification: version, tampered F2 signature, tampered F3 signature,
duplicate field, trailing bytes, wrong signature context, replay, epoch
regression, stale revocation, key_class mismatch, ek resizing, traffic-key
gating, and a banned-primitive scan of the module source.

The real harmos.lib.merkle.PQCSigner is used when importable. Otherwise a local
stand-in with the same call shape, the same 2592-byte public key and the same
4627-byte signature size is installed so the harness runs with no backend.

Usage:
    python3 tools/run_c3_harness.py [--stub | --real] [--only N] [--verbose] [--path FILE]

Exit code 0 means every control passed.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import importlib.util
import os
import sys
import traceback
import types
from types import SimpleNamespace

MODULE_PATH = "/data/Omen/AI_Projects/Harmos AI/harmos-backend/src/harmos/services/c3_handshake.py"
SRC_ROOT = "/data/Omen/AI_Projects/Harmos AI/harmos-backend/src"

PK_BYTES = 2592
SIG_BYTES = 4627

VERBOSE = False
_SIGNER = None


def note(message: str) -> None:
    if VERBOSE:
        print(f"    {message}")


def fail(message: str) -> None:
    raise AssertionError(message)


def _xof(key: bytes, data: bytes, size: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < size:
        out += hmac.new(key, data + counter.to_bytes(4, "big"), hashlib.sha512).digest()
        counter += 1
    return bytes(out[:size])


class StubSigner:
    """Minimal ML-DSA-shaped signer: context bound, fixed output sizes."""

    def __init__(self, seed: bytes) -> None:
        self._seed = seed

    @classmethod
    def generate(cls) -> "StubSigner":
        return cls(os.urandom(32))

    def public_key_hex(self) -> str:
        return (self._seed + _xof(self._seed, b"pk", PK_BYTES - 32)).hex()

    def _sig(self, message: bytes, context: bytes) -> bytes:
        blob = len(context).to_bytes(2, "big") + context + message
        return _xof(self._seed, b"sig" + blob, SIG_BYTES)

    def sign(self, message: bytes, context: bytes = b"") -> str:
        return self._sig(message, context).hex()

    @staticmethod
    def verify(pk_hex: str, message: bytes, sig_hex: str, context: bytes = b"") -> bool:
        try:
            pk = bytes.fromhex(pk_hex)
            sig = bytes.fromhex(sig_hex)
        except ValueError:
            return False
        if len(pk) != PK_BYTES or len(sig) != SIG_BYTES:
            return False
        return hmac.compare_digest(StubSigner(pk[:32])._sig(message, context), sig)


def _install_stub() -> type:
    harmos = types.ModuleType("harmos")
    harmos.__path__ = []
    lib = types.ModuleType("harmos.lib")
    lib.__path__ = []
    merkle = types.ModuleType("harmos.lib.merkle")
    merkle.PQCSigner = StubSigner
    lib.merkle = merkle
    harmos.lib = lib
    sys.modules["harmos"] = harmos
    sys.modules["harmos.lib"] = lib
    sys.modules["harmos.lib.merkle"] = merkle
    return StubSigner


def _load_by_path(path: str):
    spec = importlib.util.spec_from_file_location("c3_handshake_under_test", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load module at {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def load_module(path: str, backend: str):
    if not os.path.isfile(path):
        raise SystemExit(f"module not found: {path}")

    if backend != "stub":
        if SRC_ROOT not in sys.path:
            sys.path.insert(0, SRC_ROOT)
        try:
            import harmos.lib.merkle as real_merkle

            signer = getattr(real_merkle, "PQCSigner")
            module = _load_by_path(path)
            return module, "real harmos.lib.merkle.PQCSigner", signer
        except Exception as exc:  # noqa: BLE001
            if backend == "real":
                raise SystemExit(f"real harmos.lib.merkle unavailable: {exc!r}")
            print(f"[!] real signer unavailable ({exc!r}); using local stand-in\n")

    signer = _install_stub()
    module = _load_by_path(path)
    return module, "local stand-in signer", signer


def _hs_key(c3, ss: bytes) -> bytes:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF

    return HKDF(
        algorithm=hashes.SHA512(), length=32, salt=b"", info=c3.DOMAIN + b"handshake"
    ).derive(ss)


def _aesgcm(key: bytes):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    return AESGCM(key)


def _nonce(index: int) -> bytes:
    return bytes(11) + bytes([index])


def _flip_hex(value: str) -> str:
    raw = bytearray(bytes.fromhex(value))
    raw[0] ^= 0xFF
    return bytes(raw).hex()


def _resize_ek(c3, flight1: bytes, size: int) -> bytes:
    fields = c3._parse(flight1)
    fields[b"E"] = bytes(size)
    return b"".join(c3._tlv(tag, fields[tag]) for tag in [b"V", b"A", b"I", b"K", b"E"])


def make_parties(c3, signer_cls):
    init_identity = c3.C3Identity(
        identity_id="initiator-alpha",
        signer=signer_cls.generate(),
        key_class="hsm-attested",
    )
    resp_identity = c3.C3Identity(
        identity_id="responder-omega",
        signer=signer_cls.generate(),
        key_class="hsm-attested",
    )
    initiator = c3.C3Initiator(
        identity=init_identity,
        expected_responder_pk=c3._public_key_hex(resp_identity.signer),
    )
    responder = c3.C3Responder(
        identity=resp_identity,
        registry={
            init_identity.identity_id: (
                c3._public_key_hex(init_identity.signer),
                init_identity.key_class,
            )
        },
    )
    return initiator, responder


def complete(c3, epoch: int = 0):
    initiator, responder = make_parties(c3, _SIGNER)
    state, flight1 = c3.initiate(initiator)
    rstate, flight2 = c3.respond(responder, flight1, responder.registry)
    state, flight3 = c3.finish(state, flight2)
    session = c3.accept(rstate, flight3)
    if epoch:
        session.rekey(epoch)
    return session, state, rstate, initiator, responder


def expect_c3(c3, fragment: str, fn, *args, **kwargs) -> str:
    try:
        fn(*args, **kwargs)
    except c3.C3Error as exc:
        text = str(exc)
        if fragment.lower() not in text.lower():
            fail(f"expected {fragment!r} in refusal, got {text!r}")
        note(f"refused with: {text}")
        return text
    fail(f"expected a C3Error containing {fragment!r}, nothing was raised")


BANNED = [
    "x25519", "x448", "ed25519", "ed448", "ecdh", "ecdsa", "rsa",
    "diffie-hellman", "p-256", "p-384", "secp256k1", "prime256v1",
    "sha-1", "sha1", "md5", "sha-256", "sha256", "mlkem768",
]


def control_01_version(c3):
    initiator, responder = make_parties(c3, _SIGNER)
    _, flight1 = c3.initiate(initiator)
    broken = bytearray(flight1)
    broken[5] ^= 0xFF
    expect_c3(c3, "version", c3.respond, responder, bytes(broken), responder.registry)


def control_02_tampered_f2_signature(c3):
    initiator, responder = make_parties(c3, _SIGNER)
    state, flight1 = c3.initiate(initiator)
    _, flight2 = c3.respond(responder, flight1, responder.registry)

    fields = c3._parse(flight2)
    ss = state.kem_private.decapsulate(fields[b"C"])
    hs = _hs_key(c3, ss)
    t1 = hashlib.sha512(state.flight1).digest()
    payload = _aesgcm(hs).decrypt(_nonce(0), fields[b"X"], t1)

    inner = c3._parse(payload)
    inner[b"S"] = _flip_hex(inner[b"S"].decode("ascii")).encode("ascii")
    rebuilt = b"".join(c3._tlv(tag, inner[tag]) for tag in [b"R", b"P", b"S", b"F"])
    sealed = _aesgcm(hs).encrypt(_nonce(0), rebuilt, t1)
    forged = c3._tlv(b"C", fields[b"C"]) + c3._tlv(b"X", sealed)

    expect_c3(c3, "signature", c3.finish, state, forged)


def control_03_tampered_f3_signature(c3):
    initiator, responder = make_parties(c3, _SIGNER)
    state, flight1 = c3.initiate(initiator)
    rstate, flight2 = c3.respond(responder, flight1, responder.registry)
    state, flight3 = c3.finish(state, flight2)

    t2 = bytes.fromhex(rstate.t2)
    payload = _aesgcm(rstate.hs_key).decrypt(_nonce(1), c3._parse(flight3)[b"X"], t2)
    inner = c3._parse(payload)
    inner[b"S"] = _flip_hex(inner[b"S"].decode("ascii")).encode("ascii")
    rebuilt = b"".join(c3._tlv(tag, inner[tag]) for tag in [b"I", b"P", b"S", b"F"])
    sealed = _aesgcm(rstate.hs_key).encrypt(_nonce(1), rebuilt, t2)

    expect_c3(c3, "signature", c3.accept, rstate, c3._tlv(b"X", sealed))


def control_04_duplicate_field(c3):
    initiator, responder = make_parties(c3, _SIGNER)
    _, flight1 = c3.initiate(initiator)
    expect_c3(
        c3, "duplicate", c3.respond, responder, flight1 + c3._tlv(b"I", b"initiator-alpha"), responder.registry
    )


def control_05_trailing_bytes(c3):
    initiator, responder = make_parties(c3, _SIGNER)
    _, flight1 = c3.initiate(initiator)
    expect_c3(c3, "trailing", c3.respond, responder, flight1 + b"\x00\x00", responder.registry)


def control_06_wrong_context(c3):
    initiator, responder = make_parties(c3, _SIGNER)
    state, flight1 = c3.initiate(initiator)
    _, flight2 = c3.respond(
        responder, flight1, responder.registry, b"HARMOS-SIG-V2:conduit:c3-wrong"
    )
    expect_c3(c3, "signature", c3.finish, state, flight2)


def control_07_replay(c3):
    initiator, responder = make_parties(c3, _SIGNER)
    state, flight1 = c3.initiate(initiator)
    rstate, flight2 = c3.respond(responder, flight1, responder.registry)
    state, flight3 = c3.finish(state, flight2)
    c3.accept(rstate, flight3)
    expect_c3(c3, "replay", c3.respond, responder, flight1, responder.registry)


def control_08_epoch_regression(c3):
    session, *_ = complete(c3)
    expect_c3(c3, "epoch", session.rekey, 0)
    session.rekey(4)
    if session.epoch != 4:
        fail(f"epoch not advanced, still {session.epoch}")
    expect_c3(c3, "epoch", session.rekey, 4)
    expect_c3(c3, "epoch", session.rekey, 3)


def control_09_stale_revocation(c3):
    initiator, responder = make_parties(c3, _SIGNER)
    _, flight1 = c3.initiate(initiator)
    responder.revocation = SimpleNamespace(expired=True)
    expect_c3(c3, "revocation", c3.respond, responder, flight1, responder.registry)


def control_10_key_class_mismatch(c3):
    initiator, responder = make_parties(c3, _SIGNER)
    _, flight1 = c3.initiate(initiator)
    pk = c3._public_key_hex(initiator.identity.signer)
    responder.registry[initiator.identity.identity_id] = (pk, "software")
    expect_c3(c3, "key_class", c3.respond, responder, flight1, responder.registry)


def control_11_ek_length(c3):
    initiator, responder = make_parties(c3, _SIGNER)
    _, flight1 = c3.initiate(initiator)
    for size in (1567, 1569):
        expect_c3(
            c3, "length", c3.respond, responder, _resize_ek(c3, flight1, size), responder.registry
        )


def control_12_traffic_key_gating(c3):
    initiator, responder = make_parties(c3, _SIGNER)
    state, flight1 = c3.initiate(initiator)
    if state.traffic_keys is not None:
        fail("initiator traffic keys set before flight 2")
    rstate, flight2 = c3.respond(responder, flight1, responder.registry)
    if rstate.traffic_keys is not None:
        fail("responder traffic keys set before accept()")
    state, flight3 = c3.finish(state, flight2)
    if state.traffic_keys is None:
        fail("initiator traffic keys not derived after flight 2 verified")
    if rstate.traffic_keys is not None:
        fail("responder traffic keys set before accept()")
    session = c3.accept(rstate, flight3)
    if rstate.traffic_keys is None:
        fail("responder traffic keys not set after accept()")
    if session.traffic_keys != rstate.traffic_keys:
        fail("session key differs from the responder state key")
    if state.traffic_keys != session.traffic_keys:
        fail("initiator and responder traffic keys diverge")
    if len(session.traffic_keys) != 32:
        fail(f"traffic key is {len(session.traffic_keys)} bytes, expected 32")


def control_13_banned_names(c3):
    with open(MODULE_PATH, "r", encoding="utf-8") as handle:
        source = handle.read().lower()
    hits = [token for token in BANNED if token in source]
    if hits:
        fail(f"banned primitive names present: {', '.join(hits)}")


CONTROLS = [
    ("01 version mismatch", control_01_version),
    ("02 tampered F2 signature", control_02_tampered_f2_signature),
    ("03 tampered F3 signature", control_03_tampered_f3_signature),
    ("04 duplicate field", control_04_duplicate_field),
    ("05 trailing bytes", control_05_trailing_bytes),
    ("06 wrong signature context", control_06_wrong_context),
    ("07 replay", control_07_replay),
    ("08 epoch regression", control_08_epoch_regression),
    ("09 stale revocation", control_09_stale_revocation),
    ("10 key_class mismatch", control_10_key_class_mismatch),
    ("11 ek length", control_11_ek_length),
    ("12 traffic key gating", control_12_traffic_key_gating),
    ("13 banned primitive names", control_13_banned_names),
]


def main(argv=None) -> int:
    global VERBOSE, _SIGNER, MODULE_PATH

    parser = argparse.ArgumentParser(description="Standalone harness for c3_handshake.py")
    parser.add_argument("--path", default=MODULE_PATH)
    parser.add_argument("--stub", action="store_true")
    parser.add_argument("--real", action="store_true")
    parser.add_argument("--only", type=int, default=0)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)

    VERBOSE = args.verbose
    MODULE_PATH = args.path
    backend = "real" if args.real else ("stub" if args.stub else "auto")

    c3, backend_label, _SIGNER = load_module(MODULE_PATH, backend)

    print(f"module   : {MODULE_PATH}")
    print(f"backend  : {backend_label}")
    print(f"python   : {sys.version.split()[0]}")
    print()

    selected = CONTROLS
    if args.only:
        selected = [item for item in CONTROLS if item[0].startswith(f"{args.only:02d}")]
        if not selected:
            raise SystemExit(f"no control numbered {args.only}")

    failures = 0
    for name, fn in selected:
        try:
            fn(c3)
        except AssertionError as exc:
            failures += 1
            print(f"FAIL  {name}: {exc}")
        except Exception as exc:  # noqa: BLE001
            failures += 1
            print(f"ERROR {name}: {exc!r}")
            if VERBOSE:
                traceback.print_exc()
        else:
            print(f"ok    {name}")

    print()
    print(f"{len(selected) - failures}/{len(selected)} controls passed")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
