# -*- coding: utf-8 -*-
"""KUN-FL Stage 2-A: lifted batched v4 over F_{FP^34} (self-contained, not wired).

Mirror of ``batched_v4.py`` (prover + verifier, same geometry, same rejection
reasons) with the LIFTED algebra:

  * ``_combine`` / ``_fold`` return the FULL element, never ``acc[0]``;
  * ``rho`` is carried in the proof as a FULL element (the shipped path stores
    ``rho[0]``, i.e. a projection);
  * ``_leafk`` commits all 34 coefficients (136-byte payload, v5 tag);
  * every comparison in the verifier is element equality.

Draws use v5 tags so nothing can collide with the shipped v4 challenges.

NOT WIRED: nothing in fri.py or batched_v4.py imports this module; the shipped
path is untouched, so the advisor gate keeps measuring the shipped paths and D26
stays RED until the flip.

STRUCTURE NOTE (inherited verbatim from the shipped design, NOT changed here):
query indices are carried in the proof and checked for range and distinctness;
the sampling derivation from the transcript is not re-derived by the verifier
there either. This is recorded, not fixed, by this stage.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from harmos.lib.kun import challenge_sites as _cs
from harmos.lib.kun import ext_field34 as _ef
from harmos.lib.kun.kun_digest import hash_digest, DIGEST_BYTES

P = _ef.FP
DEG = _ef.DEG

TAG_ALPHA = b"kun/batch/alpha/v5"
TAG_RHO = b"kun/batch/rho/v5"
TAG_LEAF0 = b"kun/batch/v5/leaf0"
TAG_LEAFK = b"kun/batch/v5/leafk"
HASH_DOMAIN = b"kun/batch/v5"
SIDE_L, SIDE_R, SIDE_P = 0, 1, 2


def _h(*parts: bytes) -> bytes:
    return hash_digest(b"".join(parts), HASH_DOMAIN)


def _be4(v: int) -> bytes:
    return int(v).to_bytes(4, "big")


def _embed(v):
    if not isinstance(v, int):
        return v
    e = [0] * DEG
    e[0] = v % P
    return tuple(e)


def _is_elem(e) -> bool:
    return isinstance(e, tuple) and len(e) == DEG and all(0 <= c < P for c in e)


def encode_elem(v) -> bytes:
    """Canonical 136-byte payload for a leaf (34 x u32 BE)."""
    e = _embed(v)
    return b"".join(int(c % P).to_bytes(4, "big") for c in e)


def draw_alpha(root: bytes, k: int) -> tuple:
    return _cs._ext34_draw(TAG_ALPHA, root, _be4(k))


def draw_rho(root0: bytes, idx0: int | None = None) -> tuple:
    if idx0 is None:
        return _cs._ext34_draw(TAG_RHO, root0)
    return _cs._ext34_draw(TAG_RHO, root0, _be4(idx0))


def _leaf0(payload) -> bytes:
    """Statement-side leaf: the raw base-field traces at one position."""
    return _h(TAG_LEAF0, b"".join(_be4(v) for v in payload))


def _leafk(v) -> bytes:
    return _h(TAG_LEAFK, encode_elem(v))


def merkle_levels(leaves) -> list:
    levels = [list(leaves)]
    while len(levels[-1]) > 1:
        cur = levels[-1]
        nxt = [_h(cur[i], cur[i + 1]) for i in range(0, len(cur) - 1, 2)]
        if len(cur) % 2 == 1:
            nxt.append(cur[-1])
        levels.append(nxt)
    return levels


def _range_path(stack, base: int, span: int):
    if span < 1 or span & (span - 1):
        raise ValueError("span must be a power of two")
    if base % span:
        raise ValueError("base must be aligned to span")
    level = span.bit_length() - 1
    pos = base >> level
    entries = []
    for cur in stack[level:]:
        if len(cur) == 1:
            break
        if pos % 2 == 0:
            if pos + 1 < len(cur):
                entries.append((SIDE_R, cur[pos + 1]))
            else:
                entries.append((SIDE_P, cur[pos]))
        else:
            entries.append((SIDE_L, cur[pos - 1]))
        pos >>= 1
    return entries


def _verify_range(subtree, entries, root) -> bool:
    cur = list(subtree)
    while len(cur) > 1:
        nxt = [_h(cur[i], cur[i + 1]) for i in range(0, len(cur) - 1, 2)]
        if len(cur) % 2 == 1:
            nxt.append(cur[-1])
        cur = nxt
    node = cur[0]
    for side, sib in entries:
        if side == SIDE_L:
            node = _h(sib, node)
        elif side == SIDE_R:
            node = _h(node, sib)
        elif side == SIDE_P:
            pass
        else:
            return False
    return node == root


def _combine(rho, payload):
    """Lifted combine: sum(payload[j] * rho^j) as a FULL ELEMENT."""
    acc = _ef.ZERO
    rpow = _ef.ONE
    for v in payload:
        acc = _ef.add(acc, _ef.mul(rpow, _embed(v)))
        rpow = _ef.mul(rpow, rho)
    return acc


def _fold(vals, alpha, f):
    """Lifted fold: per group, sum(vals[j] * alpha^j) as a FULL ELEMENT."""
    if len(vals) % f:
        raise ValueError("fold requires level length divisible by fold factor")
    out = []
    for i in range(0, len(vals), f):
        acc = _ef.ZERO
        apow = _ef.ONE
        for j in range(f):
            acc = _ef.add(acc, _ef.mul(apow, _embed(vals[i + j])))
            apow = _ef.mul(apow, alpha)
        out.append(acc)
    return out


def _query_indices(n0: int, q: int, transcript: bytes):
    if q < 1:
        raise ValueError("q must be >= 1")
    if q > n0:
        raise ValueError("q must not exceed n0: distinct query indices are required")
    idxs = []
    seen = set()
    counter = 0
    while len(idxs) < q:
        dg = _h(transcript, _be4(counter))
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
    values: list
    path: list


@dataclass
class QueryProof:
    idx0: int
    group0: list
    path0: list
    levels: list
    chain_roots: list = field(default_factory=list)
    last_level: list = field(default_factory=list)
    terminal_values: list = field(default_factory=list)


@dataclass
class BatchedProofV4Lifted:
    trace_count: int
    n0: int
    final_size: int
    q: int
    fold_factor: int
    root0: bytes
    rho: tuple
    round_roots: list
    final_values: list
    queries: list


def _decompose(n0, final_size, f):
    if f < 2 or f & (f - 1):
        raise ValueError("fold_factor must be a power of two >= 2")
    if n0 & (n0 - 1) or final_size & (final_size - 1) or n0 <= final_size:
        raise ValueError("domain sizes must be powers of two with n0 > final_size")
    x, r = n0 // final_size, 0
    while x > 1:
        if x % f:
            raise ValueError("n0/final_size must be a power of fold_factor")
        x //= f
        r += 1
    if x != 1 or r < 2:
        raise ValueError("domain does not decompose under fold_factor (r >= 2 required)")
    return r


def batched_prove_v4_lifted(traces, n0=64, final_size=8, q=2, fold_factor=2):
    if q < 1:
        raise ValueError("q must be >= 1")
    if q > n0:
        raise ValueError("q must not exceed n0")
    T = len(traces)
    f = fold_factor
    if T == 0:
        raise ValueError("no traces")
    r = _decompose(n0, final_size, f)
    for tr in traces:
        if len(tr) != n0:
            raise ValueError("trace length mismatch")
        if any(not (0 <= v < P) for v in tr):
            raise ValueError("element out of field")

    stack0 = merkle_levels([_leaf0([traces[t][i] for t in range(T)]) for i in range(n0)])
    root0 = stack0[-1][0]
    rho = draw_rho(root0)
    combined = [_combine(rho, [traces[t][i] for t in range(T)]) for i in range(n0)]
    val_levels = [combined]
    roots = [root0]
    stacks = [stack0]
    while len(val_levels[-1]) > final_size:
        k = len(roots) - 1
        alpha = draw_alpha(roots[-1], k)
        nxt = _fold(val_levels[-1], alpha, f)
        stk = merkle_levels([_leafk(v) for v in nxt])
        roots.append(stk[-1][0])
        val_levels.append(nxt)
        stacks.append(stk)
    final_values = list(val_levels[-1])
    transcript = b"".join(roots) + b"".join(encode_elem(v) for v in final_values)

    queries = []
    for idx0 in _query_indices(n0, q, transcript):
        rho_q = draw_rho(root0, idx0)
        combined_q = [_combine(rho_q, [traces[t][i] for t in range(T)]) for i in range(n0)]
        chain_levels_q = [combined_q]
        chain_roots_q = [root0]
        chain_stacks_q = [stack0]
        while len(chain_levels_q[-1]) > final_size:
            ck = len(chain_roots_q) - 1
            alpha_q = draw_alpha(chain_roots_q[-1], ck)
            nxt_q = _fold(chain_levels_q[-1], alpha_q, f)
            stk_q = merkle_levels([_leafk(v) for v in nxt_q])
            chain_roots_q.append(stk_q[-1][0])
            chain_levels_q.append(nxt_q)
            chain_stacks_q.append(stk_q)
        i = idx0
        base0 = (i // f) * f
        group0 = [[traces[t][base0 + j] for t in range(T)] for j in range(f)]
        path0 = _range_path(stacks[0], base0, f)
        lqs = []
        for k in range(1, len(chain_levels_q) - 2):
            i //= f
            base_k = (i // f) * f
            lqs.append(LevelQuery(values=list(chain_levels_q[k][base_k:base_k + f]),
                                  path=_range_path(chain_stacks_q[k], base_k, f)))
        queries.append(QueryProof(idx0, group0, path0, lqs,
                                  chain_roots=list(chain_roots_q[:r]),
                                  last_level=list(chain_levels_q[-2]),
                                  terminal_values=list(chain_levels_q[-1])))
    return BatchedProofV4Lifted(T, n0, final_size, q, f, root0, rho,
                                roots[-1:], final_values, queries)


def batched_verify_v4_lifted(pr) -> tuple:
    T, f = pr.trace_count, pr.fold_factor
    if f < 2 or f & (f - 1):
        return False, "fold_factor"
    if len(pr.final_values) != pr.final_size:
        return False, "final_size"
    if any(not _is_elem(v) for v in pr.final_values):
        return False, "final_range"
    if len(pr.queries) != pr.q:
        return False, "query_count"
    seen_idx = set()
    for qp in pr.queries:
        if qp.idx0 in seen_idx:
            return False, "idx_duplicate"
        seen_idx.add(qp.idx0)
    try:
        r = _decompose(pr.n0, pr.final_size, f)
    except ValueError:
        return False, "domain_shape"
    if len(pr.round_roots) != 1:
        return False, "round_roots_len"
    final_root = pr.round_roots[-1]
    if not _is_elem(pr.rho):
        return False, "rho"
    if draw_rho(pr.root0) != pr.rho:
        return False, "rho"
    if merkle_levels([_leafk(v) for v in pr.final_values])[-1][0] != final_root:
        return False, "final_root"
    for qp in pr.queries:
        if not (0 <= qp.idx0 < pr.n0):
            return False, "idx_range"
        if len(qp.group0) != f or any(len(g) != T for g in qp.group0):
            return False, "group0_shape"
        if any(not (0 <= v < P) for g in qp.group0 for v in g):
            return False, "group0_range"
        if len(qp.levels) + 2 != r:
            return False, "levels_len"
        if len(qp.last_level) != pr.final_size * f:
            return False, "last_level_len"
        if len(qp.terminal_values) != pr.final_size:
            return False, "terminal_len"
        if any(not _is_elem(v) for v in qp.last_level) or any(not _is_elem(v) for v in qp.terminal_values):
            return False, "tail_range"
        rho_q = draw_rho(pr.root0, qp.idx0)
        if len(qp.chain_roots) != r:
            return False, "chain_roots_len"
        if qp.chain_roots[0] != pr.root0:
            return False, "chain_roots_base"
        combined = [_combine(rho_q, qp.group0[j]) for j in range(f)]
        if not _verify_range([_leaf0(qp.group0[j]) for j in range(f)], qp.path0, pr.root0):
            return False, "path0"
        if merkle_levels([_leafk(v) for v in qp.last_level])[-1][0] != qp.chain_roots[r - 1]:
            return False, "last_level_root"
        alpha_last = draw_alpha(qp.chain_roots[r - 1], r - 1)
        if _fold(qp.last_level, alpha_last, f) != qp.terminal_values:
            return False, "fold_full_tail"
        i = qp.idx0
        for k in range(r - 1):
            if k == 0:
                vals = combined
            else:
                lq = qp.levels[k - 1]
                if len(lq.values) != f:
                    return False, "level_len%d" % k
                if any(not _is_elem(v) for v in lq.values):
                    return False, "level_range%d" % k
                if not _verify_range([_leafk(v) for v in lq.values], lq.path, qp.chain_roots[k]):
                    return False, "path%d" % k
                vals = lq.values
            alpha_qk = draw_alpha(qp.chain_roots[k], k)
            expected = _ef.ZERO
            apow = _ef.ONE
            for v in vals:
                expected = _ef.add(expected, _ef.mul(apow, _embed(v)))
                apow = _ef.mul(apow, alpha_qk)
            i //= f
            if k + 1 < r - 1:
                if expected != qp.levels[k].values[i % f]:
                    return False, "fold%d" % k
            elif expected != qp.last_level[i]:
                return False, "fold_last"
    return True, "ok"


def proof_size(pr) -> dict:
    vals = 0
    paths = 0
    for qp in pr.queries:
        vals += 4 * DEG * (len(qp.last_level) + len(qp.terminal_values))
        vals += len(pr.final_values) * 4 * DEG
        for lq in qp.levels:
            vals += len(lq.values) * 4 * DEG
            paths += sum(len(e[1]) for e in lq.path)
        paths += sum(len(e[1]) for e in qp.path0)
    return {"value_bytes": vals, "path_bytes": paths, "total_bytes": vals + paths}


# --- KUN-FL L3: wire v5 for the LIFTED v4 proof (element-valued) ---
# v4 wrote rho as one u32 and every value as a u32. v5 carries rho and every
# folded/terminal value as a FULL F_{FP^34} element (34 coefficients through
# encode_elem), while the base-field trace payload (group0) stays u32. The
# u32 / root / path encodings are REUSED verbatim from batched_v4 so the two
# wires agree on everything that did not change.
MAGIC_V5 = b"KUN-BATCH-V5\x00"
ELEM_BYTES = DEG * 4


def decode_elem(b: bytes) -> tuple:
    """Inverse of encode_elem, validated by round-trip (no endianness guess)."""
    if len(b) != ELEM_BYTES:
        raise ValueError("element must be %d bytes, got %d" % (ELEM_BYTES, len(b)))
    for _order in ("big", "little"):
        _v = tuple(int.from_bytes(b[4 * _i:4 * _i + 4], _order) for _i in range(DEG))
        if encode_elem(_v) == b:
            return _v
    raise ValueError("element bytes do not round-trip through encode_elem")


def _v5_elems(vs) -> bytes:
    from harmos.lib.kun import batched_v4 as _B4
    return _B4._w_u32(len(vs)) + b"".join(encode_elem(v) for v in vs)


def serialize_v5(pr) -> bytes:
    from harmos.lib.kun import batched_v4 as _B4
    out = bytearray()
    out += MAGIC_V5
    for _v in (pr.trace_count, pr.n0, pr.final_size, pr.q, pr.fold_factor):
        out += _B4._w_u32(_v)
    out += bytes(pr.root0)
    out += encode_elem(pr.rho)
    out += _B4._w_u32(len(pr.round_roots))
    for _r in pr.round_roots:
        out += bytes(_r)
    out += _v5_elems(pr.final_values)
    out += _B4._w_u32(len(pr.queries))
    for _qp in pr.queries:
        out += _B4._w_u32(_qp.idx0)
        out += _B4._w_u32(len(_qp.group0))
        for _g in _qp.group0:
            out += _B4._w_vals(_g)
        out += _B4._w_path(_qp.path0)
        out += _B4._w_u32(len(_qp.levels))
        for _lq in _qp.levels:
            out += _v5_elems(_lq.values)
            out += _B4._w_path(_lq.path)
        out += _B4._w_u32(len(_qp.chain_roots))
        for _cr in _qp.chain_roots:
            out += bytes(_cr)
        out += _v5_elems(_qp.last_level)
        out += _v5_elems(_qp.terminal_values)
    return bytes(out)


def deserialize_v5(data: bytes) -> object:
    from harmos.lib.kun import batched_v4 as _B4
    r = _B4._R(data)
    if r.raw(len(MAGIC_V5)) != MAGIC_V5:
        raise ValueError("bad magic")
    tc, n0, fs, q, f = r.u32(), r.u32(), r.u32(), r.u32(), r.u32()
    root0 = r.raw(DIGEST_BYTES)
    rho = decode_elem(r.raw(ELEM_BYTES))
    round_roots = r.roots()
    final_values = [decode_elem(r.raw(ELEM_BYTES)) for _ in range(r.u32())]
    queries = []
    for _ in range(r.u32()):
        idx0 = r.u32()
        group0 = [r.vals() for _ in range(r.u32())]
        path0 = r.path()
        levels = []
        for _ in range(r.u32()):
            vals = [decode_elem(r.raw(ELEM_BYTES)) for _ in range(r.u32())]
            pth = r.path()
            levels.append(LevelQuery(values=vals, path=pth))
        chain_roots = r.roots()
        last_level = [decode_elem(r.raw(ELEM_BYTES)) for _ in range(r.u32())]
        terminal_values = [decode_elem(r.raw(ELEM_BYTES)) for _ in range(r.u32())]
        queries.append(QueryProof(idx0, group0, path0, levels, chain_roots,
                                  last_level, terminal_values))
    if r.i != len(data):
        raise ValueError("trailing bytes")
    return BatchedProofV4Lifted(tc, n0, fs, q, f, root0, rho, round_roots,
                                final_values, queries)
