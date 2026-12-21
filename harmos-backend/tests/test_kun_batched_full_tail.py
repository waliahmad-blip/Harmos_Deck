"""Phase 1 full-opening batched profile: last two levels opened in full.

Replaces the single sampled qfinal with last_level (full level r-1,
root-checked) + terminal_values (full terminal, fold-checked). A
forger can no longer match one terminal position while the rest of
the level is garbage.
"""
from dataclasses import replace

from harmos.lib.kun import batched as kb


def _honest(fold_factor=2):
    traces = [
        [i % kb.P for i in range(256)],
        [(i * 7) % kb.P for i in range(256)],
        [(i * 13 + 5) % kb.P for i in range(256)],
    ]
    return kb.batched_prove(traces, n0=256, final_size=16, q=4, fold_factor=fold_factor)


def test_full_tail_carried_and_verifies():
    for f in (2, 4):
        pr = _honest(f)
        ok, reason = kb.batched_verify(pr)
        assert ok, reason
        for qp in pr.queries:
            assert len(qp.last_level) == 16 * f
            assert len(qp.terminal_values) == 16
            assert not hasattr(qp, "qfinal")


def test_terminal_forgery_rejected():
    pr = _honest()
    qp = pr.queries[0]
    bad = replace(qp, terminal_values=[(v + 1) % kb.P if j == 3 else v
                                       for j, v in enumerate(qp.terminal_values)])
    ok, _ = kb.batched_verify(replace(pr, queries=[bad, *pr.queries[1:]]))
    assert not ok


def test_last_level_forgery_rejected():
    pr = _honest()
    qp = pr.queries[0]
    bad = replace(qp, last_level=[(v + 1) % kb.P if j == 0 else v
                                  for j, v in enumerate(qp.last_level)])
    ok, _ = kb.batched_verify(replace(pr, queries=[bad, *pr.queries[1:]]))
    assert not ok


def test_truncated_tail_rejected():
    pr = _honest()
    qp = pr.queries[0]
    ok, _ = kb.batched_verify(replace(pr, queries=[replace(qp, last_level=qp.last_level[:-1]), *pr.queries[1:]]))
    assert not ok
    ok, _ = kb.batched_verify(replace(pr, queries=[replace(qp, terminal_values=qp.terminal_values[:-1]), *pr.queries[1:]]))
    assert not ok


def test_wire_deterministic_with_full_tail():
    assert kb.serialize(_honest(2)) == kb.serialize(_honest(2))
    assert kb.serialize(_honest(4)) == kb.serialize(_honest(4))
