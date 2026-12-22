# v3 regression: pinned to the legacy batched API on purpose (the public API is v4).
"""K6-B1 per-query rho_q battery.

The expected-data artifact is generated from the real production prover,
serializer, challenge derivation, folding machinery, Merkle machinery,
and Link-4 binder by the landing block. Tests assert live recomputation
against that generated artifact and against real verification outcomes.
"""
from __future__ import annotations

import copy
import hashlib
import json
import struct
from pathlib import Path

import pytest

from harmos.lib.kun import batched as kb

BACKEND = Path(__file__).resolve().parents[1]
ARTIFACT = BACKEND / "dev" / "kun" / "k6b1_expected.json"


def _load_expected():
    return json.loads(ARTIFACT.read_text())


def _traces(t=4, n0=64, salt=0):
    return [
        [(i * 37 + tr * 11 + salt * 101) % kb.P for i in range(n0)]
        for tr in range(t)
    ]


def _params(case):
    p = case["params"]
    return int(p["n0"]), int(p["final_size"]), int(p["q"]), int(p["fold_factor"]), int(p["salt"])


def _proof_for_case(case):
    n0, final_size, q, fold, salt = _params(case)
    return kb.batched_prove_v3(
        traces=_traces(n0=n0, salt=salt),
        n0=n0,
        final_size=final_size,
        q=q,
        fold_factor=fold,
    )


def _hexlify_obj(value):
    if isinstance(value, bytes):
        return "0x" + value.hex()
    if isinstance(value, bytearray):
        return "0x" + bytes(value).hex()
    if isinstance(value, dict):
        return {str(k): _hexlify_obj(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_hexlify_obj(v) for v in value]
    return value


def _u32(buf, off):
    return int.from_bytes(buf[off:off + 4], "big"), off + 4


def _wire_prefix(wire):
    off = 0
    trace_count, off = _u32(wire, off)
    n0, off = _u32(wire, off)
    final_size, off = _u32(wire, off)
    q, off = _u32(wire, off)
    fold_factor, off = _u32(wire, off)
    root0 = wire[off:off + 128]
    off += 128
    rho = int.from_bytes(wire[off:off + 16], "big")
    off += 16
    query_count, off = _u32(wire, off)
    chain_records = []
    for _ in range(query_count):
        roots_count, off = _u32(wire, off)
        roots = []
        for _ in range(roots_count):
            roots.append(wire[off:off + 128])
            off += 128
        nll, off = _u32(wire, off)
        last_level = []
        for _ in range(nll):
            last_level.append(int.from_bytes(wire[off:off + 4], "little"))
            off += 4
        ntv, off = _u32(wire, off)
        terminal_values = []
        for _ in range(ntv):
            terminal_values.append(int.from_bytes(wire[off:off + 4], "little"))
            off += 4
        chain_records.append({"roots": roots, "last_level": last_level,
                              "terminal_values": terminal_values})
    return {
        "trace_count": trace_count,
        "n0": n0,
        "final_size": final_size,
        "q": q,
        "fold_factor": fold_factor,
        "root0": root0,
        "rho": rho,
        "query_count": query_count,
        "chain_records": chain_records,
        "chain_section_end_offset": off,
    }


def _recompute_query_chain(case, pr, qp):
    n0, final_size, q, fold, salt = _params(case)
    traces = _traces(n0=n0, salt=salt)
    rho_q = kb._challenge(
        b"kun/batch/rho",
        pr.root0,
        qp.idx0.to_bytes(4, "big"),
    )
    combined_q = [
        kb._combine_ext(rho_q, [traces[t][i] for t in range(len(traces))])
        for i in range(n0)
    ]
    leaves0 = [
        kb._leaf0([traces[t][i] for t in range(len(traces))])
        for i in range(n0)
    ]
    stack0 = kb.merkle_levels(leaves0)
    assert stack0[-1][0] == pr.root0

    chain_levels = [combined_q]
    chain_roots = [pr.root0]
    chain_stacks = [stack0]

    while len(chain_levels[-1]) > final_size:
        ck = len(chain_roots) - 1
        alpha = kb._challenge(
            b"kun/batch/alpha",
            chain_roots[-1],
            ck.to_bytes(4, "big"),
        )
        nxt = kb._fold(chain_levels[-1], alpha, fold)
        stk = kb.merkle_levels([kb._leafk(v) for v in nxt])
        chain_roots.append(stk[-1][0])
        chain_levels.append(nxt)
        chain_stacks.append(stk)

    i = qp.idx0
    levels = []
    for k in range(1, len(chain_levels) - 2):
        i //= fold
        base_k = (i // fold) * fold
        levels.append({
            "values": list(chain_levels[k][base_k:base_k + fold]),
            "path": kb._range_path(chain_stacks[k], base_k, fold),
        })

    return {
        "rho_q": rho_q,
        "chain_roots": chain_roots[:len(chain_levels) - 1],
        "levels": levels,
        "last_level": list(chain_levels[-2]),
        "terminal_values": list(chain_levels[-1]),
    }


def _assert_honest(pr):
    ok, reason = kb.batched_verify_v3(pr)
    assert ok, reason


def test_artifact_exists_and_has_schema():
    assert ARTIFACT.exists()
    data = _load_expected()
    assert data["schema"] == "kun/k6b1-expected/v1"
    assert int(data["field_modulus"]) == kb.P
    assert set(data["cases"]) == {"f2", "f4"}


def test_artifact_matches_live_proof_shape():
    data = _load_expected()
    for name, case in data["cases"].items():
        pr = _proof_for_case(case)
        _assert_honest(pr)
        assert pr.root0.hex() == case["root0"]
        assert pr.rho == case["rho"]
        assert [x.hex() for x in pr.round_roots] == case["round_roots"]
        assert pr.final_values == case["final_values"]
        assert len(kb.serialize_v3(pr)) == case["serialize_len"]
        assert hashlib.sha512(kb.serialize_v3(pr)).hexdigest() == case["serialize_sha512"]
        assert len(pr.queries) == len(case["queries"])


def test_honest_verifies_all_recorded_cases():
    data = _load_expected()
    for case in data["cases"].values():
        _assert_honest(_proof_for_case(case))


@pytest.mark.parametrize("case_name", ["f2", "f4"])
def test_levels_count_is_r_minus_two(case_name):
    case = _load_expected()["cases"][case_name]
    pr = _proof_for_case(case)
    r = len(pr.queries[0].chain_roots)
    for qp in pr.queries:
        assert len(qp.levels) == r - 2
        assert len(qp.chain_roots) == r
        assert qp.chain_roots[0] == pr.root0


@pytest.mark.parametrize("case_name", ["f2", "f4"])
def test_global_rho_is_recomputed_from_root0(case_name):
    case = _load_expected()["cases"][case_name]
    pr = _proof_for_case(case)
    rho_ext = kb._challenge(b"kun/batch/rho", pr.root0)
    assert pr.rho == rho_ext[0]
    assert pr.rho == case["rho"]


@pytest.mark.parametrize("case_name", ["f2", "f4"])
def test_rho_q_matches_recorded_data(case_name):
    case = _load_expected()["cases"][case_name]
    pr = _proof_for_case(case)
    for qp, rec in zip(pr.queries, case["queries"]):
        rho_q = kb._challenge(
            b"kun/batch/rho",
            pr.root0,
            qp.idx0.to_bytes(4, "big"),
        )
        assert qp.idx0 == rec["idx0"]
        assert rho_q[0] == rec["rho_q"]
        assert rho_q[0] != pr.rho


@pytest.mark.parametrize("case_name", ["f2", "f4"])
def test_rho_q_values_are_distinct(case_name):
    case = _load_expected()["cases"][case_name]
    values = [int(rec["rho_q"]) for rec in case["queries"]]
    assert len(values) == len(set(values))


@pytest.mark.parametrize("case_name", ["f2", "f4"])
def test_chain_roots_match_recorded_data(case_name):
    case = _load_expected()["cases"][case_name]
    pr = _proof_for_case(case)
    for qp, rec in zip(pr.queries, case["queries"]):
        assert [x.hex() for x in qp.chain_roots] == rec["chain_roots"]


@pytest.mark.parametrize("case_name", ["f2", "f4"])
def test_tail_matches_recorded_data(case_name):
    case = _load_expected()["cases"][case_name]
    pr = _proof_for_case(case)
    for qp, rec in zip(pr.queries, case["queries"]):
        assert qp.last_level == rec["last_level"]
        assert qp.terminal_values == rec["terminal_values"]


@pytest.mark.parametrize("case_name", ["f2", "f4"])
def test_recomputed_chain_matches_proof(case_name):
    case = _load_expected()["cases"][case_name]
    pr = _proof_for_case(case)
    for qp in pr.queries:
        chain = _recompute_query_chain(case, pr, qp)
        assert chain["rho_q"][0] == kb._challenge(
            b"kun/batch/rho",
            pr.root0,
            qp.idx0.to_bytes(4, "big"),
        )[0]
        assert [x.hex() for x in chain["chain_roots"]] == [x.hex() for x in qp.chain_roots]
        assert chain["last_level"] == qp.last_level
        assert chain["terminal_values"] == qp.terminal_values
        assert len(chain["levels"]) == len(qp.levels)
        for live, recomputed in zip(qp.levels, chain["levels"]):
            assert live.values == recomputed["values"]
            assert _hexlify_obj(live.path) == _hexlify_obj(recomputed["path"])


@pytest.mark.parametrize("case_name", ["f2", "f4"])
def test_path0_verifies_against_root0(case_name):
    case = _load_expected()["cases"][case_name]
    pr = _proof_for_case(case)
    for qp in pr.queries:
        leaves0 = [kb._leaf0(g) for g in qp.group0]
        assert kb._verify_range(leaves0, qp.path0, pr.root0)


@pytest.mark.parametrize("case_name", ["f2", "f4"])
def test_level_paths_verify_against_per_query_roots(case_name):
    case = _load_expected()["cases"][case_name]
    pr = _proof_for_case(case)
    for qp in pr.queries:
        for j, lq in enumerate(qp.levels):
            k = j + 1
            leaves = [kb._leafk(v) for v in lq.values]
            assert kb._verify_range(leaves, lq.path, qp.chain_roots[k])


@pytest.mark.parametrize("case_name", ["f2", "f4"])
def test_wire_chain_section_matches_recorded_layout(case_name):
    case = _load_expected()["cases"][case_name]
    pr = _proof_for_case(case)
    wire = kb.serialize_v3(pr)
    parsed = _wire_prefix(wire)
    assert parsed["trace_count"] == pr.trace_count
    assert parsed["n0"] == pr.n0
    assert parsed["final_size"] == pr.final_size
    assert parsed["q"] == pr.q
    assert parsed["fold_factor"] == pr.fold_factor
    assert parsed["root0"] == pr.root0
    assert parsed["rho"] == pr.rho
    assert parsed["query_count"] == len(pr.queries)
    assert parsed["chain_section_end_offset"] == case["chain_section_end_offset"]
    for rec, qp in zip(parsed["chain_records"], pr.queries):
        assert [x.hex() for x in rec["roots"]] == [x.hex() for x in qp.chain_roots]
        assert rec["last_level"] == qp.last_level
        assert rec["terminal_values"] == qp.terminal_values


@pytest.mark.parametrize("case_name", ["f2", "f4"])
def test_wire_determinism_matches_artifact(case_name):
    case = _load_expected()["cases"][case_name]
    a = kb.serialize_v3(_proof_for_case(case))
    b = kb.serialize_v3(_proof_for_case(case))
    assert a == b
    assert len(a) == case["serialize_len"]
    assert hashlib.sha512(a).hexdigest() == case["serialize_sha512"]


@pytest.mark.parametrize("salt", list(range(12)))
def test_many_deterministic_inputs_verify(salt):
    traces = _traces(n0=64, salt=salt)
    pr = kb.batched_prove_v3(traces=traces, n0=64, final_size=8, q=4, fold_factor=2)
    _assert_honest(pr)
    for qp in pr.queries:
        chain = _recompute_query_chain(
            {"params": {"n0": 64, "final_size": 8, "q": 4, "fold_factor": 2, "salt": salt}},
            pr,
            qp,
        )
        assert chain["last_level"] == qp.last_level
        assert chain["terminal_values"] == qp.terminal_values


@pytest.mark.parametrize("tamper", [
    "final_values",
    "rho",
    "last_level",
    "group0",
    "level_values",
    "chain_roots_pop",
    "chain_roots_base",
    "chain_roots_nonbase",
    "idx0",
])
def test_tamper_matrix_is_rejected(tamper):
    case = _load_expected()["cases"]["f2"]
    pr = _proof_for_case(case)
    _assert_honest(pr)
    bad = copy.deepcopy(pr)
    if tamper == "final_values":
        bad.final_values[0] ^= 1
    elif tamper == "rho":
        bad.rho ^= 1
    elif tamper == "last_level":
        bad.queries[0].last_level[0] ^= 1
    elif tamper == "group0":
        bad.queries[0].group0[0][0] ^= 1
    elif tamper == "level_values":
        assert bad.queries[0].levels
        bad.queries[0].levels[0].values[0] ^= 1
    elif tamper == "chain_roots_pop":
        bad.queries[0].chain_roots.pop()
    elif tamper == "chain_roots_base":
        bad.queries[0].chain_roots[0] = bytes(64)
    elif tamper == "chain_roots_nonbase":
        bad.queries[0].chain_roots[1] = bytes(64)
    elif tamper == "idx0":
        bad.queries[0].idx0 = (bad.queries[0].idx0 + 1) % bad.n0
    else:
        raise AssertionError(tamper)
    ok, reason = kb.batched_verify_v3(bad)
    assert not ok
    assert reason


@pytest.mark.parametrize("field", ["last_level", "chain_roots", "group0", "levels"])
def test_cross_query_partial_injection_is_rejected(field):
    case = _load_expected()["cases"]["f2"]
    pr = _proof_for_case(case)
    _assert_honest(pr)
    bad = copy.deepcopy(pr)
    if field == "last_level":
        bad.queries[0].last_level = list(pr.queries[1].last_level)
    elif field == "chain_roots":
        bad.queries[0].chain_roots = list(pr.queries[1].chain_roots)
    elif field == "group0":
        bad.queries[0].group0 = copy.deepcopy(pr.queries[1].group0)
    elif field == "levels":
        bad.queries[0].levels = copy.deepcopy(pr.queries[1].levels)
    ok, reason = kb.batched_verify_v3(bad)
    assert not ok
    assert reason


def test_negative_controls_do_not_mutate_recorded_artifact():
    before = _load_expected()
    case = before["cases"]["f2"]
    pr = _proof_for_case(case)
    _assert_honest(pr)
    after = _load_expected()
    assert before == after


def test_struct_prefix_matches_serializer_header():
    case = _load_expected()["cases"]["f2"]
    pr = _proof_for_case(case)
    wire = kb.serialize_v3(pr)
    fields = struct.unpack(">5I", wire[:20])
    assert fields == (pr.trace_count, pr.n0, pr.final_size, pr.q, pr.fold_factor)


def test_round_roots_binding_profile_is_pinned():
    """D3: round_roots carries exactly the final root and it is bound.
    A second root trips round_roots_len. This pins the profile so a future
    change cannot silently alter it."""
    import copy as _c
    case = _load_expected()["cases"]["f2"]
    pr = _proof_for_case(case)
    _assert_honest(pr)
    assert len(pr.round_roots) == 1
    last = _c.deepcopy(pr)
    last.round_roots[0] = bytes(64)
    ok, why = kb.batched_verify_v3(last)
    assert not ok and why == "final_root", (ok, why)
    two = _c.deepcopy(pr)
    two.round_roots = [pr.round_roots[0], pr.round_roots[0]]
    ok, why = kb.batched_verify_v3(two)
    assert not ok and why == "round_roots_len", (ok, why)
