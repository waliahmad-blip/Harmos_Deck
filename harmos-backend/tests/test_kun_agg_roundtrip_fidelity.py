#!/usr/bin/env python3
"""Roundtrip fidelity tests for Link-9 aggregation (2026-12-09, rev 2).

Covers BOTH caller contracts:
- dict-list input (aggregate_proofs shape)
- AggregatedProof object input (historical serialize_proof contract,
  exercised by tests/test_kun_proof_aggregation.py)

Pre-fix code fabricated b"dummy" content; these tests enforce byte-exact
reconstruction and would fail against any regression to fabrication."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from harmos.lib.kun.proof_agg.aggregator import (
    create_proof_aggregator,
    AggregatedProof,
)


def _proof_dict(tag):
    return {
        "commitments": [b"commit-" + tag, b"commit2-" + tag],
        "merkle_roots": [b"root-" + tag],
        "folding_challenges": [b"chal-" + tag, b"chal2-" + tag],
        "final_poly": b"poly-" + tag,
        "query_indices": [1, 2, 3],
        "authentication_paths": [b"auth-" + tag],
    }


def test_roundtrip_preserves_content_dicts():
    agg = create_proof_aggregator("1.0.0-fidelity")
    d1 = _proof_dict(b"A")
    d2 = _proof_dict(b"B")
    proofs = [d1, d2]

    ser = agg.serialize_proof(proofs)
    assert isinstance(ser, (bytes, bytearray)), "serialize must return bytes"

    out = agg.deserialize_proof(bytes(ser))
    assert isinstance(out, AggregatedProof)

    assert out.commitments == d1["commitments"] + d2["commitments"], (
        "commitments lost: %r" % (out.commitments,))
    assert out.merkle_roots == d1["merkle_roots"] + d2["merkle_roots"], (
        "merkle_roots lost: %r" % (out.merkle_roots,))
    assert out.folding_challenges == (
        d1["folding_challenges"] + d2["folding_challenges"]), (
        "folding_challenges lost: %r" % (out.folding_challenges,))
    assert out.final_polynomials == [d1["final_poly"], d2["final_poly"]], (
        "final_polynomials lost: %r" % (out.final_polynomials,))

    assert b"dummy" not in bytes(ser), "serializer emitted literal dummy bytes"
    assert out.query_data != b"dummy", "query_data fabricated, not reconstructed"
    assert out.authentication_paths != b"dummy", "auth paths fabricated"
    assert out.query_data == agg._serialize_query_data(proofs), (
        "query_data does not match what serialize computed")
    assert out.metadata.proof_count == 2, "proof_count not preserved"


def test_roundtrip_aggregated_object_contract():
    """The historical contract: serialize an AggregatedProof OBJECT
    (as tests/test_kun_proof_aggregation.py does) and get it back intact."""
    agg = create_proof_aggregator("1.0.0-fidelity")
    obj = agg.aggregate_proofs([_proof_dict(b"X"), _proof_dict(b"Y")])
    assert isinstance(obj, AggregatedProof)

    ser = agg.serialize_proof(obj)
    assert isinstance(ser, (bytes, bytearray)), "serialize must return bytes"

    out = agg.deserialize_proof(bytes(ser))
    assert out.commitments == obj.commitments, "object commitments lost"
    assert out.merkle_roots == obj.merkle_roots, "object merkle_roots lost"
    assert out.query_data == obj.query_data, "object query_data lost"
    assert out.folding_challenges == obj.folding_challenges, "object challenges lost"
    assert out.final_polynomials == obj.final_polynomials, "object polynomials lost"
    assert out.batch_commitment == obj.batch_commitment, "batch commitment lost"
    assert out.metadata == obj.metadata, "metadata not roundtripped exactly"


def test_roundtrip_is_deterministic():
    agg = create_proof_aggregator("1.0.0-fidelity")
    proofs = [_proof_dict(b"X")]
    s1 = agg.serialize_proof(proofs)
    s2 = agg.serialize_proof(proofs)
    assert bytes(s1) == bytes(s2), "serialization must be deterministic"


def test_deserialize_rejects_legacy_payload():
    agg = create_proof_aggregator("1.0.0-fidelity")
    try:
        agg.deserialize_proof(b"NOTKAG1-junk")
    except ValueError as e:
        assert "KAG1" in str(e)
    else:
        raise AssertionError("legacy payload must be rejected, not dummy-padded")
