"""Tests for A8: ML-KEM-768 (FIPS 203) via liboqs.

Every test runs bounded millisecond-scale operations — keygen, encaps,
decaps, one hash squeeze. No search paths, no astronomical routing
(the B2-M5 hang lesson, applied).
"""
from __future__ import annotations

import hashlib
import importlib.util
import pathlib
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"


def _load_py():
    for p in _SRC.rglob("mlkem.py"):
        spec = importlib.util.spec_from_file_location(p.stem, p)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[p.stem] = mod
        spec.loader.exec_module(mod)
        if hasattr(mod, "keypair"):
            return mod
    raise ImportError("mlkem module not found under src/")


mk = _load_py()


# ---------- sizes ----------
def test_sizes_match_fips203():
    assert mk.SIZES == {
        "public_key": 1184,
        "secret_key": 2400,
        "ciphertext": 1088,
        "shared_secret": 32,
    }


def test_keypair_sizes_asserted():
    kp = mk.keypair()
    assert len(kp.ek) == 1184
    assert len(kp.sk) == 2400


def test_encapsulation_sizes_asserted():
    kp = mk.keypair()
    res = mk.encapsulate(kp.ek)
    assert len(res.ct) == 1088
    assert len(res.ss) == 32


# ---------- roundtrip ----------
def test_roundtrip_shared_secrets_match():
    kp = mk.keypair()
    res = mk.encapsulate(kp.ek)
    ss = mk.decapsulate(kp.sk, res.ct)
    assert ss == res.ss


def test_roundtrip_multiple_pairs():
    for seed in range(4):
        kp = mk.keypair()
        res = mk.encapsulate(kp.ek)
        assert mk.decapsulate(kp.sk, res.ct) == res.ss, f"pair {seed}"


# ---------- semantics ----------
def test_encapsulation_is_randomized():
    kp = mk.keypair()
    r1 = mk.encapsulate(kp.ek)
    r2 = mk.encapsulate(kp.ek)
    assert r1.ct != r2.ct
    assert r1.ss != r2.ss


def test_keypairs_are_unique():
    k1 = mk.keypair()
    k2 = mk.keypair()
    assert k1.ek != k2.ek
    assert k1.sk != k2.sk


def test_tampered_ciphertext_implicit_rejection():
    """FIPS 203: decapsulation never fails; a corrupted ct yields a
    DIFFERENT deterministic secret. Pinned so callers rely on it."""
    kp = mk.keypair()
    res = mk.encapsulate(kp.ek)
    tampered = bytearray(res.ct)
    tampered[0] ^= 0xFF
    ss_bad = mk.decapsulate(kp.sk, bytes(tampered))
    assert len(ss_bad) == 32
    assert ss_bad != res.ss
    # deterministic: same tampered ct -> same pseudo-secret
    assert mk.decapsulate(kp.sk, bytes(tampered)) == ss_bad


def test_wrong_key_sizes_refused():
    with pytest.raises(ValueError):
        mk.encapsulate(b"short")
    with pytest.raises(ValueError):
        mk.decapsulate(b"short", b"x" * 1088)
    kp = mk.keypair()
    with pytest.raises(ValueError):
        mk.decapsulate(kp.sk, b"short-ct")


# ---------- hybrid combiner ----------
def test_combiner_deterministic():
    a = mk.combine_shared_secrets(b"A" * 32, b"B" * 32)
    b = mk.combine_shared_secrets(b"A" * 32, b"B" * 32)
    assert a == b
    assert len(a) == 32


def test_combiner_domain_separated():
    """Swapping legs or the alg tag must change the output."""
    x = mk.combine_shared_secrets(b"A" * 32, b"B" * 32, "x25519")
    y = mk.combine_shared_secrets(b"B" * 32, b"A" * 32, "x25519")
    assert x != y
    z = mk.combine_shared_secrets(b"A" * 32, b"B" * 32, "p256")
    assert x != z


def test_combiner_manual_reference():
    """Pin the exact construction — a silent recipe change fails here."""
    ss_m, ss_c = b"M" * 32, b"C" * 32
    h = hashlib.sha512()
    h.update(b"harmos/mlkem/hybrid/v1\x00")
    h.update((32).to_bytes(8, "big"))
    h.update(ss_m)
    h.update((32).to_bytes(8, "big"))
    h.update(ss_c)
    tag = b"x25519"
    h.update(len(tag).to_bytes(8, "big"))
    h.update(tag)
    assert mk.combine_shared_secrets(ss_m, ss_c, "x25519") == h.digest()[:32]


def test_combiner_refuses_empty_and_wrong_leg():
    with pytest.raises(ValueError):
        mk.combine_shared_secrets(b"", b"B" * 32)
    with pytest.raises(ValueError):
        mk.combine_shared_secrets(b"A" * 32, b"")
    with pytest.raises(ValueError):
        mk.combine_shared_secrets(b"A" * 31, b"B" * 32)  # wrong mlkem size


# ---------- interop with raw oqs ----------
def test_wrapper_interops_with_raw_oqs():
    """A keypair from the wrapper encapsulated by RAW oqs must agree."""
    import oqs
    kp = mk.keypair()
    with oqs.KeyEncapsulation("ML-KEM-768") as kem:
        ct, ss = kem.encap_secret(kp.ek)
    # decapsulation requires the sk at construction (same as the wrapper)
    with oqs.KeyEncapsulation("ML-KEM-768", secret_key=kp.sk) as kem:
        ss_back = kem.decap_secret(ct)
    assert ss == ss_back
    assert mk.decapsulate(kp.sk, ct) == ss


# ---------- integration shape: hybrid handshake ----------
def test_hybrid_handshake_end_to_end():
    """R5 shape: both parties derive the SAME combined secret."""
    kp = mk.keypair()
    # initiator
    res = mk.encapsulate(kp.ek)
    ss_initiator = mk.combine_shared_secrets(
        res.ss, b"classical-leg-" + b"0" * 17
    )
    # responder
    ss_responder_mlkem = mk.decapsulate(kp.sk, res.ct)
    ss_responder = mk.combine_shared_secrets(
        ss_responder_mlkem, b"classical-leg-" + b"0" * 17
    )
    assert ss_initiator == ss_responder
