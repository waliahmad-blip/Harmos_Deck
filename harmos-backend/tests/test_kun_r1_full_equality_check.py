#!/usr/bin/env python3
"""R1-full equality check tests (2026-12-09).

Statement carries final_size; verify_degree_binding enforces
len(final_values) == final_size (strictly stronger than the former
> T bound). BatchedProof.final_size and Statement.final_size must
match in honest certificates — checked separately by batched_verify."""

import sys
import os
import hashlib

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from harmos.lib.kun.recursion import (
    Statement,
    Certificate,
    verify_degree_binding,
    verify_inner,
)
from harmos.lib.kun import batched as kb


def _stmt(**over):
    base = dict(
        final_size=16,  # <-- NEW: first field
        T=4,
        f=2,
        r=1,
        rho=1,
        alphas=[5, 105, 205, 305, 405, 505, 605, 705, 805, 905, 1005],
        cb=[6, 7],
        nv=[8],
        outer_roots=[b"\x01" * 64, b"\x02" * 64],
        final_values=list(range(16)),
    )
    base.update(over)
    if "chain_roots" not in over:
        base["chain_roots"] = [bytes([3 + i]) * 64 for i in range(int(base["r"]))]
    return Statement(**base)


def test_honest_statement_with_matching_final_size_binds():
    ok, why = verify_degree_binding(Certificate(stmt=_stmt(), witness=[]))
    assert ok, why


def test_wrong_final_size_rejected_by_equality_check():
    bad = _stmt(final_size=15)  # final_values has 16 elements
    ok, why = verify_degree_binding(Certificate(stmt=bad, witness=[]))
    assert not ok
    assert "final_values count 16 != final_size 15" in why


def test_zero_final_size_rejected():
    bad = _stmt(final_size=0, final_values=[])
    ok, why = verify_degree_binding(Certificate(stmt=bad, witness=[]))
    assert not ok  # either final_size or final_values triggers rejection


def test_batched_proof_final_size_matches_statement():
    # Honest certificate: prover-derived final_size matches statement
    pr = kb.batched_prove(
        traces=[[1, 2] * 16] * 4,
        n0=32,
        final_size=8,  # <-- matches prover's terminal domain size
        q=2,
    )
    from harmos.lib.kun.recursion import prove_inner
    cert = prove_inner(pr, pr.queries[0])
    assert cert.stmt.final_size == pr.final_size  # invariant
    ok, why = verify_degree_binding(cert)
    assert ok, "honest certificate must satisfy equality check: %r" % (why,)


def test_synthetic_fixture_updated_to_include_final_size():
    """Legacy no-field construction must fail LOUDLY at construction time
    (missing required dataclass arg -> TypeError naming final_size)."""
    import pytest
    with pytest.raises(TypeError) as exc:
        Statement(
            T=4,
            f=2,
            r=1,
            rho=1,
            alphas=[5, 105, 205, 305, 405, 505, 605, 705, 805, 905, 1005],
            cb=[6, 7],
            nv=[8],
            outer_roots=[b"\x01" * 64, b"\x02" * 64],
            final_values=[9], chain_roots=[bytes([3]) * 64] * (1))
    assert "final_size" in str(exc.value)


# --- KUN-FL L3: pin this file to the BASE-FIELD v4 entry points ---
# kun_fl_install.ON is now True, so the shipped v4 names (and the batched.py
# wrappers that delegate to them) route to the LIFTED path (element-valued
# fold/combine, rho as an element, wire v5). This file characterises BASE-FIELD
# v4 semantics, so it is pinned to the *_legacy twin.
import sys as _v4_sys
import pytest as _v4_pytest

_V4_PINS = ("batched_prove_v4", "batched_verify_v4", "serialize_v4", "deserialize_v4",
            "_fold", "_combine_ext")


def _v4_targets():
    _g = globals()
    _c = [_v4_sys.modules.get("harmos.lib.kun.batched_v4")]
    for _n in ("B", "_B", "B4", "V4", "batched_v4", "module"):
        _c.append(_g.get(_n))
    for _o in list(_g.values()):
        if hasattr(_o, "serialize_v4_legacy") and hasattr(_o, "batched_prove_v4_legacy"):
            _c.append(_o)
    _seen, _out = set(), []
    for _o in _c:
        if _o is None or id(_o) in _seen:
            continue
        if hasattr(_o, "serialize_v4_legacy"):
            _seen.add(id(_o))
            _out.append(_o)
    return _out


@_v4_pytest.fixture(autouse=True)
def _v4_pin_base_field_legacy(monkeypatch):
    for _o in _v4_targets():
        for _b in _V4_PINS:
            _leg = getattr(_o, _b + "_legacy", None)
            if _leg is not None:
                monkeypatch.setattr(_o, _b, _leg, raising=False)


# NOTE (KUN-FL L3): recursion.witness_from_query and batched_r1cs still index the
# v4 values as base-field ints (int(qp.terminal_values[i])). Wiring the recursion
# witness to the LIFTED element is the recursion-gating item, NOT an accident -
# so this equality check runs against the base-field v4 prover until that lands.
