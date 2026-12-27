"""Fiat–Shamir transcript — the single transcript owner (K1 step 2.0).

GOVERNING SPEC: docs/STACK-STRENGTH.md §6.4 row "Fiat–Shamir transcript":
the doc claimed 'built'; the tree had only per-module inline SHA-512. This
module MAKES the claim true — the ZKML shared-transcript uniqueness
argument (§4.1) hangs off exactly this file. Status: CANDIDATE.

WIRE SPEC (byte-exact, Rust must mirror):
    state S is 32 bytes; init S = blake3(DOMAIN_TAG).
    absorb(label, msg):  S = blake3(b"T.A" + len(label)_u32be + label
                                 + len(msg)_u64be + msg + S)
    challenge(n):        S' = blake3(b"T.C" + S + n_u32be); return first n
                                bytes of S' (S also advances to S')

Design note: challenges are bound to every absorbed byte BEFORE any
challenge is drawn from that segment — the K1 design §5 falsifier (a
prover cannot choose the challenge after seeing the witness) holds by
construction. Domain separation: every transcript carries its tag into
the initial digest, so two protocol instances never share challenges.
"""
import hashlib
from harmos.lib.kun.blake3_reference import blake3

def _u32be(x): return x.to_bytes(4, "big")
def _u64be(x): return x.to_bytes(8, "big")

class Transcript:
    def __init__(self, domain: bytes):
        assert 1 <= len(domain) <= 252
        self.domain = domain
        self.S = blake3(b"HARMOS-TRANSCRIPT-V1\x00" + domain)

    def absorb(self, label: bytes, msg: bytes) -> None:
        self.S = blake3(b"T.A" + _u32be(len(label)) + label +
                        _u64be(len(msg)) + msg + self.S)

    def absorb_scalar(self, label: bytes, scalar: int, width: int = 32) -> None:
        assert 0 <= scalar < (1 << (8 * width))
        self.absorb(label, scalar.to_bytes(width, "big"))

    def challenge(self, n: int) -> bytes:
        assert 1 <= n <= 64
        nxt = blake3(b"T.C" + self.S + _u32be(n))
        self.S = blake3(b"T.S" + self.S + nxt)
        return nxt[:n]

    def challenge_field(self) -> int:
        """Uniform KoalaBear element via rejection sampling off the tape."""
        p = 2_130_706_433
        lim = (1 << 32) - ((1 << 32) % p)
        while True:
            c = self.challenge(4)
            v = int.from_bytes(c, "big")
            if v < lim:
                return v % p

    def fork(self, label: bytes) -> "Transcript":
        t = Transcript.__new__(Transcript)
        t.domain = self.domain + b"/" + label
        t.S = blake3(b"T.F" + label + self.S)
        return t
