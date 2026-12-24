# -*- coding: utf-8 -*-
"""KUN-FL Stage 1c-A: lifted plain FRI over F_{FP^34} values.

WHAT THIS IS
    The shipped plain FRI (``fri.py`` prove/verify) with the lifted primitive
    (``fri_ext``, Stage 1a/1b) substituted: values are 34-coefficient
    elements, leaves commit all 34 coefficients, the folding challenge comes
    from the v5 deep tag, and the verifier compares the folded value AS AN
    ELEMENT.

    Same geometry as the shipped plain path: rounds fold while
    ``len(layer) > 2``; index ``j`` pairs with ``j + half``; ``x = domain(ni)
    [idx % half]``; the FS seed binds roots + both final elements + n0 + q; a
    folded value must equal the next layer's ``v1`` or, on the last round, a
    final value.

WHAT THIS IS NOT
    Not wired: nothing in ``fri.py`` or ``batched_v4.py`` imports it, there is
    no wire format and no DEEP-QIR round-0/terminal extras (those are 1c-B
    rust mirror and 1c-C DEEP-QIR + wire). The shipped path is untouched, so
    the advisor gate keeps measuring the shipped paths (A12/D26 unchanged).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from harmos.lib.kun import ext_field34 as _ef
from harmos.lib.kun import fri as _F
from harmos.lib.kun import fri_ext as _X
from harmos.lib.kun.kun_digest import hash_digest as _hash_digest, DIGEST_BYTES

FP = _ef.FP
DEG = _ef.DEG
QUERY_PREFIX = b"kun/fri/deep/query/v5"
DIGEST_DOMAIN = _X.DIGEST_DOMAIN


def _be4(v: int) -> bytes:
    return int(v).to_bytes(4, "big")


def encode_elem(v) -> bytes:
    """Canonical 136-byte encoding (34 x u32 BE); bare ints are embedded."""
    e = _X.embed(v) if isinstance(v, int) else v
    return b"".join(int(c % FP).to_bytes(4, "big") for c in e)


def fs_alpha(round_index: int, root: bytes):
    """Folding challenge in F_{FP^34} from the v5 deep tag."""
    return _X.fs_alpha_ext34(round_index, root)


def query_seed(roots, finals, n0: int, q: int) -> bytes:
    """FS seed over roots + BOTH FINAL ELEMENTS + n0 + q (binds the query count)."""
    return _hash_digest(
        QUERY_PREFIX
        + b"".join(roots)
        + encode_elem(finals[0])
        + encode_elem(finals[1])
        + _be4(n0)
        + _be4(q),
        DIGEST_DOMAIN,
    )


def query_index(seed: bytes, t: int, n0: int) -> int:
    return int.from_bytes(_hash_digest(seed + _be4(t), DIGEST_DOMAIN), "big") % n0


def query_index_attempt(seed: bytes, t: int, n0: int, attempt: int) -> int:
    """Attempt `attempt` for query t. Attempt 0 is the bare draw (unchanged)."""
    if attempt == 0:
        return query_index(seed, t, n0)
    return int.from_bytes(
        _hash_digest(seed + _be4(t) + _be4(attempt), DIGEST_DOMAIN), "big") % n0


def query_indices(seed: bytes, q: int, n0: int) -> list:
    """Deterministic DISTINCT sampling: q pairwise-distinct indices from the seed.

    Two queries on the same position are the same test, so a collision silently
    reduces the number of independent openings and therefore the proximity term.
    The first non-colliding attempt is taken; both sides compute the same list.
    """
    if q > n0:
        raise ValueError("q (%d) exceeds the domain size (%d)" % (q, n0))
    taken = set()
    out = []
    for t in range(q):
        a = 0
        while True:
            j = query_index_attempt(seed, t, n0, a)
            if j not in taken:
                break
            a += 1
        taken.add(j)
        out.append(j)
    return out


def merkle_path(leaves, index: int):
    level = list(leaves)
    path = []
    i = index
    while len(level) > 1:
        path.append(level[i ^ 1])
        level = [_X.node_hash(level[k], level[k + 1]) for k in range(0, len(level), 2)]
        i //= 2
    return path


def merkle_verify(leaf: bytes, path, index: int, root: bytes) -> bool:
    h = leaf
    i = index
    for sib in path:
        h = _X.node_hash(h, sib) if i % 2 == 0 else _X.node_hash(sib, h)
        i //= 2
    return h == root


@dataclass
class QueryRoundExt:
    idx: int
    idx2: int
    v1: tuple
    v2: tuple
    path1: list = field(default_factory=list)
    path2: list = field(default_factory=list)


@dataclass
class FriProofExt:
    n0: int
    roots: list
    final_values: list
    queries: list


def _is_elem(e) -> bool:
    return isinstance(e, tuple) and len(e) == DEG


def prove_ext(evals, num_queries: int) -> FriProofExt:
    """Lifted plain prover: layer 0 values are base-field, everything after is an element."""
    n0 = len(evals)
    if n0 < 2 or n0 & (n0 - 1):
        raise ValueError("eval count must be a power of two >= 2; got %d" % n0)
    if num_queries < 1:
        raise ValueError("num_queries must be >= 1; got %d" % num_queries)
    for v in evals:
        if not 0 <= v < FP:
            raise ValueError("evaluation %r outside field" % (v,))

    cur = [_X.embed(v) for v in evals]
    roots, leaves_per_round, layers = [], [], []

    while len(cur) > 2:
        leaves = [_X.leaf_hash(v) for v in cur]
        root = _X.merkle_root(leaves)
        alpha = fs_alpha(len(roots), root)
        half = len(cur) // 2
        dom = _F.domain(len(cur))
        nxt = [_X.fold_ext(cur[j], cur[j + half], dom[j], alpha) for j in range(half)]
        roots.append(root)
        leaves_per_round.append(leaves)
        layers.append(list(cur))
        cur = nxt

    final_values = [cur[0], cur[1]]
    seed = query_seed(roots, final_values, n0, num_queries)

    queries = []
    _idxs = query_indices(seed, num_queries, n0)
    for t in range(num_queries):
        j = _idxs[t]
        chain = []
        for i, leaves in enumerate(leaves_per_round):
            ni = n0 >> i
            half = ni // 2
            idx2 = (j + half) % ni
            chain.append(QueryRoundExt(
                idx=j, idx2=idx2,
                v1=layers[i][j], v2=layers[i][idx2],
                path1=merkle_path(leaves, j), path2=merkle_path(leaves, idx2),
            ))
            j %= half
        queries.append(chain)

    return FriProofExt(n0=n0, roots=roots, final_values=final_values, queries=queries)


def verify_ext(proof: FriProofExt, min_queries: int | None = None) -> bool:
    """Lifted verifier: element equality on every fold, full-coefficient leaves."""
    from harmos.lib.kun.fri_config import QUERY_CAP as _QP_MAX
    if len(proof.queries) > _QP_MAX:
        return False
    if min_queries is not None and len(proof.queries) < min_queries:
        return False
    n0 = proof.n0
    if not isinstance(n0, int) or n0 < 2 or n0 & (n0 - 1):
        return False
    if len(proof.final_values) != 2 or not all(_is_elem(e) for e in proof.final_values):
        return False
    if any(len(r) != DIGEST_BYTES for r in proof.roots):
        return False

    R = len(proof.roots)
    seed = query_seed(proof.roots, proof.final_values, n0, len(proof.queries))

    _idxs = query_indices(seed, len(proof.queries), n0)
    for t, chain in enumerate(proof.queries):
        if len(chain) != R:
            return False
        expected = _idxs[t]
        for i, qr in enumerate(chain):
            ni = n0 >> i
            half = ni // 2
            if expected >= ni or qr.idx != expected:
                return False
            if qr.idx2 != (expected + half) % ni:
                return False
            if not (_is_elem(qr.v1) and _is_elem(qr.v2)):
                return False
            if not merkle_verify(_X.leaf_hash(qr.v1), qr.path1, qr.idx, proof.roots[i]):
                return False
            if not merkle_verify(_X.leaf_hash(qr.v2), qr.path2, qr.idx2, proof.roots[i]):
                return False
            alpha = fs_alpha(i, proof.roots[i])
            x = _F.domain(ni)[qr.idx % half]
            first, second = (qr.v1, qr.v2) if qr.idx < half else (qr.v2, qr.v1)
            predicted = _X.fold_ext(first, second, x, alpha)
            if i + 1 < R:
                nxt = chain[i + 1]
                if nxt.idx != qr.idx % half:
                    return False
                if nxt.v1 != predicted:
                    return False
            else:
                if proof.final_values[qr.idx % half] != predicted:
                    return False
            expected = qr.idx % half
    return True


def proof_size(proof: FriProofExt) -> dict:
    """Measured byte budget of an element-valued proof (values + Merkle paths)."""
    vals = 0
    paths = 0
    for chain in proof.queries:
        for qr in chain:
            vals += 2 * (4 * DEG)
            paths += sum(len(p) for p in qr.path1) + sum(len(p) for p in qr.path2)
    return {"value_bytes": vals, "path_bytes": paths, "total_bytes": vals + paths}
