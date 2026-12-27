"""B3-M2/M3 v4 -- the 512-bit QUANTUM batched FRI path.

Parallel to batched.py (v3: KoalaBear F_{p^11}, SHA-512 chained 1024-bit digest).
v4 swaps the three load-bearing pieces:

  challenge field  F_{FP^34} over the Harmos field FP = 3*2^30 + 1
                   (ext_field34, x^34 + x + 2, Frobenius-certified)
  challenge draws  challenge_sites.rho_base_ext34 / rho_q_ext34 / alpha_ext34
                   (exact-uniform: 512-bit chunks of HARMOS-W2304 + rejection)
  digest           HARMOS-W2304, 2048-bit output, 2304-bit capacity
                   (classical collision 2^1152, quantum BHT 2^768)

The v3 path is untouched. This module is the migration target.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from harmos.lib.kun import ext_field34 as _ef
from harmos.lib.kun.kun_digest import hash_digest, DIGEST_BYTES

P = 3221225473  # the Harmos field FP; KoalaBear is NOT used here
DEG = 34
EMBED = (0,) * (DEG - 1)

TAG_LEAF0 = b"kun/batch/v4/leaf0"
TAG_LEAFK = b"kun/batch/v4/leafk"
HASH_DOMAIN = b"kun/batch/v4"
SIDE_L, SIDE_R, SIDE_P = 0, 1, 2


def _h(*parts: bytes) -> bytes:
    return hash_digest(b"".join(parts), HASH_DOMAIN)


def _challenge(*parts: bytes):
    from harmos.lib.kun import challenge_sites as cs
    tag = parts[0]
    if tag == b"kun/batch/alpha":
        return cs.alpha_ext34(parts[1], int.from_bytes(parts[2], "big"))
    if tag == b"kun/batch/rho":
        if len(parts) == 2:
            return cs.rho_base_ext34(parts[1])
        return cs.rho_q_ext34(parts[1], int.from_bytes(parts[2], "big"))
    raise ValueError("unknown challenge tag")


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
            nxt.append(cur[-1])
        levels.append(nxt)
    return levels


def _auth_path(stack, idx):
    entries = []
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


def _verify_path(leaf, entries, root):
    cur = leaf
    for side, sib in entries:
        if side == SIDE_L:
            cur = _h(sib, cur)
        elif side == SIDE_R:
            cur = _h(cur, sib)
        elif side == SIDE_P:
            pass
        else:
            return False
    return cur == root


def _range_path(stack, base, span):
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


def _verify_range(subtree, entries, root):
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


def _fold(vals, alpha, f):
    from harmos.lib.kun import kun_fl_install as _inst
    if _inst.ON:
        return _inst.v4_fold_lifted(vals, alpha, f)
    if len(vals) % f:
        raise ValueError("fold requires level length divisible by fold factor")
    out = []
    for i in range(0, len(vals), f):
        acc = _ef.ZERO
        apow = _ef.ONE
        for j in range(f):
            acc = _ef.add(acc, _ef.mul(apow, (vals[i + j],) + EMBED))
            apow = _ef.mul(apow, alpha)
        out.append(acc[0])
    return out


def _combine_ext(rho, payload):
    from harmos.lib.kun import kun_fl_install as _inst
    if _inst.ON:
        return _inst.v4_combine_lifted(rho, payload)
    acc = _ef.ZERO
    rpow = _ef.ONE
    for v in payload:
        acc = _ef.add(acc, _ef.mul(rpow, (v,) + EMBED))
        rpow = _ef.mul(rpow, rho)
    return acc[0]


def _query_indices(n0, q, transcript):
    if q < 1:
        raise ValueError("q must be >= 1")
    if q > n0:
        raise ValueError("q must not exceed n0: distinct query indices are required")
    idxs = []
    seen = set()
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
class BatchedProofV4:
    trace_count: int
    n0: int
    final_size: int
    q: int
    fold_factor: int
    root0: bytes
    rho: int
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


def batched_prove_v4(traces, n0=64, final_size=8, q=2, fold_factor=2):
    from harmos.lib.kun import kun_fl_install as _inst
    if _inst.ON:
        return _inst.v4_prove_lifted(traces, n0, final_size, q, fold_factor)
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
    rho = _challenge(b"kun/batch/rho", root0)
    combined = [_combine_ext(rho, [traces[t][i] for t in range(T)]) for i in range(n0)]
    val_levels = [combined]
    roots = [root0]
    stacks = [stack0]
    while len(val_levels[-1]) > final_size:
        k = len(roots) - 1
        alpha = _challenge(b"kun/batch/alpha", roots[-1], k.to_bytes(4, "big"))
        nxt = _fold(val_levels[-1], alpha, f)
        stk = merkle_levels([_leafk(v) for v in nxt])
        roots.append(stk[-1][0])
        val_levels.append(nxt)
        stacks.append(stk)
    final_values = list(val_levels[-1])
    transcript = b"".join(roots) + b"".join(_enc(v) for v in final_values)
    queries = []
    for idx0 in _query_indices(n0, q, transcript):
        rho_q = _challenge(b"kun/batch/rho", root0, idx0.to_bytes(4, "big"))
        combined_q = [_combine_ext(rho_q, [traces[t][i] for t in range(T)]) for i in range(n0)]
        chain_levels_q = [combined_q]
        chain_roots_q = [root0]
        chain_stacks_q = [stack0]
        while len(chain_levels_q[-1]) > final_size:
            ck = len(chain_roots_q) - 1
            alpha_q = _challenge(b"kun/batch/alpha", chain_roots_q[-1], ck.to_bytes(4, "big"))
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
    return BatchedProofV4(T, n0, final_size, q, f, root0, rho[0],
                          roots[-1:], final_values, queries)


def batched_verify_v4(pr):
    from harmos.lib.kun import kun_fl_install as _inst
    if _inst.ON:
        return _inst.v4_verify_lifted(pr)
    T, f = pr.trace_count, pr.fold_factor
    if f < 2 or f & (f - 1):
        return False, "fold_factor"
    if len(pr.final_values) != pr.final_size:
        return False, "final_size"
    if any(not (0 <= v < P) for v in pr.final_values):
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
    rho_ext = _challenge(b"kun/batch/rho", pr.root0)
    if rho_ext[0] != pr.rho:
        return False, "rho"
    fin_stack = merkle_levels([_leafk(v) for v in pr.final_values])
    if fin_stack[-1][0] != final_root:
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
        if any(not (0 <= v < P) for v in qp.last_level) or any(not (0 <= v < P) for v in qp.terminal_values):
            return False, "tail_range"
        rho_q = _challenge(b"kun/batch/rho", pr.root0, qp.idx0.to_bytes(4, "big"))
        if len(qp.chain_roots) != r:
            return False, "chain_roots_len"
        if qp.chain_roots[0] != pr.root0:
            return False, "chain_roots_base"
        combined = [_combine_ext(rho_q, qp.group0[j]) for j in range(f)]
        leaves0 = [_leaf0(qp.group0[j]) for j in range(f)]
        if not _verify_range(leaves0, qp.path0, pr.root0):
            return False, "path0"
        if merkle_levels([_leafk(v) for v in qp.last_level])[-1][0] != qp.chain_roots[r - 1]:
            return False, "last_level_root"
        alpha_last = _challenge(b"kun/batch/alpha", qp.chain_roots[r - 1], (r - 1).to_bytes(4, "big"))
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
                if any(not (0 <= v < P) for v in lq.values):
                    return False, "level_range%d" % k
                if not _verify_range([_leafk(v) for v in lq.values], lq.path, qp.chain_roots[k]):
                    return False, "path%d" % k
                vals = lq.values
            alpha_qk = _challenge(b"kun/batch/alpha", qp.chain_roots[k], k.to_bytes(4, "big"))
            expected = _ef.ZERO
            apow = _ef.ONE
            for v in vals:
                expected = _ef.add(expected, _ef.mul(apow, (v,) + EMBED))
                apow = _ef.mul(apow, alpha_qk)
            expected = expected[0]
            i //= f
            if k + 1 < r - 1:
                if expected != qp.levels[k].values[i % f]:
                    return False, "fold%d" % k
            elif expected != qp.last_level[i]:
                return False, "fold_last"
    return True, "ok"


# --- wire format v4 (S51): versioned, 192-byte roots ----------------------
MAGIC_V4 = b"KUN-BATCH-V4\x00"
ROOT_BYTES = DIGEST_BYTES  # KUN-FL S2c-pre: one width constant (192 until the flip)


def _w_u32(v):
    return int(v).to_bytes(4, "big")


def _w_vals(vs):
    return _w_u32(len(vs)) + b"".join(_w_u32(v) for v in vs)


def _w_path(entries):
    out = _w_u32(len(entries))
    for side, sib in entries:
        out += bytes([side]) + sib
    return out


def serialize_v4(pr) -> bytes:
    from harmos.lib.kun import kun_fl_install as _inst
    if _inst.ON:
        return _inst.v4_serialize_v5(pr)
    out = bytearray()
    out += MAGIC_V4
    for v in (pr.trace_count, pr.n0, pr.final_size, pr.q, pr.fold_factor):
        out += _w_u32(v)
    out += pr.root0
    out += _w_u32(pr.rho)
    out += _w_u32(len(pr.round_roots))
    for r in pr.round_roots:
        out += r
    out += _w_vals(pr.final_values)
    out += _w_u32(len(pr.queries))
    for qp in pr.queries:
        out += _w_u32(qp.idx0)
        out += _w_u32(len(qp.group0))
        for g in qp.group0:
            out += _w_vals(g)
        out += _w_path(qp.path0)
        out += _w_u32(len(qp.levels))
        for lq in qp.levels:
            out += _w_vals(lq.values)
            out += _w_path(lq.path)
        out += _w_u32(len(qp.chain_roots))
        for cr in qp.chain_roots:
            out += cr
        out += _w_vals(qp.last_level)
        out += _w_vals(qp.terminal_values)
    return bytes(out)


class _R:
    def __init__(self, b):
        self.b = b
        self.i = 0

    def u32(self):
        v = int.from_bytes(self.b[self.i:self.i + 4], "big")
        self.i += 4
        return v

    def raw(self, n):
        v = self.b[self.i:self.i + n]
        self.i += n
        return v

    def vals(self) -> list:
        return [self.u32() for _ in range(self.u32())]

    def path(self) -> list:
        n = self.u32()
        return [(self.raw(1)[0], self.raw(ROOT_BYTES)) for _ in range(n)]

    def roots(self) -> list:
        return [self.raw(ROOT_BYTES) for _ in range(self.u32())]


def deserialize_v4(data: bytes):
    from harmos.lib.kun import kun_fl_install as _inst
    if _inst.ON:
        return _inst.v4_deserialize_v5(data)
    r = _R(data)
    if r.raw(len(MAGIC_V4)) != MAGIC_V4:
        raise ValueError("bad magic")
    tc, n0, fs, q, f = r.u32(), r.u32(), r.u32(), r.u32(), r.u32()
    root0 = r.raw(ROOT_BYTES)
    rho = r.u32()
    round_roots = r.roots()
    final_values = r.vals()
    queries = []
    for _ in range(r.u32()):
        idx0 = r.u32()
        group0 = [r.vals() for _ in range(r.u32())]
        path0 = r.path()
        levels = []
        for _ in range(r.u32()):
            vals = r.vals()
            pth = r.path()
            levels.append(LevelQuery(values=vals, path=pth))
        chain_roots = r.roots()
        last_level = r.vals()
        terminal_values = r.vals()
        queries.append(QueryProof(idx0, group0, path0, levels, chain_roots,
                                  last_level, terminal_values))
    if r.i != len(data):
        raise ValueError("trailing bytes")
    return BatchedProofV4(tc, n0, fs, q, f, root0, rho, round_roots,
                          final_values, queries)


# --- KUN-FL L3: PRE-INSTALL base-field v4 implementation (install guard stripped) ---
# Extracted mechanically from the text above (never retyped) so the base-field
# semantics and the rust differentials stay reachable once kun_fl_install.ON
# is True (L3), following the fri.py L2b-1 pattern.

def _fold_legacy(vals, alpha, f):
    if len(vals) % f:
        raise ValueError("fold requires level length divisible by fold factor")
    out = []
    for i in range(0, len(vals), f):
        acc = _ef.ZERO
        apow = _ef.ONE
        for j in range(f):
            acc = _ef.add(acc, _ef.mul(apow, (vals[i + j],) + EMBED))
            apow = _ef.mul(apow, alpha)
        out.append(acc[0])
    return out


def _combine_ext_legacy(rho, payload):
    acc = _ef.ZERO
    rpow = _ef.ONE
    for v in payload:
        acc = _ef.add(acc, _ef.mul(rpow, (v,) + EMBED))
        rpow = _ef.mul(rpow, rho)
    return acc[0]


def batched_prove_v4_legacy(traces, n0=64, final_size=8, q=2, fold_factor=2):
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
    rho = _challenge(b"kun/batch/rho", root0)
    combined = [_combine_ext_legacy(rho, [traces[t][i] for t in range(T)]) for i in range(n0)]
    val_levels = [combined]
    roots = [root0]
    stacks = [stack0]
    while len(val_levels[-1]) > final_size:
        k = len(roots) - 1
        alpha = _challenge(b"kun/batch/alpha", roots[-1], k.to_bytes(4, "big"))
        nxt = _fold_legacy(val_levels[-1], alpha, f)
        stk = merkle_levels([_leafk(v) for v in nxt])
        roots.append(stk[-1][0])
        val_levels.append(nxt)
        stacks.append(stk)
    final_values = list(val_levels[-1])
    transcript = b"".join(roots) + b"".join(_enc(v) for v in final_values)
    queries = []
    for idx0 in _query_indices(n0, q, transcript):
        rho_q = _challenge(b"kun/batch/rho", root0, idx0.to_bytes(4, "big"))
        combined_q = [_combine_ext_legacy(rho_q, [traces[t][i] for t in range(T)]) for i in range(n0)]
        chain_levels_q = [combined_q]
        chain_roots_q = [root0]
        chain_stacks_q = [stack0]
        while len(chain_levels_q[-1]) > final_size:
            ck = len(chain_roots_q) - 1
            alpha_q = _challenge(b"kun/batch/alpha", chain_roots_q[-1], ck.to_bytes(4, "big"))
            nxt_q = _fold_legacy(chain_levels_q[-1], alpha_q, f)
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
    return BatchedProofV4(T, n0, final_size, q, f, root0, rho[0],
                          roots[-1:], final_values, queries)


def batched_verify_v4_legacy(pr) -> tuple:
    T, f = pr.trace_count, pr.fold_factor
    if f < 2 or f & (f - 1):
        return False, "fold_factor"
    if len(pr.final_values) != pr.final_size:
        return False, "final_size"
    if any(not (0 <= v < P) for v in pr.final_values):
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
    rho_ext = _challenge(b"kun/batch/rho", pr.root0)
    if rho_ext[0] != pr.rho:
        return False, "rho"
    fin_stack = merkle_levels([_leafk(v) for v in pr.final_values])
    if fin_stack[-1][0] != final_root:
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
        if any(not (0 <= v < P) for v in qp.last_level) or any(not (0 <= v < P) for v in qp.terminal_values):
            return False, "tail_range"
        rho_q = _challenge(b"kun/batch/rho", pr.root0, qp.idx0.to_bytes(4, "big"))
        if len(qp.chain_roots) != r:
            return False, "chain_roots_len"
        if qp.chain_roots[0] != pr.root0:
            return False, "chain_roots_base"
        combined = [_combine_ext_legacy(rho_q, qp.group0[j]) for j in range(f)]
        leaves0 = [_leaf0(qp.group0[j]) for j in range(f)]
        if not _verify_range(leaves0, qp.path0, pr.root0):
            return False, "path0"
        if merkle_levels([_leafk(v) for v in qp.last_level])[-1][0] != qp.chain_roots[r - 1]:
            return False, "last_level_root"
        alpha_last = _challenge(b"kun/batch/alpha", qp.chain_roots[r - 1], (r - 1).to_bytes(4, "big"))
        if _fold_legacy(qp.last_level, alpha_last, f) != qp.terminal_values:
            return False, "fold_full_tail"
        i = qp.idx0
        for k in range(r - 1):
            if k == 0:
                vals = combined
            else:
                lq = qp.levels[k - 1]
                if len(lq.values) != f:
                    return False, "level_len%d" % k
                if any(not (0 <= v < P) for v in lq.values):
                    return False, "level_range%d" % k
                if not _verify_range([_leafk(v) for v in lq.values], lq.path, qp.chain_roots[k]):
                    return False, "path%d" % k
                vals = lq.values
            alpha_qk = _challenge(b"kun/batch/alpha", qp.chain_roots[k], k.to_bytes(4, "big"))
            expected = _ef.ZERO
            apow = _ef.ONE
            for v in vals:
                expected = _ef.add(expected, _ef.mul(apow, (v,) + EMBED))
                apow = _ef.mul(apow, alpha_qk)
            expected = expected[0]
            i //= f
            if k + 1 < r - 1:
                if expected != qp.levels[k].values[i % f]:
                    return False, "fold%d" % k
            elif expected != qp.last_level[i]:
                return False, "fold_last"
    return True, "ok"


# --- wire format v4 (S51): versioned, 192-byte roots ----------------------


def serialize_v4_legacy(pr) -> bytes:
    out = bytearray()
    out += MAGIC_V4
    for v in (pr.trace_count, pr.n0, pr.final_size, pr.q, pr.fold_factor):
        out += _w_u32(v)
    out += pr.root0
    out += _w_u32(pr.rho)
    out += _w_u32(len(pr.round_roots))
    for r in pr.round_roots:
        out += r
    out += _w_vals(pr.final_values)
    out += _w_u32(len(pr.queries))
    for qp in pr.queries:
        out += _w_u32(qp.idx0)
        out += _w_u32(len(qp.group0))
        for g in qp.group0:
            out += _w_vals(g)
        out += _w_path(qp.path0)
        out += _w_u32(len(qp.levels))
        for lq in qp.levels:
            out += _w_vals(lq.values)
            out += _w_path(lq.path)
        out += _w_u32(len(qp.chain_roots))
        for cr in qp.chain_roots:
            out += cr
        out += _w_vals(qp.last_level)
        out += _w_vals(qp.terminal_values)
    return bytes(out)


def deserialize_v4_legacy(data: bytes):
    r = _R(data)
    if r.raw(len(MAGIC_V4)) != MAGIC_V4:
        raise ValueError("bad magic")
    tc, n0, fs, q, f = r.u32(), r.u32(), r.u32(), r.u32(), r.u32()
    root0 = r.raw(ROOT_BYTES)
    rho = r.u32()
    round_roots = r.roots()
    final_values = r.vals()
    queries = []
    for _ in range(r.u32()):
        idx0 = r.u32()
        group0 = [r.vals() for _ in range(r.u32())]
        path0 = r.path()
        levels = []
        for _ in range(r.u32()):
            vals = r.vals()
            pth = r.path()
            levels.append(LevelQuery(values=vals, path=pth))
        chain_roots = r.roots()
        last_level = r.vals()
        terminal_values = r.vals()
        queries.append(QueryProof(idx0, group0, path0, levels, chain_roots,
                                  last_level, terminal_values))
    if r.i != len(data):
        raise ValueError("trailing bytes")
    return BatchedProofV4(tc, n0, fs, q, f, root0, rho, round_roots,
                          final_values, queries)
