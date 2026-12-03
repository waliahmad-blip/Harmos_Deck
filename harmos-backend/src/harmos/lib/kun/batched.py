"""B3-M2 — L1 multi-trace batched FRI (docs/DECISIONS/B3-RECURSION-DESIGN.md §4 L1).

T trace evaluation vectors share ONE Merkle tree (per-domain-point
multi-value leaves), ONE folding chain, ONE query set. The combining
challenge rho is transcript-derived (FS over the level-0 root), so the
scheme is seedless and anti-cherry-picking carries over from §89.12.
Mirror module: harmos-kun-rs/src/batched.rs — byte-identical serialization.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass

P = 2130706433  # KoalaBear: 2**31 - 2**24 + 1 (prime — trap bank)
TAG_LEAF0 = b"kun/batch/leaf0/v1\x00"
TAG_LEAFK = b"kun/batch/leafk/v1\x00"
SIDE_L, SIDE_R, SIDE_P = 0, 1, 2


def _h(*parts: bytes) -> bytes:
    return hashlib.sha512(b"".join(parts)).digest()


def _challenge(*parts: bytes) -> int:
    return int.from_bytes(_h(*parts)[:16], "big") % P


def _enc(x: int) -> bytes:
    return x.to_bytes(4, "little")


def _leaf0(payload: list[int]) -> bytes:
    return _h(TAG_LEAF0, b"".join(_enc(v) for v in payload))


def _leafk(v: int) -> bytes:
    return _h(TAG_LEAFK, _enc(v))


def merkle_levels(leaves: list[bytes]) -> list[list[bytes]]:
    levels = [list(leaves)]
    while len(levels[-1]) > 1:
        cur = levels[-1]
        nxt = [_h(cur[i], cur[i + 1]) for i in range(0, len(cur) - 1, 2)]
        if len(cur) % 2 == 1:
            nxt.append(cur[-1])  # promotion: odd node carried, never duplicated
        levels.append(nxt)
    return levels


def _auth_path(stack: list[list[bytes]], idx: int) -> list[tuple[int, bytes]]:
    entries: list[tuple[int, bytes]] = []
    for cur in stack:
        if len(cur) == 1:
            break
        if idx % 2 == 0:
            if idx + 1 < len(cur):
                entries.append((SIDE_R, cur[idx + 1]))
            else:
                entries.append((SIDE_P, cur[idx]))
        else:
            entries.append((SIDE_L, cur[idx - 1]))
        idx //= 2
    return entries


def _verify_path(leaf: bytes, entries: list[tuple[int, bytes]], root: bytes) -> bool:
    cur = leaf
    for side, sib in entries:
        if side == SIDE_L:
            cur = _h(sib, cur)
        elif side == SIDE_R:
            cur = _h(cur, sib)
        # SIDE_P: promotion — node carries unchanged
    return cur == root


def _fold(vals: list[int], alpha: int) -> list[int]:
    if len(vals) % 2:
        raise ValueError("fold requires even-length level")
    inv = (1 - alpha) % P
    return [(vals[i] * inv + vals[i + 1] * alpha) % P for i in range(0, len(vals), 2)]


def _query_indices(n0: int, q: int, transcript: bytes) -> list[int]:
    idxs: list[int] = []
    seen: set[int] = set()
    counter = 0
    while len(idxs) < q:
        dg = _h(transcript, counter.to_bytes(4, "big"))
        for i in range(0, 64, 4):
            v = int.from_bytes(dg[i:i + 4], "big") % n0
            if v not in seen:
                seen.add(v)
                idxs.append(v)
                if len(idxs) == q:
                    break
        counter += 1
    return idxs


@dataclass
class LevelQuery:
    a: int
    b: int
    path: list[tuple[int, bytes]]


@dataclass
class QueryProof:
    idx0: int
    payload_a: list[int]
    payload_b: list[int]
    path0: list[tuple[int, bytes]]
    levels: list[LevelQuery]


@dataclass
class BatchedProof:
    trace_count: int
    n0: int
    final_size: int
    q: int
    root0: bytes
    rho: int
    round_roots: list[bytes]
    final_values: list[int]
    queries: list[QueryProof]


def batched_prove(traces: list[list[int]], n0: int = 256, final_size: int = 16, q: int = 8) -> BatchedProof:
    T = len(traces)
    if T == 0:
        raise ValueError("no traces")
    if n0 & (n0 - 1) or n0 <= final_size or final_size & (final_size - 1):
        raise ValueError("domain sizes must be powers of two with n0 > final_size")
    for tr in traces:
        if len(tr) != n0:
            raise ValueError("trace length mismatch")
        if any(not (0 <= v < P) for v in tr):
            raise ValueError("element out of field")
    stack0 = merkle_levels([_leaf0([traces[t][i] for t in range(T)]) for i in range(n0)])
    root0 = stack0[-1][0]
    rho = _challenge(b"kun/batch/rho", root0)
    combined = [
        sum(pow(rho, t, P) * traces[t][i] for t in range(T)) % P
        for i in range(n0)
    ]
    val_levels = [combined]
    roots = [root0]
    stacks = [stack0]
    while len(val_levels[-1]) > final_size:
        k = len(roots) - 1
        alpha = _challenge(b"kun/batch/alpha", roots[-1], k.to_bytes(4, "big"))
        nxt = _fold(val_levels[-1], alpha)
        stk = merkle_levels([_leafk(v) for v in nxt])
        roots.append(stk[-1][0])
        val_levels.append(nxt)
        stacks.append(stk)
    r = len(roots) - 1
    final_values = list(val_levels[-1])
    transcript = b"".join(roots) + b"".join(_enc(v) for v in final_values)
    queries = []
    for idx0 in _query_indices(n0, q, transcript):
        i = idx0
        base = i & ~1
        payload_a = [traces[t][base] for t in range(T)]
        payload_b = [traces[t][base + 1] for t in range(T)]
        path0 = _auth_path(stacks[0], base)
        lqs = []
        for k in range(1, r):
            i >>= 1
            base_k = i & ~1
            lqs.append(LevelQuery(
                val_levels[k][base_k],
                val_levels[k][base_k + 1],
                _auth_path(stacks[k], base_k),
            ))
        queries.append(QueryProof(idx0, payload_a, payload_b, path0, lqs))
    return BatchedProof(T, n0, final_size, q, root0, rho, roots[1:], final_values, queries)


def batched_verify(pr: BatchedProof) -> tuple[bool, str]:
    T = pr.trace_count
    if len(pr.final_values) != pr.final_size:
        return False, "final_size"
    if any(not (0 <= v < P) for v in pr.final_values):
        return False, "final_range"
    if len(pr.queries) != pr.q:
        return False, "query_count"
    r = len(pr.round_roots)
    if _challenge(b"kun/batch/rho", pr.root0) != pr.rho:
        return False, "rho"
    roots = [pr.root0, *pr.round_roots]
    fin_stack = merkle_levels([_leafk(v) for v in pr.final_values])
    if fin_stack[-1][0] != roots[r]:
        return False, "final_root"
    alphas = [_challenge(b"kun/batch/alpha", roots[k], k.to_bytes(4, "big")) for k in range(r)]
    for qp in pr.queries:
        if not (0 <= qp.idx0 < pr.n0):
            return False, "idx_range"
        if len(qp.payload_a) != T or len(qp.payload_b) != T:
            return False, "payload_len"
        if len(qp.levels) + 1 != r:
            return False, "levels_len"
        if any(not (0 <= v < P) for v in qp.payload_a + qp.payload_b):
            return False, "payload_range"
        base0 = qp.idx0 & ~1
        la, lb = _leaf0(qp.payload_a), _leaf0(qp.payload_b)
        if not qp.path0 or qp.path0[0] != (SIDE_R, lb):
            return False, "sibling0"
        if not _verify_path(la, qp.path0, pr.root0):
            return False, "path0"

        def comb(payload: list[int]) -> int:
            acc, rpow = 0, 1
            for v in payload:
                acc = (acc + rpow * v) % P
                rpow = rpow * pr.rho % P
            return acc

        a, b = comb(qp.payload_a), comb(qp.payload_b)
        i = qp.idx0
        for k in range(r):
            if k >= 1:
                lq = qp.levels[k - 1]
                if not (0 <= lq.a < P) or not (0 <= lq.b < P):
                    return False, f"level_range{k}"
                if not lq.path or lq.path[0] != (SIDE_R, _leafk(lq.b)):
                    return False, f"sibling{k}"
                if not _verify_path(_leafk(lq.a), lq.path, roots[k]):
                    return False, f"path{k}"
                a, b = lq.a, lq.b
            expected = (a * ((1 - alphas[k]) % P) + b * alphas[k]) % P
            i >>= 1
            if k + 1 < r:
                nxt = qp.levels[k]
                val = nxt.a if i % 2 == 0 else nxt.b
            else:
                if i >= pr.final_size:
                    return False, "final_idx"
                val = pr.final_values[i]
            if expected != val:
                return False, f"fold{k}"
    return True, "ok"


def serialize(pr: BatchedProof) -> bytes:
    out = bytearray()
    out += pr.trace_count.to_bytes(4, "big")
    out += pr.n0.to_bytes(4, "big")
    out += pr.final_size.to_bytes(4, "big")
    out += pr.q.to_bytes(4, "big")
    out += pr.root0
    out += pr.rho.to_bytes(16, "big")
    out += len(pr.round_roots).to_bytes(4, "big")
    for rt in pr.round_roots:
        out += rt
    out += len(pr.final_values).to_bytes(4, "big")
    for v in pr.final_values:
        out += _enc(v)
    out += len(pr.queries).to_bytes(4, "big")
    for qp in pr.queries:
        out += qp.idx0.to_bytes(4, "big")
        for payload in (qp.payload_a, qp.payload_b):
            out += len(payload).to_bytes(4, "big")
            out += b"".join(_enc(v) for v in payload)
        out += len(qp.path0).to_bytes(4, "big")
        for side, sib in qp.path0:
            out += side.to_bytes(1, "big")
            out += sib
        out += len(qp.levels).to_bytes(4, "big")
        for lq in qp.levels:
            out += _enc(lq.a)
            out += _enc(lq.b)
            out += len(lq.path).to_bytes(4, "big")
            for side, sib in lq.path:
                out += side.to_bytes(1, "big")
                out += sib
    return bytes(out)
