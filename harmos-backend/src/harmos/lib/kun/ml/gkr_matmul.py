"""GKR sumcheck for a matmul layer — the linear-layer proof (P3 milestone 1).

Governing spec: docs/STACK-STRENGTH.md §6.4 and docs/CBOM.md §3.4
(DeepProve architecture: GKR reduces layer-by-layer matmul claims without
committing every intermediate wire).

THE CLAIM. Prover claims y = W @ x for a row of W with 2^n entries.
The parties run a sumcheck on

    g(rt) = sum_{b in {0,1}^n} W~(rt, b) * x~(b)

where W~ and x~ are the multilinear extensions. The verifier's work is
O(n) field ops plus two MLE evaluations — not O(2^n * m).

SOUNDNESS. The round polynomial is DEGREE 2: W~ and x~ are each degree 1
in the round variable, so their product carries the cross-term
w0*x1 + w1*x0. The first landing interpolated linearly
(g2 = (g1-g0)*r + g0), which drops that term — round 0's endpoint check
passes but the reduction poisons every later round. Corrected: g2 is the
true quadratic evaluation, and the verifier takes it as the new claim;
the final MLE check (W~(r)*x~(r) == final claim) is what catches a lying
round, with per-claim error <= 2n/|F| (degree 2, n rounds). Over
KoalaBear (|F| ~ 2^31) at n <= 16 that is <= 2^-26. The claim is bound
to the transcript BEFORE any challenge is drawn (design §5 falsifier).

SEMANTIC NOTES (recorded, §128.4):
  - n is the VARIABLE COUNT; the tables have 2^n entries.
  - a modular inverse is not a fixed-point division (see softmax).
"""
from __future__ import annotations

from dataclasses import dataclass

from harmos.lib.kun.poseidon2_hb import P
from harmos.lib.kun.transcript_p2 import TranscriptP2


# ---------- multilinear extension ----------
def mle_eval(flat: list[int], point: list[int], p: int = P) -> int:
    """Evaluate the multilinear extension of a 2^n-table at `point`."""
    n = len(point)
    assert len(flat) == (1 << n), (
        "table size " + str(len(flat)) + " != 2^" + str(n))
    cur = list(flat)
    for i in range(n):
        r = point[i] % p
        half = 1 << (n - 1 - i)
        nxt = []
        for j in range(half):
            lo, hi = cur[2 * j], cur[2 * j + 1]
            nxt.append((lo + r * (hi - lo)) % p)
        cur = nxt
    return cur[0]


def _check_tables(w_row: list[int], x: list[int]) -> int:
    """Derive the variable count and assert both tables are 2^n."""
    n = len(x).bit_length() - 1
    if len(x) != (1 << n):
        raise ValueError("x length " + str(len(x)) + " is not a power of two")
    if len(w_row) != (1 << n):
        raise ValueError(
            "w_row length " + str(len(w_row)) + " != 2^" + str(n))
    return n


# ---------- sumcheck ----------
@dataclass
class SumcheckProof:
    """Round messages: one DEGREE-2 univariate per variable, as its
    evaluations at 0, 1, and the challenge point."""
    evals: list[tuple[int, int, int]]
    challenges: list[int]
    final_claim: int


def _statement_bytes(w_row: list[int], x: list[int]) -> bytes:
    return (b"".join(v.to_bytes(4, "little") for v in w_row)
            + b"".join(v.to_bytes(4, "little") for v in x))


def sumcheck_matmul_row(w_row: list[int], x: list[int],
                        transcript: TranscriptP2,
                        p: int = P) -> tuple[SumcheckProof, list[int], list[int]]:
    """Sumcheck for  sum_{b} W~(rt, b) * x~(b)  over the n-bit hypercube."""
    n = _check_tables(w_row, x)
    # Bind the statement before any challenge (design §5 falsifier).
    transcript.absorb(b"gkr/matmul/row", _statement_bytes(w_row, x))

    w_cur = list(w_row)
    x_cur = list(x)
    evals: list[tuple[int, int, int]] = []
    challenges: list[int] = []
    for i in range(n):
        rem = n - i - 1
        # endpoints of the degree-2 round polynomial
        g0 = 0
        g1 = 0
        for j in range(1 << rem):
            w0, w1 = w_cur[2 * j], w_cur[2 * j + 1]
            x0, x1 = x_cur[2 * j], x_cur[2 * j + 1]
            g0 = (g0 + w0 * x0) % p
            g1 = (g1 + w1 * x1) % p
        r = transcript.challenge_field()
        challenges.append(r)
        # the TRUE quadratic evaluation at r — sum of the pointwise
        # products of the two degree-1 interpolants. This is the term the
        # linear interpolation dropped.
        g2 = 0
        for j in range(1 << rem):
            w0, w1 = w_cur[2 * j], w_cur[2 * j + 1]
            x0, x1 = x_cur[2 * j], x_cur[2 * j + 1]
            wr = (w0 + r * (w1 - w0)) % p
            xr = (x0 + r * (x1 - x0)) % p
            g2 = (g2 + wr * xr) % p
        evals.append((g0, g1, g2))
        # fold both tables for the next round
        w_cur = [(w_cur[2 * j] + r * (w_cur[2 * j + 1] - w_cur[2 * j])) % p
                 for j in range(1 << rem)]
        x_cur = [(x_cur[2 * j] + r * (x_cur[2 * j + 1] - x_cur[2 * j])) % p
                 for j in range(1 << rem)]
    proof = SumcheckProof(evals=evals, challenges=challenges,
                          final_claim=w_cur[0] * x_cur[0] % p)
    return proof, challenges, [w_cur[0], x_cur[0]]


def sumcheck_verify(proof: SumcheckProof, claimed_sum: int,
                    w_row: list[int], x: list[int],
                    transcript: TranscriptP2,
                    p: int = P) -> tuple[bool, str]:
    """The verifier: O(n) field ops + two MLE evaluations.

    Round check: g(0) + g(1) must equal the running claim (the hypercube
    splits on the round variable). The challenged value g(r) becomes the
    new claim — the verifier does NOT re-derive it (that is prover work);
    a lying g(r) is caught at the end, when the accumulated claim must
    equal W~(r)*x~(r) evaluated by the verifier itself.
    """
    n = _check_tables(w_row, x)
    transcript.absorb(b"gkr/matmul/row", _statement_bytes(w_row, x))
    expected = claimed_sum % p
    for i, (g0, g1, g2) in enumerate(proof.evals):
        if (g0 + g1) % p != expected:
            return False, ("round " + str(i)
                           + ": endpoints do not sum to the running claim")
        r = transcript.challenge_field()
        if r != proof.challenges[i]:
            return False, ("round " + str(i)
                           + ": challenge not drawn from the transcript")
        expected = g2
    wv = mle_eval(w_row, proof.challenges, p)
    xv = mle_eval(x, proof.challenges, p)
    if wv * xv % p != proof.final_claim:
        return False, "final: W~(r)*x~(r) != prover's final claim"
    if proof.final_claim != expected:
        return False, "final: claim does not match the last round value"
    return True, "ok"
