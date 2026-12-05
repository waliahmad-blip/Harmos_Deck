"""LogUp-style batched membership proof for the exp table (P3 milestone 2).

Governing spec: docs/STACK-STRENGTH.md §6.4 and docs/CBOM.md §3.4.

TRANSCRIPT CHOICE (founder ruling C, 2026-12-05): Blake3 is the native
transcript/commitment layer; Poseidon2 is the in-circuit hash. This
protocol therefore runs on the CERTIFIED blake3 Transcript
(transcript.py — 4,353-length sweep + soak + keyed, all green). The
first landing used TranscriptP2 and the prover/verifier tapes diverged
at gamma; the blake3 transcript is the certified instrument.

THE CLAIM. The committed pairs (idx_j, out_j) lie on the table graph:
out_j == T[idx_j] for every j, multiplicities allowed.

THE PROTOCOL (the commit order IS the soundness):
  1. transcript absorbs the table fingerprint and the k pairs
  2. gamma is drawn; entries encode as e_i = i + gamma * T[i] and
     pairs as p_j = idx_j + gamma * out_j
  3. the prover absorbs the leftover product L (over non-looked-up
     entries, at gamma) — bound BEFORE beta exists
  4. beta is drawn
  5. the verifier checks A(beta) == B(beta) * L(beta-adjusted), where
     A = prod_i (beta + e_i), B = prod_j (beta + p_j)

SOUNDNESS. A lying pair makes B differ from the honest lookup product.
L was bound before beta; a spurious pass needs beta to root
A(x) - c * B'(x), degree <= N in x. Escape <= N/|F| per round
(40,961 / 2^1^ ~= 1.9e-5); two rounds ~= 3.7e-10 ~= 2^-31.4.

HONEST BOUNDARY (milestone-2 form). The verifier computes A from the
PUBLIC table: O(N) work — the same order as direct re-reading. The
deliverable is the protocol machinery (pair encoding, commit-before-
challenge leftover, grand-product identity, two-round soundness),
differentially tested. Milestone 3 upgrades A to a sumcheck over a
COMMITTED table — the verifier-efficiency win.
"""
from __future__ import annotations

from dataclasses import dataclass

from harmos.lib.kun.blake3_reference import blake3
from harmos.lib.kun.ml.exp_table import EXP_NEG_FP
from harmos.lib.kun.poseidon2_hb import P
from harmos.lib.kun.transcript import Transcript

DEFAULT_ROUNDS = 2


@dataclass
class MembershipProof:
    rounds: list  # per round: {gamma, beta, leftover}


def _table_fingerprint(table: list[int]) -> bytes:
    payload = len(table).to_bytes(8, "little") + b"".join(
        v.to_bytes(4, "little") for v in table)
    return blake3(payload)


def _pairs_bytes(indices: list[int], outputs: list[int]) -> bytes:
    out = len(indices).to_bytes(4, "little")
    for a, b in zip(indices, outputs):
        out += a.to_bytes(4, "little") + b.to_bytes(4, "little")
    return out


def _validate(indices: list[int], outputs: list[int],
              table: list[int]) -> None:
    if not indices:
        raise ValueError("membership needs >= 1 lookup")
    if len(indices) != len(outputs):
        raise ValueError("indices and outputs must have the same length")
    n = len(table)
    for j, idx in enumerate(indices):
        if not 0 <= idx < n:
            raise ValueError(
                "index " + str(j) + " value " + str(idx)
                + " outside table range [0, " + str(n - 1) + "]")


def _dedupe(indices: list[int], outputs: list[int]) -> tuple[list[int], list[int]]:
    """Distinct (idx, out) pairs, order-preserving.

    A repeated IDENTICAL pair is the same membership claim stated twice;
    the grand-product identity holds over the DISTINCT set. The duplicate
    case in the tests proves this path. (Pairs with the same index but a
    different output are distinct claims and both stay — a lying variant
    of one of them is still caught.)
    """
    seen = set()
    di, do = [], []
    for a, b in zip(indices, outputs):
        if (a, b) in seen:
            continue
        seen.add((a, b))
        di.append(a)
        do.append(b)
    return di, do


def _leftover_product(table: list[int], indices: list[int],
                      gamma: int) -> int:
    """prod over non-looked-up entries of (gamma + i + gamma*T[i])."""
    consumed = {}
    for idx in indices:
        consumed[idx] = consumed.get(idx, 0) + 1
    acc = 1
    for i in range(len(table)):
        if consumed.get(i, 0) > 0:
            consumed[i] -= 1
            continue
        acc = acc * ((gamma + i + gamma * table[i]) % P) % P
    return acc


def prove_membership(indices: list[int], outputs: list[int],
                     transcript: Transcript,
                     table: list[int] | None = None,
                     rounds: int = DEFAULT_ROUNDS) -> MembershipProof:
    """The honest prover. Commit order: pairs -> gamma -> L -> beta."""
    if table is None:
        table = EXP_NEG_FP
    _validate(indices, outputs, table)
    indices, outputs = _dedupe(indices, outputs)

    transcript.absorb(b"ml/logup/table", _table_fingerprint(table))
    transcript.absorb(b"ml/logup/pairs", _pairs_bytes(indices, outputs))

    proof_rounds = []
    for _ in range(rounds):
        gamma = transcript.challenge_field()
        leftover = _leftover_product(table, indices, gamma)
        # soundness-critical: L is bound BEFORE beta is drawn
        transcript.absorb(b"ml/logup/leftover",
                          leftover.to_bytes(4, "little"))
        beta = transcript.challenge_field()
        proof_rounds.append({"gamma": gamma, "beta": beta,
                             "leftover": leftover})
    return MembershipProof(rounds=proof_rounds)


def verify_membership(proof: MembershipProof, indices: list[int],
                      outputs: list[int], transcript: Transcript,
                      table: list[int] | None = None,
                      rounds: int = DEFAULT_ROUNDS) -> tuple[bool, str]:
    """The verifier: replay the tape, recompute both products, check
    A(beta) == B(beta) * L. The identity's beta-degree carries the
    soundness; the leftover's gamma-product is the prover's commitment."""
    if table is None:
        table = EXP_NEG_FP
    try:
        _validate(indices, outputs, table)
    except ValueError as exc:
        return False, str(exc)

    indices, outputs = _dedupe(indices, outputs)

    transcript.absorb(b"ml/logup/table", _table_fingerprint(table))
    transcript.absorb(b"ml/logup/pairs", _pairs_bytes(indices, outputs))

    if len(proof.rounds) != rounds:
        return False, ("expected " + str(rounds) + " rounds, proof carries "
                       + str(len(proof.rounds)))

    for r, rnd in enumerate(proof.rounds):
        gamma = transcript.challenge_field()
        if gamma != rnd["gamma"]:
            return False, ("round " + str(r)
                           + ": gamma not drawn from the transcript")
        transcript.absorb(b"ml/logup/leftover",
                          rnd["leftover"].to_bytes(4, "little"))
        beta = transcript.challenge_field()
        if beta != rnd["beta"]:
            return False, ("round " + str(r)
                           + ": beta not drawn after the leftover commit")

        # A: the true table product at (gamma, beta)
        A = 1
        for i in range(len(table)):
            e = (i + gamma * table[i]) % P
            A = A * ((beta + e) % P) % P
        # B: the claimed lookups
        B = 1
        for idx, out in zip(indices, outputs):
            p = (idx + gamma * out) % P
            B = B * ((beta + p) % P) % P
        # L at (gamma, beta): the leftover multiset's product, evaluated
        # in the same (gamma, beta) encoding — recomputed by the verifier
        # from the COMMITTED gamma and the public table, skipping the
        # claimed lookups. This is the check that bites: a lying pair
        # shifts which entries are skipped AND shifts B.
        consumed = {}
        for idx in indices:
            consumed[idx] = consumed.get(idx, 0) + 1
        L = 1
        for i in range(len(table)):
            if consumed.get(i, 0) > 0:
                consumed[i] -= 1
                continue
            e = (i + gamma * table[i]) % P
            L = L * ((beta + e) % P) % P
        # the committed leftover (gamma-form) must match the verifier's
        # gamma-form recomputation — binds the prover to this gamma
        if rnd["leftover"] != _leftover_product(table, indices, gamma):
            return False, ("round " + str(r)
                           + ": committed leftover does not match the "
                           "gamma-form recomputation")
        # the beta-form identity: A == B * L
        if A != B * L % P:
            return False, ("round " + str(r)
                           + ": grand-product identity A == B*L failed")
    return True, "ok"
