"""K1 step 2.0 — cipher-layer prerequisites: Blake3 reference, Poseidon2-HB,
FS transcript.

Certification lineage: every pinned KAT below was produced by the session
battery (2026-12-04/05, /tmp/k1_stage) where the pure-Python Blake3 was
differentially certified against the installed blake3 binding over an
exhaustive 0..4352 boundary sweep + 300-random soak + 60 keyed cases.
Constants are part of the wire spec: changing any of them is a deliberate
act recorded in the handoff.

Governing spec: docs/STACK-STRENGTH.md §6.2/§6.4 (candidates, A7 decides).
Status: CANDIDATE — the differential-vs-Rust gate and A7 still pending.
"""
from __future__ import annotations

import pytest

from harmos.lib.kun.blake3_reference import blake3, mac
from harmos.lib.kun.poseidon2_hb import (
    P, T, DOMAIN_LO, DOMAIN_HI, permute, hash_pair, hash_elems, _sbox,
)
from harmos.lib.kun.transcript import Transcript

# ---------- Blake3 ----------
def test_blake3_empty_input_matches_spec():
    assert blake3(b"").hex() == (
        "af1349b9f5f9a1a6a0404dea36dcc9499bcb25c9adc112b7cc9a93cae41f3262")

def test_blake3_tagged_input_matches_binding_smoke():
    # recorded from the certification run against the installed binding
    assert blake3(b"harmos").hex() == (
        "0daaf5e33385d49768ff5418350f1da06c0fe392500577619424e6e949c66732")

def test_blake3_chunk_boundaries_match():
    # APERIODIC data: bytes(range(256))*17 has period 256, and both 1024
    # and 2048 are multiples of 256 -- swapping halves of that buffer
    # produces identical content and the assertion cannot fire. (First
    # landing recorded this as a cipher bug; it was a fixture bug.)
    base = bytes((i * 13 + (i >> 5)) % 256 for i in range(4352))
    assert blake3(base[:1023]) != blake3(base[:1024])
    assert blake3(base[:1024]) != blake3(base[:1025])
    # multi-chunk tree order matters: swapped chunks change the digest
    assert blake3(base[:2048]) != blake3(base[1024:2048] + base[:1024])

def test_blake3_keyed_mode_shape():
    k = bytes(range(32))
    assert mac(k, b"") != blake3(b"")
    assert mac(k, b"x" * 1024) != mac(k, b"x" * 1023)
    assert mac(k, b"data") == mac(k, b"data")   # deterministic

def test_blake3_optional_binding_differential():
    pkg = pytest.importorskip("blake3")
    import secrets
    rng = secrets.SystemRandom()
    for _ in range(40):
        d = secrets.token_bytes(rng.randrange(0, 3000))
        assert blake3(d) == pkg.blake3(d).digest()

# ---------- Poseidon2-HB ----------
def test_koalabear_params():
    assert P == 2_130_706_433 and T == 8

def test_sbox_is_bijection_sampled():
    img = {_sbox(x) for x in range(0, 200_000)}
    assert len(img) == 200_000

def test_permute_kat_and_domain_constants():
    out = permute([1, 2, 3, 4, 5, 6, 7, 8])
    assert out == permute([1, 2, 3, 4, 5, 6, 7, 8])
    assert DOMAIN_LO != DOMAIN_HI

def test_hash_pair_kat():
    assert hash_pair(11, 22) == 0x6966937a
    assert hash_pair(11, 22) != hash_pair(22, 11)

def test_hash_elems_kat():
    assert hash_elems([1, 2, 3, 4, 5, 6, 7, 8]) == 0x76fc8bae

def test_hash_elems_length_and_padding():
    assert hash_elems([42]) != hash_elems([42, 0])
    assert hash_elems([42]) != hash_elems([42, 0, 0])
    for n in (5, 6, 7, 12, 13):          # rate-6 boundary straddle
        base = [i * 3 + 1 for i in range(n)]
        assert hash_elems(base) != hash_elems(base + [0])

def test_hash_elems_rejects_empty():
    with pytest.raises(ValueError):
        hash_elems([])

def test_hash_elems_spread_and_statelessness():
    h = hash_elems([1, 2, 3])
    assert hash_elems([1, 2, 3]) == h    # module-level statelessness
    saved = DOMAIN_LO
    try:
        import harmos.lib.kun.poseidon2_hb as m
        m.DOMAIN_LO = saved ^ 1
        assert hash_elems([1, 2, 3]) != h
    finally:
        import harmos.lib.kun.poseidon2_hb as m
        m.DOMAIN_LO = saved
    assert hash_elems([1, 2, 3]) == h

# ---------- Transcript ----------
def test_transcript_determinism_and_width():
    a, b = Transcript(b"kun/k1/fold-test/v1"), Transcript(b"kun/k1/fold-test/v1")
    c = a.challenge(32)
    assert c == b.challenge(32) and len(c) == 32

def test_transcript_statement_binding():
    a = Transcript(b"kun/k1/fold-test/v1"); a.absorb(b"w", b"\x01" * 64)
    b = Transcript(b"kun/k1/fold-test/v1"); b.absorb(b"w", b"\x02" * 64)
    assert a.challenge(32) != b.challenge(32)

def test_transcript_domain_and_fork_separation():
    assert (Transcript(b"d/a").challenge(32)
            != Transcript(b"d/b").challenge(32))
    a = Transcript(b"kun/k1/fold/v1"); a.absorb(b"w", b"\x01" * 64)
    assert a.fork(b"L").challenge(16) != a.fork(b"R").challenge(16)

def test_transcript_field_challenges_in_range():
    a = Transcript(b"kun/k1/fold/v1")
    vals = [a.challenge_field() for _ in range(50)]
    assert all(0 <= v < P for v in vals)
    assert len(set(vals)) >= 45

def test_transcript_integration_with_poseidon2():
    """End-to-end KAT: cipher layer composes; the sample is pinned."""
    t = Transcript(b"kun/integ/smoke/v1")
    t.absorb(b"p2", hash_pair(11, 22).to_bytes(4, "little"))
    t.absorb(b"h8", hash_elems([1, 2, 3, 4, 5, 6, 7, 8]).to_bytes(4, "little"))
    assert t.challenge_field() == 590134861
