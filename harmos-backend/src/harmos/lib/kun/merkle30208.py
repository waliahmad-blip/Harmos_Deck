"""KUN-10000 Merkle layer over HARMOS-W30208: 3776-byte leaves and nodes.

leaf(v)      = hash30208(LEAF_PREFIX || be4(v), DEEP_DOMAIN)
node(l, r)   = hash30208(NODE_PREFIX || l || r, DEEP_DOMAIN)
Prefixes come from profile_kun2000 and are DISJOINT from the legacy ones.
"""
from __future__ import annotations

from harmos.lib.kun import profile_kun10000 as P
from harmos.lib.kun import wide_digest30208 as W

OUT = W.OUT_BYTES          # 768
DEEP = P.DEEP_DOMAIN


def leaf(v: int) -> bytes:
    return W.hash30208(P.LEAF_PREFIX + int(v).to_bytes(4, "big"), DEEP)


def node(l: bytes, r: bytes) -> bytes:
    if len(l) != OUT or len(r) != OUT:
        raise ValueError("node requires two %d-byte children" % OUT)
    return W.hash30208(P.NODE_PREFIX + l + r, DEEP)


def root(leaves: list[bytes]) -> bytes:
    if not leaves:
        raise ValueError("empty tree has no root in this profile")
    level = list(leaves)
    while len(level) > 1:
        if len(level) % 2:
            raise ValueError("odd level: this profile promotes nothing silently")
        level = [node(level[i], level[i + 1]) for i in range(0, len(level), 2)]
    return level[0]


def path(leaves: list[bytes], index: int) -> list[bytes]:
    p = []
    level = list(leaves)
    i = index
    while len(level) > 1:
        p.append(level[i ^ 1])
        level = [node(level[j], level[j + 1]) for j in range(0, len(level), 2)]
        i //= 2
    return p


def verify(root_hex: bytes, leaf: bytes, index: int, path_: list[bytes], count: int) -> bool:
    if count < 1 or count & (count - 1):
        return False
    if index < 0 or index >= count:
        return False
    h = leaf
    i = index
    for sib in path_:
        h = node(sib, h) if i & 1 else node(h, sib)
        i >>= 1
    return h == root_hex


def build(leaves) -> list:
    """All hash levels of the tree, computed ONCE (paths become O(log n) lookups)."""
    levels = [list(leaves)]
    cur = list(leaves)
    while len(cur) > 1:
        cur = [node(cur[i], cur[i + 1]) for i in range(0, len(cur), 2)]
        levels.append(cur)
    return levels


def path_from(levels, index) -> list:
    p = []
    i = index
    for lvl in levels[:-1]:
        p.append(lvl[i ^ 1])
        i //= 2
    return p


def build(leaves):
    """All hash levels of the tree, computed ONCE (paths become O(log n) lookups)."""
    levels = [list(leaves)]
    cur = list(leaves)
    while len(cur) > 1:
        cur = [node(cur[i], cur[i + 1]) for i in range(0, len(cur), 2)]
        levels.append(cur)
    return levels


def path_from(levels, index):
    p = []
    i = index
    for lvl in levels[:-1]:
        p.append(lvl[i ^ 1])
        i //= 2
    return p
