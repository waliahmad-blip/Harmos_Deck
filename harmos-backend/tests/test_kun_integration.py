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
            T=4, f=2, r=1, rho=i + 1,
            alphas=[i + 2], cb=[i + 3, i + 4], nv=[i + 5],
            outer_roots=[bytes([i]) * 64], final_values=[i + 6],
        )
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
    assert verify_folded_accumulator(folded, acc)
    assert verify_flat_accumulator(acc)


def test_fold_accumulator_poseidon2_verifies():
    acc = _acc(8)
    folded = fold_accumulator(acc, TranscriptP2(b"kun/k1/integ/v1"))
    assert verify_folded_accumulator(folded, acc)


def test_folded_agrees_with_flat():
    acc = _acc(8)
    for tr_cls in (Transcript, TranscriptP2):
        folded = fold_accumulator(acc, tr_cls(b"kun/k1/integ/v1"))
        assert verify_folded_accumulator(folded, acc) == verify_flat_accumulator(acc)


def test_tampered_tip_fails():
    acc = _acc(8)
    folded = fold_accumulator(acc, Transcript(b"kun/k1/integ/v1"))
    acc.tip = bytes(64)  # wrong tip
    assert not verify_folded_accumulator(folded, acc)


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

import inspect as _k5_inspect
import pytest as _k5_pytest


def _k5_structural_accumulator(first, last):
    from harmos.lib.kun.accumulate import Accumulator

    values = {"count": 2, "links": [first, last], "tip": last}
    kwargs = {}
    for name, parameter in _k5_inspect.signature(Accumulator).parameters.items():
        if parameter.kind in (
            _k5_inspect.Parameter.VAR_POSITIONAL,
            _k5_inspect.Parameter.VAR_KEYWORD,
        ):
            continue
        if name in values:
            if parameter.kind is _k5_inspect.Parameter.POSITIONAL_ONLY:
                raise RuntimeError("unsupported accumulator constructor")
            kwargs[name] = values[name]
        elif parameter.default is _k5_inspect.Parameter.empty:
            raise RuntimeError("unrecognized accumulator constructor")

    claim = Accumulator(**kwargs)
    if (
        type(claim) is not Accumulator
        or claim.count != 2
        or list(claim.links) != values["links"]
        or claim.tip != last
    ):
        raise RuntimeError("accumulator regression fixture is no longer valid")
    return claim


@_k5_pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="A folded result is accepted for a changed accumulator with the same tip",
)
def test_k5_folded_result_must_bind_supplied_accumulator():
    from harmos.lib.kun.integration import (
        accumulator_to_instances,
        fold_accumulator,
        verify_folded_accumulator,
    )

    last = b"\x03" + bytes(63)
    original = _k5_structural_accumulator(b"\x01" + bytes(63), last)
    changed = _k5_structural_accumulator(b"\x02" + bytes(63), last)
    if accumulator_to_instances(original)[0].x == accumulator_to_instances(changed)[0].x:
        raise RuntimeError("regression fixtures no longer produce different instances")

    folded = fold_accumulator(original)
    if not verify_folded_accumulator(folded, original):
        raise RuntimeError("honest folded fixture is no longer accepted")

    assert not verify_folded_accumulator(folded, changed)
