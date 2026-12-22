# v3 regression: pinned to the legacy batched API on purpose (the public API is v4).
"""K6-B1 verifier hardening battery (M3B landing)."""
from __future__ import annotations

import copy
import pytest

from harmos.lib.kun import batched as kb
from harmos.lib.kun import recursion as rc

P = kb.P

def _traces(n0=64, seed=1, t=4):
    return [[(i * 7919 + tr * 104729 + seed * 1299709 + i * i) % P
             for i in range(n0)] for tr in range(t)]

def _proof(n0=64, final_size=8, q=5, fold=2, seed=1):
    return kb.batched_prove_v3(traces=_traces(n0=n0, seed=seed),
                            n0=n0, final_size=final_size, q=q,
                            fold_factor=fold)

def _assert_honest(pr):
    ok, why = kb.batched_verify_v3(pr)
    assert ok, why

def test_honest_proof_verifies_all_parameterizations():
    for n0, fs, q, f in [(64, 8, 5, 2), (64, 4, 5, 4), (256, 16, 8, 2)]:
        pr = _proof(n0=n0, final_size=fs, q=q, fold=f)
        _assert_honest(pr)

def test_duplicate_idx0_rejected():
    pr = _proof()
    _assert_honest(pr)
    bad = copy.deepcopy(pr)
    bad.queries[1] = copy.deepcopy(bad.queries[0])
    ok, why = kb.batched_verify_v3(bad)
    assert not ok and why == "idx_duplicate", (ok, why)

def test_all_queries_identical_rejected():
    pr = _proof()
    _assert_honest(pr)
    bad = copy.deepcopy(pr)
    first = copy.deepcopy(bad.queries[0])
    for i in range(len(bad.queries)):
        bad.queries[i] = copy.deepcopy(first)
    ok, why = kb.batched_verify_v3(bad)
    assert not ok and why == "idx_duplicate", (ok, why)

def test_prover_indices_are_distinct():
    for seed in range(1, 8):
        pr = _proof(seed=seed)
        idxs = [q.idx0 for q in pr.queries]
        assert len(idxs) == len(set(idxs))
        _assert_honest(pr)

def test_q_greater_than_n0_raises():
    with pytest.raises(ValueError):
        kb.batched_prove_v3(traces=_traces(n0=16), n0=16, final_size=8, q=17, fold_factor=2)
    with pytest.raises(ValueError):
        kb._query_indices(8, 9, b"t")

def test_q_equal_to_n0_allowed():
    # Phase 1 needs r >= 2 (level r-1 must be a _leafk level): n0=32/fs=8/f=2 -> r=2
    pr = kb.batched_prove_v3(traces=_traces(n0=32), n0=32, final_size=8, q=32, fold_factor=2)
    _assert_honest(pr)
    assert len({q.idx0 for q in pr.queries}) == 32


def test_single_fold_domain_rejected():
    with pytest.raises(ValueError):
        kb.batched_prove_v3(traces=_traces(n0=16), n0=16, final_size=8, q=5, fold_factor=2)
    with pytest.raises(ValueError):
        kb._decompose(16, 8, 2)
    pr = _proof()
    bad = copy.deepcopy(pr)
    bad.n0 = 16
    ok, why = kb.batched_verify_v3(bad)
    assert not ok and why == "domain_shape"

@pytest.mark.parametrize("n0,fs,q,f", [(64, 8, 5, 2), (64, 4, 5, 4), (256, 16, 8, 2)])
def test_chain_roots_length_is_r(n0, fs, q, f):
    pr = _proof(n0=n0, final_size=fs, q=q, fold=f)
    _assert_honest(pr)
    r = len(pr.queries[0].chain_roots)
    for qp in pr.queries:
        assert len(qp.chain_roots) == r

def test_chain_roots_wire_section_has_r_roots():
    pr = _proof()
    _assert_honest(pr)
    blob = kb.serialize_v3(pr)
    # R4: 5*4 header + root0(128) + rho(16) = 164
    off = 164
    nq = int.from_bytes(blob[off:off + 4], "big")
    off += 4
    assert nq == len(pr.queries)
    r = len(pr.queries[0].chain_roots)
    for qp in pr.queries:
        ncr = int.from_bytes(blob[off:off + 4], "big")
        off += 4
        assert ncr == r
        for k in range(ncr):
            assert blob[off:off + 128] == qp.chain_roots[k]
            off += 128
        nll = int.from_bytes(blob[off:off + 4], "big")
        off += 4
        assert nll == len(qp.last_level) == pr.final_size * pr.fold_factor
        for _k in range(nll):
            assert int.from_bytes(blob[off:off + 4], "little") == qp.last_level[_k]
            off += 4
        ntv = int.from_bytes(blob[off:off + 4], "big")
        off += 4
        assert ntv == len(qp.terminal_values) == pr.final_size
        for _k in range(ntv):
            assert int.from_bytes(blob[off:off + 4], "little") == qp.terminal_values[_k]
            off += 4

@pytest.mark.parametrize("side", [2, 3, 7, 200, 255])
def test_malformed_side_rejected(side):
    pr = _proof()
    _assert_honest(pr)
    bad = copy.deepcopy(pr)
    _, sib = bad.queries[0].path0[0]
    bad.queries[0].path0[0] = (side, sib)
    ok, why = kb.batched_verify_v3(bad)
    assert not ok, "side=%d must be rejected" % side

def test_round_roots_binding_profile_is_pinned():
    # D3: round_roots carries exactly the final root; it is bound.
    pr = _proof(n0=256, final_size=16, q=8, fold=2)
    _assert_honest(pr)
    assert len(pr.round_roots) == 1
    last = copy.deepcopy(pr)
    last.round_roots[0] = bytes(64)
    ok, why = kb.batched_verify_v3(last)
    assert not ok and why == "final_root", (ok, why)
    two = copy.deepcopy(pr)
    two.round_roots = [pr.round_roots[0], pr.round_roots[0]]
    ok, why = kb.batched_verify_v3(two)
    assert not ok and why == "round_roots_len", (ok, why)

def test_recursion_honest_certificates_verify():
    pr = _proof(n0=64, final_size=8, q=3, fold=2)
    _assert_honest(pr)
    for qp in pr.queries:
        cert = rc.prove_inner(pr, qp)
        ok, why = rc.verify_inner(cert)
        assert ok, "idx0=%d: %s" % (qp.idx0, why)

def test_recursion_chain_base_is_bound():
    pr = _proof(n0=64, final_size=8, q=3, fold=2)
    cert = rc.prove_inner(pr, pr.queries[0])
    cert.stmt.outer_roots[0] = bytes(64)
    ok, why = rc.verify_inner(cert)
    assert not ok and why == "chain_base", (ok, why)

def test_recursion_nonbase_chain_root_tamper_rejected():
    pr = _proof(n0=64, final_size=8, q=3, fold=2)
    cert = rc.prove_inner(pr, pr.queries[0])
    cert.stmt.chain_roots[-1] = bytes(64)
    ok, why = rc.verify_inner(cert)
    assert not ok, why
