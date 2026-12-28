"""KUN-20000 FRI: prove and verify over F(FP^1536) with HARMOS-W60160.

n0 = 8192 evaluations, fold factor 2, 13 rounds to one value, q distinct queries.
Full elements are carried at every round (no coefficient-0 projection).

This module is the REFERENCE. At full size it is not runnable in Python: one
hash60160 is about 1.7 s, so a single 8192-leaf tree is hours. The production
path is harmos-kun-rs/src/fri20000.rs. n0 and q are parameters so a small-scale
test can exercise the same code path.
"""
from __future__ import annotations

from harmos.lib.kun import challenge_sites1536 as CS
from harmos.lib.kun import ext_field1536 as E
from harmos.lib.kun import fold1536 as F
from harmos.lib.kun import merkle60160 as M
from harmos.lib.kun import profile_kun20000 as P
from harmos.lib.kun import wide_digest60160 as W

N0 = P.N0
Q = P.Q_PROOF


def _enc(e) -> bytes:
    return b"".join(int(c).to_bytes(4, "big") for c in e)


def leaf(e) -> bytes:
    return W.hash60160(P.LEAF_PREFIX + _enc(e), P.DEEP_DOMAIN)


def _alpha(roots, k) -> tuple:
    return CS.alpha(roots[-1], k)


def _indices(roots, n0, q) -> list:
    seed = W.hash60160(b"".join(roots), P.DEEP_DOMAIN)
    out, ctr = [], 0
    while len(out) < q:
        h = W.hash60160_prefix(seed + ctr.to_bytes(4, "big"), P.DEEP_DOMAIN, 8)
        v = int.from_bytes(h[:8], "big") % n0
        if v not in out:
            out.append(v)
        ctr += 1
    return out


def prove(vals, q=Q, n0=N0) -> dict:
    if len(vals) != n0:
        raise ValueError("prove needs exactly n0 evaluations")
    cur = list(vals)
    roots, levels, leaves_all = [], [], []
    while True:
        leaves = [leaf(e) for e in cur]
        tree = M.build(leaves)
        r = tree[-1][0]
        roots.append(r)
        levels.append(cur)
        leaves_all.append(tree)
        if len(cur) == 1:
            break
        cur = F.fold(cur, _alpha(roots, len(roots)), 2)
    idxs = _indices(roots, n0, q)
    queries = []
    for i in idxs:
        chain = []
        j = i
        for l in range(len(levels) - 1):
            j0 = j & ~1
            pair = (levels[l][j0], levels[l][j0 + 1])
            pth = M.path_from(leaves_all[l], j0)
            chain.append((j, pair, pth))
            j //= 2
        queries.append((i, chain))
    return {"roots": roots, "final": levels[-1][0], "queries": queries, "q": q, "n0": n0}


def verify(proof) -> bool:
    roots = proof["roots"]
    final = proof["final"]
    queries = proof["queries"]
    q = proof["q"]
    n0 = proof["n0"]
    if q != Q or len(queries) != Q:
        return False
    idxs = [i for i, _ in queries]
    if len(set(idxs)) != len(idxs):
        return False
    nlev = len(roots)
    for i, chain in queries:
        if len(chain) != nlev - 1:
            return False
        j = i
        expected = None
        for l in range(nlev - 1):
            idx, (v0, v1), pth = chain[l]
            if idx != j:
                return False
            count = n0 >> l
            j0 = j & ~1
            if expected is not None:
                if expected != (v0 if (j % 2 == 0) else v1):
                    return False
            if not M.verify(roots[l], leaf(v0), j0, pth, count):
                return False
            if leaf(v1) != pth[0]:
                return False
            a = _alpha(roots[:l + 1], l + 1)
            expected = F.fold([v0, v1], a, 2)[0]
            j //= 2
        if expected != final:
            return False
    return True
