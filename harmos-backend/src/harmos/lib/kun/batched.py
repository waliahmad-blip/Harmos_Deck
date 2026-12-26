"""B3-M2/M3 — L1 multi-trace batched FRI with configurable fold factor.

T trace evaluation vectors share ONE Merkle tree (per-domain-point
multi-value leaves), ONE folding chain, ONE query set. The combining
challenge rho is transcript-derived (FS over the level-0 root), so the
scheme is seedless and anti-cherry-picking carries over from §89.12.

B3-M3: fold_factor is now a parameter (power of two, >= 2). Folded-level
query groups are authenticated with RANGE paths — the f contiguous leaves
are folded to a subtree root by the verifier, then walked up with
log2(N_k) - log2(f) siblings. Mirror: harmos-kun-rs/src/batched.rs —
byte-identical serialization (wire v2: fold_factor is an explicit field).
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from harmos.lib.kun import ext_field11 as _ef

P = 2130706433  # KoalaBear: 2**31 - 2**24 + 1 (prime — trap bank)

# Soundness accounting as arithmetic (L0-2): R1 — the rho-combination draw
# is now an F_{p^4} element (~2^124 space, tag kun/batch/rho/v2), mirroring
# B2's alpha_ext. Each queried position gives a forgery probability of
# ~1/P^4 ~= 2^-123.95; the conservative 30-bit accounting below is retained
# ONLY as a q-derivation floor (q = ceil(target_bits / 30) is unchanged, so
# the wire and query count stay byte-identical). The fold-check term and the
# rho term are both ~124 bits now; the end-to-end bottleneck is the challenge
# term itself, not the per-query base-field legacy. Wire: rho serializes as
# coefficient 0 (16B BE), byte-identical shape to the pre-R1 wire.
BITS_PER_QUERY = 30
DEFAULT_TARGET_BITS = 240  # -> derived q = 8, byte-identical to the pinned wire


def derived_q(target_bits: int = DEFAULT_TARGET_BITS) -> int:
    """Minimum query count reaching target_bits of fold-check forgery margin.

    Conservative: bits_per_query = floor(log2(P)) = 30. Override always wins
    when an explicit q is passed to batched_prove.
    """
    if target_bits < 1:
        raise ValueError("target_bits must be >= 1")
    return -(-target_bits // BITS_PER_QUERY)  # ceil division, integer-exact
TAG_LEAF0 = b"kun/batch/leaf0/v1\x00"
TAG_LEAFK = b"kun/batch/leafk/v1\x00"
SIDE_L, SIDE_R, SIDE_P = 0, 1, 2


def _h(*parts: bytes) -> bytes:
    a = hashlib.sha512(b"KUN-FRI-WIDE-A-V1" + b"".join(parts)).digest()
    c = hashlib.sha512(b"KUN-FRI-WIDE-B-V1" + b"".join(parts) + a).digest()
    return a + c


def _challenge(*parts: bytes):
    """R2 dispatch: the alpha/rho tags yield F_{p^11} elements (~340.88-bit
    space); every other tag keeps the legacy base-field SHA-512 draw mod P.
    Call shape unchanged: _challenge(b"kun/batch/alpha", root, k_be4)
    returns an 11-tuple instead of an int.
    """
    from harmos.lib.kun import challenge_sites
    if parts and parts[0] == b"kun/batch/alpha":
        return challenge_sites.alpha_ext11(parts[1], int.from_bytes(parts[2], "big"))
    if parts and parts[0] == b"kun/batch/rho":
        if len(parts) == 2:
            return challenge_sites.rho_base_ext11(parts[1])
        return challenge_sites.rho_q_ext11(parts[1], int.from_bytes(parts[2], "big"))
    return challenge_sites.challenge(*parts) % P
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
        elif side == SIDE_P:
            pass  # promotion: odd node carried, no sibling hash
        else:
            return False
    return cur == root


def _range_path(stack: list[list[bytes]], base: int, span: int) -> list[tuple[int, bytes]]:
    """Auth path for the aligned perfect subtree [base, base+span) of the leaf level.

    span must be a power of two and base must be a multiple of span. The
    verifier folds the span leaves to the subtree root itself, so the path
    starts at level log2(span) — log2(N)-log2(span) entries instead of log2(N).
    """
    if span < 1 or span & (span - 1):
        raise ValueError("span must be a power of two")
    if base % span:
        raise ValueError("base must be aligned to span")
    level = span.bit_length() - 1
    pos = base >> level
    entries: list[tuple[int, bytes]] = []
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


def _verify_range(subtree: list[bytes], entries: list[tuple[int, bytes]], root: bytes) -> bool:
    """Fold the subtree leaves to their root, then walk the entries up."""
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
            pass  # promotion: odd node carried, no sibling hash
        else:
            return False
    return node == root


def _fold(vals: list[int], alpha, f: int) -> list[int]:
    """B2: fold in F_{p^4} with the extension challenge alpha.

    alpha may be an F_{p^4} 4-tuple (production path) or a plain int
    (legacy test callers); ints are embedded as (v,) + (0,) * 10. Each
    base-field value v is embedded the same way. The folded extension
    element is projected to its first coefficient; that scalar is what
    the next level's Merkle leaf commits to, so wire and tree layouts
    stay base-field while the challenge space is ~2^124.
    """
    if len(vals) % f:
        raise ValueError("fold requires level length divisible by fold factor")
    if isinstance(alpha, int):
        alpha = (alpha,) + (0,) * 10  # R2: F_{p^11} embed
    out: list[int] = []
    for i in range(0, len(vals), f):
        acc = _ef.ZERO
        apow = _ef.ONE
        for j in range(f):
            acc = _ef.add(acc, _ef.mul(apow, (vals[i + j],) + (0,) * 10))
            apow = _ef.mul(apow, alpha)
        out.append(acc[0])
    return out


def _combine_ext(rho, payload: list[int]) -> int:
    """R2: rho-combine a payload group in F_{p^11} and project to coeff 0.
    rho is an F_{p^11} 11-tuple (production path) or a plain int (legacy
    callers); ints embed as (v,0,...,0). Each payload value embeds the same
    way. The combined extension element is projected to its first
    coefficient — the scalar the Merkle leaf commits to — so wire and tree
    layouts stay base-field while the challenge space is ~2^340.88.
    """
    if isinstance(rho, int):
        rho = (rho,) + (0,) * 10
    acc = _ef.ZERO
    rpow = _ef.ONE
    for v in payload:
        acc = _ef.add(acc, _ef.mul(rpow, (v,) + (0,) * 10))
        rpow = _ef.mul(rpow, rho)
    return acc[0]
def _query_indices(n0: int, q: int, transcript: bytes) -> list[int]:
    if q < 1:
        raise ValueError("q must be >= 1")
    if q > n0:
        raise ValueError(
            "q must not exceed n0: distinct query indices are required"
        )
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
    values: list[int]
    path: list[tuple[int, bytes]]


@dataclass
class QueryProof:
    idx0: int
    group0: list[list[int]]
    path0: list[tuple[int, bytes]]
    levels: list[LevelQuery]
    chain_roots: list[bytes] = field(default_factory=list)
    last_level: list[int] = field(default_factory=list)  # Phase 1: full level r-1
    terminal_values: list[int] = field(default_factory=list)  # Phase 1: full terminal


@dataclass
class BatchedProof:
    trace_count: int
    n0: int
    final_size: int
    q: int
    fold_factor: int
    root0: bytes
    rho: int
    round_roots: list[bytes]
    final_values: list[int]
    queries: list[QueryProof]


def _decompose(n0: int, final_size: int, f: int) -> int:
    """Return the round count r with n0 == final_size * f**r, r >= 2.

    Phase 1 root-authenticates level r-1 with _leafk leaves; level 0 is the
    trace level (_leaf0 leaves) and cannot be root-checked, so r == 1 is
    out of domain.
    """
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


def batched_prove(
    traces: list[list[int]],
    n0: int = 256,
    final_size: int = 16,
    q: int | None = None,
    fold_factor: int = 2,
    target_bits: int = DEFAULT_TARGET_BITS,
) -> BatchedProof:
    if q is None:
        q = derived_q(target_bits)
    if q < 1:
        raise ValueError("q must be >= 1")
    if q > n0:
        raise ValueError(
            "q must not exceed n0: K6-B1 derives rho_q = "
            "FS('kun/batch/rho', root0, idx0) and requires q "
            "pairwise-distinct query indices; only n0 exist"
        )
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
    rho = _challenge(b"kun/batch/rho", root0)  # R1: F_{p^4} 4-tuple
    combined = [
        _combine_ext(rho, [traces[t][i] for t in range(T)])
        for i in range(n0)
    ]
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
    queries: list[QueryProof] = []
    for idx0 in _query_indices(n0, q, transcript):
        # K6-B1: per-query challenge rho_q = FS("kun/batch/rho", root0,
        # idx0) with its OWN committed fold chain — the chain is the
        # soundness anchor for this challenge. q chains give q
        # independent Schwartz-Zippel evaluations of the batching
        # identity (the batching class bound multiplies: q * 31 bits).
        rho_q = _challenge(b"kun/batch/rho", root0, idx0.to_bytes(4, "big"))  # R1: ext
        combined_q = [
            _combine_ext(rho_q, [traces[t][i] for t in range(T)])
            for i in range(n0)
        ]
        chain_levels_q = [combined_q]
        chain_roots_q = [root0]
        chain_stacks_q = [stack0]
        # K6-B1: chain_roots_q produces r+1 roots, but only indices
        # 0..r-1 are read. The terminal root commits to a level that
        # is never opened, so the wire carries exactly r roots.
        while len(chain_levels_q[-1]) > final_size:
            ck = len(chain_roots_q) - 1
            alpha_q = _challenge(b"kun/batch/alpha",
                                 chain_roots_q[-1], ck.to_bytes(4, "big"))
            nxt_q = _fold(chain_levels_q[-1], alpha_q, f)
            stk_q = merkle_levels([_leafk(v) for v in nxt_q])
            chain_roots_q.append(stk_q[-1][0])
            chain_levels_q.append(nxt_q)
            chain_stacks_q.append(stk_q)
        i = idx0
        base0 = (i // f) * f
        group0 = [[traces[t][base0 + j] for t in range(T)] for j in range(f)]
        path0 = _range_path(stacks[0], base0, f)
        # K6-B1: the query's disclosed levels come from ITS OWN chain
        # (chain_levels_q), authenticated against the per-query roots
        # (chain_stacks_q / chain_roots_q) — the soundness anchor for
        # this query's rho_q challenge.
        lqs: list[LevelQuery] = []
        # Phase 1 full opening: sampled levels for k = 1..r-2, then the
        # FULL last two levels (level r-1 and the terminal). The terminal
        # is no longer a single sampled qfinal.
        for k in range(1, len(chain_levels_q) - 2):
            i //= f
            base_k = (i // f) * f
            lqs.append(LevelQuery(
                values=list(chain_levels_q[k][base_k:base_k + f]),
                path=_range_path(chain_stacks_q[k], base_k, f),
            ))
        queries.append(QueryProof(idx0, group0, path0, lqs,
                                  chain_roots=list(chain_roots_q[:r]),
                                  last_level=list(chain_levels_q[-2]),
                                  terminal_values=list(chain_levels_q[-1])))
    return BatchedProof(T, n0, final_size, q, f, root0, rho[0], roots[-1:], final_values, queries)

def batched_verify(pr: BatchedProof) -> tuple[bool, str]:
    """Verify a K6-B1/M5 BatchedProof.

    M5/D3: r is derived from (n0, final_size, f), never from len(round_roots).
    D3: the in-memory round_roots list carries exactly the final root; the
    verifier requires len(round_roots) == 1 and binds that single root. The
    intermediate global roots are reconstructable by re-folding the global
    combined level (see link7), so carrying them was redundant.
    """
    T, f = pr.trace_count, pr.fold_factor
    if f < 2 or f & (f - 1):
        return False, "fold_factor"
    if len(pr.final_values) != pr.final_size:
        return False, "final_size"
    if any(not (0 <= v < P) for v in pr.final_values):
        return False, "final_range"
    if len(pr.queries) != pr.q:
        return False, "query_count"
    # K6-B1 soundness anchor: rho_q = FS(tag, root0, idx0). Duplicate
    # idx0 repeats rho_q, so the q*31 batching bound would be false.
    seen_idx: set[int] = set()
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
        rho_q = _challenge(b"kun/batch/rho", pr.root0,
                           qp.idx0.to_bytes(4, "big"))
        if len(qp.chain_roots) != r:
            return False, "chain_roots_len"
        if qp.chain_roots[0] != pr.root0:
            return False, "chain_roots_base"
        combined = []
        for j in range(f):
            combined.append(_combine_ext(rho_q, qp.group0[j]))
        leaves0 = [_leaf0(qp.group0[j]) for j in range(f)]
        if not _verify_range(leaves0, qp.path0, pr.root0):
            return False, "path0"
        # Phase 1: full opening of the last two levels — root-check both
        # full levels, then fold the FULL last level and require equality
        # with the FULL terminal (not a single sampled qfinal).
        if merkle_levels([_leafk(v) for v in qp.last_level])[-1][0] != qp.chain_roots[r - 1]:
            return False, "last_level_root"
        # No terminal root is carried (chain_roots has exactly r entries,
        # levels 0..r-1); the terminal is authenticated by the full fold
        # of the root-checked last_level.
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
                    return False, f"level_len{k}"
                if any(not (0 <= v < P) for v in lq.values):
                    return False, f"level_range{k}"
                if not _verify_range([_leafk(v) for v in lq.values], lq.path, qp.chain_roots[k]):
                    return False, f"path{k}"
                vals = lq.values
            alpha_qk = _challenge(b"kun/batch/alpha",
                                  qp.chain_roots[k], k.to_bytes(4, "big"))
            expected = _ef.ZERO
            apow = _ef.ONE
            for v in vals:
                expected = _ef.add(expected, _ef.mul(apow, (v,) + (0,) * 10))
                apow = _ef.mul(apow, alpha_qk)
            expected = expected[0]
            i //= f
            if k + 1 < r - 1:
                if expected != qp.levels[k].values[i % f]:
                    return False, f"fold{k}"
            elif expected != qp.last_level[i]:
                return False, "fold_last"
    return True, "ok"


def serialize(pr: BatchedProof) -> bytes:
    """Serialize the K6-B1/M5 wire.

    M5: round_roots[0..r-2] are not written. The round-root section carries
    exactly one final root for honest proofs, and zero roots for an empty
    malformed proof. r itself is not on the wire; verifiers derive it from
    n0, final_size, and fold_factor.
    """
    out = bytearray()
    out += pr.trace_count.to_bytes(4, "big")
    out += pr.n0.to_bytes(4, "big")
    out += pr.final_size.to_bytes(4, "big")
    out += pr.q.to_bytes(4, "big")
    out += pr.fold_factor.to_bytes(4, "big")
    out += pr.root0
    out += pr.rho.to_bytes(16, "big")
    out += len(pr.queries).to_bytes(4, "big")
    for qp in pr.queries:
        out += len(qp.chain_roots).to_bytes(4, "big")
        for cr in qp.chain_roots:
            out += cr
        out += len(qp.last_level).to_bytes(4, "big")
        out += b"".join(_enc(v) for v in qp.last_level)
        out += len(qp.terminal_values).to_bytes(4, "big")
        out += b"".join(_enc(v) for v in qp.terminal_values)
    final_roots = pr.round_roots[-1:]
    out += len(final_roots).to_bytes(4, "big")
    for rt in final_roots:
        out += rt
    out += len(pr.final_values).to_bytes(4, "big")
    for v in pr.final_values:
        out += _enc(v)
    out += len(pr.queries).to_bytes(4, "big")
    for qp in pr.queries:
        out += qp.idx0.to_bytes(4, "big")
        out += len(qp.group0).to_bytes(4, "big")
        for g in qp.group0:
            out += len(g).to_bytes(4, "big")
            out += b"".join(_enc(v) for v in g)
        out += len(qp.path0).to_bytes(4, "big")
        for side, sib in qp.path0:
            out += side.to_bytes(1, "big")
            out += sib
        out += len(qp.levels).to_bytes(4, "big")
        for lq in qp.levels:
            out += len(lq.values).to_bytes(4, "big")
            out += b"".join(_enc(v) for v in lq.values)
            out += len(lq.path).to_bytes(4, "big")
            for side, sib in lq.path:
                out += side.to_bytes(1, "big")
                out += sib
    return bytes(out)




# --- v3 legacy aliases (v3 downstream: recursion, accumulate, batched_r1cs, link7, v3 wire tests)
batched_prove_v3 = batched_prove
batched_verify_v3 = batched_verify
serialize_v3 = serialize
BatchedProofV3 = BatchedProof
QueryProofV3 = QueryProof
LevelQueryV3 = LevelQuery

# ---------------------------------------------------------------------------
# FLIP (founder ruling, S51): v4 is the production default.
# The three entry points below dispatch to the 512-bit QUANTUM path:
#   field   F_{FP^34} over the Harmos field (not KoalaBear)
#   draws   width-34 exact-uniform on HARMOS-W2304
#   digest  HARMOS-W2304, 256-byte roots
# The v3 implementation above is retained for the legacy path and for the
# tests that exercise its helpers directly (_challenge, _fold, _combine_ext,
# merkle_levels, P, derived_q are NOT flipped here).
# ---------------------------------------------------------------------------
from harmos.lib.kun import batched_v4 as _v4  # noqa: E402

FIELD = _v4.P


def batched_prove(traces, n0=256, final_size=16, q=None, fold_factor=2,
                  target_bits=DEFAULT_TARGET_BITS):
    if q is None:
        q = derived_q(target_bits)
    return _v4.batched_prove_v4(traces, n0=n0, final_size=final_size, q=q,
                                fold_factor=fold_factor)


def batched_verify(pr):
    return _v4.batched_verify_v4(pr)


def serialize(pr):
    return _v4.serialize_v4(pr)


BatchedProof = _v4.BatchedProofV4
QueryProof = _v4.QueryProof
LevelQuery = _v4.LevelQuery
