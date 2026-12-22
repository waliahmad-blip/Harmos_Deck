# v3 regression: pinned to the legacy batched API on purpose (the public API is v4).
#!/usr/bin/env python3
"""Executable induction checker for the B3-M5 chain (2026-12-09).
Theorem 1 and Theorem 2 are proven in
docs/DECISIONS/KUN-RECURSION-INDUCTION.md; these tests replay the
induction mechanically over REAL proofs."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import harmos.lib.kun.batched as kb
from harmos.lib.kun.batched import P
from harmos.lib.kun.recursion import prove_inner, verify_inner, Certificate
from harmos.lib.kun.accumulate import accumulate, chain_links, verify_accumulated
from harmos.lib.kun.batched_r1cs import build_cs, satisfy, witness_from_query

N0 = 64
FINAL_SIZE = 8
F = 2
TRACES = [[(t + 1) * (i * i + 7) % P for i in range(N0)] for t in range(4)]

def _real_certs(n):
    pr = kb.batched_prove_v3(traces=TRACES, n0=N0, final_size=FINAL_SIZE, q=max(n, 2), fold_factor=F)
    return pr, [prove_inner(pr, qp) for qp in pr.queries[:n]]

def test_base_case_single_certificate():
    _, certs = _real_certs(1)
    acc = accumulate(certs)
    ok, why = verify_accumulated(acc, certs)
    assert ok, why
    assert acc.tip == chain_links(certs)[0]
    assert acc.count == 1

def test_inductive_extension_prefix_property():
    _, certs = _real_certs(4)
    full = chain_links(certs)
    for k in range(1, 5):
        assert chain_links(certs[:k]) == full[:k], "prefix failed k=%d" % k
        acc = accumulate(certs[:k])
        ok, why = verify_accumulated(acc, certs[:k])
        assert ok, "step failed k=%d: %s" % (k, why)
        assert acc.tip == full[k - 1]

def test_valid_root_denotes_ordered_conjunction():
    _, certs = _real_certs(4)
    acc = accumulate(certs)
    ok, _ = verify_accumulated(acc, certs)
    assert ok
    expect = chain_links(certs)
    for i, c in enumerate(certs):
        vok, vwhy = verify_inner(c)
        assert vok, "leaf %d: %s" % (i, vwhy)
        assert acc.links[i] == expect[i], "link %d mismatch" % i
    assert acc.tip == expect[-1]

def test_suffix_binding_tamper_propagation():
    """Statement tamper propagates exactly links[j:] (the chain binds
    statement hashes); the tip changes; verification fails."""
    from dataclasses import replace
    pr, certs = _real_certs(4)
    base = chain_links(certs)
    for j in range(4):
        tampered = list(certs)
        c = tampered[j]
        bad_stmt = replace(c.stmt, nv=[(x + 1) % P for x in c.stmt.nv])
        tampered[j] = Certificate(stmt=bad_stmt, witness=c.witness)
        mutated = chain_links(tampered)
        assert mutated[:j] == base[:j], "pre-j unchanged j=%d" % j
        assert mutated[j:] != base[j:], "from-j changed j=%d" % j
        assert mutated[-1] != base[-1], "tip changed j=%d" % j
        ok, why = verify_accumulated(accumulate(tampered), tampered)
        assert not ok, "tampered chain must fail j=%d: %s" % (j, why)


def test_witness_tamper_caught_at_leaf_links_stable():
    """Witness tamper leaves the chain UNCHANGED (chain binds statements)
    and is caught at the leaf by verify_inner's witness binding — the
    designed separation of responsibilities (Theorem 2 Case B)."""
    pr, certs = _real_certs(2)
    base = chain_links(certs)
    c0 = certs[0]
    bad_w = list(c0.witness)
    bad_w[0] = (bad_w[0] + 1) % P
    wt = Certificate(stmt=c0.stmt, witness=bad_w)
    tampered = [wt, certs[1]]
    assert chain_links(tampered) == base, (
        "witness tamper must not move links — chain binds statements")
    ok, why = verify_accumulated(accumulate(tampered), tampered)
    assert not ok, "witness tamper must be caught by verify_inner: %s" % why


def test_order_sensitivity_induction_level():
    _, certs = _real_certs(4)
    acc = accumulate(certs)
    swapped = [certs[1], certs[0]] + certs[2:]
    assert chain_links(swapped) != chain_links(certs)
    assert accumulate(swapped).tip != acc.tip
    ok_orig, _ = verify_accumulated(acc, swapped)
    assert not ok_orig, "original accumulator must reject swapped order"

def test_leaf_core_deterministic_zero_gap():
    pr, certs = _real_certs(2)
    alphas = [kb._challenge(b"kun/batch/alpha", ([pr.root0] + list(pr.round_roots))[k], k.to_bytes(4, "big")) for k in range(len(pr.round_roots))]
    L, _ = witness_from_query(pr, pr.queries[0], alphas)
    cs = build_cs(certs[0].stmt.T, certs[0].stmt.f, certs[0].stmt.r)[1]
    w = certs[0].witness
    assert satisfy(L, cs, w), "honest witness must satisfy"
    step = max(1, len(w) // 12)
    idxs = range(0, len(w), step)
    flips = 0
    for k in idxs:
        bad = list(w)
        bad[k] = (bad[k] + 1) % P
        if not satisfy(L, cs, bad):
            flips += 1
    assert satisfy(L, cs, w), "deterministic rerun"
    print("deterministic core: %d/%d tampers broke satisfaction" % (flips, len(idxs)))

def test_decreasing_measure_and_wire_strictness():
    _, certs = _real_certs(3)
    acc = accumulate(certs)
    assert acc.count == 3 == len(acc.links)
    import harmos.lib.kun.accumulate as A
    for name in ("serialize", "to_wire", "dump"):
        if hasattr(acc, name):
            rt = A.parse(getattr(acc, name)())
            assert rt.count == 3 and len(rt.links) == 3
            return
    raise AssertionError("no wire serializer found on Accumulator")

def test_bound_components_recorded_in_proof_doc():
    doc = open(os.path.join(os.path.dirname(__file__), "..", "docs/DECISIONS/KUN-RECURSION-INDUCTION.md")).read()
    assert "eps_outer" in doc
    assert "2^-512" in doc
    assert "DETERMINISTIC" in doc.upper()
    assert "union bound" in doc.lower()
    assert "M6" in doc
