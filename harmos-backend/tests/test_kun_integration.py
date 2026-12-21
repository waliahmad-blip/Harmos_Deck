"""K1 step 2.5 — accumulator tip becomes a folded proof.

Governing spec: docs/STACK-STRENGTH.md §6.3, design §8 wk5.
"""
from __future__ import annotations
import pytest

from harmos.lib.kun.accumulate import accumulate
from harmos.lib.kun.integration import (
    accumulator_to_instances, fold_accumulator,
    verify_folded_accumulator, verify_flat_accumulator,
)
from harmos.lib.kun.recursion import Certificate, Statement
from harmos.lib.kun.transcript import Transcript
from harmos.lib.kun.transcript_p2 import TranscriptP2


def _acc(n=8):
    certs = []
    for i in range(n):
        stmt = Statement(
            final_size=1,
            T=4, f=2, r=1, rho=i + 1,
            alphas=[i + 2], cb=[i + 3, i + 4], nv=[i + 5],
            outer_roots=[bytes([i]) * 64], final_values=[i + 6], chain_roots=[bytes([3]) * 64] * (1))
        certs.append(Certificate(stmt=stmt, witness=[]))
    return accumulate(certs)


def test_accumulator_to_instances_shape():
    acc = _acc(5)
    insts = accumulator_to_instances(acc)
    assert len(insts) == 5
    for inst in insts:
        assert len(inst.az) == len(inst.bz) == len(inst.cz) == 1


def test_fold_accumulator_blake3_verifies():
    acc = _acc(8)
    folded = fold_accumulator(acc, Transcript(b"kun/k1/integ/v1"))
    assert verify_folded_accumulator(folded, acc, Transcript(b"kun/k1/integ/v1"))
    assert verify_flat_accumulator(acc)


def test_fold_accumulator_poseidon2_verifies():
    acc = _acc(8)
    folded = fold_accumulator(acc, TranscriptP2(b"kun/k1/integ/v1"))
    assert verify_folded_accumulator(folded, acc, TranscriptP2(b"kun/k1/integ/v1"))


def test_folded_agrees_with_flat():
    acc = _acc(8)
    for tr_cls in (Transcript, TranscriptP2):
        folded = fold_accumulator(acc, tr_cls(b"kun/k1/integ/v1"))
        assert verify_folded_accumulator(folded, acc, tr_cls(b"kun/k1/integ/v1")) == verify_flat_accumulator(acc)


def test_tampered_tip_fails():
    acc = _acc(8)
    folded = fold_accumulator(acc, Transcript(b"kun/k1/integ/v1"))
    acc.tip = bytes(64)  # wrong tip
    assert not verify_folded_accumulator(folded, acc, Transcript(b"kun/k1/integ/v1"))


def test_single_link_refused():
    acc = _acc(1)
    with pytest.raises(ValueError):
        fold_accumulator(acc, Transcript(b"kun/k1/integ/v1"))


def test_transcript_p2_interface_parity():
    a = TranscriptP2(b"kun/k1/parity/v1")
    b = TranscriptP2(b"kun/k1/parity/v1")
    assert a.challenge(32) == b.challenge(32)
    a.absorb(b"w", b"\x01" * 64)
    assert a.challenge_field() != b.challenge_field()
    f1, f2 = a.fork(b"L"), a.fork(b"R")
    assert f1.challenge_field() != f2.challenge_field()


def test_default_inner_hash_is_poseidon2():
    """Founder ruling 2026-12-05: Poseidon2 in-circuit."""
    from harmos.lib.kun.integration import INNER_HASH, default_transcript
    from harmos.lib.kun.transcript_p2 import TranscriptP2
    assert INNER_HASH == "poseidon2"
    assert isinstance(default_transcript(), TranscriptP2)


def test_fold_accumulator_default_uses_poseidon2():
    acc = _acc(8)
    folded = fold_accumulator(acc)          # no transcript -> ruled default
    assert verify_folded_accumulator(folded, acc)


# The integration verifier should bind a folded result to the accumulator
# claim it is asked to verify. The links below are synthetic; this test
# does not claim that they form valid cryptographic chains.

import pytest as _k5_pytest




def test_k5_folded_result_must_bind_supplied_accumulator():
    from copy import deepcopy

    original = _acc(8)
    if (
        original.count != 8
        or len(original.links) != original.count
        or original.tip != original.links[-1]
        or not isinstance(original.links[0], bytes)
        or len(original.links[0]) < 4
    ):
        raise RuntimeError("generated accumulator fixture is no longer valid")

    changed = deepcopy(original)
    first = changed.links[0]
    changed.links[0] = bytes([first[0] ^ 1]) + first[1:]
    if changed.links[0] == original.links[0] or changed.tip != original.tip:
        raise RuntimeError("first-link mutation was not constructed")
    if accumulator_to_instances(original)[0].x == accumulator_to_instances(changed)[0].x:
        raise RuntimeError("first-link mutation did not change its field instance")

    folded = fold_accumulator(original)
    if not verify_folded_accumulator(folded, original):
        raise RuntimeError("generated folded fixture is no longer accepted")

    assert not verify_folded_accumulator(folded, changed)


def test_accumulator_tip_binds_external_commitment_root():
    """s5.accumulator_tip: the tip must come from an externally enforced
    commitment root, not from the accumulator object's own fields."""
    acc = _acc(8)
    folded = fold_accumulator(acc)
    assert verify_folded_accumulator(folded, acc, external_tip=acc.tip) is True
    assert verify_folded_accumulator(folded, acc, external_tip=bytes(128)) is False
