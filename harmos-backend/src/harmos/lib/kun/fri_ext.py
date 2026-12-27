# -*- coding: utf-8 -*-
"""KUN-FL Stage 1a: the FRI fold/commit primitive over F_{FP^34}.

WHY
    Stage 0 (``dev/kun/kun_field_lift_baseline.json``, generated) measured
    that every wide challenge draw is CONSUMED at coefficient 0, so the
    effective alphabet is FP (31.585 bits) and the commit-phase fixed term is
    2^-10.0. The only fix is to lift the folded VALUE type into F_{FP^34}.

GOLDEN RULE OF THIS MODULE
    A folded value is a 34-coefficient element and is compared AS AN ELEMENT.
    No consumer may index ``[0]``. ``fold_accepts`` compares all 34 components.

SCOPE
    Primitive only. Nothing in fri.py or batched_v4.py imports this module, so
    no figure moves and gate D26 stays red until Stage 1b/1c wire it in.

DOMAIN SEPARATION
    Every constant is v5 and deep-specific: the deep layer no longer shares the
    batched alpha tag (``kun/batch/alpha/v4``) or the v4 digest domain.
"""
from __future__ import annotations

from harmos.lib.kun import ext_field34 as _ef
from harmos.lib.kun import challenge_sites as _cs
from harmos.lib.kun.kun_digest import hash_digest as _hash_digest

DEG = _ef.DEG
FP = _ef.FP
ZERO = _ef.ZERO
ONE = _ef.ONE

DIGEST_DOMAIN = b"kun/fri/deep/v5"
LEAF_PREFIX = b"kun/fri/deep/leaf/v5"
NODE_PREFIX = b"kun/fri/deep/node/v5"
TAG_ALPHA = b"kun/fri/deep/alpha/v5"


def embed(v) -> tuple:
    """Base-field value -> element of F_{FP^34}; elements pass through."""
    if not isinstance(v, int):
        return v
    e = [0] * DEG
    e[0] = v % FP
    return tuple(e)


def consumed_alphabet_bits() -> float:
    """The alphabet a checker of THIS primitive actually consumes."""
    import math
    return DEG * math.log2(FP)


def fs_alpha_ext34(round_index: int, root: bytes) -> tuple:
    """Deep folding challenge: 34 exact-uniform coefficients, own v5 tag."""
    return _cs._ext34_draw(TAG_ALPHA, root, int(round_index).to_bytes(4, "big"))


def fold_ext(v1, v2, x, alpha) -> tuple:
    """(f(x)+f(-x))/2 + alpha*(f(x)-f(-x))/(2x) over F_{FP^34}. Returns an ELEMENT."""
    a = embed(v1)
    b = embed(v2)
    xx = embed(x)
    s = _ef.mul(_ef.add(a, b), _ef.inv(embed(2)))
    d = _ef.mul(_ef.sub(a, b), _ef.inv(_ef.mul(embed(2), xx)))
    return _ef.add(s, _ef.mul(alpha, d))


def fold_residual(v1, v2, x, alpha, claimed):
    """Element-valued residual; the lifted check is 'residual == ZERO'."""
    return _ef.sub(fold_ext(v1, v2, x, alpha), embed(claimed))


def fold_accepts(v1, v2, x, alpha, claimed) -> bool:
    """The lifted verifier equality: ALL 34 components must match."""
    return fold_residual(v1, v2, x, alpha, claimed) == ZERO


def leaf_payload(v) -> bytes:
    """Canonical leaf bytes: prefix + 34 x u32 BE (136 payload bytes)."""
    e = embed(v)
    return LEAF_PREFIX + b"".join(int(c % FP).to_bytes(4, "big") for c in e)


def leaf_hash(v) -> bytes:
    return _hash_digest(leaf_payload(v), DIGEST_DOMAIN)


def node_hash(left: bytes, right: bytes) -> bytes:
    return _hash_digest(NODE_PREFIX + left + right, DIGEST_DOMAIN)


def merkle_root(leaves) -> bytes:
    level = list(leaves)
    while len(level) > 1:
        level = [node_hash(level[i], level[i + 1]) for i in range(0, len(level), 2)]
    return level[0]
