"""B3-M6 — chained certificate accumulation (design §4 L5, one-level form).

Construction: link_0 = H(DOMAIN || 0^64 || stmt_0);
link_i = H(DOMAIN || link_{i-1} || stmt_i). The tip is the last link, so
the accumulator is a single 64-byte commitment to the ENTIRE chain in
order — tampering with any statement cascades to every later link.

Honest boundary: verifier work remains O(links) certificate checks. The
chain gives ORDER + AGGREGATION, not verifier folding; Nova-style
verifier compression is post-launch (design §8). Mirror:
harmos-kun-rs/src/accumulate.rs — byte-identical wire format.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass

from harmos.lib.kun.recursion import Certificate, verify_inner

CHAIN_DOMAIN = b"kun/accum/link/v1\x00"
_WIDE_A = b"KUN-ACCUM-WIDE-A-V1"
_WIDE_B = b"KUN-ACCUM-WIDE-B-V1"
ZERO_PREV = bytes(128)  # R4: 128-byte links
P = 2130706433


def _h(*parts: bytes) -> bytes:
    """R4: 1024-bit domain-separated digest, mirrors fri.py _sha."""
    msg = b"".join(parts)
    a = hashlib.sha512(_WIDE_A + msg).digest()
    c = hashlib.sha512(_WIDE_B + msg + a).digest()
    return a + c


@dataclass
class Accumulator:
    tip: bytes          # H of the last link — commits to the whole chain
    links: list[bytes]  # chained per-certificate links, in order
    count: int

    def serialize(self) -> bytes:
        out = bytearray()
        out += self.tip
        out += len(self.links).to_bytes(4, "big")
        for lk in self.links:
            out += lk
        out += self.count.to_bytes(4, "big")
        return bytes(out)


def parse(blob: bytes) -> Accumulator:
    """Strict wire parser: exact lengths, count == len(links), count >= 1."""
    if len(blob) < 128 + 4:
        raise ValueError("accumulator wire too short")
    off = 0
    tip = blob[off:off + 128]
    off += 128
    n = int.from_bytes(blob[off:off + 4], "big")
    off += 4
    if n < 1 or len(blob) < off + n * 128 + 4:
        raise ValueError("accumulator wire length mismatch")
    links = []
    for i in range(n):
        links.append(blob[off + i * 128:off + (i + 1) * 128])
    off += n * 128
    count = int.from_bytes(blob[off:off + 4], "big")
    if count != n:
        raise ValueError("accumulator count field disagrees with link count")
    return Accumulator(tip=tip, links=links, count=count)


def chain_links(certs: list[Certificate]) -> list[bytes]:
    links: list[bytes] = []
    prev = ZERO_PREV
    for cert in certs:
        sh = cert.stmt.hash()
        links.append(_h(CHAIN_DOMAIN, prev, sh))
        prev = links[-1]
    return links


def accumulate(certs: list[Certificate]) -> Accumulator:
    if not certs:
        raise ValueError("no certificates")
    links = chain_links(certs)
    return Accumulator(tip=links[-1], links=links, count=len(certs))


def verify_accumulated(acc: Accumulator, certs: list[Certificate],
                       external_tip: bytes | None = None) -> tuple[bool, str]:
    if acc.count != len(certs) or len(acc.links) != len(certs):
        return False, "count"
    if not certs:
        return False, "empty"
    expect = chain_links(certs)
    for i, (got, want) in enumerate(zip(acc.links, expect)):
        if got != want:
            return False, f"link{i}"
    for i, cert in enumerate(certs):
        ok, reason = verify_inner(cert)
        if not ok:
            return False, f"cert{i}:{reason}"
    if acc.tip != acc.links[-1]:
        return False, "tip"
    if external_tip is not None and acc.tip != external_tip:
        return False, "external_tip"
    return True, "ok"
