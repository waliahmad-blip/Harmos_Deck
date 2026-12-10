"""B3-M4 — R1CS arithmetization of the batched FRI fold-chain verifier.

Arithmetizes, per queried position, the ALGEBRAIC core of
harmos.lib.kun.batched.batched_verify: the rho-combination of the level-0
payload groups, the alpha-power fold checks for every round, and the
fold-output equalities. Merkle/hash binding of the claimed values to the
commitments is OUT OF SCOPE here — it is M5's cost center (see
docs/DECISIONS/B3-M4-INNER-HASH.md).

Constraint convention: A(.) * B(.) = C(.) over KoalaBear, variable 0 is
the constant ONE. Quadratic constraints are those whose B side touches a
variable other than ONE. Mirror: harmos-kun-rs/src/batched_r1cs.rs —
byte-identical canonical serialization (differential via kun_b3r1cs_diff).
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass

P = 2130706433

Row = dict[int, int]
Constraint = tuple[Row, Row, Row]


@dataclass(frozen=True)
class Layout:
    T: int
    f: int
    r: int
    idx_one: int
    idx_rho: int
    base_alpha: int
    base_rp: int
    base_ap: int
    base_pl: int
    base_pt: int
    base_cb: int
    base_va: int
    base_pf: int
    base_fd: int
    base_nv: int
    n_vars: int


def make_layout(T: int, f: int, r: int) -> Layout:
    if T < 1 or f < 2 or f & (f - 1) or r < 1:
        raise ValueError("bad shape")
    one = 0
    rho = 1
    alpha = 2
    rp = alpha + r
    ap = rp + T
    pl = ap + r * f
    pt = pl + T * f
    cb = pt + T * f
    va = cb + f
    pf = va + r * f
    fd = pf + r * f
    nv = fd + r
    return Layout(T, f, r, one, rho, alpha, rp, ap, pl, pt, cb, va, pf, fd, nv, nv + r)


def _red(x: int) -> int:
    return x % P


def build_cs(T: int, f: int, r: int) -> tuple[Layout, list[Constraint]]:
    L = make_layout(T, f, r)
    cs: list[Constraint] = []

    def add(a: Row, b: Row, c: Row) -> None:
        cs.append((
            {i: _red(v) for i, v in a.items()},
            {i: _red(v) for i, v in b.items()},
            {i: _red(v) for i, v in c.items()},
        ))

    ONE = {L.idx_one: 1}
    # rhopow[0] = 1
    add(dict(ONE), dict(ONE), {L.base_rp: 1})
    # rhopow[t+1] = rhopow[t] * rho
    for t in range(1, T):
        add({L.base_rp + t - 1: 1}, {L.idx_rho: 1}, {L.base_rp + t: 1})
    for k in range(r):
        ak = L.base_alpha + k
        # apow[k][0] = 1
        add(dict(ONE), dict(ONE), {L.base_ap + k * f: 1})
        # apow[k][j+1] = apow[k][j] * alpha_k
        for j in range(1, f):
            add({L.base_ap + k * f + j - 1: 1}, {ak: 1}, {L.base_ap + k * f + j: 1})
    # combined[j] partials: rhopow[t] * payload[t][j] = partial[t][j]
    for j in range(f):
        for t in range(T):
            add(
                {L.base_rp + t: 1},
                {L.base_pl + t * f + j: 1},
                {L.base_pt + t * f + j: 1},
            )
        # combined[j] = sum_t partial[t][j]  (linear)
        add(
            {L.base_pt + t * f + j: 1 for t in range(T)},
            dict(ONE),
            {L.base_cb + j: 1},
        )
    # fold partials: apow[k][j] * vals[k][j] = pf[k][j]
    for k in range(r):
        for j in range(f):
            add(
                {L.base_ap + k * f + j: 1},
                {L.base_va + k * f + j: 1},
                {L.base_pf + k * f + j: 1},
            )
        # fold[k] = sum_j pf[k][j]  (linear)
        add(
            {L.base_pf + k * f + j: 1 for j in range(f)},
            dict(ONE),
            {L.base_fd + k: 1},
        )
        # equality: fold[k] - nextval[k] = 0
        add(
            {L.base_fd + k: 1, L.base_nv + k: P - 1},
            dict(ONE),
            {},
        )
    return L, cs


def counts(cs: list[Constraint]) -> tuple[int, int, int]:
    quad = sum(1 for _a, b, _c in cs if b != {0: 1})
    lin = len(cs) - quad
    return quad, lin, len(cs)


def canonical_bytes(cs: list[Constraint]) -> bytes:
    def ser_row(row: Row) -> str:
        return ",".join(f"{i}:{row[i]}" for i in sorted(row))

    return ";".join(
        f"{ser_row(a)}|{ser_row(b)}|{ser_row(c)}" for a, b, c in cs
    ).encode()


def structural_fingerprint(T: int, f: int, r: int) -> str:
    _L, cs = build_cs(T, f, r)
    return hashlib.sha512(canonical_bytes(cs)).hexdigest()


def synth_witness(T: int, f: int, r: int) -> tuple[Layout, list[int]]:
    """Deterministic satisfying witness (mirrored in Rust) for the differential."""
    L = make_layout(T, f, r)
    w = [0] * L.n_vars
    w[L.idx_one] = 1
    rho = (T * 31 + 7) % P
    w[L.idx_rho] = rho
    alphas = [(k * 101 + 5) % P for k in range(r)]
    for k in range(r):
        w[L.base_alpha + k] = alphas[k]
    w[L.base_rp] = 1
    for t in range(1, T):
        w[L.base_rp + t] = w[L.base_rp + t - 1] * rho % P
    payload = [[(t * 7 + j * 13 + 1) % P for j in range(f)] for t in range(T)]
    for t in range(T):
        for j in range(f):
            w[L.base_pl + t * f + j] = payload[t][j]
            w[L.base_pt + t * f + j] = w[L.base_rp + t] * payload[t][j] % P
    for j in range(f):
        w[L.base_cb + j] = sum(w[L.base_pt + t * f + j] for t in range(T)) % P
    for k in range(r):
        w[L.base_ap + k * f] = 1
        for j in range(1, f):
            w[L.base_ap + k * f + j] = w[L.base_ap + k * f + j - 1] * alphas[k] % P
        for j in range(f):
            w[L.base_va + k * f + j] = (k * 17 + j * 5 + 3) % P
            w[L.base_pf + k * f + j] = (
                w[L.base_ap + k * f + j] * w[L.base_va + k * f + j] % P
            )
        w[L.base_fd + k] = sum(w[L.base_pf + k * f + j] for j in range(f)) % P
        w[L.base_nv + k] = w[L.base_fd + k]
    return L, w


def witness_from_query(pr, qp, alphas=None):
    """Build the K6-B1 witness for one query.

    K6-B1 uses a per-query rho_q and a per-query committed fold chain.
    The witness must therefore use qp.chain_roots for alpha derivation,
    qp.levels for intermediate folded values, and qp.qfinal for the terminal
    folded target. The optional alphas argument is retained for callers but is
    not authoritative when qp.chain_roots is present.
    """
    from harmos.lib.kun import batched as _kb

    P = _kb.P
    T = pr.trace_count
    f = pr.fold_factor
    r = len(pr.round_roots)
    L = make_layout(T, f, r)
    w = [0] * L.n_vars

    w[L.idx_one] = 1
    rho_q = _kb._challenge(
        b"kun/batch/rho",
        pr.root0,
        qp.idx0.to_bytes(4, "big"),
    )
    w[L.idx_rho] = rho_q

    chain_roots = list(getattr(qp, "chain_roots", []) or [])
    if len(chain_roots) >= r:
        alphas_q = [
            _kb._challenge(
                b"kun/batch/alpha",
                chain_roots[k],
                k.to_bytes(4, "big"),
            )
            for k in range(r)
        ]
    elif alphas is not None and len(alphas) >= r:
        alphas_q = [int(x) % P for x in alphas[:r]]
    else:
        roots = [pr.root0, *pr.round_roots]
        alphas_q = [
            _kb._challenge(
                b"kun/batch/alpha",
                roots[k],
                k.to_bytes(4, "big"),
            )
            for k in range(r)
        ]

    for k in range(r):
        w[L.base_alpha + k] = alphas_q[k] % P

    w[L.base_rp] = 1
    for t in range(1, T):
        w[L.base_rp + t] = w[L.base_rp + t - 1] * rho_q % P

    for k in range(r):
        w[L.base_ap + k * f] = 1
        for j in range(1, f):
            w[L.base_ap + k * f + j] = (
                w[L.base_ap + k * f + j - 1] * alphas_q[k] % P
            )

    for j in range(f):
        if len(qp.group0[j]) != T:
            raise ValueError("group0 row length mismatch")
        for t in range(T):
            pv = int(qp.group0[j][t]) % P
            w[L.base_pl + t * f + j] = pv
            w[L.base_pt + t * f + j] = w[L.base_rp + t] * pv % P

    for j in range(f):
        w[L.base_cb + j] = sum(
            w[L.base_pt + t * f + j] for t in range(T)
        ) % P

    for j in range(f):
        w[L.base_va + j] = w[L.base_cb + j]
    for k in range(1, r):
        if k - 1 >= len(qp.levels):
            raise ValueError("missing K6-B1 intermediate level")
        vals = qp.levels[k - 1].values
        if len(vals) != f:
            raise ValueError("level values length mismatch")
        for j in range(f):
            w[L.base_va + k * f + j] = int(vals[j]) % P

    for k in range(r):
        for j in range(f):
            w[L.base_pf + k * f + j] = (
                w[L.base_ap + k * f + j] *
                w[L.base_va + k * f + j] % P
            )
        w[L.base_fd + k] = sum(
            w[L.base_pf + k * f + j] for j in range(f)
        ) % P

    i = qp.idx0
    for k in range(r):
        i //= f
        if k + 1 < r:
            if k >= len(qp.levels):
                raise ValueError("missing K6-B1 target level")
            w[L.base_nv + k] = int(qp.levels[k].values[i % f]) % P
        else:
            w[L.base_nv + k] = int(getattr(qp, "qfinal", 0)) % P

    return L, w


def satisfy(L: Layout, cs: list[Constraint], w: list[int]) -> bool:
    if len(w) != L.n_vars:
        return False

    def ev(row: Row) -> int:
        return sum(v * w[i] for i, v in row.items()) % P

    return all(ev(a) * ev(b) % P == ev(c) for a, b, c in cs)
