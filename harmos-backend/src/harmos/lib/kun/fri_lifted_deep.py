# -*- coding: utf-8 -*-
"""KUN-FL Stage 1c-C: lifted DEEP-QIR FRI over F_{FP^34} values.

Mirrors the shipped deep path (``fri.py`` prove_deep / verify_deep) with the
lifted primitive substituted. Every load-bearing check is preserved:

  * statement re-derivation: the round-0 opening must equal the committed LDE
    leaf AND f(z) for the unique degree-<n0 interpolant of ``deep_evals``;
  * D_s terminal binding: ``final_values[k] == horner(coeffs, dom_s[k])`` and
    the terminal Merkle root matches;
  * folded-column constancy: all ``folded_values`` equal, committed under
    ``roots[-2]``, plus the per-query terminal equality ``qr.v1 == qr.v2``;
  * FS index derivation bound to statement_root + all roots + final_values +
    n0 + m + q, and ``min_queries`` enforcement.

Value type: every committed layer, every opening and the folded column are
34-coefficient ELEMENTS; only the statement-side objects (``deep_evals`` and
``final_values``, both evaluations of the statement polynomial) stay in FP.

Not wired: nothing in fri.py or batched_v4.py imports this module, and the
advisor gate keeps measuring the shipped paths (A12/D26 unchanged, D26 red).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from harmos.lib.kun import ext_field34 as _ef
from harmos.lib.kun import fri as _F
from harmos.lib.kun import fri_ext as _X
from harmos.lib.kun import fri_lifted as _L
from harmos.lib.kun.kun_digest import hash_digest as _hash_digest, DIGEST_BYTES

FP = _ef.FP
DEG = _ef.DEG
DIGEST_DOMAIN = _X.DIGEST_DOMAIN
DEEP_SEED_PREFIX = b"kun/fri/deep/seed/v5"
DEEP_STATEMENT_PREFIX = b"kun/fri/deep/statement/v5"


def _be4(v: int) -> bytes:
    return int(v).to_bytes(4, "big")


def _elem(v):
    return _X.embed(v) if isinstance(v, int) else v


def _is_elem(e) -> bool:
    return isinstance(e, tuple) and len(e) == DEG


def _leaf(v) -> bytes:
    return _X.leaf_hash(_elem(v))


def deep_statement_commitment_ext(evals) -> bytes:
    """External statement commitment over the base-domain evals (lifted, DIGEST_BYTES long)."""
    return _hash_digest(
        DEEP_STATEMENT_PREFIX + b"".join(_leaf(int(v)) for v in evals),
        DIGEST_DOMAIN,
    )


@dataclass
class DeepQueryRound:
    idx: int
    idx2: int
    v1: tuple
    v2: tuple
    path1: list = field(default_factory=list)
    path2: list = field(default_factory=list)


@dataclass
class DeepProofExt:
    n0: int
    deep_s: int
    roots: list
    final_values: list
    queries: list
    deep_evals: tuple
    deep_statement: bytes
    folded_values: tuple


def _merkle_ok(root: bytes, leaf: bytes, index: int, path, count: int) -> bool:
    if count < 2 or count & (count - 1) != 0 or index >= count:
        return False
    if len(path) != count.bit_length() - 1:
        return False
    return _L.merkle_verify(leaf, path, index, root)


def _seed(statement_root, roots, final_values, n0: int, m: int, q: int) -> bytes:
    return _hash_digest(
        DEEP_SEED_PREFIX
        + (statement_root or b"")
        + b"".join(roots)
        + b"".join(_be4(v) for v in final_values)
        + _be4(n0)
        + _be4(m)
        + _be4(q),
        DIGEST_DOMAIN,
    )


def _index(seed: bytes, t: int, m: int) -> int:
    return int.from_bytes(_hash_digest(seed + _be4(t), DIGEST_DOMAIN), "big") % m


def _index_attempt(seed: bytes, t: int, m: int, attempt: int) -> int:
    """Attempt `attempt` for query t. Attempt 0 is the bare draw (unchanged)."""
    if attempt == 0:
        return _index(seed, t, m)
    return int.from_bytes(
        _hash_digest(seed + _be4(t) + _be4(attempt), DIGEST_DOMAIN), "big") % m


def _indices(seed: bytes, q: int, m: int) -> list:
    """Deterministic DISTINCT sampling over the deep domain of size m."""
    if q > m:
        raise ValueError("q (%d) exceeds the deep domain size (%d)" % (q, m))
    taken = set()
    out = []
    for t in range(q):
        a = 0
        while True:
            j = _index_attempt(seed, t, m, a)
            if j not in taken:
                break
            a += 1
        taken.add(j)
        out.append(j)
    return out


def prove_deep_ext(evals, num_queries: int, s: int = 16,
                   statement_root: bytes | None = None) -> DeepProofExt:
    n0 = len(evals)
    if n0 < 2 or n0 & (n0 - 1) != 0:
        raise ValueError("eval count must be a power of two >= 2; got %d" % n0)
    if s < 2 or s & (s - 1) != 0:
        raise ValueError("deep blowup s must be a power of two >= 2; got %d" % s)
    if num_queries < 1:
        raise ValueError("num_queries must be >= 1")
    for v in evals:
        if not 0 <= v < FP:
            raise ValueError("evaluation outside field")
    if statement_root is not None:
        if len(statement_root) != DIGEST_BYTES:
            raise ValueError("statement_root must be %d bytes; got %d" % (DIGEST_BYTES, len(statement_root)))
        if deep_statement_commitment_ext(evals) != statement_root:
            raise ValueError("statement_root does not match the statement commitment")

    m = s * n0
    coeffs = _F._lagrange_coeffs(list(evals), n0)
    dom_e = _F.domain(m)
    cur = [_elem(_F._horner(coeffs, w)) for w in dom_e]
    leaves = [_X.leaf_hash(v) for v in cur]
    roots = [_X.merkle_root(leaves)]
    leaves_per_round = [leaves]
    layers = [list(cur)]

    while len(cur) > s:
        i = len(roots)
        alpha = _X.fs_alpha_ext34(i, roots[-1])
        half = len(cur) // 2
        dom = _F.domain(len(cur))
        nxt = [_X.fold_ext(cur[j], cur[j + half], dom[j], alpha) for j in range(half)]
        leaves = [_X.leaf_hash(v) for v in nxt]
        roots.append(_X.merkle_root(leaves))
        leaves_per_round.append(leaves)
        layers.append(list(nxt))
        cur = nxt

    dom_s = _F.domain(s)
    final_values = [_F._horner(coeffs, w) for w in dom_s]
    roots.append(_X.merkle_root([_leaf(v) for v in final_values]))
    folded_values = tuple(cur)

    seed = _seed(statement_root, roots, final_values, n0, m, num_queries)
    queries = []
    _idxs = _indices(seed, num_queries, m)
    for t in range(num_queries):
        j = _idxs[t]
        chain = []
        for i, lv in enumerate(leaves_per_round):
            ni = m >> i
            half = ni // 2
            idx2 = (j + half) % ni
            chain.append(DeepQueryRound(
                idx=j, idx2=idx2,
                v1=layers[i][j], v2=layers[i][idx2],
                path1=_L.merkle_path(lv, j), path2=_L.merkle_path(lv, idx2),
            ))
            j %= half
        queries.append(chain)

    return DeepProofExt(
        n0=n0, deep_s=s, roots=roots, final_values=final_values, queries=queries,
        deep_evals=tuple(int(v) for v in evals),
        deep_statement=statement_root or b"",
        folded_values=folded_values,
    )


def verify_deep_ext(proof: DeepProofExt, min_queries: int | None = None,
                    statement_root: bytes | None = None) -> bool:
    s = proof.deep_s
    if not isinstance(s, int) or s < 2 or s & (s - 1) != 0:
        return False
    n0 = proof.n0
    if not isinstance(n0, int) or n0 < 2 or n0 & (n0 - 1) != 0:
        return False
    m = s * n0
    if len(proof.deep_evals) != n0 or len(proof.final_values) != s:
        return False
    if len(proof.folded_values) != s or not all(_is_elem(e) for e in proof.folded_values):
        return False
    for v in proof.deep_evals:
        if not 0 <= v < FP:
            return False
    for v in proof.final_values:
        if not 0 <= v < FP:
            return False
    if statement_root is not None:
        if len(statement_root) != DIGEST_BYTES or proof.deep_statement != statement_root:
            return False
        if deep_statement_commitment_ext(list(proof.deep_evals)) != statement_root:
            return False
    elif proof.deep_statement:
        return False

    fold_rounds = m.bit_length() - s.bit_length() + 1
    if len(proof.roots) != fold_rounds + 1:
        return False
    q = len(proof.queries)
    from harmos.lib.kun.fri_config import QUERY_CAP as _QP_MAX
    if q > _QP_MAX:
        return False
    if q < 1 or (min_queries is not None and q < min_queries):
        return False

    coeffs = _F._lagrange_coeffs(list(proof.deep_evals), n0)
    dom_e = _F.domain(m)
    dom_s = _F.domain(s)

    for k in range(s):
        if _F._horner(coeffs, dom_s[k]) != proof.final_values[k]:
            return False
    if _X.merkle_root([_leaf(v) for v in proof.final_values]) != proof.roots[-1]:
        return False
    if any(v != proof.folded_values[0] for v in proof.folded_values):
        return False
    if _X.merkle_root([_leaf(v) for v in proof.folded_values]) != proof.roots[-2]:
        return False

    seed = _seed(statement_root, proof.roots, proof.final_values, n0, m, q)

    _idxs = _indices(seed, len(proof.queries), m)
    for t, chain in enumerate(proof.queries):
        if len(chain) != fold_rounds:
            return False
        z = _idxs[t]
        qr0 = chain[0]
        if qr0.idx != z or qr0.idx2 != (z + m // 2) % m:
            return False
        if not _is_elem(qr0.v1) or not _is_elem(qr0.v2):
            return False
        if not _merkle_ok(proof.roots[0], _leaf(qr0.v1), z, qr0.path1, m):
            return False
        if qr0.v1 != _elem(_F._horner(coeffs, dom_e[z])):
            return False
        if not _merkle_ok(proof.roots[0], _leaf(qr0.v2), qr0.idx2, qr0.path2, m):
            return False
        if qr0.v2 != _elem(_F._horner(coeffs, dom_e[qr0.idx2])):
            return False

    for chain in proof.queries:
        if len(chain) != fold_rounds:
            return False
        for i, qr in enumerate(chain):
            ni = m >> i
            half = ni // 2
            if qr.idx >= ni or qr.idx2 != (qr.idx + half) % ni:
                return False
            if not _is_elem(qr.v1) or not _is_elem(qr.v2):
                return False
            if i > 0:
                if not _merkle_ok(proof.roots[i], _leaf(qr.v1), qr.idx, qr.path1, ni):
                    return False
                if not _merkle_ok(proof.roots[i], _leaf(qr.v2), qr.idx2, qr.path2, ni):
                    return False
            x = _F.domain(ni)[qr.idx % half]
            alpha = _X.fs_alpha_ext34(i + 1, proof.roots[i])
            first, second = (qr.v1, qr.v2) if qr.idx < half else (qr.v2, qr.v1)
            predicted = _X.fold_ext(first, second, x, alpha)
            if i + 1 < len(chain):
                if chain[i + 1].idx != qr.idx % half:
                    return False
                if chain[i + 1].v1 != predicted:
                    return False
            else:
                if qr.v1 != qr.v2:
                    return False
    return True


def proof_size(proof: DeepProofExt) -> dict:
    vals = 0
    paths = 0
    for chain in proof.queries:
        for qr in chain:
            vals += 2 * (4 * DEG)
            paths += sum(len(p) for p in qr.path1) + sum(len(p) for p in qr.path2)
    return {"value_bytes": vals, "path_bytes": paths, "total_bytes": vals + paths}
