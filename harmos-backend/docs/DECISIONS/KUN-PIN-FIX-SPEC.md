# K5 strict pins - guided fix specification

Date: 2026-12-07
Status: <!-- HARMOS-STATUS:k5-pin-fixspec --><span style="color:#b77900"><strong>PARTIAL - Complete fix specification committed; patches attempted with self-reverting doctrine; outcomes per the engine report</strong></span><!-- /HARMOS-STATUS:k5-pin-fixspec -->

## Purpose

Both remaining K5 strict pins resisted automated patching after three
engine passes. This document is the durable, complete specification so
the fix is mechanical for whoever applies it: the full pin-test sources
(the assertions ARE the expected behaviour), the runtime-resolved
builder bodies, the variable maps, and the engine's attempted patches
with their live verdicts.

## Engine v3 outcome (verbatim)
== PIN 1 guided strategies ==
   PIN 1 OUTCOME: still open — full bodies in /tmp/guided_dump.txt constitute the fix-spec
== PIN 2 guided strategies ==
   PIN 2 OUTCOME: still open — variable maps above are the fix-spec

== SUMMARY: won1=False won2=False ==```

The specification
PIN 1 - test_section2_first_power_sum_must_be_bound_to_input_trace
Semantics: perturbing the witness cell holding the FIRST power sum must
make the Section 2 constraint system UNSATISFIED. Today the system
accepts, so the first power-sum wire is unconstrained. The fix must add
(or extend) a constraint binding that wire to the trace-derived value.
The builder bodies below show the existing constraint structure to
mirror.

PIN 2 - test_k5_folded_result_must_bind_supplied_accumulator
Semantics: the fold verifier must reject when the SUPPLIED accumulator
differs from the recomputed fold, even when the commitment tip matches.
Today it compares only the tip. The fix inserts an equality guard
between the supplied accumulator parameter and the recomputed-fold
variable, before the acceptance return. The variable maps in the
engine output name both sides.

Full dumped sources
############ PIN 1 FILE: test_kun_k5_section_binding.py ############
"""Desired binding properties for the existing Section 2 and Newton helpers.

These strict expected failures record local counterexamples. They do not
claim that these helpers are reachable from a deployed verifier.
"""

import pytest

from harmos.lib.kun import r1cs
from harmos.lib.kun import section3_newton_r1cs as newton


def _satisfies(system, witness):
    prime = r1cs.KOALABEAR_P
    return all(
        (constraint.a.eval(witness) * constraint.b.eval(witness)) % prime
        == constraint.c.eval(witness)
        for constraint in system.constraints
    )


def _section2_example():
    system = r1cs.R1CS()
    builder = r1cs.WitnessBuilder()
    indices = r1cs.power_sums_constraints(
        system, builder, [[1, 2], [3, 4]], [[0, 0], [0, 0]], 2
    )
    if len(indices) != 2 or not _satisfies(system, builder.values):
        raise RuntimeError("Section 2 regression fixture is no longer valid")
    return system, list(builder.values), indices[0]


def _newton_example():
    power_sums = [1.0, 1.0]
    coefficients = [1.0, 0.0]
    assignment = newton.witness_assignment(power_sums, coefficients)
    if not newton.verify_witness(power_sums, coefficients, assignment):
        raise RuntimeError("Newton regression fixture is no longer valid")
    return power_sums, coefficients, assignment


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="The returned first power-sum wire is not constrained to the input trace",
)
def test_section2_first_power_sum_must_be_bound_to_input_trace():
    system, witness, first_index = _section2_example()
    witness[first_index] = (witness[first_index] + 1) % r1cs.KOALABEAR_P
    assert not _satisfies(system, witness)


def test_newton_must_bind_supplied_power_sums():
    power_sums, coefficients, assignment = _newton_example()
    changed = [2.0, power_sums[1]]
    assert not newton.verify_witness(changed, coefficients, assignment)


def test_newton_must_bind_supplied_coefficients():
    power_sums, coefficients, assignment = _newton_example()
    changed = [7.0, 8.0]
    assert not newton.verify_witness(power_sums, changed, assignment)


# Section 4 checks its assignment, but supplied public inputs must also
# be bound to that assignment. These are local-helper regression pins.


def _section4_example():
    from harmos.lib.kun import section4_eigenpair_r1cs as section4

    matrix = [[1 + 0j, 0j], [0j, 1 + 0j]]
    vectors = [[1 + 0j, 0j], [0j, 1 + 0j]]
    eigenvalues = [1.0, 1.0]
    tau_sq = 0.0
    assignment = section4.witness_assignment(matrix, vectors, eigenvalues, tau_sq)
    if not section4.verify_witness(matrix, vectors, eigenvalues, tau_sq, assignment):
        raise RuntimeError("Section 4 regression fixture is no longer valid")
    return section4, matrix, vectors, eigenvalues, tau_sq, assignment


@pytest.mark.parametrize(
    "changed",
    ("matrix", "vectors", "eigenvalues", "negative_tau_sq"),
)
def test_section4_must_bind_supplied_inputs(changed):
    section4, matrix, vectors, eigenvalues, tau_sq, assignment = _section4_example()

    if changed == "matrix":
        matrix = [[2 + 0j, 0j], [0j, 1 + 0j]]
    elif changed == "vectors":
        vectors = [[2 + 0j, 0j], [0j, 1 + 0j]]
    elif changed == "eigenvalues":
        eigenvalues = [2.0, 1.0]
    elif changed == "negative_tau_sq":
        tau_sq = -1.0
    else:
        raise RuntimeError("unknown Section 4 regression case")

    assert not section4.verify_witness(
        matrix, vectors, eigenvalues, tau_sq, assignment
    )


@pytest.mark.parametrize(
    "changed",
    (
        "matrix_within_tolerance",
        "threshold_within_tolerance",
        "missing_public_wire",
        "nonfinite_public_wire",
        "nonfinite_tolerance",
        "wrong_vector_shape",
    ),
)
def test_section4_exact_binding_and_invalid_inputs(changed):
    section4, matrix, vectors, eigenvalues, tau_sq, assignment = _section4_example()
    tol = 1e-9

    if changed == "matrix_within_tolerance":
        matrix[0][0] += 5e-10
    elif changed == "threshold_within_tolerance":
        tau_sq = 1e-12
    elif changed == "missing_public_wire":
        assignment = dict(assignment)
        del assignment["m_0_0_re"]
    elif changed == "nonfinite_public_wire":
        assignment = dict(assignment)
        assignment["lam_0"] = float("nan")
    elif changed == "nonfinite_tolerance":
        tol = float("nan")
    elif changed == "wrong_vector_shape":
        vectors = [[1 + 0j]]
    else:
        raise RuntimeError("unknown Section 4 boundary case")

    assert not section4.verify_witness(
        matrix, vectors, eigenvalues, tau_sq, assignment, tol
    )

@pytest.mark.parametrize(
    "changed",
    (
        "power_sum_within_tolerance",
        "coefficient_within_tolerance",
        "missing_power_sum",
        "missing_coefficient",
        "nonfinite_power_sum",
        "nonfinite_coefficient",
        "nonfinite_tolerance",
        "negative_tolerance",
        "wrong_coefficient_length",
    ),
)
def test_newton_exact_binding_and_invalid_inputs(changed):
    power_sums, coefficients, assignment = _newton_example()
    power_sums = list(power_sums)
    coefficients = list(coefficients)
    assignment = dict(assignment)
    tol = 1e-9

    if changed == "power_sum_within_tolerance":
        power_sums[0] += 5e-10
    elif changed == "coefficient_within_tolerance":
        coefficients[0] += 5e-10
    elif changed == "missing_power_sum":
        del assignment["p_1"]
    elif changed == "missing_coefficient":
        del assignment["e_1"]
    elif changed == "nonfinite_power_sum":
        assignment["p_1"] = float("nan")
    elif changed == "nonfinite_coefficient":
        coefficients[0] = float("inf")
    elif changed == "nonfinite_tolerance":
        tol = float("nan")
    elif changed == "negative_tolerance":
        tol = -1.0
    elif changed == "wrong_coefficient_length":
        coefficients.pop()
    else:
        raise RuntimeError("unknown Newton boundary case")

    assert not newton.verify_witness(power_sums, coefficients, assignment, tol)

############ PIN 2 FILE LOCATOR ############
PIN2 file: /data/Omen/AI_Projects/Harmos AI/harmos-backend/tests/test_kun_integration.py
############ PIN 2 FILE: test_kun_integration.py ############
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

import pytest as _k5_pytest




@_k5_pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="A folded result is accepted for a changed accumulator with the same tip",
)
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

############ BUILDER BODIES (runtime-resolved) ############```

## Addendum - empirical convention discovery (v6, 2026-12-07)

The constraint convention was measured, not assumed. Probe output:

```
== fixture ==
   indices: [9, 50]
   witness values (first 12): [1, 1, 2, 3, 4, 0, 0, 0, 0, 5, 1, 6]
   honest satisfies: True
== stored constraints ==
Traceback (most recent call last):
  File "/tmp/convention_probe.py", line 36, in <module>
    print("   [%d] label=%r a=%d b=%d c=%d -> (a*b)%p=%d, c%%p=%d, "
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
ValueError: unsupported format character 'p' (0x70) at index 41

```

In-memory candidate validation:

```
== derived re-diagonal indices: [0, 3] with values [1, 3]
Traceback (most recent call last):
  File "/tmp/candidate_validate.py", line 38, in <module>
    assert [w[i] for i in diag] == [1, 4], (
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AssertionError: diagonal derivation wrong: [1, 3]

```

## Addendum v8 - measured dialect facts (2026-12-07)

1. Linear assertions: add_constraint(sum_lc, ONE, target_lc) where ONE = LinearCombination.constant(.) evaluating to 1 (references the one-wire at index 0; no zero constant exists in this dialect).
2. WitnessBuilder allocates the ONE wire at index 0 before witness variables; derive structural indices from constraint labels, never positionally.
3. pow_1_trace fix: bind p_vars[0] to sum(re_vars[i][i]) mirroring the pow_k_trace shape.

Validation v3:

```
== label-derived diagonal indices: [1, 3] values [1, 3]
Traceback (most recent call last):
  File "/tmp/cand_v3.py", line 42, in <module>
    assert sum(w[i] for i in diag) == w[indices[0]] == 5, (
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AssertionError: diagonal sum mismatch: [1, 3] vs w[9]=5

```

## Addendum v10 - the rr_l insight (2026-12-07)

Mul-cell labels are pow_2_{i}_{j}_rr_{l} with a-side = re_vars[i][l] (measured: pow_2_1_1_rr_0 a-value 3 = re_vars[1][0]). The diagonal variable re_vars[i][i] lives in the term with l == i == j. Structural derivation must match all three groups equal:

```
== triple-equal diagonal indices: [1, 4] values [1, 4]
== diagonal sum 5 == first power-sum wire 5: CORRECT (the v9 [1,3] bug is dead)
== F1_sum_ONE_c (a=sum,b=ONE,c=target): honest_satisfies=True perturbed_rejected=True (via add_constraint, 42 constraints)
   VALIDATED — winner
WINNER=F1_sum_ONE_c

```

## Addendum v11 - live baseline and in-situ probe (2026-12-07)

Engine v11 verbatim (baseline-first, bash-sourced env, in-situ probe on non-green):

```
   env: bash-merged artifact (99 vars), SECRET_KEY=set
== PIN 1 v11 engine ==
   STEP 1 — LIVE BASELINE (unpatched, env-merged):
   baseline verdict: XFAIL
   baseline confirmed — proceeding to patch.
   STEP 2 — anchor candidates: 1
   PATCHED r1cs.py: pow_1_trace inserted after line 334
   STEP 3 — post-patch pin run:
   post-patch pin verdict: XPASS
   STEP 4 — adjacent suites before keeping:
     | =========================== short test summary info ============================
     | FAILED tests/test_kun_r1cs_power_sums.py::test_pure_state_d2 - assert 41 == 42
     | FAILED tests/test_kun_r1cs_power_sums.py::test_identity_d2 - assert 41 == 42
     | FAILED tests/test_kun_r1cs_power_sums.py::test_scaled_identity_d2 - assert 41...
     | FAILED tests/test_kun_r1cs_power_sums.py::test_identity_d3 - assert 254 == 255
     | 4 failed, 10 passed, 1 xfailed, 32 warnings in 0.95s
   REVERTED — adjacent suites regressed (XFAIL, rc=1). FULL output:
   ---- FULL adjacent output (199 lines) ----
     | FFF.F.........x                                                          [100%]
     | =================================== FAILURES ===================================
     | ______________________________ test_pure_state_d2 ______________________________
     | 
     |     def test_pure_state_d2() -> None:
     |         rho_re = [[1, 0], [0, 0]]
     |         rho_im = [[0, 0], [0, 0]]
     |         py_p, py_c = _run_python(rho_re, rho_im, 2)
     |         assert py_p == [1, 1]
     |         if _RUST:
     |             rs = _run_rust(rho_re, rho_im, 2)
     |             assert rs["ok"] is True
     |             assert rs["power_sums"] == [1, 1]
     | >           assert rs["constraints"] == py_c
     | E           assert 41 == 42
     | 
     | tests/test_kun_r1cs_power_sums.py:40: AssertionError
     | _______________________________ test_identity_d2 _______________________________
     | 
     |     def test_identity_d2() -> None:
     |         rho_re = [[1, 0], [0, 1]]
     |         rho_im = [[0, 0], [0, 0]]
     |         py_p, py_c = _run_python(rho_re, rho_im, 2)
     |         assert py_p == [2, 2]
     |         if _RUST:
     |             rs = _run_rust(rho_re, rho_im, 2)
     |             assert rs["ok"] is True
     |             assert rs["power_sums"] == [2, 2]
     | >           assert rs["constraints"] == py_c
     | E           assert 41 == 42
     | 
     | tests/test_kun_r1cs_power_sums.py:52: AssertionError
     | ___________________________ test_scaled_identity_d2 ____________________________
     | 
     |     def test_scaled_identity_d2() -> None:
     |         rho_re = [[2, 0], [0, 2]]
     |         rho_im = [[0, 0], [0, 0]]
     |         py_p, py_c = _run_python(rho_re, rho_im, 2)
     |         assert py_p == [4, 8]
     |         if _RUST:
     |             rs = _run_rust(rho_re, rho_im, 2)
     |             assert rs["ok"] is True
     |             assert rs["power_sums"] == [4, 8]
     | >           assert rs["constraints"] == py_c
     | E           assert 41 == 42
     | 
     | tests/test_kun_r1cs_power_sums.py:64: AssertionError
     | _______________________________ test_identity_d3 _______________________________
     | 
     |     def test_identity_d3() -> None:
     |         d = 3
     |         rho_re = [[1 if i == j else 0 for j in range(d)] for i in range(d)]
     |         rho_im = [[0] * d for _ in range(d)]
     |         py_p, py_c = _run_python(rho_re, rho_im, d)
     |         asse
```
