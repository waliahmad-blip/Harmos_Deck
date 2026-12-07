"""K6 / Confidential — hiding commitment research prototype.

Research prototype. NOT wired into any statement, verifier, or product
path. Establishes no end-to-end security.

PURPOSE: the first concrete artifact of the confidential layer directive
(build encryption composition side by side with I300). This module is a
hash-based hiding commitment over arbitrary byte messages, designed so
its IN-CIRCUIT instantiation is a named, gated obligation rather than a
silent assumption.

SCHEME:
    Com(m, r; tag) = H(domain || len(tag) || tag || len(m) || m || len(r) || r)

    H = BLAKE2b-256 (out-of-circuit research instantiation, stdlib)
    r = uniformly random, >= 256 bits (32 bytes) — MANDATORY
    canonical length framing prevents concatenation ambiguity

SECURITY PROPERTIES — STATED HONESTLY:

  BINDING (computational): opening (m, r) to a different (m', r') with
  the same commitment requires a collision in H under the framed
  encoding. Rests on the collision resistance of the instantiated hash.
  NOT information-theoretic.

  HIDING (computational, random-oracle model): given C, an attacker
  distinguishing m from m' for a fresh 256-bit r faces ~2^-256
  distinguishing advantage per candidate in the ROM. This is NOT
  statistical hiding, NOT the discrete-log hiding of a Pedersen
  commitment, and NOT zero knowledge. The QROM analogue is an open
  obligation.

  ZERO KNOWLEDGE: NOT PROVIDED. Witness-hiding inside the KUN proof
  system is the separate masking-promotion obligation (K5 item lifted
  to a feature); nothing here constitutes ZK.

IN-CIRCUIT INSTANTIATION: deliberately NOT Poseidon2-hardcoded. The
advisor's standing finding requires approving an exact hash instance
and mode, not a name; until that review closes, the in-circuit hash is
an open obligation and this module accepts any 256-bit digest function
matching the DigestFn protocol.
"""

from __future__ import annotations

import hashlib
import hmac
from typing import Callable, Tuple

DigestFn = Callable[[bytes], bytes]

DOMAIN = b"kun/confidential/commit/v1"
MIN_RANDOMNESS_BYTES = 32       # 256-bit randomness floor
DIGEST_SIZE = 32


def _default_digest(data: bytes) -> bytes:
    return hashlib.blake2b(data, digest_size=DIGEST_SIZE).digest()


def _frame(tag: bytes, message: bytes, randomness: bytes) -> bytes:
    """Canonical framing: unambiguous domain/tag/message/randomness
    separation with explicit length prefixes (big-endian)."""
    if not isinstance(tag, bytes) or not isinstance(message, bytes) \
            or not isinstance(randomness, bytes):
        raise TypeError("tag, message, randomness must be bytes")
    return (
        DOMAIN
        + len(tag).to_bytes(4, "big") + tag
        + len(message).to_bytes(8, "big") + message
        + len(randomness).to_bytes(4, "big") + randomness
    )


def commit(message: bytes, randomness: bytes,
           tag: bytes = b"default",
           digest_fn: DigestFn = _default_digest) -> bytes:
    """Hiding commitment. Raises ValueError when randomness is below
    the 256-bit floor — weak randomness silently destroys hiding."""
    if len(randomness) < MIN_RANDOMNESS_BYTES:
        raise ValueError(
            f"randomness must be >= {MIN_RANDOMNESS_BYTES} bytes "
            f"(256-bit floor for hiding), got {len(randomness)}")
    return digest_fn(_frame(tag, message, randomness))


def verify(message: bytes, randomness: bytes, commitment: bytes,
           tag: bytes = b"default",
           digest_fn: DigestFn = _default_digest) -> bool:
    """Constant-time recompute-and-compare. A tampered message,
    randomness, tag, or commitment returns False."""
    if len(randomness) < MIN_RANDOMNESS_BYTES:
        return False
    expected = commit(message, randomness, tag, digest_fn)
    return hmac.compare_digest(expected, commitment)


def find_second_opening(message: bytes, randomness: bytes,
                        alt_message: bytes, tag: bytes = b"default",
                        max_trials: int = 1 << 16) -> Tuple[bool, bytes]:
    """Demonstrative equivocation search: try to open alt_message to
    the SAME commitment by brute-forcing randomness. Returns
    (found, second_randomness). Over a 256-bit digest, success within
    a small trial budget is astronomically unlikely — this makes the
    binding intuition concrete, it does not prove it."""
    target = commit(message, randomness, tag)
    for i in range(max_trials):
        cand = i.to_bytes(MIN_RANDOMNESS_BYTES, "big")
        if commit(alt_message, cand, tag) == target:
            return True, cand
    return False, b""


OPEN_OBLIGATIONS: Tuple[str, ...] = (
    "in-circuit instantiation: replace/augment the digest with the "
    "approved Poseidon2 instance and mode ONCE the hash-instance/mode "
    "review closes (advisor standing finding) — never before",
    "QROM hiding analysis for the exact framing used here",
    "witness-hiding inside the KUN proof system (masking promotion): "
    "a separate, larger obligation — this module provides none",
    "key-commitment binding (Tier 2): a proof must name the "
    "encryption context it speaks under; design pending "
    "KUN-ADVISOR-REVIEW-4",
    "wire into a statement: nothing here touches any KUN wire or "
    "verifier path yet",
)


def report() -> str:
    lines = [
        "Confidential layer — hiding commitment prototype",
        "  scheme: hash-based, canonical framing, 256-bit randomness floor",
        "  binding: computational (hash collision resistance)",
        "  hiding: computational, random-oracle model (NOT statistical,",
        "          NOT Pedersen-style, NOT zero knowledge)",
        "  in-circuit hash: OPEN, gated on the hash-instance review",
        "  open obligations:",
    ]
    for ob in OPEN_OBLIGATIONS:
        lines.append(f"    - {ob}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
    m = b"medical-record-payload"
    r = hashlib.blake2b(b"demo-seed", digest_size=32).digest()
    c = commit(m, r)
    print(f"  commitment: {c.hex()[:32]}...")
    print(f"  verify honest: {verify(m, r, c)}")
    print(f"  verify tampered: {verify(m + b'x', r, c)}")
    found, _ = find_second_opening(m, r, b"forged-payload")
    print(f"  equivocation found in 2^1^ trials: {found} (expected False)")
    assert verify(m, r, c) and not verify(m + b"x", r, c) and not found
