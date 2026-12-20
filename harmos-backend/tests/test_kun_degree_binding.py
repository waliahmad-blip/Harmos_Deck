"""Item-5 — degree/arity binding regression tests (turn 15).

Before verify_degree_binding, a Statement could assert arbitrary list
shapes (alphas/cb/outer_roots counts disconnected from T/f/r). These
tests freeze the binding: forged or malformed statements are rejected
with a reason, honest ones pass.
"""
from harmos.lib.kun.recursion import Certificate, Statement, verify_degree_binding


def _stmt(**over):
    base = dict(final_size=1, T=4, f=2, r=1, rho=1, alphas=[5, 105, 205, 305, 405, 505, 605, 705, 805, 905, 1005], cb=[6, 7], nv=[8],
                outer_roots=[b"\x01" * 64, b"\x02" * 64], final_values=[9])
    base.update(over)
    if "chain_roots" not in over:
        base["chain_roots"] = [bytes([3 + i]) * 64 for i in range(int(base["r"]))]
    return Statement(**base)


def test_honest_statement_binds():
    ok, why = verify_degree_binding(Certificate(stmt=_stmt(), witness=[]))
    assert ok, why


def test_alphas_count_must_equal_rounds():
    bad = _stmt(r=3, alphas=list(range(32)))  # 3 rounds need 33 coeffs (11*r)
    ok, why = verify_degree_binding(Certificate(stmt=bad, witness=[]))
    assert not ok and "alphas" in why


def test_cb_count_must_equal_arity():
    bad = _stmt(cb=[1, 2, 3])  # f=2 but 3 coefficients
    ok, why = verify_degree_binding(Certificate(stmt=bad, witness=[]))
    assert not ok and "cb" in why


def test_outer_roots_count_must_equal_rounds():
    bad = _stmt(r=2, alphas=list(range(22)), outer_roots=[b"\x01" * 128, b"\x02" * 128])  # 22 alphas pass, 2 outer_roots != r+1=3
    ok, why = verify_degree_binding(Certificate(stmt=bad, witness=[]))
    assert not ok and "outer_roots" in why


def test_nv_cannot_exceed_trace_width():
    bad = _stmt(nv=[1, 2, 3, 4, 5])  # T=4 but 5 new values
    ok, why = verify_degree_binding(Certificate(stmt=bad, witness=[]))
    assert not ok and "nv" in why


def test_nonpositive_parameters_rejected():
    bad = _stmt(T=0)
    ok, why = verify_degree_binding(Certificate(stmt=bad, witness=[]))
    assert not ok and "nonpositive" in why

def test_verify_inner_rejects_forged_statement_shape():
    # End-to-end: the wired check fires inside verify_inner itself.
    from harmos.lib.kun.recursion import Certificate, Statement, verify_inner
    bad = Statement(final_size=1, T=4, f=2, r=3, rho=1, alphas=[1, 2, 3], cb=[6, 7], nv=[8],
                    outer_roots=[b"\x01" * 64], final_values=[9], chain_roots=[bytes([3]) * 64] * (3))
    ok, why = verify_inner(Certificate(stmt=bad, witness=[]))
    assert not ok and "degree binding" in why


def test_verify_inner_still_accepts_honest_fixture_shape():
    # The integration-test fixture shape (T=4, f=2, r=1, 1 alpha, 2 cb,
    # 1 nv, 1 root, 1 final) must remain acceptable — wiring must not
    # break honest callers.
    from harmos.lib.kun.recursion import Certificate, Statement, verify_inner
    good = Statement(final_size=1, T=4, f=2, r=1, rho=1, alphas=[5, 105, 205, 305, 405, 505, 605, 705, 805, 905, 1005], cb=[6, 7], nv=[8],
                     outer_roots=[b"\x01" * 64, b"\x02" * 64], final_values=[9], chain_roots=[bytes([3]) * 64] * (1))
    ok, why = verify_inner(Certificate(stmt=good, witness=[]))
    # verify_inner may reject for OTHER reasons (empty witness etc.) but
    # never for degree binding:
    assert "degree binding" not in why or ok, why


def test_real_shaped_final_values_pass_degree_binding():
    """Regression pin (R3, 2026-12-09): final_values is the terminal
    folded domain level (final_size = n0/f^r entries) and routinely
    exceeds the trace count T. A real-shaped statement (T=4, f=4, r=2,
    16 final values) must pass degree binding — the former `> T` check
    rejected every such honest certificate."""
    big = _stmt(final_size=16, T=4, f=4, r=2,
                alphas=list(range(5, 5 + 22 * 100, 100)), cb=[6, 7, 8, 9], nv=[8, 9],
                outer_roots=[b"\x01" * 64] * 3,
                final_values=list(range(16)))
    ok, why = verify_degree_binding(Certificate(stmt=big, witness=[]))
    assert ok, why
