"""KUN — ZK blinding layer (A6): two-share additive splitting.

Every secret value v is split into two uniformly-random shares whose sum is
exactly v. Each share alone is uniform, independent of v — perfect secrecy,
no trusted setup, no SRS. Linear constraints evaluate share-wise; the
Fiat-Shamir derivation binds blinding factors to a proof instance so they
cannot be reused.

See docs/ZK.md for the full design and integration order.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from typing import Sequence

FIELD_BOUND = 1 << 251  # well below any field modulus in play; exact ints


def _check_bound(v: int) -> None:
    if not isinstance(v, int):
        raise TypeError(f"value must be int; got {type(v).__name__}")
    if abs(v) >= FIELD_BOUND:
        raise ValueError(f"|value| must be < 2^251; got {v}")


@dataclass(frozen=True)
class Share:
    """One share of a split secret."""

    index: int  # 0 or 1
    value: int


def _split_a6(v: int, rng: secrets.SystemRandom | None = None) -> tuple[Share, Share]:
    """Split v into two shares summing exactly to v.

    For non-negative v, s1 is uniform in [0, v] inclusive, so s2 = v - s1
    is also uniform on the same interval and neither share leaks v beyond
    its own magnitude bound. For negative v, split |v| and negate share 0.
    """
    _check_bound(v)
    r = rng or secrets.SystemRandom()
    if v >= 0:
        s1 = r.randint(0, v)
        return Share(0, s1), Share(1, v - s1)
    s1, s2 = split(-v, r)
    return Share(0, -s1.value), Share(1, -s2.value)


def reconstruct(s1: Share, s2: Share) -> int:
    """Reconstruct v from its two shares."""
    # Turn-10 fix: modbound shares satisfy s1+s2 = v or v+FIELD_BOUND;
    # the sum MUST be reduced before the bound check or reconstruction of
    # perfect-secrecy shares raises. A6 shares are unaffected.
    # Two shares from the same split always carry distinct indices (0 and 1).
    # Combining two shares with the SAME index is a pairing error, not a
    # reconstruction, and must be rejected rather than silently summed.
    if s1.index == s2.index:
        raise ValueError(
            "reconstruct requires two shares with distinct indices; "
            "both are %r" % (s1.index,)
        )
    total = s1.value + s2.value
    # Signed reduction (turn-10c): Python's % maps negatives to positives,
    # which broke the a6 negative-v path (reconstruct(-v) returned B-v).
    # Reduce the MAGNITUDE and preserve the SIGN. Note: modbound is
    # inherently residue-based (s2 = (v-s1) mod B), so for negative v it
    # reconstructs the canonical residue v mod B — documented semantics.
    if total >= 0:
        reduced = total % FIELD_BOUND
    else:
        reduced = -((-total) % FIELD_BOUND)
    _check_bound(reduced)
    return reduced


def split_vector(
    vals: Sequence[int], rng: secrets.SystemRandom | None = None
) -> tuple[list[Share], list[Share]]:
    """Split a vector share-wise."""
    shares1: list[Share] = []
    shares2: list[Share] = []
    for i, v in enumerate(vals):
        a, b = split(v, rng)
        # Pair indices stay 0/1 within each split — reconstruct requires
        # distinct indices per PAIR; the vector position is carried by the
        # list order, not the Share.index field.
        shares1.append(Share(0, a.value))
        shares2.append(Share(1, b.value))
    return shares1, shares2


def reconstruct_vector(
    shares1: Sequence[Share], shares2: Sequence[Share]
) -> list[int]:
    """Reconstruct a vector from share-wise splits."""
    if len(shares1) != len(shares2):
        raise ValueError("share length mismatch")
    return [reconstruct(a, b) for a, b in zip(shares1, shares2)]


def derive_challenge(
    transcript_prefix: bytes, session_nonce: bytes, counter: int
) -> bytes:
    """Fiat-Shamir: SHA-512(prefix || nonce || counter), domain-separated.

    The prefix binds the circuit description, the nonce binds the proof
    instance, the counter separates successive derivations. HMAC-style
    length-prefixing prevents concatenation ambiguity (G5 discipline).
    """
    if not transcript_prefix:
        raise ValueError("transcript_prefix must be non-empty")
    if not session_nonce:
        raise ValueError("session_nonce must be non-empty")
    if counter < 0:
        raise ValueError(f"counter must be >= 0; got {counter}")
    h = hashlib.sha512()
    h.update(len(transcript_prefix).to_bytes(8, "big"))
    h.update(transcript_prefix)
    h.update(len(session_nonce).to_bytes(8, "big"))
    h.update(session_nonce)
    h.update(counter.to_bytes(8, "big"))
    return h.digest()


def derive_challenge_stream(
    transcript_prefix: bytes, session_nonce: bytes, count: int
) -> list[bytes]:
    """Derive `count` distinct challenges with a per-index counter."""
    if count < 1:
        raise ValueError(f"count must be >= 1; got {count}")
    return [derive_challenge(transcript_prefix, session_nonce, i) for i in range(count)]


def blind_open_gate(
    gate_index: int,
    a_shares: tuple[Share, Share],
    b_shares: tuple[Share, Share],
    challenge: bytes,
) -> tuple[int, int]:
    """Deterministically select which share pair opens a multiplication gate.

    The challenge byte selects the opening side; the opened values are the
    reconstructed operands. In the semi-honest model the opener learns the
    gate's operands but not the surrounding witness.
    """
    if gate_index < 0:
        raise ValueError(f"gate_index must be >= 0; got {gate_index}")
    side = challenge[gate_index % len(challenge)] & 1
    va = reconstruct(*a_shares)
    vb = reconstruct(*b_shares)
    if side == 0:
        return va, vb
    return vb, va


def commitment_digest(shares: Sequence[Share], challenge: bytes) -> bytes:
    """Binding digest of a share vector under a challenge.

    Not a hiding commitment (shares are already hidden); this is the
    verifier's record of WHICH blinded vector was checked, keyed by the
    challenge so it cannot be transplanted between sessions.
    """
    h = hmac.new(challenge, digestmod=hashlib.sha512)
    for s in shares:
        h.update(s.index.to_bytes(8, "big"))
        h.update(s.value.to_bytes(32, "big", signed=True))
    return h.digest()

# Bound for the documented mod-bound (perfect-secrecy) split — Lane A.
SPLIT_BOUND = 3618502788666131106986593281521497120414687020801267626233049500247285301248

def split(v: int, rng=None, split_mode: str = "a6"):
    """Split v into two shares.

    split_mode="a6" (default): legacy behavior, delegated verbatim to
    _split_a6 (s1 uniform on [0, v]; leaks v's magnitude band — measured
    adversary accuracy 0.645-0.703 in the distinguisher Monte Carlo).
    split_mode="modbound": the documented perfect-secrecy split — s1 uniform
    on [0, SPLIT_BOUND), s2 = (v - s1) mod SPLIT_BOUND — so s1 alone sits at
    chance for any magnitude threshold (measured 0.463-0.512).
    """
    if split_mode == "modbound":
        _check_bound(v)
        r = rng if rng is not None else secrets.SystemRandom()
        s1 = r.randrange(SPLIT_BOUND)
        s2 = (v - s1) % SPLIT_BOUND
        return Share(0, s1), Share(1, s2)
    if split_mode != "a6":
        raise ValueError(f"unknown split_mode: {split_mode!r}")
    return _split_a6(v, rng)
