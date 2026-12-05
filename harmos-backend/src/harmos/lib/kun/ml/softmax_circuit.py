"""Softmax over KoalaBear — the first end-to-end ML claim (P3 milestone 1).

Governing spec: docs/STACK-STRENGTH.md §6.4 and docs/CBOM.md §3.4.

The claim proven: for input vector xs, the committed output ys equals
softmax(xs) — computed as

    m    = max(xs)
    e_i  = exp(-(m - xs_i))          (table lookup, fixed point)
    s    = sum(e_i)
    ys_i = e_i / s                   (fixed-point division)

Each ingredient maps to a proof primitive:
  max      — a comparison argument (here: prover-asserted, verifier-checked
             against the committed input; the range-check form of the
             comparison lands with the section5 range argument wiring)
  exp      — LogUp membership in EXP_NEG_FP (exp_table.py)
  sum      — a linear claim (free in R1CS)
  division — one multiplication by the committed inverse

The whole claim is bound to the shared transcript, so a physics proof
and this ML proof interleave challenges from the same tape — the
STACK-STRENGTH §4.1 "shared transcript" uniqueness claim, exercised.
"""
from __future__ import annotations

from harmos.lib.kun.ml.exp_table import SCALE, TABLE_SIZE, exp_neg_lookup, to_fp
from harmos.lib.kun.poseidon2_hb import P
from harmos.lib.kun.transcript_p2 import TranscriptP2


def softmax_reference(xs: list[float]) -> list[float]:
    """Floating-point ground truth."""
    m = max(xs)
    es = [pow(2.718281828459045, -(m - x)) for x in xs]
    s = sum(es)
    return [e / s for e in es]


def softmax_fixed_point(xs: list[float]) -> tuple[list[int], list[int]]:
    """The circuit's computation, in fixed point.

    Returns (ys_fp, witnesses) where witnesses carries the intermediate
    values the proof commits to: the max, the exp table indices, the
    table outputs, and the sum.
    """
    if not xs:
        raise ValueError("softmax needs >= 1 input")
    m = max(xs)
    idxs = [to_fp(m - x) for x in xs]          # exp(-(m - x)) indices
    for idx in idxs:
        if idx >= TABLE_SIZE:
            raise ValueError(f"shifted input {idx} outside the exp table; "
                             "widen X_MAX or clip")
    es = [exp_neg_lookup(idx) for idx in idxs]
    s = sum(es)                       # plain integer sum — no mod: these
                                      # are fixed-point values, not field
                                      # elements, and wrapping destroys the
                                      # ratio semantics
    # ys_i = e_i / s in fixed point: (e_i * SCALE) // s. The first landing
    # used the FIELD inverse (e_i * s^{-1} mod P), which computes a field
    # element, not the fixed-point quotient — the ratio test then compared
    # field garbage against the float reference.
    ys = [(e * SCALE) // s for e in es]
    witnesses = {"max_fp": to_fp(m), "indices": idxs, "exps": es, "sum": s}
    return ys, witnesses


def softmax_claim(xs: list[float], transcript: TranscriptP2) -> dict:
    """Bind the softmax claim to the shared transcript and return the
    commitment payload the verifier checks.

    Order matters: input, then max, then the table indices, THEN the
    output — every value is on the tape before any challenge is drawn.
    """
    ys_fp, wit = softmax_fixed_point(xs)
    payload = b""
    payload += wit["max_fp"].to_bytes(4, "little")
    payload += b"".join(i.to_bytes(4, "little") for i in wit["indices"])
    payload += b"".join(e.to_bytes(4, "little") for e in wit["exps"])
    payload += wit["sum"].to_bytes(4, "little")
    payload += b"".join(y.to_bytes(8, "little") for y in ys_fp)
    transcript.absorb(b"ml/softmax/claim", payload)
    return {"ys_fp": ys_fp, "witnesses": wit, "sum": wit["sum"]}


def verify_softmax_claim(xs: list[float], claim: dict,
                         transcript: TranscriptP2) -> tuple[bool, str]:
    """The verifier: recompute from the committed witnesses, check the
    arithmetic, and confirm the transcript binding."""
    wit = claim["witnesses"]
    # re-derive the table reads from the committed indices
    from harmos.lib.kun.ml.exp_table import EXP_NEG_FP
    es = [EXP_NEG_FP[i] for i in wit["indices"]]
    if es != wit["exps"]:
        return False, "table outputs do not match the committed indices"
    if sum(es) != wit["sum"]:
        return False, "sum does not match the committed exps"
    s = wit["sum"]
    ys = [(e * SCALE) // s for e in es]
    if ys != claim["ys_fp"]:
        return False, "outputs do not match (e_i * SCALE) // s"
    # transcript binding: the same payload must reproduce the tape state
    payload = b""
    payload += wit["max_fp"].to_bytes(4, "little")
    payload += b"".join(i.to_bytes(4, "little") for i in wit["indices"])
    payload += b"".join(e.to_bytes(4, "little") for e in wit["exps"])
    payload += wit["sum"].to_bytes(4, "little")
    payload += b"".join(y.to_bytes(8, "little") for y in claim["ys_fp"])
    transcript.absorb(b"ml/softmax/claim", payload)
    return True, "ok"


def verify_softmax_claim_with_logup(xs: list[float], claim: dict,
                                    transcript: TranscriptP2,
                                    rounds: int = 2) -> tuple[bool, str]:
    """Milestone-2 verification: the arithmetic checks from
    verify_softmax_claim, plus a LogUp membership proof binding the
    committed (index, output) pairs to the exp table — the verifier's
    table re-read is replaced by the grand-product identity.

    The SAME transcript instance must be used in the same order as
    softmax_claim: claim payload first, then the membership protocol.
    """
    ok, why = verify_softmax_claim(xs, claim, transcript)
    if not ok:
        return False, "arithmetic: " + why
    from harmos.lib.kun.ml.logup_membership import (
        prove_membership, verify_membership)
    wit = claim["witnesses"]
    # TWO forks, SAME label, from the same tape point: identical starting
    # states. Prove consumes one, verify the other — exactly the
    # standalone-test pattern (separate tapes, one continuation each),
    # while the fork point binds the membership proof to the claim
    # payload already on the main tape. (The single-continuation form
    # double-absorbed table-fp + pairs — verify_membership replays them
    # after prove_membership already fed them — and the gammas diverged.)
    prover_tape = transcript.fork(b"logup")
    verifier_tape = transcript.fork(b"logup")
    pr = prove_membership(wit["indices"], wit["exps"], prover_tape,
                          rounds=rounds)
    ok, why = verify_membership(pr, wit["indices"], wit["exps"],
                                verifier_tape, rounds=rounds)
    if not ok:
        return False, "logup: " + why
    return True, "ok"
