"""B3-M5 — one-level recursion: the inner statement certifies fold-chain
R1CS satisfaction, bound to the OUTER commitment chain (roots + final
values enter the statement hash), so the inner proof is meaningless
without the outer FRI proof it recurses on.

Soundness shape (docs/DECISIONS/B3-M5-COMPOSED-FLOOR.md): the constraint
check is deterministic over the disclosed witness; the witness is bound
to the statement by SHA-512. No new algebraic gap — the composed floor is
the union bound eps_outer + eps_hash. Honest boundary: verifier work is
O(|constraints|) today; accumulation (M6) is where verifier compression
lands. Mirror: harmos-kun-rs/src/recursion.rs — byte-identical wire.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from harmos.lib.kun.batched_r1cs import (
    Constraint,
    Layout,
    build_cs,
    satisfy,
    witness_from_query,
)
from harmos.lib.kun import batched as kb

P = 2130706433
TAG_STMT = b"kun/recur/stmt/v1\x00"


def _h(*parts: bytes) -> bytes:
    return hashlib.sha512(b"".join(parts)).digest()


def _enc(x: int) -> bytes:
    return x.to_bytes(4, "little")


@dataclass
class Statement:
    final_size: int
    T: int
    f: int
    r: int
    rho: int
    alphas: list[int]
    cb: list[int]          # combined level-0 values, f entries
    nv: list[int]          # fold-output targets, r entries
    outer_roots: list[bytes]   # root0 + round roots (r+1 x 64B)
    final_values: list[int]    # outer final values, final_size entries
    # K6-B1: the QUERY'S OWN committed fold chain, r x 64B. Appended
    # after final_values so the canonical prefix is unchanged. Only the
    # first r roots are carried: every alpha derives from chain_roots[k]
    # for k < r, and the terminal root commits to a level never opened.
    chain_roots: list[bytes] = field(default_factory=list)
    # K6-B1/M4: query index is statement-carried and canonical, so the
    # verifier can recompute rho_q = FS(tag, chain_root0, idx0_be32).
    idx0: int = 0

    def canonical(self) -> bytes:
        out = bytearray(TAG_STMT)
        for v in (self.final_size, self.T, self.f, self.r):
            out += v.to_bytes(4, "big")
        out += self.rho.to_bytes(16, "big")
        for a in self.alphas:
            out += _enc(a)
        for v in self.cb:
            out += _enc(v)
        for v in self.nv:
            out += _enc(v)
        for rt in self.outer_roots:
            out += rt
        for v in self.final_values:
            out += _enc(v)
        for rt in self.chain_roots:
            out += rt
        out += (int(self.idx0) & 0xFFFFFFFF).to_bytes(4, "big")
        return bytes(out)

    def hash(self) -> bytes:
        return _h(self.canonical())


@dataclass
class Certificate:
    stmt: Statement
    witness: list[int]

    def serialize(self) -> bytes:
        out = bytearray()
        out += self.stmt.canonical()
        out += len(self.witness).to_bytes(4, "big")
        for v in self.witness:
            out += _enc(v)
        return bytes(out)


def alphas_of(pr, qp=None) -> list:
    """Return the fold alphas for a proof/query.

    K6-B1: when a QueryProof carries its own chain_roots, alphas derive from
    that query's committed fold chain. The optional qp argument preserves the
    pre-K6-B1 call shape for callers that only have the global proof roots.
    """
    from harmos.lib.kun import batched as _kb
    chain_roots = list(getattr(qp, "chain_roots", []) or []) if qp is not None else []
    if chain_roots:
        roots = chain_roots
        r = len(chain_roots)
    else:
        roots = [pr.root0, *pr.round_roots]
        r = len(pr.round_roots)
    from harmos.lib.kun import challenge_sites as _cs
    return [
        _cs.alpha_ext11(roots[k], k)
        for k in range(r)
    ]


def combined_of(qp, rho, T: int, f: int) -> list[int]:
    """K6-B1: rho is the QUERY'S OWN challenge rho_q =
    FS("kun/batch/rho", root0, idx0) — per-query batching.
    R2: rho is an F_{p^11} 11-tuple (or a legacy int, embedded (v,0,...,0));
    the combination runs in the extension and projects to coefficient 0."""
    if isinstance(rho, int):
        rho = (rho,) + (0,) * 10
    out = []
    for j in range(f):
        acc = (0,) * 11
        rpow = (1,) + (0,) * 10
        for t in range(T):
            v = qp.group0[j][t]
            acc = tuple((acc[i] + rpow[i] * v) % P for i in range(11))
            rpow = kb._ef.mul(rpow, rho)
        out.append(acc[0])
    return out
def targets_of(pr, qp, alphas):
    """Return the next-level folded targets for one K6-B1 query.

    For k < r-1 the target is the selected value in qp.levels[k]. For the
    final fold the target is qp.qfinal, the terminal value of this query's own
    committed chain. The alphas argument is retained for call-shape parity.
    """
    f = pr.fold_factor
    r = len(qp.chain_roots)
    i = qp.idx0
    out = []
    for k in range(r):
        i //= f
        if k + 1 < r - 1:
            if k >= len(qp.levels):
                raise ValueError("missing K6-B1 target level")
            out.append(int(qp.levels[k].values[i % f]))
        elif k + 1 == r - 1:
            out.append(int(qp.last_level[i]))
        else:
            out.append(int(qp.terminal_values[i]))
    return out


def prove_inner(pr, qp):
    """Create a K6-B1 recursion certificate for one query.

    The statement keeps the BASE rho as its rho field, per design. The
    per-query rho_q is carried by cb and by the witness rhopow chain.
    Alphas, intermediate levels, and the final target come from the query's
    own chain. Global outer_roots/final_values remain for degree binding.
    """
    from harmos.lib.kun import batched as _kb
    from harmos.lib.kun import batched_r1cs as _br

    T = pr.trace_count
    f = pr.fold_factor
    r = len(qp.chain_roots)
    alphas = alphas_of(pr, qp)
    alphas_flat = [c for a in alphas for c in a]
    L, w = _br.witness_from_query(pr, qp, alphas)
    rho_q = _kb._challenge(
        b"kun/batch/rho",
        pr.root0,
        qp.idx0.to_bytes(4, "big"),
    )
    cb = combined_of(qp, rho_q, T, f)
    nv = targets_of(pr, qp, alphas)
    stmt = Statement(
        final_size=pr.final_size,
        T=T,
        f=f,
        r=r,
        rho=pr.rho,
        alphas=alphas_flat,
        cb=cb,
        nv=nv,
        outer_roots=[*qp.chain_roots, pr.round_roots[-1]],
        final_values=list(pr.final_values),
        chain_roots=list(qp.chain_roots[:r]),
        idx0=int(qp.idx0),
    )
    return Certificate(stmt=stmt, witness=w)


def verify_inner(cert: Certificate) -> tuple[bool, str]:
    """Verify inner R1CS certificate with hard K6-B1 rho_q binding."""
    s = cert.stmt
    db_ok, db_why = verify_degree_binding(cert)
    if not db_ok:
        return False, f"degree binding: {db_why}"
    if s.T < 1 or s.f < 2 or s.f & (s.f - 1) or s.r < 1:
        return False, "shape"
    if len(s.alphas) != 11 * s.r or len(s.cb) != s.f or len(s.nv) != s.r:
        return False, "stmt_lens"
    if len(s.outer_roots) != s.r + 1:
        return False, "roots_len"
    if any(not (0 <= v < P) for v in cert.witness):
        return False, "witness_range"
    if s.chain_roots[0] != s.outer_roots[0]:
        return False, "chain_base"

    base_rho = kb._challenge(b"kun/batch/rho", s.outer_roots[0])
    if s.rho != base_rho[0]:
        return False, "rho_outer"

    idx0_be32 = int(s.idx0).to_bytes(4, "big")
    rho_q = kb._challenge(
        b"kun/batch/rho",
        s.chain_roots[0],
        idx0_be32,
    )

    from harmos.lib.kun import challenge_sites as _cs
    expect_alphas = [c for k in range(s.r) for c in _cs.alpha_ext11(s.chain_roots[k], k)]
    if expect_alphas != s.alphas:
        return False, "alphas_fs"

    L2, cs = build_cs(s.T, s.f, s.r)
    if len(cert.witness) != L2.n_vars:
        return False, "witness_len"
    if isinstance(rho_q, int):
        rho_q = (rho_q,) + (0,) * 10
    for cc in range(11):
        if cert.witness[L2.idx_rho + cc] != rho_q[cc] % P:
            return False, "rho_bind"
    if cert.witness[L2.base_rp] != 1:
        return False, "rho_bind"
    if L2.T >= 2 and cert.witness[L2.base_rp + 11] != rho_q[0] % P:
        return False, "rho_bind"

    for k in range(s.r):
        for cc in range(11):
            if cert.witness[L2.base_alpha + 11 * k + cc] != s.alphas[11 * k + cc]:
                return False, f"alpha_bind{k}_{cc}"
    for j in range(s.f):
        acc = sum(cert.witness[L2.base_pt + (t * s.f + j) * 11] for t in range(s.T)) % P
        if acc != s.cb[j]:
            return False, f"cb_bind{j}"
    for k in range(s.r):
        if cert.witness[L2.base_nv + k] != s.nv[k]:
            return False, f"nv_bind{k}"
    if not satisfy(L2, cs, cert.witness):
        return False, "constraints"
    return True, "ok"


def certificate_size_report(pr) -> dict:
    certs = [prove_inner(pr, qp) for qp in pr.queries]
    outer = len(kb.serialize_v3(pr))
    inner = sum(len(c.serialize()) for c in certs)
    return {
        "outer_proof_bytes": outer,
        "inner_certificates_bytes": inner,
        "certificates": len(certs),
        "per_certificate": inner // max(len(certs), 1),
    }

def verify_degree_binding(cert) -> tuple[bool, str]:
    """Degree/arity/query-index binding."""
    s = cert.stmt
    if s.T < 1 or s.f < 1 or s.r < 1:
        return False, "nonpositive structural parameter"
    if len(s.alphas) != 11 * s.r:
        return False, f"alphas count {len(s.alphas)} != 11*rounds {11 * s.r}"
    if len(s.cb) != s.f:
        return False, f"cb count {len(s.cb)} != arity {s.f}"
    if len(s.nv) > s.T:
        return False, f"nv count {len(s.nv)} exceeds trace width {s.T}"
    if len(s.outer_roots) != s.r + 1:
        return False, f"outer_roots count {len(s.outer_roots)} != rounds+1 {s.r + 1}"
    if len(s.chain_roots) != s.r:
        return False, f"chain_roots count {len(s.chain_roots)} != rounds {s.r}"
    if not isinstance(s.idx0, int) or s.idx0 < 0 or s.idx0 >= (1 << 32):
        return False, f"idx0 {s.idx0!r} outside uint32 range"
    expect_n0 = s.final_size
    for _ in range(s.r):
        expect_n0 *= s.f
    if s.idx0 >= expect_n0:
        return False, f"idx0 {s.idx0} outside domain {expect_n0}"
    if s.final_size < 1:
        return False, "nonpositive final_size"
    if len(s.final_values) != s.final_size:
        return False, (
            f"final_values count {len(s.final_values)} != final_size {s.final_size}")
    return True, "degree/arity binding consistent"
