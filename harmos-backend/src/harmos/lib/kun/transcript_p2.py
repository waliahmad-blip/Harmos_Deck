"""Poseidon2-based FS transcript — the A7 candidate-2 variant (K1 step 2.4).

Governing spec: docs/STACK-STRENGTH.md §6.2/§6.4 and the signed design §6.
Same interface as transcript.Transcript (absorb/challenge/challenge_field/
fork) so the folding layer can swap the inner hash without changing shape.

State is 8 field elements (the Poseidon2 width). Absorb maps bytes into
field elements in 4-byte chunks, then permutes. Challenge draws from the
permuted state. This is a legitimate sponge transcript; the A7 measures
whether it beats the blake3 transcript on the folded proof.

Status: CANDIDATE — A7 decides.
"""
from __future__ import annotations

from harmos.lib.kun.poseidon2_hb import P, permute

_TAG = b"HARMOS-TRANSCRIPT-P2-V1\x00"


def _bytes_to_elems(b: bytes) -> list[int]:
    out = []
    for i in range(0, len(b), 4):
        chunk = b[i:i + 4]
        out.append(int.from_bytes(chunk, "little") % P)
    return out


class TranscriptP2:
    def __init__(self, domain: bytes):
        assert 1 <= len(domain) <= 252
        self.domain = domain
        self.state = [0] * 8
        self._absorb_raw(_TAG + domain)

    def _absorb_raw(self, data: bytes) -> None:
        elems = _bytes_to_elems(data)
        # rate = 6 (2 capacity lanes held at state[0], state[1])
        for i in range(0, len(elems), 6):
            block = elems[i:i + 6]
            while len(block) < 6:
                block.append(0)
            self.state = [self.state[0], self.state[1]] + block
            self.state = permute(self.state)

    def absorb(self, label: bytes, msg: bytes) -> None:
        payload = (len(label).to_bytes(4, "big") + label
                   + len(msg).to_bytes(8, "big") + msg)
        self._absorb_raw(payload)

    def challenge(self, n: int) -> bytes:
        assert 1 <= n <= 32
        self.state = permute(self.state)
        out = b"".join(e.to_bytes(4, "little") for e in self.state[:8])
        return out[:n]

    def challenge_field(self) -> int:
        self.state = permute(self.state)
        return self.state[0] % P

    def fork(self, label: bytes) -> "TranscriptP2":
        t = TranscriptP2.__new__(TranscriptP2)
        t.domain = self.domain + b"/" + label
        t.state = list(self.state)
        t._absorb_raw(b"T.F" + label)
        return t
