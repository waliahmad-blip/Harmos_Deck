"""KUN — FRI commitment layer (rec 7).

Field p = 3*2^30 + 1 (2-adicity 30), generator 5. Folding:

    f_{i+1}(x^2) = (f_i(x) + f_i(-x))/2 + alpha_i (f_i(x) - f_i(-x))/(2x)

alpha_i is Fiat-Shamir-derived from round i's Merkle root; query indices
are FS-derived from all roots + the final layer, so proofs are fully
deterministic. Merkle leaves and nodes use domain-separated SHA-512
(R4: 1024-bit wide digests, two-call SHA-512 construction). Python and Rust use matching field, transcript,
Merkle, folding and query derivations.
Protocol notes: harmos-backend/docs/FRI.md.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from harmos.lib.kun.kun_digest import DIGEST_BYTES  # KUN-FL S2c-pre: the digest width, one constant

FP = 3_221_225_473  # 3 * 2^30 + 1
GEN = 5
LEAF_PREFIX = b"HARMOS-FRI-LEAF\x00"
NODE_PREFIX = b"HARMOS-FRI-NODE\x00"
ALPHA_PREFIX = b"HARMOS-FRI-ALPHA"
QUERY_PREFIX = b"HARMOS-FRI-QUERY"


# ---------- field ----------
def fp_add(a: int, b: int) -> int:
    s = a + b
    return s - FP if s >= FP else s


def fp_sub(a: int, b: int) -> int:
    return a - b if a >= b else a + FP - b


def fp_mul(a: int, b: int) -> int:
    return (a * b) % FP


def fp_pow(base: int, exp: int) -> int:
    return pow(base, exp, FP)


def fp_inv(a: int) -> int:
    return pow(a, FP - 2, FP)


def fp_from_bytes(b: bytes) -> int:
    v = 0
    for byte in b:
        v = (v * 256 + byte) % FP
    return v


def domain(size: int) -> list[int]:
    if size < 2 or size & (size - 1) != 0:
        raise ValueError(f"domain size must be a power of two >= 2; got {size}")
    omega = fp_pow(GEN, (FP - 1) // size)
    out = [1] * size
    for i in range(1, size):
        out[i] = fp_mul(out[i - 1], omega)
    return out


# ---------- merkle ----------
_WIDE_A = b"KUN-FRI-WIDE-A-V1"
_WIDE_B = b"KUN-FRI-WIDE-B-V1"

def _sha(b: bytes) -> bytes:
    """Deep-layer digest: HARMOS-W2304 (256-byte roots, 1152 classical collision
    bits, 768 quantum under BHT). Domain-separated from the batched layer."""
    from harmos.lib.kun.kun_digest import hash_digest
    return hash_digest(b, DEEP_DOMAIN)


DEEP_DOMAIN = b"kun/fri/deep/v4"


def _sha_r4(b: bytes) -> bytes:
    """LEGACY R4 wide digest (two SHA-512 calls, 128 bytes, ~2^256 collision).
    NOT used by the deep layer; kept ONLY as the parity reference for the CUDA
    kernel, which still implements R4 (see tests/test_kun_cuda_fri.py)."""
    a = hashlib.sha512(_WIDE_A + b).digest()
    c = hashlib.sha512(_WIDE_B + b + a).digest()
    return a + c


def leaf_hash_r4(v: int) -> bytes:
    return _sha_r4(LEAF_PREFIX + v.to_bytes(4, "big"))


def leaf_hash(v: int) -> bytes:
    return _sha(LEAF_PREFIX + v.to_bytes(4, "big"))


def _node_hash(l: bytes, r: bytes) -> bytes:
    return _sha(NODE_PREFIX + l + r)


def merkle_root(leaves: list[bytes]) -> bytes:
    level = list(leaves)
    while len(level) > 1:
        level = [_node_hash(level[i], level[i + 1]) for i in range(0, len(level), 2)]
    return level[0]


def merkle_path(leaves: list[bytes], index: int) -> list[bytes]:
    path: list[bytes] = []
    level = list(leaves)
    i = index
    while len(level) > 1:
        path.append(level[i ^ 1])
        level = [_node_hash(level[j], level[j + 1]) for j in range(0, len(level), 2)]
        i //= 2
    return path


def merkle_verify(
    root: bytes, leaf: bytes, index: int, path: list[bytes], count: int
) -> bool:
    if count < 2 or count & (count - 1) != 0 or index >= count:
        return False
    if len(path) != count.bit_length() - 1:
        return False
    h = leaf
    i = index
    for sib in path:
        h = _node_hash(h, sib) if i % 2 == 0 else _node_hash(sib, h)
        i //= 2
    return h == root


# ---------- proof types ----------
@dataclass(frozen=True)
class QueryRound:
    idx: int
    idx2: int
    v1: int
    v2: int
    path1: list[bytes] = field(default_factory=list)
    path2: list[bytes] = field(default_factory=list)


@dataclass(frozen=True)
class FriProof:
    n0: int
    roots: list[bytes]
    final_values: list[int]
    queries: list[list[QueryRound]]
    deep_s: int = 0
    deep_evals: tuple[int, ...] = ()
    deep_statement: bytes = b""
    folded_values: tuple[int, ...] = ()


# ---------- fiat-shamir ----------
def _be4(v: int) -> bytes:
    return v.to_bytes(4, "big")


def fs_alpha(round: int, root: bytes) -> int:
    return fp_from_bytes(_sha(ALPHA_PREFIX + _be4(round) + root))


def _query_seed(roots: list[bytes], finals: list[int], n0: int, q: int) -> bytes:
    return _sha(
        QUERY_PREFIX
        + b"".join(roots)
        + _be4(finals[0])
        + _be4(finals[1])
        + _be4(n0)
        + _be4(q)
    )


def _query_index(seed: bytes, t: int, n0: int) -> int:
    return fp_from_bytes(_sha(seed + _be4(t))) % n0


# ---------- fold ----------
def _unbiased_query_index(seed: bytes, t: int, n0: int) -> int:
    """Reduce the raw digest modulo n0 directly (no FP reduction)."""
    return int.from_bytes(_sha(seed + _be4(t)), "big") % n0


def _config_query_seed(roots, finals, n0, q, degree_bound, blowup) -> bytes:
    """Transcript seed binding degree and blowup for configured proofs."""
    return _sha(
        QUERY_PREFIX
        + b"".join(roots)
        + _be4(finals[0])
        + _be4(finals[1])
        + _be4(n0)
        + _be4(q)
        + _be4(degree_bound)
        + _be4(blowup)
    )


def _fold(v1: int, v2: int, x: int, alpha: int) -> int:
    inv2 = fp_inv(2)
    s = fp_add(v1, v2)
    d = fp_sub(v1, v2)
    inv2x = fp_inv(fp_mul(2, x))
    return fp_add(fp_mul(s, inv2), fp_mul(alpha, fp_mul(d, inv2x)))


# ---------- prover ----------
def prove(evals: list[int], num_queries: int, _seed_builder=None, _index_fn=None) -> FriProof:
    from harmos.lib.kun import kun_fl_install as _inst
    if _inst.ON:
        if _seed_builder is not None or _index_fn is not None:
            raise NotImplementedError(
                "KUN-FL lifted path takes no custom seed builder / index fn; "
                "use the base-field path with kun_fl_install.ON = False")
        return _inst.prove_lifted(evals, num_queries)
    n0 = len(evals)
    if n0 < 2 or n0 & (n0 - 1) != 0:
        raise ValueError(f"eval count must be a power of two >= 2; got {n0}")
    if num_queries < 1:
        raise ValueError(f"num_queries must be >= 1; got {num_queries}")
    for v in evals:
        if not 0 <= v < FP:
            raise ValueError(f"evaluation {v} outside field")

    roots: list[bytes] = []
    leaves_per_round: list[list[bytes]] = []
    layers: list[list[int]] = []
    cur = list(evals)

    while len(cur) > 2:
        leaves = [leaf_hash(v) for v in cur]
        root = merkle_root(leaves)
        round_i = len(roots)
        alpha = fs_alpha(round_i, root)
        half = len(cur) // 2
        dom = domain(len(cur))
        nxt = [
            _fold(cur[j], cur[j + half], dom[j], alpha) for j in range(half)
        ]
        roots.append(root)
        leaves_per_round.append(leaves)
        layers.append(list(cur))
        cur = nxt

    final_values = [cur[0], cur[1]]

    if _seed_builder is not None:
        seed = _seed_builder(roots, final_values, n0, num_queries)
    else:
        seed = _query_seed(roots, final_values, n0, num_queries)
    queries: list[list[QueryRound]] = []
    for t in range(num_queries):
        j = _index_fn(seed, t, n0) if _index_fn is not None else _query_index(seed, t, n0)
        chain: list[QueryRound] = []
        for i, leaves in enumerate(leaves_per_round):
            ni = n0 >> i
            half = ni // 2
            idx2 = (j + half) % ni
            chain.append(
                QueryRound(
                    idx=j,
                    idx2=idx2,
                    v1=layers[i][j],
                    v2=layers[i][idx2],
                    path1=merkle_path(leaves, j),
                    path2=merkle_path(leaves, idx2),
                )
            )
            j %= half
        queries.append(chain)

    return FriProof(n0=n0, roots=roots, final_values=final_values, queries=queries)


# ---------- verifier ----------
def verify(proof: FriProof, min_queries: int | None = None, config=None) -> bool:
    from harmos.lib.kun import kun_fl_install as _inst
    if _inst.ON:
        if config is not None:
            raise NotImplementedError(
                "KUN-FL lifted path does not implement the raw-config verifier; "
                "use the base-field path with kun_fl_install.ON = False")
        return _inst.verify_lifted(proof, min_queries)
    n0 = proof.n0
    if config is not None:
        try:
            if getattr(config, "domain_size", None) != n0:
                return False
            if getattr(config, "num_queries", None) is None or len(proof.queries) != config.num_queries:
                return False
            if getattr(config, "degree_bound", 0) <= 0 or getattr(config, "blowup", 0) <= 0:
                return False
            if n0 < config.blowup * config.degree_bound:
                return False
            if getattr(config, "grinding_bits", 0) != 0:
                return False
        except Exception:
            return False
    if n0 < 2 or n0 & (n0 - 1) != 0:
        return False
    if len(proof.final_values) != 2:
        return False
    rounds = n0.bit_length() - 2
    if len(proof.roots) != rounds:
        return False
    if not proof.queries:
        return False
    # Queue item 4: query count is a soundness parameter (each query buys
    # log2(blowup) proximity bits). Without a floor, a prover shrinks the
    # proof and silently collapses the margin. Optional enforcement keeps
    # legacy callers green; security-critical callers pass the config floor.
    if min_queries is not None and len(proof.queries) < min_queries:
        return False
    q = len(proof.queries)
    for v in proof.final_values:
        if not 0 <= v < FP:
            return False

    if rounds == 0:
        # n0 = 2: no folding rounds, no queries — the final values ARE the
        # commitment. Field-range is the only check.
        return all(0 <= v < FP for v in proof.final_values)

    if config is not None:
        seed = _config_query_seed(proof.roots, proof.final_values, n0, q, config.degree_bound, config.blowup)
    else:
        seed = _query_seed(proof.roots, proof.final_values, n0, q)
    for t, chain in enumerate(proof.queries):
        if len(chain) != rounds:
            return False
        expected_idx = _unbiased_query_index(seed, t, n0) if config is not None else _query_index(seed, t, n0)
        if chain[0].idx != expected_idx:
            return False

    for chain in proof.queries:
        for i, qr in enumerate(chain):
            ni = n0 >> i
            half = ni // 2
            if qr.idx >= ni or qr.idx2 != (qr.idx + half) % ni:
                return False
            if not (0 <= qr.v1 < FP and 0 <= qr.v2 < FP):
                return False
            if not merkle_verify(proof.roots[i], leaf_hash(qr.v1), qr.idx, qr.path1, ni):
                return False
            if not merkle_verify(proof.roots[i], leaf_hash(qr.v2), qr.idx2, qr.path2, ni):
                return False
            x = domain(ni)[qr.idx % half]
            alpha = fs_alpha(i, proof.roots[i])
            # Orientation: the prover folds (low, high) per pair. A query
            # index >= half sits on the HIGH element of pair idx-half, so
            # v1/v2 arrive swapped and must be restored before folding —
            # otherwise the difference term flips sign.
            first, second = (qr.v1, qr.v2) if qr.idx < half else (qr.v2, qr.v1)
            predicted = _fold(first, second, x, alpha)
            if i + 1 < len(chain):
                nxt_qr = chain[i + 1]
                if nxt_qr.idx != qr.idx % half:
                    return False
                if nxt_qr.v1 != predicted:
                    return False
            else:
                if proof.final_values[qr.idx % half] != predicted:
                    return False
    return True


# ---------- helper: polynomial evaluations over the domain ----------
def poly_evals(coeffs: list[int], n: int) -> list[int]:
    dom = domain(n)
    out = []
    for x in dom:
        acc = 0
        for c in reversed(coeffs):
            acc = fp_add(fp_mul(acc, x), c)
        out.append(acc)
    return out


# ---------- R5: DEEP-QIR deep path ----------
DEEP_ALPHA_PREFIX = b"HARMOS-FRI-DEEP-ALPHA"
DEEP_SEED_PREFIX = b"HARMOS-FRI-DEEP-SEED"
DEEP_STATEMENT_PREFIX = b"HARMOS-FRI-DEEP-STATEMENT"


def _lagrange_coeffs(evals: list[int], n: int) -> list[int]:
    """Coefficients of the unique degree-<n polynomial through
    (domain(n)[j], evals[j]). Direct O(n^2) basis construction:
    L_j(x) = prod_{k!=j} (x - w_k) / (w_j - w_k), f = sum_j ev_j * L_j.
    n is a power of two."""
    dom = domain(n)
    coeffs = [0] * n
    for j in range(n):
        # numerator: prod_{k!=j} (x - w_k), ascending coeffs
        num = [1]
        for k in range(n):
            if k == j:
                continue
            # multiply num by (x - w_k): new[i] = old[i-1] - w_k*old[i]
            shifted = [0] + num
            wk = dom[k]
            for i in range(len(num) + 1):
                a = shifted[i]
                b = fp_mul(wk, num[i]) if i < len(num) else 0
                shifted[i] = fp_sub(a, b)
            num = shifted
        # denominator: prod_{k!=j} (w_j - w_k)
        denom = 1
        for k in range(n):
            if k != j:
                denom = fp_mul(denom, fp_sub(dom[j], dom[k]))
        scale = fp_mul(evals[j], fp_inv(denom))
        for i, c in enumerate(num):
            coeffs[i] = fp_add(coeffs[i], fp_mul(c, scale))
    return coeffs


def _horner(coeffs: list[int], x: int) -> int:
    acc = 0
    for c in reversed(coeffs):
        acc = fp_add(fp_mul(acc, x), c)
    return acc


def prove_configured(evals: list[int], config) -> FriProof:
    """Security-critical prover path: enforce degree, domain, blowup,
    and query count from a RawFriConfig, and bind them into the
    transcript. Grinding credit is rejected (not implemented)."""
    if config is None:
        raise ValueError("prove_configured requires a RawFriConfig")
    if getattr(config, "grinding_bits", 0) != 0:
        raise ValueError("raw grinding not implemented; grinding_bits must be 0")
    if len(evals) != config.domain_size:
        raise ValueError(f"eval count {len(evals)} != config domain_size {config.domain_size}")
    if config.domain_size < config.blowup * config.degree_bound:
        raise ValueError("domain_size < blowup * degree_bound")
    coeffs = _lagrange_coeffs(list(evals), config.domain_size)
    if any(c != 0 for c in coeffs[config.degree_bound:]):
        raise ValueError("evaluations are not evaluations of a polynomial of degree < degree_bound")
    # KUN-FL L2c: the configured (raw-config) transcript stays BASE-FIELD.
    return prove_legacy(
        evals,
        config.num_queries,
        _seed_builder=lambda roots, finals, n0_, q_: _config_query_seed(
            roots, finals, n0_, q_, config.degree_bound, config.blowup
        ),
        _index_fn=_unbiased_query_index,
    )


def verify_configured(proof: FriProof, config) -> bool:
    """Security-critical verifier path: exact query count and config
    binding required; no min_queries=None escape hatch."""
    if config is None:
        return False
    # KUN-FL L2c: raw-config transcript stays base-field.
    return verify_legacy(proof, config=config)


def deep_statement_commitment_base(evals) -> bytes:
    """Base-field statement commitment over base-domain evals (legacy twin body)."""
    return _sha(DEEP_STATEMENT_PREFIX + b"".join(leaf_hash(int(v)) for v in evals))


def deep_statement_commitment(evals) -> bytes:
    """External statement commitment over base-domain evals.

    Under the installed lifted path (kun_fl_install.ON) this is the commitment the
    lifted prover and verifier use (fri_lifted_deep.deep_statement_commitment_ext,
    DIGEST_BYTES long); otherwise the base-field commitment is returned.
    """
    from harmos.lib.kun import kun_fl_install as _inst
    if _inst.ON:
        from harmos.lib.kun import fri_lifted_deep as _D
        return _D.deep_statement_commitment_ext(evals)
    return deep_statement_commitment_base(evals)


def prove_deep(evals: list[int], num_queries: int, s: int = 16, statement_root: bytes | None = None) -> FriProof:
    """DEEP-QIR: commit the LDE of the trace polynomial over the extended
    domain E (size s*n0), fold E down to a degree-<s column of size s, and
    sample query points z uniformly from E. The verifier reconstructs f
    (degree < n0) from deep_evals, evaluates f(z), and checks the opening
    against it AND against the committed leaf. Round-0 proximity rides the
    extended-domain structure (rho^2 regime) instead of the plain fiber."""
    from harmos.lib.kun import kun_fl_install as _inst
    if _inst.ON:
        return _inst.prove_deep_lifted(evals, num_queries, s, statement_root)
    n0 = len(evals)
    if n0 < 2 or n0 & (n0 - 1) != 0:
        raise ValueError(f"eval count must be a power of two >= 2; got {n0}")
    if s < 2 or s & (s - 1) != 0:
        raise ValueError(f"deep blowup s must be a power of two >= 2; got {s}")
    if num_queries < 1:
        raise ValueError("num_queries must be >= 1")
    for v in evals:
        if not 0 <= v < FP:
            raise ValueError(f"evaluation {v} outside field")
    if statement_root is not None:
        if len(statement_root) != DIGEST_BYTES:
            raise ValueError(f"statement_root must be DIGEST_BYTES; got {len(statement_root)}")
        if deep_statement_commitment_base(evals) != statement_root:
            raise ValueError("statement_root does not match deep_statement_commitment(evals)")
    m = s * n0
    coeffs = _lagrange_coeffs(evals, n0)
    dom_e = domain(m)
    lde = [_horner(coeffs, w) for w in dom_e]
    leaves = [leaf_hash(v) for v in lde]
    root0 = merkle_root(leaves)
    roots = [root0]
    leaves_per_round = [leaves]
    layers = [list(lde)]
    cur = list(lde)
    # Fold E down to size s (degree-<s column), NOT to 2: the terminal
    # column is real data, not a degenerate constant.
    while len(cur) > s:
        i = len(roots)
        alpha = fs_alpha(i, roots[-1])
        half = len(cur) // 2
        dom = domain(len(cur))
        nxt = [_fold(cur[j], cur[j + half], dom[j], alpha) for j in range(half)]
        leaves = [leaf_hash(v) for v in nxt]
        root = merkle_root(leaves)
        roots.append(root)
        leaves_per_round.append(leaves)
        layers.append(list(nxt))
        cur = nxt
    # DEEP terminal: f restricted to D_s (size s), committed as its own
    # Merkle root appended after the E fold chain. The fold chain over E
    # is the proximity structure; the D_s column is the DEEP-QIR terminal
    # that binds f to the commitment at the small domain.
    dom_s = domain(s)
    term_vals = [_horner(coeffs, w) for w in dom_s]
    term_leaves = [leaf_hash(v) for v in term_vals]
    term_root = merkle_root(term_leaves)
    roots.append(term_root)
    final_values = term_vals
    folded_values = tuple(cur)
    seed = _sha(
        DEEP_SEED_PREFIX
        + (statement_root or b"")
        + b"".join(roots)
        + b"".join(_be4(v) for v in final_values)
        + _be4(n0)
        + _be4(m)
        + _be4(num_queries)
    )
    queries: list[list[QueryRound]] = []
    for t in range(num_queries):
        j = _unbiased_query_index(seed, t, m)
        chain: list[QueryRound] = []
        for i, leaves in enumerate(leaves_per_round):
            ni = m >> i
            half = ni // 2
            idx2 = (j + half) % ni
            chain.append(
                QueryRound(
                    idx=j,
                    idx2=idx2,
                    v1=layers[i][j],
                    v2=layers[i][idx2],
                    path1=merkle_path(leaves, j),
                    path2=merkle_path(leaves, idx2),
                )
            )
            j %= half
        queries.append(chain)
    return FriProof(
        n0=n0,
        roots=roots,
        final_values=final_values,
        queries=queries,
        deep_s=s,
        deep_evals=tuple(evals),
        deep_statement=statement_root or b"",
        folded_values=folded_values,
    )


def verify_deep(proof: FriProof, min_queries: int | None = None, statement_root: bytes | None = None) -> bool:
    from harmos.lib.kun import kun_fl_install as _inst
    if _inst.ON:
        return _inst.verify_deep_lifted(proof, min_queries, statement_root)
    if proof.deep_s < 2 or proof.deep_s & (proof.deep_s - 1) != 0:
        return False
    s = proof.deep_s
    n0 = proof.n0
    m = s * n0
    if n0 < 2 or n0 & (n0 - 1) != 0:
        return False
    if len(proof.deep_evals) != n0:
        return False
    if len(proof.final_values) != s:
        return False
    if proof.deep_s > 0 and len(proof.folded_values) != s:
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
        if deep_statement_commitment_base(list(proof.deep_evals)) != statement_root:
            return False
    elif proof.deep_statement:
        return False
    # root-0 over E + (log2(m) - log2(s)) fold rounds down to the size-s column.
    fold_rounds = m.bit_length() - s.bit_length() + 1
    # fold_rounds E-roots + 1 terminal D_s root
    if len(proof.roots) != fold_rounds + 1:
        return False
    q = len(proof.queries)
    if q < 1:
        return False
    if min_queries is not None and q < min_queries:
        return False
    coeffs = _lagrange_coeffs(list(proof.deep_evals), n0)
    dom_e = domain(m)
    # DEEP terminal binding: f restricted to the folded domain of size s
    # must equal the committed terminal column. Without this, tampering
    # deep_evals shifts f by a Lagrange basis that vanishes on all queried
    # E-points and the f(z) check passes vacuously.
    dom_s = domain(s)
    for k in range(s):
        if _horner(coeffs, dom_s[k]) != proof.final_values[k]:
            return False
    # terminal Merkle root must match the committed D_s column
    term_leaves = [leaf_hash(v) for v in proof.final_values]
    if merkle_root(term_leaves) != proof.roots[-1]:
        return False
    # §14: full opening of the folded size-s column (roots[-2]). All s
    # values must be equal — a paired check alone misses even
    # nonconstant terminals (e.g. x^(2*n0) folds to z^2).
    if any(v != proof.folded_values[0] for v in proof.folded_values):
        return False
    if merkle_root([leaf_hash(v) for v in proof.folded_values]) != proof.roots[-2]:
        return False
    seed = _sha(
        DEEP_SEED_PREFIX
        + (statement_root or b"")
        + b"".join(proof.roots)
        + b"".join(_be4(v) for v in proof.final_values)
        + _be4(n0)
        + _be4(m)
        + _be4(q)
    )
    for t, chain in enumerate(proof.queries):
        if len(chain) != fold_rounds:
            return False
        z = _unbiased_query_index(seed, t, m)
        qr0 = chain[0]
        if qr0.idx != z or qr0.idx2 != (z + m // 2) % m:
            return False
        # Round-0 leaf binding: opening must be the committed LDE leaf...
        if not merkle_verify(proof.roots[0], leaf_hash(qr0.v1), z, qr0.path1, m):
            return False
        # ...AND equal f(z) for the unique degree-<n0 polynomial consistent
        # with deep_evals. Both checks bind: leaf -> commit, f(z) -> DEEP.
        if qr0.v1 != _horner(coeffs, dom_e[z]):
            return False
        if not merkle_verify(proof.roots[0], leaf_hash(qr0.v2), qr0.idx2, qr0.path2, m):
            return False
        # The paired opening is bound to the same interpolant as well.
        if qr0.v2 != _horner(coeffs, dom_e[qr0.idx2]):
            return False
    fold_rounds = m.bit_length() - s.bit_length() + 1
    for chain in proof.queries:
        if len(chain) != fold_rounds:
            return False
        for i, qr in enumerate(chain):
            ni = m >> i
            half = ni // 2
            if qr.idx >= ni or qr.idx2 != (qr.idx + half) % ni:
                return False
            if not (0 <= qr.v1 < FP and 0 <= qr.v2 < FP):
                return False
            if i > 0:
                if not merkle_verify(proof.roots[i], leaf_hash(qr.v1), qr.idx, qr.path1, ni):
                    return False
                if not merkle_verify(proof.roots[i], leaf_hash(qr.v2), qr.idx2, qr.path2, ni):
                    return False
            x = domain(ni)[qr.idx % half]
            # Prover sequencing: roots starts as [root0] and the fold loop
            # runs i = len(roots) from 1, so fold round j uses
            # fs_alpha(j+1, roots[j]) -- the round index is offset by one
            # and the alpha derives from the INPUT column's root. DEEP_ALPHA
            # is never used in the fold chain.
            alpha = fs_alpha(i + 1, proof.roots[i])
            first, second = (qr.v1, qr.v2) if qr.idx < half else (qr.v2, qr.v1)
            predicted = _fold(first, second, x, alpha)
            if i + 1 < len(chain):
                if chain[i + 1].idx != qr.idx % half:
                    return False
                if chain[i + 1].v1 != predicted:
                    return False
            else:
                # Terminal round: after log2(n0) folds the degree bound is
                # < n0 / 2^log2(n0) = 1, so the size-s folded column is
                # constant. The two openings must agree; this closes the
                # previously discarded terminal fold. (final_values is f on
                # D_s, a different object, and is bound separately above.)
                if qr.v1 != qr.v2:
                    return False
    return True


def merkle_root_r4(leaves):
    """Legacy R4 tree root: runs merkle_root with _sha swapped to _sha_r4.
    Used ONLY for the CUDA parity test (the CUDA kernel implements R4)."""
    global _sha
    orig = _sha
    _sha = _sha_r4
    try:
        return merkle_root(leaves)
    finally:
        _sha = orig

# ---------- KUN-FL install: pinned base-field legacy entry points ----------
# Byte-identical to the pre-install implementations (the guard that routes to
# the lifted path is removed). They exist so the base-field semantics and the
# rust differentials stay reachable after kun_fl_install.ON is flipped True.
def prove_legacy(evals: list[int], num_queries: int, _seed_builder=None, _index_fn=None) -> FriProof:
    n0 = len(evals)
    if n0 < 2 or n0 & (n0 - 1) != 0:
        raise ValueError(f"eval count must be a power of two >= 2; got {n0}")
    if num_queries < 1:
        raise ValueError(f"num_queries must be >= 1; got {num_queries}")
    for v in evals:
        if not 0 <= v < FP:
            raise ValueError(f"evaluation {v} outside field")

    roots: list[bytes] = []
    leaves_per_round: list[list[bytes]] = []
    layers: list[list[int]] = []
    cur = list(evals)

    while len(cur) > 2:
        leaves = [leaf_hash(v) for v in cur]
        root = merkle_root(leaves)
        round_i = len(roots)
        alpha = fs_alpha(round_i, root)
        half = len(cur) // 2
        dom = domain(len(cur))
        nxt = [
            _fold(cur[j], cur[j + half], dom[j], alpha) for j in range(half)
        ]
        roots.append(root)
        leaves_per_round.append(leaves)
        layers.append(list(cur))
        cur = nxt

    final_values = [cur[0], cur[1]]

    if _seed_builder is not None:
        seed = _seed_builder(roots, final_values, n0, num_queries)
    else:
        seed = _query_seed(roots, final_values, n0, num_queries)
    queries: list[list[QueryRound]] = []
    for t in range(num_queries):
        j = _index_fn(seed, t, n0) if _index_fn is not None else _query_index(seed, t, n0)
        chain: list[QueryRound] = []
        for i, leaves in enumerate(leaves_per_round):
            ni = n0 >> i
            half = ni // 2
            idx2 = (j + half) % ni
            chain.append(
                QueryRound(
                    idx=j,
                    idx2=idx2,
                    v1=layers[i][j],
                    v2=layers[i][idx2],
                    path1=merkle_path(leaves, j),
                    path2=merkle_path(leaves, idx2),
                )
            )
            j %= half
        queries.append(chain)

    return FriProof(n0=n0, roots=roots, final_values=final_values, queries=queries)


def verify_legacy(proof: FriProof, min_queries: int | None = None, config=None) -> bool:
    n0 = proof.n0
    if config is not None:
        try:
            if getattr(config, "domain_size", None) != n0:
                return False
            if getattr(config, "num_queries", None) is None or len(proof.queries) != config.num_queries:
                return False
            if getattr(config, "degree_bound", 0) <= 0 or getattr(config, "blowup", 0) <= 0:
                return False
            if n0 < config.blowup * config.degree_bound:
                return False
            if getattr(config, "grinding_bits", 0) != 0:
                return False
        except Exception:
            return False
    if n0 < 2 or n0 & (n0 - 1) != 0:
        return False
    if len(proof.final_values) != 2:
        return False
    rounds = n0.bit_length() - 2
    if len(proof.roots) != rounds:
        return False
    if not proof.queries:
        return False
    # Queue item 4: query count is a soundness parameter (each query buys
    # log2(blowup) proximity bits). Without a floor, a prover shrinks the
    # proof and silently collapses the margin. Optional enforcement keeps
    # legacy callers green; security-critical callers pass the config floor.
    if min_queries is not None and len(proof.queries) < min_queries:
        return False
    q = len(proof.queries)
    for v in proof.final_values:
        if not 0 <= v < FP:
            return False

    if rounds == 0:
        # n0 = 2: no folding rounds, no queries — the final values ARE the
        # commitment. Field-range is the only check.
        return all(0 <= v < FP for v in proof.final_values)

    if config is not None:
        seed = _config_query_seed(proof.roots, proof.final_values, n0, q, config.degree_bound, config.blowup)
    else:
        seed = _query_seed(proof.roots, proof.final_values, n0, q)
    for t, chain in enumerate(proof.queries):
        if len(chain) != rounds:
            return False
        expected_idx = _unbiased_query_index(seed, t, n0) if config is not None else _query_index(seed, t, n0)
        if chain[0].idx != expected_idx:
            return False

    for chain in proof.queries:
        for i, qr in enumerate(chain):
            ni = n0 >> i
            half = ni // 2
            if qr.idx >= ni or qr.idx2 != (qr.idx + half) % ni:
                return False
            if not (0 <= qr.v1 < FP and 0 <= qr.v2 < FP):
                return False
            if not merkle_verify(proof.roots[i], leaf_hash(qr.v1), qr.idx, qr.path1, ni):
                return False
            if not merkle_verify(proof.roots[i], leaf_hash(qr.v2), qr.idx2, qr.path2, ni):
                return False
            x = domain(ni)[qr.idx % half]
            alpha = fs_alpha(i, proof.roots[i])
            # Orientation: the prover folds (low, high) per pair. A query
            # index >= half sits on the HIGH element of pair idx-half, so
            # v1/v2 arrive swapped and must be restored before folding —
            # otherwise the difference term flips sign.
            first, second = (qr.v1, qr.v2) if qr.idx < half else (qr.v2, qr.v1)
            predicted = _fold(first, second, x, alpha)
            if i + 1 < len(chain):
                nxt_qr = chain[i + 1]
                if nxt_qr.idx != qr.idx % half:
                    return False
                if nxt_qr.v1 != predicted:
                    return False
            else:
                if proof.final_values[qr.idx % half] != predicted:
                    return False
    return True


def prove_deep_legacy(evals: list[int], num_queries: int, s: int = 16, statement_root: bytes | None = None) -> FriProof:
    """DEEP-QIR: commit the LDE of the trace polynomial over the extended
    domain E (size s*n0), fold E down to a degree-<s column of size s, and
    sample query points z uniformly from E. The verifier reconstructs f
    (degree < n0) from deep_evals, evaluates f(z), and checks the opening
    against it AND against the committed leaf. Round-0 proximity rides the
    extended-domain structure (rho^2 regime) instead of the plain fiber."""
    n0 = len(evals)
    if n0 < 2 or n0 & (n0 - 1) != 0:
        raise ValueError(f"eval count must be a power of two >= 2; got {n0}")
    if s < 2 or s & (s - 1) != 0:
        raise ValueError(f"deep blowup s must be a power of two >= 2; got {s}")
    if num_queries < 1:
        raise ValueError("num_queries must be >= 1")
    for v in evals:
        if not 0 <= v < FP:
            raise ValueError(f"evaluation {v} outside field")
    if statement_root is not None:
        if len(statement_root) != DIGEST_BYTES:
            raise ValueError(f"statement_root must be DIGEST_BYTES; got {len(statement_root)}")
        if deep_statement_commitment_base(evals) != statement_root:
            raise ValueError("statement_root does not match deep_statement_commitment(evals)")
    m = s * n0
    coeffs = _lagrange_coeffs(evals, n0)
    dom_e = domain(m)
    lde = [_horner(coeffs, w) for w in dom_e]
    leaves = [leaf_hash(v) for v in lde]
    root0 = merkle_root(leaves)
    roots = [root0]
    leaves_per_round = [leaves]
    layers = [list(lde)]
    cur = list(lde)
    # Fold E down to size s (degree-<s column), NOT to 2: the terminal
    # column is real data, not a degenerate constant.
    while len(cur) > s:
        i = len(roots)
        alpha = fs_alpha(i, roots[-1])
        half = len(cur) // 2
        dom = domain(len(cur))
        nxt = [_fold(cur[j], cur[j + half], dom[j], alpha) for j in range(half)]
        leaves = [leaf_hash(v) for v in nxt]
        root = merkle_root(leaves)
        roots.append(root)
        leaves_per_round.append(leaves)
        layers.append(list(nxt))
        cur = nxt
    # DEEP terminal: f restricted to D_s (size s), committed as its own
    # Merkle root appended after the E fold chain. The fold chain over E
    # is the proximity structure; the D_s column is the DEEP-QIR terminal
    # that binds f to the commitment at the small domain.
    dom_s = domain(s)
    term_vals = [_horner(coeffs, w) for w in dom_s]
    term_leaves = [leaf_hash(v) for v in term_vals]
    term_root = merkle_root(term_leaves)
    roots.append(term_root)
    final_values = term_vals
    folded_values = tuple(cur)
    seed = _sha(
        DEEP_SEED_PREFIX
        + (statement_root or b"")
        + b"".join(roots)
        + b"".join(_be4(v) for v in final_values)
        + _be4(n0)
        + _be4(m)
        + _be4(num_queries)
    )
    queries: list[list[QueryRound]] = []
    for t in range(num_queries):
        j = _unbiased_query_index(seed, t, m)
        chain: list[QueryRound] = []
        for i, leaves in enumerate(leaves_per_round):
            ni = m >> i
            half = ni // 2
            idx2 = (j + half) % ni
            chain.append(
                QueryRound(
                    idx=j,
                    idx2=idx2,
                    v1=layers[i][j],
                    v2=layers[i][idx2],
                    path1=merkle_path(leaves, j),
                    path2=merkle_path(leaves, idx2),
                )
            )
            j %= half
        queries.append(chain)
    return FriProof(
        n0=n0,
        roots=roots,
        final_values=final_values,
        queries=queries,
        deep_s=s,
        deep_evals=tuple(evals),
        deep_statement=statement_root or b"",
        folded_values=folded_values,
    )


def verify_deep_legacy(proof: FriProof, min_queries: int | None = None, statement_root: bytes | None = None) -> bool:
    if proof.deep_s < 2 or proof.deep_s & (proof.deep_s - 1) != 0:
        return False
    s = proof.deep_s
    n0 = proof.n0
    m = s * n0
    if n0 < 2 or n0 & (n0 - 1) != 0:
        return False
    if len(proof.deep_evals) != n0:
        return False
    if len(proof.final_values) != s:
        return False
    if proof.deep_s > 0 and len(proof.folded_values) != s:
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
        if deep_statement_commitment_base(list(proof.deep_evals)) != statement_root:
            return False
    elif proof.deep_statement:
        return False
    # root-0 over E + (log2(m) - log2(s)) fold rounds down to the size-s column.
    fold_rounds = m.bit_length() - s.bit_length() + 1
    # fold_rounds E-roots + 1 terminal D_s root
    if len(proof.roots) != fold_rounds + 1:
        return False
    q = len(proof.queries)
    if q < 1:
        return False
    if min_queries is not None and q < min_queries:
        return False
    coeffs = _lagrange_coeffs(list(proof.deep_evals), n0)
    dom_e = domain(m)
    # DEEP terminal binding: f restricted to the folded domain of size s
    # must equal the committed terminal column. Without this, tampering
    # deep_evals shifts f by a Lagrange basis that vanishes on all queried
    # E-points and the f(z) check passes vacuously.
    dom_s = domain(s)
    for k in range(s):
        if _horner(coeffs, dom_s[k]) != proof.final_values[k]:
            return False
    # terminal Merkle root must match the committed D_s column
    term_leaves = [leaf_hash(v) for v in proof.final_values]
    if merkle_root(term_leaves) != proof.roots[-1]:
        return False
    # §14: full opening of the folded size-s column (roots[-2]). All s
    # values must be equal — a paired check alone misses even
    # nonconstant terminals (e.g. x^(2*n0) folds to z^2).
    if any(v != proof.folded_values[0] for v in proof.folded_values):
        return False
    if merkle_root([leaf_hash(v) for v in proof.folded_values]) != proof.roots[-2]:
        return False
    seed = _sha(
        DEEP_SEED_PREFIX
        + (statement_root or b"")
        + b"".join(proof.roots)
        + b"".join(_be4(v) for v in proof.final_values)
        + _be4(n0)
        + _be4(m)
        + _be4(q)
    )
    for t, chain in enumerate(proof.queries):
        if len(chain) != fold_rounds:
            return False
        z = _unbiased_query_index(seed, t, m)
        qr0 = chain[0]
        if qr0.idx != z or qr0.idx2 != (z + m // 2) % m:
            return False
        # Round-0 leaf binding: opening must be the committed LDE leaf...
        if not merkle_verify(proof.roots[0], leaf_hash(qr0.v1), z, qr0.path1, m):
            return False
        # ...AND equal f(z) for the unique degree-<n0 polynomial consistent
        # with deep_evals. Both checks bind: leaf -> commit, f(z) -> DEEP.
        if qr0.v1 != _horner(coeffs, dom_e[z]):
            return False
        if not merkle_verify(proof.roots[0], leaf_hash(qr0.v2), qr0.idx2, qr0.path2, m):
            return False
        # The paired opening is bound to the same interpolant as well.
        if qr0.v2 != _horner(coeffs, dom_e[qr0.idx2]):
            return False
    fold_rounds = m.bit_length() - s.bit_length() + 1
    for chain in proof.queries:
        if len(chain) != fold_rounds:
            return False
        for i, qr in enumerate(chain):
            ni = m >> i
            half = ni // 2
            if qr.idx >= ni or qr.idx2 != (qr.idx + half) % ni:
                return False
            if not (0 <= qr.v1 < FP and 0 <= qr.v2 < FP):
                return False
            if i > 0:
                if not merkle_verify(proof.roots[i], leaf_hash(qr.v1), qr.idx, qr.path1, ni):
                    return False
                if not merkle_verify(proof.roots[i], leaf_hash(qr.v2), qr.idx2, qr.path2, ni):
                    return False
            x = domain(ni)[qr.idx % half]
            # Prover sequencing: roots starts as [root0] and the fold loop
            # runs i = len(roots) from 1, so fold round j uses
            # fs_alpha(j+1, roots[j]) -- the round index is offset by one
            # and the alpha derives from the INPUT column's root. DEEP_ALPHA
            # is never used in the fold chain.
            alpha = fs_alpha(i + 1, proof.roots[i])
            first, second = (qr.v1, qr.v2) if qr.idx < half else (qr.v2, qr.v1)
            predicted = _fold(first, second, x, alpha)
            if i + 1 < len(chain):
                if chain[i + 1].idx != qr.idx % half:
                    return False
                if chain[i + 1].v1 != predicted:
                    return False
            else:
                # Terminal round: after log2(n0) folds the degree bound is
                # < n0 / 2^log2(n0) = 1, so the size-s folded column is
                # constant. The two openings must agree; this closes the
                # previously discarded terminal fold. (final_values is f on
                # D_s, a different object, and is bound separately above.)
                if qr.v1 != qr.v2:
                    return False
    return True

