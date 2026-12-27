"""KUN-10000 FRI: prove and verify over F(FP^768) with HARMOS-W30208.

n0 = 4096 evaluations, fold factor 2, 9 rounds to one value, q distinct queries.
Full elements are carried at every round (no coefficient-0 projection).
"""
from __future__ import annotations

from harmos.lib.kun import challenge_sites768 as CS
from harmos.lib.kun import ext_field768 as E
from harmos.lib.kun import fold768 as F
from harmos.lib.kun import merkle30208 as M
from harmos.lib.kun import profile_kun10000 as P
from harmos.lib.kun import wide_digest30208 as W

N0 = P.N0
Q = P.Q_PROOF


def _enc(e) -> bytes:
    return b"".join(int(c).to_bytes(4, "big") for c in e)


def leaf(e) -> bytes:
    return W.hash30208(P.LEAF_PREFIX + _enc(e), P.DEEP_DOMAIN)


def _alpha(roots, k) -> tuple:
    return CS.alpha(roots[-1], k)


def _indices(roots, n0, q) -> list:
    seed = W.hash30208(b"".join(roots), P.DEEP_DOMAIN)
    out, ctr = [], 0
    while len(out) < q:
        h = W.hash30208_prefix(seed + ctr.to_bytes(4, "big"), P.DEEP_DOMAIN, 8)
        v = int.from_bytes(h[:8], "big") % n0
        if v not in out:
            out.append(v)
        ctr += 1
    return out


def prove(vals, q=Q) -> dict:
    assert len(vals) == N0
    cur = list(vals)
    roots, levels, leaves_all = [], [], []
    while True:
        leaves = [leaf(e) for e in cur]
        tree = M.build(leaves)
        r = tree[-1][0]
        roots.append(r); levels.append(cur); leaves_all.append(tree)
        if len(cur) == 1:
            break
        cur = F.fold(cur, _alpha(roots, len(roots)), 2)
    idxs = _indices(roots, N0, q)
    queries = []
    for i in idxs:
        chain = []
        j = i
        for l in range(len(levels) - 1):
            j0 = j & ~1                      # canonical order: even index first
            pair = (levels[l][j0], levels[l][j0 + 1])
            pth = M.path_from(leaves_all[l], j0)   # O(log n) lookup in the prebuilt tree
            chain.append((j, pair, pth))
            j //= 2
        queries.append((i, chain))
    return {"roots": roots, "final": levels[-1][0], "queries": queries, "q": q}


def verify(proof) -> bool:
    roots, final, queries, q = proof["roots"], proof["final"], proof["queries"], proof["q"]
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
            count = N0 >> l
            j0 = j & ~1
            if expected is not None:
                # the value carried from the previous fold sits at index j in this level
                if expected != (v0 if (j % 2 == 0) else v1):
                    return False
            if not M.verify(roots[l], leaf(v0), j0, pth, count):
                return False
            if leaf(v1) != pth[0]:           # the sibling is the first path element
                return False
            a = _alpha(roots[:l + 1], l + 1)
            expected = F.fold([v0, v1], a, 2)[0]
            j //= 2
        if expected != final:
            return False
    return True
