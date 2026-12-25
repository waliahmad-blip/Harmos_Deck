"""The shipped statement commitment must match the shipped prover (fence item #2)."""
from harmos.lib.kun import fri, fri_lifted_deep as D, kun_fl_install as K, fri_config as FC


def test_commitment_is_the_lifted_one_when_installed():
    ev = [3, 5, 9, 17]
    c = fri.deep_statement_commitment(ev)
    assert len(c) == 256
    assert c == D.deep_statement_commitment_ext(ev)


def test_the_documented_call_pattern_works():
    ev = [3, 5, 9, 17]
    root = fri.deep_statement_commitment(ev)
    p = fri.prove_deep(ev, 2, s=2, statement_root=root)
    assert fri.verify_deep(p, 2, statement_root=root) is True


def test_a_wrong_root_is_still_refused():
    ev = [3, 5, 9, 17]
    root = bytearray(fri.deep_statement_commitment(ev))
    root[0] ^= 0xFF
    try:
        fri.prove_deep(ev, 2, s=2, statement_root=bytes(root))
    except ValueError:
        return
    raise AssertionError("a wrong statement_root was accepted")
