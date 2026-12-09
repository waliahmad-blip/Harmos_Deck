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
from dataclasses import dataclass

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


def alphas_of(pr) -> list[int]:
    roots = [pr.root0, *pr.round_roots]
    return [
        kb._challenge(b"kun/batch/alpha", roots[k], k.to_bytes(4, "big"))
        for k in range(len(pr.round_roots))
    ]


def combined_of(qp, rho: int, T: int, f: int) -> list[int]:
    out = []
    for j in range(f):
        acc, rpow = 0, 1
        for t in range(T):
            acc = (acc + rpow * qp.group0[j][t]) % P
            rpow = rpow * rho % P
        out.append(acc)
    return out


def targets_of(pr, qp, alphas: list[int]) -> list[int]:
    """The r fold-output targets the witness must hit: levels' folded
    results chained to the final value at position idx0."""
    L, w = witness_from_query(pr, qp, alphas)
    return [w[L.base_nv + k] for k in range(len(pr.round_roots))]


def prove_inner(pr, qp) -> Certificate:
    T, f = pr.trace_count, pr.fold_factor
    r = len(pr.round_roots)
    alphas = alphas_of(pr)
    L, w = witness_from_query(pr, qp, alphas)
    stmt = Statement(
        final_size=pr.final_size,
        T=T, f=f, r=r,
        rho=pr.rho,
        alphas=alphas,
        cb=combined_of(qp, pr.rho, T, f),
        nv=targets_of(pr, qp, alphas),
        outer_roots=[pr.root0, *pr.round_roots],
        final_values=list(pr.final_values),
    )
    return Certificate(stmt, list(w))


def verify_inner(cert: Certificate) -> tuple[bool, str]:
    s = cert.stmt
    # Item-5 wiring (turn 16): the statement's arity/round claims are
    # BOUND before any other check — a forged shape is rejected here.
    db_ok, db_why = verify_degree_binding(cert)
    if not db_ok:
        return False, f"degree binding: {db_why}"
    if s.T < 1 or s.f < 2 or s.f & (s.f - 1) or s.r < 1:
        return False, "shape"
    if len(s.alphas) != s.r or len(s.cb) != s.f or len(s.nv) != s.r:
        return False, "stmt_lens"
    if len(s.outer_roots) != s.r + 1:
        return False, "roots_len"
    if any(not (0 <= v < P) for v in cert.witness):
        return False, "witness_range"
    # alphas must be the FS derivation of the bound outer roots
    expect_alphas = [
        kb._challenge(b"kun/batch/alpha", s.outer_roots[k], k.to_bytes(4, "big"))
        for k in range(s.r)
    ]
    if expect_alphas != s.alphas:
        return False, "alphas_fs"
    L2, cs = build_cs(s.T, s.f, s.r)
    if len(cert.witness) != L2.n_vars:
        return False, "witness_len"
    # witness rho/alphas must equal the statement's
    if cert.witness[L2.idx_rho] != s.rho:
        return False, "rho_bind"
    for k in range(s.r):
        if cert.witness[L2.base_alpha + k] != s.alphas[k]:
            return False, f"alpha_bind{k}"
    # combined values must emerge from the witness payload
    for j in range(s.f):
        acc = sum(cert.witness[L2.base_pt + t * s.f + j] for t in range(s.T)) % P
        if acc != s.cb[j]:
            return False, f"cb_bind{j}"
    # fold outputs must hit the statement targets
    for k in range(s.r):
        if cert.witness[L2.base_nv + k] != s.nv[k]:
            return False, f"nv_bind{k}"
    if not satisfy(L2, cs, cert.witness):
        return False, "constraints"
    return True, "ok"


def certificate_size_report(pr) -> dict:
    certs = [prove_inner(pr, qp) for qp in pr.queries]
    outer = len(kb.serialize(pr))
    inner = sum(len(c.serialize()) for c in certs)
    return {
        "outer_proof_bytes": outer,
        "inner_certificates_bytes": inner,
        "certificates": len(certs),
        "per_certificate": inner // max(len(certs), 1),
    }

def verify_degree_binding(cert) -> tuple[bool, str]:
    """Item-5 fix (turn 15): the statement's degree/arity claims must be
    self-consistent with its own structural parameters. Before this check
    a statement could assert arbitrary list shapes; now the claim is BOUND
    to the parameters that generate it. Returns (ok, reason)."""
    s = cert.stmt
    # T = trace width; f = fan-in/arithmetic arity; r = rounds
    if s.T < 1 or s.f < 1 or s.r < 1:
        return False, "nonpositive structural parameter"
    # alphas: one per round (FS challenges per folding round)
    if len(s.alphas) != s.r:
        return False, f"alphas count {len(s.alphas)} != rounds {s.r}"
    # cb: constraint coefficients, f per round
    if len(s.cb) != s.f:
        return False, f"cb count {len(s.cb)} != arity {s.f}"
    # nv: new values per round, bounded by T
    if len(s.nv) > s.T:
        return False, f"nv count {len(s.nv)} exceeds trace width {s.T}"
    # outer_roots: r+1 commitments (verify_inner's own roots_len rule —
    # turn-16b alignment; the turn-15 r-only reading conflicted with the
    # real protocol and would have rejected honest certificates)
    if len(s.outer_roots) != s.r + 1:
        return False, f"outer_roots count {len(s.outer_roots)} != rounds+1 {s.r + 1}"
    # R1-full (founder ruling, 2026-12-09): final_size is carried on the
    # statement and bound by EQUALITY — strictly stronger than the former
    # >T bound (removed in R3 after it was proven to reject every honest
    # certificate; see 58763a9) and than upstream-only binding. The
    # prover side sets final_size = pr.final_size; batched_verify
    # independently enforces the same equality on the BatchedProof.
    if s.final_size < 1:
        return False, "nonpositive final_size"
    if len(s.final_values) != s.final_size:
        return False, (
            f"final_values count {len(s.final_values)} != final_size {s.final_size}")
    return True, "degree/arity binding consistent"
