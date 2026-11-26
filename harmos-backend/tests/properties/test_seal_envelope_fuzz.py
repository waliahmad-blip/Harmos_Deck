# -*- coding: utf-8 -*-
"""Fuzz build_envelope: valid inputs never produce invalid envelopes.

If build_envelope accepts an input, the resulting body must pass
seal_transcript_bytes (the signing path) without re-validation errors.
Catches an envelope builder that produces a body the transcript rejects —
a class of bug that only shows up under production-shaped input.
"""
from __future__ import annotations

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from harmos.lib.seal.envelope import (
    ACTOR_TYPES, GENESIS_PREV, PLANES,
    build_envelope, leaf_hash, seal_transcript_bytes,
)

_PLANE_STRATEGY = st.sampled_from(sorted(PLANES))
_ACTOR_TYPE_STRATEGY = st.sampled_from(sorted(ACTOR_TYPES))
_TEXT = st.text(min_size=1, max_size=100, alphabet=st.characters(
    whitelist_categories=("Lu", "Ll", "Nd", "Pc", "Pd")))


@given(
    plane=_PLANE_STRATEGY,
    object_type=_TEXT,
    object_id=_TEXT,
    event_type=_TEXT,
    actor_type=_ACTOR_TYPE_STRATEGY,
    actor_id=_TEXT,
    payload_key=_TEXT,
    payload_val=st.integers(min_value=-(2**31), max_value=2**31),
)
@settings(max_examples=30, deadline=None)
def test_build_envelope_produces_transcriptable_body(
    plane, object_type, object_id, event_type, actor_type, actor_id,
    payload_key, payload_val,
):
    """Any valid input -> a body that the signing path accepts."""
    body = build_envelope(
        plane=plane, object_type=object_type, object_id=object_id,
        realm_id="rlm_test", event_sequence=0, chain_length=1,
        event_type=event_type, actor_type=actor_type, actor_id=actor_id,
        actor_assertion_digest="0" * 128,
        occurred_at=1700000000.0,
        payload={payload_key: payload_val},
        prev_leaf_hash=GENESIS_PREV,
        old_state=None, new_state={"k": "v"},
        key_id="k" * 64, key_class="DEV",
    )
    # The signing path must accept it
    transcript = seal_transcript_bytes(body)
    assert isinstance(transcript, bytes)
    assert len(transcript) > 0
    # leaf_hash must be deterministic
    h1 = leaf_hash(body, body["occurred_at"])
    h2 = leaf_hash(body, body["occurred_at"])
    assert h1 == h2
    assert len(h1) == 128
    int(h1, 16)


@given(seq=st.integers(min_value=1, max_value=1000))
@settings(max_examples=20, deadline=None)
def test_build_envelope_rejects_non_genesis_at_seq_0(seq):
    """At event_sequence 0, a non-genesis prev must be rejected."""
    from harmos.lib.seal.exceptions import SealPayloadError
    bad_prev = "a" * 128  # not GENESIS_PREV
    with pytest.raises(SealPayloadError, match="sequence 0 must carry the genesis"):
        build_envelope(
            plane="custody", object_type="X", object_id="Y",
            realm_id="rlm_test", event_sequence=0, chain_length=1,
            event_type="E", actor_type="system", actor_id="a",
            actor_assertion_digest="0" * 128,
            occurred_at=1700000000.0, payload={},
            prev_leaf_hash=bad_prev, old_state=None, new_state=None,
            key_id="k" * 64, key_class="DEV",
        )
