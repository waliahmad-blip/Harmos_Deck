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
EXT_C = 4  # x^11 = -x^10 - 4 in F_P[x]/(x^11 + x^10 + 4)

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
    # R2: rho is an 11-coeff F_{p^11} element at slots 1..11; alpha must
    # start at rho + 11 = 12 (the old alpha=5 overlapped rho[4..10]).
    alpha = rho + 11
    rp = alpha + 11 * r
    ap = rp + 11 * T
    pl = ap + r * f * 11
    pt = pl + T * f * 11
    cb = pt + T * f * 11
    va = cb + f * 11
    pf = va + r * f
    fd = pf + r * f * 11
    nv = fd + r * 11
    aux = nv + r
    raux = aux + 121 * r * (f - 1)
    return Layout(T, f, r, one, rho, alpha, rp, ap, pl, pt, cb, va, pf, fd, nv, aux, raux, raux + 121 * T * (f - 1))


def _red(x: int) -> int:
    return x % P


def _ext_reduce(d):
    """Reduce degree sums d[0..20] mod x^11 + x^10 + 4. Returns 11 coeffs.
    x^11 = -x^10 - 4; fold high degrees DOWN: x^deg = -x^(deg-1) - 4*x^(deg-11)
    processed deg 20..11 so x^(deg-1) folds further when deg-1 >= 11."""
    work = list(d[:21])
    for deg in range(20, 10, -1):
        coeff = work[deg]
        if coeff == 0:
            continue
        work[deg] = 0
        work[deg - 1] = (work[deg - 1] - coeff) % P
        work[deg - 11] = (work[deg - 11] - 4 * coeff) % P
    return tuple(work[:11])


def _red_table():
    """RED[deg] = 11 coefficients of x^deg mod (x^11 + x^10 + 4), deg 0..20.

    x^deg for deg < 11 is the unit vector e_deg. For deg >= 11:
    x^deg = x^(deg-11) * x^11 = x^(deg-11) * (-x^10 - 4)
          = -x^(deg-1) - 4 * x^(deg-11).
    So RED[deg] = -RED[deg-1] - 4 * shift1(RED[deg-11]), where shift1 raises
    every coefficient by one degree.
    """
    red = []
    for deg in range(21):
        if deg < 11:
            v = [0] * 11
            v[deg] = 1
            red.append(tuple(v))
        else:
            prev = red[deg - 1]
            low = red[deg - 11]
            v = [0] * 11
            for cc in range(11):
                # x^deg = -x^(deg-1) - 4*x^(deg-11): both terms are UNSHIFTED
                # (x^(deg-11) is not multiplied by x), so no degree shift.
                v[cc] = (-prev[cc] - 4 * low[cc]) % P
            red.append(tuple(v))
    return red


_RED = _red_table()


def _fill_extmul_step(w, L, k, j, apow, alpha):
    """Fill 16 aux products and the 4 output coeffs for apow[k][j] = apow[k][j-1] * alpha_k.

    apow and alpha are 4-tuples of ints mod P. Writes w in place and returns
    the resulting 4-tuple. Aux slot for product s_ij = apow[i]*alpha[jj] is
    base_aux + 16*(k*(f-1) + (j-1)) + i*4 + jj.
    """
    f = L.f
    off = L.base_aux + 121 * (k * (f - 1) + (j - 1))
    s = [0] * 121
    for i in range(11):
        for jj in range(11):
            s[i * 11 + jj] = apow[i] * alpha[jj] % P
            w[off + i * 11 + jj] = s[i * 11 + jj]
    d = [0] * 21
    for i in range(11):
        for jj in range(11):
            d[i + jj] = (d[i + jj] + s[i * 11 + jj]) % P
    c = _ext_reduce(d)
    base = L.base_ap + (k * f + j) * 11
    for cc in range(11):
        w[base + cc] = c[cc]
    return c


def _fill_rho_extmul_step(w, L, t, rp, rho):
    """Fill 16 raux products and the 4 output coeffs for rhopow[t] = rhopow[t-1] * rho.

    Aux slot for product s_ij = rp[i]*rho[jj] is
    base_raux + 16*(t-1) + i*4 + jj. Writes w in place, returns the 4-tuple.
    """
    off = L.base_raux + 121 * (t - 1)
    s = [0] * 121
    for i in range(11):
        for jj in range(11):
            s[i * 11 + jj] = rp[i] * rho[jj] % P
            w[off + i * 11 + jj] = s[i * 11 + jj]
    d = [0] * 21
    for i in range(11):
        for jj in range(11):
            d[i + jj] = (d[i + jj] + s[i * 11 + jj]) % P
    c = _ext_reduce(d)
    base = L.base_rp + t * 11
    for cc in range(11):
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
    # R2: rhopow chain is an F_{p^11} chain. rhopow[t] occupies 11 vars at
    # base_rp + 11*t; idx_rho holds the 11 rho coefficients.
    # rhopow[0] = (1,0,...,0)
    add(dict(ONE), dict(ONE), {L.base_rp: 1})
    for cc in range(1, 11):
        add({}, dict(ONE), {L.base_rp + cc: 1})
    # rhopow[t+1] = rhopow[t] * rho (schoolbook ext-mul, 121 aux in raux)
    # Degree sums d[deg] = sum_{i+jj=deg} s[i*11+jj], deg in [0,20].
    # Reduce mod x^11 + x^10 + 4: x^deg = -x^(deg-1) - 4*x^(deg-11) for deg>=11.
    # Output coeff c[k] = d[k] - sum_{deg>=11, deg-1=k} d[deg] - 4*sum_{deg>=11, deg-11=k} d[deg].
    for t in range(1, T):
        roff = L.base_raux + 121 * (t - 1)
        for i in range(11):
            for jj in range(11):
                add(
                    {L.base_rp + (t - 1) * 11 + i: 1},
                    {L.idx_rho + jj: 1},
                    {roff + i * 11 + jj: 1},
                )
        # Build the 11 output rows from the RED table: output coeff k of the
        # product is sum_deg RED[deg][k] * d[deg], where d[deg] = sum of aux
        # s[i*11+jj] over i+jj == deg. RED[deg][k] is the coeff of x^k in
        # x^deg mod (x^11 + x^10 + 4).
        for k in range(11):
            row = {}
            for deg in range(21):
                coef = _RED[deg][k]
                if coef == 0:
                    continue
                for i in range(11):
                    for jj in range(11):
                        if i + jj == deg:
                            row[roff + i * 11 + jj] = row.get(roff + i * 11 + jj, 0) + coef
            row = {idx: v % P for idx, v in row.items() if v % P != 0}
            add(row, dict(ONE), {L.base_rp + t * 11 + k: 1})
    for k in range(r):
        ak0 = L.base_alpha + 11 * k
        # apow[k][0] = (1,0,...,0)
        add(dict(ONE), dict(ONE), {L.base_ap + (k * f + 0) * 11: 1})
        for cc in range(1, 11):
            add({}, dict(ONE), {L.base_ap + (k * f + 0) * 11 + cc: 1})
        # apow[k][j] = apow[k][j-1] * alpha_k  (schoolbook ext-mul, 121 aux)
        for j in range(1, f):
            aoff = L.base_aux + 121 * (k * (f - 1) + (j - 1))
            for i in range(11):
                for jj in range(11):
                    add(
                        {L.base_ap + (k * f + (j - 1)) * 11 + i: 1},
                        {ak0 + jj: 1},
                        {aoff + i * 11 + jj: 1},
                    )
            # Degree sums d[deg] = sum_{i+jj=deg} s[i*11+jj], deg in [0,20].
            # Output coeff kk = sum_deg RED[deg][kk] * d[deg] (RED table).
            for kk in range(11):
                row = {}
                for deg in range(21):
                    coef = _RED[deg][kk]
                    if coef == 0:
                        continue
                    for i in range(11):
                        for jj in range(11):
                            if i + jj == deg:
                                row[aoff + i * 11 + jj] = row.get(aoff + i * 11 + jj, 0) + coef
                row = {idx: v % P for idx, v in row.items() if v % P != 0}
                add(row, dict(ONE), {L.base_ap + (k * f + j) * 11 + kk: 1})
    # R2: combined[j] partials in F_{p^11}: rhopow[t][c] * payload[t][j]
    # = partial[t][j][c] (payload embedded (v,0,...,0), so partial[c] = rp[c]*v).
    # combined[j][c] = sum_t partial[t][j][c]; committed cb[j] = coeff 0.
    for j in range(f):
        for t in range(T):
            for cc in range(11):
                add(
                    {L.base_rp + t * 11 + cc: 1},
                    {L.base_pl + t * f + j: 1},
                    {L.base_pt + (t * f + j) * 11 + cc: 1},
                )
        for cc in range(11):
            add(
                {L.base_pt + (t * f + j) * 11 + cc: 1 for t in range(T)},
                dict(ONE),
                {L.base_cb + j * 11 + cc: 1},
            )
    # fold partials: apow[k][j][c] * va[k][j] = pf[k][j][c]  (va embedded (v,0,...,0))
    for k in range(r):
        for j in range(f):
            for cc in range(11):
                add(
                    {L.base_ap + (k * f + j) * 11 + cc: 1},
                    {L.base_va + k * f + j: 1},
                    {L.base_pf + (k * f + j) * 11 + cc: 1},
                )
        # fd[k][c] = sum_j pf[k][j][c]  (linear, coefficient-wise)
        for cc in range(11):
            add(
                {L.base_pf + (k * f + j) * 11 + cc: 1 for j in range(f)},
                dict(ONE),
                {L.base_fd + k * 11 + cc: 1},
            )
        # committed output: fd[k][0] = nv[k]
        add(
            {L.base_fd + k * 11: 1, L.base_nv + k: P - 1},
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
    # R2: rho and alphas are F_{p^11} 11-tuples.
    rho = tuple(((T * 31 + 7) + cc * (T * 13 + 11)) % P for cc in range(11))
    for cc in range(11):
        w[L.idx_rho + cc] = rho[cc]
    alphas = [tuple((k * 101 + 5 + cc * 100) % P for cc in range(11)) for k in range(r)]
    for k in range(r):
        for cc in range(11):
            w[L.base_alpha + 11 * k + cc] = alphas[k][cc]
    rp_chain = [(1,) + (0,) * 10]
    w[L.base_rp] = 1
    for cc in range(1, 11):
        w[L.base_rp + cc] = 0
    for t in range(1, T):
        rp_chain.append(_fill_rho_extmul_step(w, L, t, rp_chain[t - 1], rho))
    payload = [[(t * 7 + j * 13 + 1) % P for j in range(f)] for t in range(T)]
    for t in range(T):
        for j in range(f):
            w[L.base_pl + t * f + j] = payload[t][j]
            for cc in range(11):
                w[L.base_pt + (t * f + j) * 11 + cc] = rp_chain[t][cc] * payload[t][j] % P
    for j in range(f):
        for cc in range(11):
            w[L.base_cb + j * 11 + cc] = sum(
                w[L.base_pt + (t * f + j) * 11 + cc] for t in range(T)
            ) % P
    for k in range(r):
        apow_chain = [(1,) + (0,) * 10]
        w[L.base_ap + (k * f + 0) * 11] = 1
        for j in range(1, f):
            apow_chain.append(_fill_extmul_step(w, L, k, j, apow_chain[j - 1], alphas[k]))
        for j in range(f):
            va_val = (k * 17 + j * 5 + 3) % P
            w[L.base_va + k * f + j] = va_val
            aj = apow_chain[j]
            for cc in range(11):
                w[L.base_pf + (k * f + j) * 11 + cc] = aj[cc] * va_val % P
        fd = [0] * 11
        for j in range(f):
            for cc in range(11):
                fd[cc] = (fd[cc] + w[L.base_pf + (k * f + j) * 11 + cc]) % P
        for cc in range(11):
            w[L.base_fd + k * 11 + cc] = fd[cc]
        w[L.base_nv + k] = fd[0]
    return L, w


def _is_elem34(v) -> bool:
    """True when v is an F_{p^34} element (the lifted v4 value shape)."""
    return isinstance(v, tuple) and len(v) == 34


def _gate_lifted(qp) -> None:
    """Recursion gate (KUN-FL L3).

    This witness layout holds 11 coefficients per extension element
    (F_{p^11}); the lifted v4 query carries 34-coefficient elements
    (F_{p^34}, ext_field34.DEG). Indexing those as ints is not a small
    defect to paper over: the layout has to be widened first. Until it is,
    refuse here, loudly, rather than dying inside int() on a tuple.
    """
    seen = []
    for lvl in getattr(qp, "levels", []) or []:
        seen.extend(getattr(lvl, "values", []) or [])
    seen.extend(getattr(qp, "last_level", []) or [])
    seen.extend(getattr(qp, "terminal_values", []) or [])
    if any(_is_elem34(v) for v in seen):
        raise NotImplementedError(
            "recursion gate (KUN-FL L3): lifted v4 elements are F_{p^34} "
            "(34 coefficients); this witness layout holds 11 per value. "
            "Widen the layout before wiring recursion to the lifted path.")


def witness_from_query(pr, qp, alphas=None) -> tuple:
    """Build the K6-B1 witness for one query.

    K6-B1 uses a per-query rho_q and a per-query committed fold chain.
    The witness uses qp.chain_roots for alpha derivation (extension-field
    4-tuples via alpha_ext), qp.levels for intermediate folded values, and
    qp.qfinal for the terminal folded target. The optional alphas argument
    is retained for callers; ints are embedded as (x,0,0,0), 4-tuples pass
    through. Not authoritative when qp.chain_roots is present.
    """

    _gate_lifted(qp)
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
        rho_q = (rho_q,) + (0,) * 10
    for cc in range(11):
        w[L.idx_rho + cc] = rho_q[cc] % P

    chain_roots = list(getattr(qp, "chain_roots", []) or [])
    if len(chain_roots) >= r:
        alphas_q = [
            _cs.alpha_ext11(chain_roots[k], k)
            for k in range(r)
        ]
    elif alphas is not None and len(alphas) >= r:
        alphas_q = []
        for x in alphas[:r]:
            if isinstance(x, (tuple, list)):
                alphas_q.append(tuple(int(v) % P for v in x))
            else:
                alphas_q.append((int(x) % P,) + (0,) * 10)
    else:
        roots = [pr.root0, *pr.round_roots]
        alphas_q = [
            _cs.alpha_ext11(roots[k], k)
            for k in range(r)
        ]

    for k in range(r):
        for cc in range(11):
            w[L.base_alpha + 11 * k + cc] = alphas_q[k][cc] % P

    rp_chain = [(1,) + (0,) * 10]
    w[L.base_rp] = 1
    for cc in range(1, 11):
        w[L.base_rp + cc] = 0
    for t in range(1, T):
        rp_chain.append(_fill_rho_extmul_step(w, L, t, rp_chain[t - 1], rho_q))

    for k in range(r):
        apow_chain = [(1,) + (0,) * 10]
        w[L.base_ap + (k * f + 0) * 11] = 1
        for j in range(1, f):
            apow_chain.append(_fill_extmul_step(w, L, k, j, apow_chain[j - 1], alphas_q[k]))

    for j in range(f):
        if len(qp.group0[j]) != T:
            raise ValueError("group0 row length mismatch")
        for t in range(T):
            pv = int(qp.group0[j][t]) % P
            w[L.base_pl + t * f + j] = pv
            for cc in range(11):
                w[L.base_pt + (t * f + j) * 11 + cc] = rp_chain[t][cc] * pv % P

    for j in range(f):
        for cc in range(11):
            w[L.base_cb + j * 11 + cc] = sum(
                w[L.base_pt + (t * f + j) * 11 + cc] for t in range(T)
            ) % P

    for j in range(f):
        w[L.base_va + j] = w[L.base_cb + j * 11]
    for k in range(1, r - 1):
        if k - 1 >= len(qp.levels):
            raise ValueError("missing K6-B1 intermediate level")
        vals = qp.levels[k - 1].values
        if len(vals) != f:
            raise ValueError("level values length mismatch")
        for j in range(f):
            w[L.base_va + k * f + j] = int(vals[j]) % P
    # Phase 1: level r-1 is opened in full (last_level), not sampled.
    for j in range(f):
        w[L.base_va + (r - 1) * f + j] = int(qp.last_level[(qp.idx0 // (f ** r)) * f + j]) % P

    for k in range(r):
        apow_chain = [(1,) + (0,) * 10]
        w[L.base_ap + (k * f + 0) * 11] = 1
        for j in range(1, f):
            apow_chain.append(_fill_extmul_step(w, L, k, j, apow_chain[j - 1], alphas_q[k]))
        for j in range(f):
            va_val = w[L.base_va + k * f + j]
            aj = apow_chain[j]
            for cc in range(11):
                w[L.base_pf + (k * f + j) * 11 + cc] = aj[cc] * va_val % P
        fd = [0] * 11
        for j in range(f):
            for cc in range(11):
                fd[cc] = (fd[cc] + w[L.base_pf + (k * f + j) * 11 + cc]) % P
        for cc in range(11):
            w[L.base_fd + k * 11 + cc] = fd[cc]
        w[L.base_nv + k] = fd[0]

    i = qp.idx0
    for k in range(r):
        i //= f
        if k + 1 < r - 1:
            if k >= len(qp.levels):
                raise ValueError("missing K6-B1 target level")
            w[L.base_nv + k] = int(qp.levels[k].values[i % f]) % P
        elif k + 1 == r - 1:
            w[L.base_nv + k] = int(qp.last_level[i]) % P
        else:
            w[L.base_nv + k] = int(qp.terminal_values[i]) % P

    return L, w


def satisfy(L: Layout, cs: list[Constraint], w: list[int]) -> bool:
    if len(w) != L.n_vars:
        return False

    def ev(row: Row) -> int:
        return sum(v * w[i] for i, v in row.items()) % P

    return all(ev(a) * ev(b) % P == ev(c) for a, b, c in cs)
