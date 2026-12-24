"""HARMOS A1: the verifier-enforced query ceiling (QUERY_CAP).

Before this, every FRI/DEEP entry point enforced only a FLOOR
(min_queries) and took q from the proof itself (len(proof.queries)), so
the commit term could not be derived from any enforced bound. The term is
now hash_bits - 2*log2(QUERY_CAP), with QUERY_CAP enforced by every
shipped verifier in both languages.
"""
import pytest

from harmos.lib.kun import fri_config
from harmos.lib.kun import kun_fl_install as K


def test_commit_term_uses_the_enforced_cap():
    c = fri_config.CURRENT
    assert fri_config.QUERY_CAP == 4096
    assert c.commit_bits() == pytest.approx(c.hash_bits - 24.0)


def test_verifier_rejects_a_proof_above_the_cap(monkeypatch):
    proof = K.prove_lifted([i * i for i in range(16)], 16)
    assert K.verify_lifted(proof) is True
    monkeypatch.setattr(fri_config, "QUERY_CAP", 8, raising=False)
    assert K.verify_lifted(proof) is False
