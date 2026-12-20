"""B3-M4 — R1CS arithmetization of the batched FRI fold-chain verifier.

Arithmetizes, per queried position, the ALGEBRAIC core of
harmos.lib.kun.batched.batched_verify: the rho-combination of the level-0
payload groups, the alpha-power fold checks for every round, and the
fold-output equalities. Merkle/hash binding of the claimed values to the
commitments is OUT OF SCOPE here — it is M5's cost center (see
docs/DECISIONS/B3-M4-INNER-HASH.md).

B2: folding challenges are extension-field elements in F_{p^4} over
KoalaBear (x^4 - x - 5, irreducible, Rabin-verified at import). Each round
k carries a 4-coefficient alpha_k = (a0,a1,a2,a3). The apow chain
apow[k][j] = alpha_k^j is computed in F_{p^4} via schoolbook extension
multiplication, arithmetized with 16 auxiliary product variables per step
and the reduction x^4 = x + 5 (EXT_C = 5). Fold partials pf[k][j] are the
extension product apow[k][j] * va[k][j] where the level value va is embedded
as (v,0,0,0), so each coefficient of pf is apow_c * v. The committed fold
output is coefficient 0: fd[k][0] = nv[k].

Constraint convention: A(.) * B(.) = C(.) over KoalaBear, variable 0 is
the constant ONE. Quadratic constraints are those whose B side touches a
variable other than ONE. Mirror: harmos-kun-rs/src/batched_r1cs.rs —
byte-identical canonical serialization (differential via kun_b3r1cs_diff).
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass

P = 2130706433
EXT_C = 5  # x^4 = x + 5 in F_P[x]/(x^4 - x - 5)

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
    base_aux: int
    base_raux: int
    n_vars: int


def make_layout(T: int, f: int, r: int) -> Layout:
    if T < 1 or f < 2 or f & (f - 1) or r < 1:
        raise ValueError("bad shape")
    one = 0
    rho = 1
    alpha = 5
    rp = alpha + 4 * r
    ap = rp + 4 * T
    pl = ap + r * f * 4
    pt = pl + T * f * 4
    cb = pt + T * f * 4
    va = cb + f * 4
    pf = va + r * f
    fd = pf + r * f * 4
    nv = fd + r * 4
    aux = nv + r
    raux = aux + 16 * r * (f - 1)
    return Layout(T, f, r, one, rho, alpha, rp, ap, pl, pt, cb, va, pf, fd, nv, aux, raux, raux + 16 * T * (f - 1))


def _red(x: int) -> int:
    return x % P


def _ext_reduce(d):
    """Reduce degree sums d[0..6] mod x^4 - x - 5. Returns 4 coeffs."""
    d0, d1, d2, d3, d4, d5, d6 = d
    return (
        (d0 + EXT_C * d4) % P,
        (d1 + d4 + EXT_C * d5) % P,
        (d2 + d5 + EXT_C * d6) % P,
        (d3 + d6) % P,
    )


def _fill_extmul_step(w, L, k, j, apow, alpha):
    """Fill 16 aux products and the 4 output coeffs for apow[k][j] = apow[k][j-1] * alpha_k.

    apow and alpha are 4-tuples of ints mod P. Writes w in place and returns
    the resulting 4-tuple. Aux slot for product s_ij = apow[i]*alpha[jj] is
    base_aux + 16*(k*(f-1) + (j-1)) + i*4 + jj.
    """
    f = L.f
    off = L.base_aux + 16 * (k * (f - 1) + (j - 1))
    s = [0] * 16
    for i in range(4):
        for jj in range(4):
            s[i * 4 + jj] = apow[i] * alpha[jj] % P
            w[off + i * 4 + jj] = s[i * 4 + jj]
    d = [0] * 7
    for i in range(4):
        for jj in range(4):
            d[i + jj] = (d[i + jj] + s[i * 4 + jj]) % P
    c = _ext_reduce(d)
    base = L.base_ap + (k * f + j) * 4
    for cc in range(4):
        w[base + cc] = c[cc]
    return c


def _fill_rho_extmul_step(w, L, t, rp, rho):
    """Fill 16 raux products and the 4 output coeffs for rhopow[t] = rhopow[t-1] * rho.

    Aux slot for product s_ij = rp[i]*rho[jj] is
    base_raux + 16*(t-1) + i*4 + jj. Writes w in place, returns the 4-tuple.
    """
    off = L.base_raux + 16 * (t - 1)
    s = [0] * 16
    for i in range(4):
        for jj in range(4):
            s[i * 4 + jj] = rp[i] * rho[jj] % P
            w[off + i * 4 + jj] = s[i * 4 + jj]
    d = [0] * 7
    for i in range(4):
        for jj in range(4):
            d[i + jj] = (d[i + jj] + s[i * 4 + jj]) % P
    c = _ext_reduce(d)
    base = L.base_rp + t * 4
    for cc in range(4):
        w[base + cc] = c[cc]
    return c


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
    # R1: rhopow chain is an F_{p^4} chain. rhopow[t] occupies 4 vars at
    # base_rp + 4*t; idx_rho holds the 4 rho coefficients.
    # rhopow[0] = (1,0,0,0)
    add(dict(ONE), dict(ONE), {L.base_rp: 1})
    for cc in range(1, 4):
        add({}, dict(ONE), {L.base_rp + cc: 1})
    # rhopow[t+1] = rhopow[t] * rho (schoolbook ext-mul, 16 aux in raux)
    for t in range(1, T):
        roff = L.base_raux + 16 * (t - 1)
        for i in range(4):
            for jj in range(4):
                add(
                    {L.base_rp + (t - 1) * 4 + i: 1},
                    {L.idx_rho + jj: 1},
                    {roff + i * 4 + jj: 1},
                )
        add(
            {roff + 0: 1, roff + 7: EXT_C, roff + 10: EXT_C, roff + 13: EXT_C},
            dict(ONE),
            {L.base_rp + t * 4 + 0: 1},
        )
        add(
            {roff + 1: 1, roff + 4: 1, roff + 7: 1, roff + 10: 1, roff + 13: 1,
             roff + 11: EXT_C, roff + 14: EXT_C},
            dict(ONE),
            {L.base_rp + t * 4 + 1: 1},
        )
        add(
            {roff + 2: 1, roff + 5: 1, roff + 8: 1, roff + 11: 1, roff + 14: 1,
             roff + 15: EXT_C},
            dict(ONE),
            {L.base_rp + t * 4 + 2: 1},
        )
        add(
            {roff + 3: 1, roff + 6: 1, roff + 9: 1, roff + 12: 1, roff + 15: 1},
            dict(ONE),
            {L.base_rp + t * 4 + 3: 1},
        )
    for k in range(r):
        ak0 = L.base_alpha + 4 * k
        # apow[k][0] = (1,0,0,0)
        add(dict(ONE), dict(ONE), {L.base_ap + (k * f + 0) * 4: 1})
        for cc in range(1, 4):
            add({}, dict(ONE), {L.base_ap + (k * f + 0) * 4 + cc: 1})
        # apow[k][j] = apow[k][j-1] * alpha_k  (schoolbook ext-mul, 16 aux)
        for j in range(1, f):
            aoff = L.base_aux + 16 * (k * (f - 1) + (j - 1))
            for i in range(4):
                for jj in range(4):
                    add(
                        {L.base_ap + (k * f + (j - 1)) * 4 + i: 1},
                        {ak0 + jj: 1},
                        {aoff + i * 4 + jj: 1},
                    )
            # Degree sums of s[i][jj] = apow[i]*alpha[jj] (deg i+jj):
            # deg0: s0 | deg1: s1,s4 | deg2: s2,s5,s8 | deg3: s3,s6,s9,s12
            # deg4: s7,s10,s13 | deg5: s11,s14 | deg6: s15
            # Reduce mod x^4 = x + 5: x^4=x+5, x^5=x^2+5x, x^6=x^3+5x^2.
            # c0 = s0 + 5*(s7+s10+s13)
            add(
                {aoff + 0: 1, aoff + 7: EXT_C, aoff + 10: EXT_C, aoff + 13: EXT_C},
                dict(ONE),
                {L.base_ap + (k * f + j) * 4 + 0: 1},
            )
            # c1 = (s1+s4) + (s7+s10+s13) + 5*(s11+s14)
            add(
                {aoff + 1: 1, aoff + 4: 1, aoff + 7: 1, aoff + 10: 1, aoff + 13: 1,
                 aoff + 11: EXT_C, aoff + 14: EXT_C},
                dict(ONE),
                {L.base_ap + (k * f + j) * 4 + 1: 1},
            )
            # c2 = (s2+s5+s8) + (s11+s14) + 5*s15
            add(
                {aoff + 2: 1, aoff + 5: 1, aoff + 8: 1, aoff + 11: 1, aoff + 14: 1,
                 aoff + 15: EXT_C},
                dict(ONE),
                {L.base_ap + (k * f + j) * 4 + 2: 1},
            )
            # c3 = (s3+s6+s9+s12) + s15
            add(
                {aoff + 3: 1, aoff + 6: 1, aoff + 9: 1, aoff + 12: 1, aoff + 15: 1},
                dict(ONE),
                {L.base_ap + (k * f + j) * 4 + 3: 1},
            )
    # R1: combined[j] partials in F_{p^4}: rhopow[t][c] * payload[t][j]
    # = partial[t][j][c] (payload embedded (v,0,0,0), so partial[c] = rp[c]*v).
    # combined[j][c] = sum_t partial[t][j][c]; committed cb[j] = coeff 0.
    for j in range(f):
        for t in range(T):
            for cc in range(4):
                add(
                    {L.base_rp + t * 4 + cc: 1},
                    {L.base_pl + t * f + j: 1},
                    {L.base_pt + (t * f + j) * 4 + cc: 1},
                )
        for cc in range(4):
            add(
                {L.base_pt + (t * f + j) * 4 + cc: 1 for t in range(T)},
                dict(ONE),
                {L.base_cb + j * 4 + cc: 1},
            )
    # fold partials: apow[k][j][c] * va[k][j] = pf[k][j][c]  (va embedded (v,0,0,0))
    for k in range(r):
        for j in range(f):
            for cc in range(4):
                add(
                    {L.base_ap + (k * f + j) * 4 + cc: 1},
                    {L.base_va + k * f + j: 1},
                    {L.base_pf + (k * f + j) * 4 + cc: 1},
                )
        # fd[k][c] = sum_j pf[k][j][c]  (linear, coefficient-wise)
        for cc in range(4):
            add(
                {L.base_pf + (k * f + j) * 4 + cc: 1 for j in range(f)},
                dict(ONE),
                {L.base_fd + k * 4 + cc: 1},
            )
        # committed output: fd[k][0] = nv[k]
        add(
            {L.base_fd + k * 4: 1, L.base_nv + k: P - 1},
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
    rho = ((T * 31 + 7) % P, (T * 13 + 11) % P, (T * 5 + 3) % P, (T * 17 + 1) % P)
    for cc in range(4):
        w[L.idx_rho + cc] = rho[cc]
    alphas = [tuple((k * 101 + off) % P for off in (5, 105, 205, 305)) for k in range(r)]
    for k in range(r):
        for cc in range(4):
            w[L.base_alpha + 4 * k + cc] = alphas[k][cc]
    rp_chain = [(1, 0, 0, 0)]
    w[L.base_rp] = 1
    for cc in range(1, 4):
        w[L.base_rp + cc] = 0
    for t in range(1, T):
        rp_chain.append(_fill_rho_extmul_step(w, L, t, rp_chain[t - 1], rho))
    payload = [[(t * 7 + j * 13 + 1) % P for j in range(f)] for t in range(T)]
    for t in range(T):
        for j in range(f):
            w[L.base_pl + t * f + j] = payload[t][j]
            for cc in range(4):
                w[L.base_pt + (t * f + j) * 4 + cc] = rp_chain[t][cc] * payload[t][j] % P
    for j in range(f):
        for cc in range(4):
            w[L.base_cb + j * 4 + cc] = sum(
                w[L.base_pt + (t * f + j) * 4 + cc] for t in range(T)
            ) % P
    for k in range(r):
        apow_chain = [(1, 0, 0, 0)]
        w[L.base_ap + (k * f + 0) * 4] = 1
        for j in range(1, f):
            apow_chain.append(_fill_extmul_step(w, L, k, j, apow_chain[j - 1], alphas[k]))
        for j in range(f):
            va_val = (k * 17 + j * 5 + 3) % P
            w[L.base_va + k * f + j] = va_val
            aj = apow_chain[j]
            for cc in range(4):
                w[L.base_pf + (k * f + j) * 4 + cc] = aj[cc] * va_val % P
        fd = [0, 0, 0, 0]
        for j in range(f):
            for cc in range(4):
                fd[cc] = (fd[cc] + w[L.base_pf + (k * f + j) * 4 + cc]) % P
        for cc in range(4):
            w[L.base_fd + k * 4 + cc] = fd[cc]
        w[L.base_nv + k] = fd[0]
    return L, w


def witness_from_query(pr, qp, alphas=None):
    """Build the K6-B1 witness for one query.

    K6-B1 uses a per-query rho_q and a per-query committed fold chain.
    The witness uses qp.chain_roots for alpha derivation (extension-field
    4-tuples via alpha_ext), qp.levels for intermediate folded values, and
    qp.qfinal for the terminal folded target. The optional alphas argument
    is retained for callers; ints are embedded as (x,0,0,0), 4-tuples pass
    through. Not authoritative when qp.chain_roots is present.
    """
    from harmos.lib.kun import batched as _kb
    from harmos.lib.kun import challenge_sites as _cs

    P = _kb.P
    T = pr.trace_count
    f = pr.fold_factor
    chain_roots_pre = list(getattr(qp, "chain_roots", []) or [])
    r = len(chain_roots_pre) if chain_roots_pre else len(pr.round_roots)
    L = make_layout(T, f, r)
    w = [0] * L.n_vars

    w[L.idx_one] = 1
    rho_q = _kb._challenge(
        b"kun/batch/rho",
        pr.root0,
        qp.idx0.to_bytes(4, "big"),
    )
    if isinstance(rho_q, int):
        rho_q = (rho_q, 0, 0, 0)
    for cc in range(4):
        w[L.idx_rho + cc] = rho_q[cc] % P

    chain_roots = list(getattr(qp, "chain_roots", []) or [])
    if len(chain_roots) >= r:
        alphas_q = [
            _cs.alpha_ext(chain_roots[k], k)
            for k in range(r)
        ]
    elif alphas is not None and len(alphas) >= r:
        alphas_q = []
        for x in alphas[:r]:
            if isinstance(x, (tuple, list)):
                alphas_q.append(tuple(int(v) % P for v in x))
            else:
                alphas_q.append((int(x) % P, 0, 0, 0))
    else:
        roots = [pr.root0, *pr.round_roots]
        alphas_q = [
            _cs.alpha_ext(roots[k], k)
            for k in range(r)
        ]

    for k in range(r):
        for cc in range(4):
            w[L.base_alpha + 4 * k + cc] = alphas_q[k][cc] % P

    rp_chain = [(1, 0, 0, 0)]
    w[L.base_rp] = 1
    for cc in range(1, 4):
        w[L.base_rp + cc] = 0
    for t in range(1, T):
        rp_chain.append(_fill_rho_extmul_step(w, L, t, rp_chain[t - 1], rho_q))

    for k in range(r):
        apow_chain = [(1, 0, 0, 0)]
        w[L.base_ap + (k * f + 0) * 4] = 1
        for j in range(1, f):
            apow_chain.append(_fill_extmul_step(w, L, k, j, apow_chain[j - 1], alphas_q[k]))

    for j in range(f):
        if len(qp.group0[j]) != T:
            raise ValueError("group0 row length mismatch")
        for t in range(T):
            pv = int(qp.group0[j][t]) % P
            w[L.base_pl + t * f + j] = pv
            for cc in range(4):
                w[L.base_pt + (t * f + j) * 4 + cc] = rp_chain[t][cc] * pv % P

    for j in range(f):
        for cc in range(4):
            w[L.base_cb + j * 4 + cc] = sum(
                w[L.base_pt + (t * f + j) * 4 + cc] for t in range(T)
            ) % P

    for j in range(f):
        w[L.base_va + j] = w[L.base_cb + j * 4]
    for k in range(1, r):
        if k - 1 >= len(qp.levels):
            raise ValueError("missing K6-B1 intermediate level")
        vals = qp.levels[k - 1].values
        if len(vals) != f:
            raise ValueError("level values length mismatch")
        for j in range(f):
            w[L.base_va + k * f + j] = int(vals[j]) % P

    for k in range(r):
        apow_chain = [(1, 0, 0, 0)]
        w[L.base_ap + (k * f + 0) * 4] = 1
        for j in range(1, f):
            apow_chain.append(_fill_extmul_step(w, L, k, j, apow_chain[j - 1], alphas_q[k]))
        for j in range(f):
            va_val = w[L.base_va + k * f + j]
            aj = apow_chain[j]
            for cc in range(4):
                w[L.base_pf + (k * f + j) * 4 + cc] = aj[cc] * va_val % P
        fd = [0, 0, 0, 0]
        for j in range(f):
            for cc in range(4):
                fd[cc] = (fd[cc] + w[L.base_pf + (k * f + j) * 4 + cc]) % P
        for cc in range(4):
            w[L.base_fd + k * 4 + cc] = fd[cc]
        w[L.base_nv + k] = fd[0]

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
