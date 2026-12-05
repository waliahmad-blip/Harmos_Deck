"""Eq-weighted sumcheck engine — P3 milestone 3, phase 1.

Governing spec: docs/STACK-STRENGTH.md §6.4; design /tmp/p3_m2_design.md
§2-§3 and the m3 phase plan (session 2026-12-05).

THE CLAIM.
    C = sum_{b in {0,1}^m} eq(x, b) · A[b] · B[b]
with eq(x, b) = prod_i (b_i ? x_i : 1 - x_i) — the MLE weighting that
GKR layer relations are built from.

ROUND POLYNOMIALS ARE DEGREE 3 (the §128.5 lesson, generalized: the
round degree is the SUM of the factor degrees — eq, A, B are each
degree 1). Four evaluations (0, 1, 2, 3) per round; the verifier
interpolates the cubic (Lagrange) and evaluates at the challenge.
Soundness <= 3m/|F| per claim (<= 48/2^1^ ~ 2^-25.6 at m = 16).

VARIABLE ORDER. Round j (j = m-1 down to 0) fixes index bit j; arrays
fold as new[k] = old[k] + r_j · (old[k + 2^j] - old[k]).

PHASE-1 HONEST BOUNDARY. The verifier's final check consumes the
prover's folded a*, b* against the PUBLIC arrays via mle_eval — O(2^m).
Phase 2 (GKR composition) turns a*, b* into the next layer's claims;
phase 3 commits the table via FRI, removing the O(N) entirely.
"""
from __future__ import annotations

from dataclasses import dataclass

from harmos.lib.kun.ml.gkr_matmul import mle_eval
from harmos.lib.kun.poseidon2_hb import P
from harmos.lib.kun.transcript import Transcript

DEGREE = 3
EVALS_PER_ROUND = 4
_INV2 = pow(2, P - 2, P)
_INV6 = pow(6, P - 2, P)
_NEG_INV2 = (P - _INV2) % P
_NEG_INV6 = (P - _INV6) % P


@dataclass
class LayerSumcheckProof:
    rounds: list  # per round: {"evals": (g0,g1,g2,g3), "r": challenge}
    final_a: int
    final_b: int


def eq_array(x: list[int], m: int, p: int = P) -> list[int]:
    """eq(x, b) over all b in {0,1}^m, little-endian indexing."""
    if len(x) != m:
        raise ValueError("x length must equal m")
    eq = [1]
    for i in range(m):
        xi = x[i] % p
        nx = (1 - xi) % p
        new = [0] * (2 * len(eq))
        half = len(eq)
        for k, e in enumerate(eq):
            new[k] = e * nx % p          # bit i = 0
            new[k + half] = e * xi % p   # bit i = 1
        eq = new
    return eq


def _fold(arr: list[int], r: int, p: int = P) -> list[int]:
    half = len(arr) // 2
    return [(arr[k] + r * (arr[k + half] - arr[k])) % p
            for k in range(half)]


def _cubic_at(g0, g1, g2, g3, r, p=P):
    """Lagrange over nodes 0,1,2,3 — the degree-3 round polynomial."""
    r = r % p
    rm1, rm2, rm3 = (r - 1) % p, (r - 2) % p, (r - 3) % p
    return (g0 * (rm1 * rm2 % p * rm3 % p) % p * _NEG_INV6 % p
            + g1 * (r * rm2 % p * rm3 % p) % p * _INV2 % p
            + g2 * (r * rm1 % p * rm3 % p) % p * _NEG_INV2 % p
            + g3 * (r * rm1 % p * rm2 % p) % p * _INV6 % p) % p


def _stmt_bytes(A, B, x) -> bytes:
    out = len(x).to_bytes(4, "little")
    for v in x:
        out += v.to_bytes(4, "little")
    for arr in (A, B):
        out += len(arr).to_bytes(4, "little")
        out += b"".join(v.to_bytes(4, "little") for v in arr)
    return out


def prove_layer_sumcheck(A: list[int], B: list[int], x: list[int],
                         transcript: Transcript,
                         p: int = P) -> LayerSumcheckProof:
    """The honest prover. Commit order: statement -> per-round
    (g-evals drawn from the folded arrays) -> challenge."""
    m = len(x)
    if len(A) != (1 << m) or len(B) != (1 << m):
        raise ValueError("A, B must have 2^m entries")
    if not all(0 <= v < p for v in x):
        raise ValueError("eq point outside the field")
    eqF = eq_array(x, m, p)
    a_cur, b_cur = list(A), list(B)
    transcript.absorb(b"ml/sumcheck/layer", _stmt_bytes(A, B, x))
    rounds = []
    for j in range(m - 1, -1, -1):
        top = 1 << j
        gevals = []
        for t in range(EVALS_PER_ROUND):
            g = 0
            for k in range(top):
                i0 = k
                i1 = k + top
                e = (eqF[i0] + t * (eqF[i1] - eqF[i0])) % p
                a = (a_cur[i0] + t * (a_cur[i1] - a_cur[i0])) % p
                b = (b_cur[i0] + t * (b_cur[i1] - b_cur[i0])) % p
                g = (g + e * a % p * b) % p
            gevals.append(g)
        r = transcript.challenge_field()
        eqF = _fold(eqF, r, p)
        a_cur = _fold(a_cur, r, p)
        b_cur = _fold(b_cur, r, p)
        rounds.append({"evals": tuple(gevals), "r": r})
    return LayerSumcheckProof(rounds=rounds,
                              final_a=a_cur[0], final_b=b_cur[0])


def verify_layer_sumcheck(proof: LayerSumcheckProof,
                          x: list[int], claimed: int,
                          transcript: Transcript,
                          A: list[int], B: list[int],
                          p: int = P) -> tuple[bool, str, list[int] | None]:
    """The verifier. Returns (ok, why, challenge_point). Phase-1 form:
    the final check consumes a*, b* against the PUBLIC arrays via
    mle_eval — the phase-2 composition replaces that with next-layer
    claims."""
    m = len(x)
    if len(proof.rounds) != m:
        return False, (f"expected {m} rounds, proof carries "
                       f"{len(proof.rounds)}"), None
    transcript.absorb(b"ml/sumcheck/layer", _stmt_bytes(A, B, x))
    claim = claimed % p
    point = [0] * m
    eq_acc = 1
    for j, rnd in enumerate(proof.rounds):
        jj = m - 1 - j
        g0, g1, g2, g3 = rnd["evals"]
        if (g0 + g1) % p != claim:
            return False, (f"round {j}: g(0)+g(1) != running claim"), None
        r = transcript.challenge_field()
        if r != rnd["r"]:
            return False, (f"round {j}: challenge not from the transcript"), None
        gr = _cubic_at(g0, g1, g2, g3, r, p)
        xj = x[jj] % p
        eq_acc = eq_acc * ((r * xj + (1 - r) * (1 - xj)) % p) % p
        claim = gr
        point[jj] = r
    if claim != eq_acc * proof.final_a % p * proof.final_b % p:
        return False, "final: claim != eq(x,r) · a* · b*", None
    if proof.final_a != mle_eval(A, point, p):
        return False, "final: a* != MLE_A(r)", None
    if proof.final_b != mle_eval(B, point, p):
        return False, "final: b* != MLE_B(r)", None
    return True, "ok", point
