# -*- coding: utf-8 -*-
"""Seal canonicalization and envelope construction.

The signed bytes are the whole guarantee: if two encoders exist, two
verifiers disagree, and the seal means nothing. These tests pin the one
encoding — and pin the refusals harder than the acceptances.
"""
from __future__ import annotations

import pytest

from harmos.lib.seal import (
    ACTOR_TYPES,
    GENESIS_PREV,
    PLANES,
    CanonicalizationError,
    SealPayloadError,
    build_envelope,
    canonical_bytes,
    leaf_hash,
    normalize_money,
    normalize_snapshot,
    normalize_timestamp,
    normalize_value,
    payload_digest,
    state_digest,
)
from harmos.models.bazar import merkle_leaf

DIGEST = "a" * 128


# ══════════════════════════════════════════════════════════════════════════
class TestNormalizeValue:
    def test_int_passes(self):
        assert normalize_value(7) == 7

    def test_string_passes(self):
        assert normalize_value("x") == "x"

    def test_none_becomes_marker(self):
        assert normalize_value(None) == "null"

    def test_float_becomes_six_decimals(self):
        assert normalize_value(1.5) == "1.500000"

    def test_float_repr_is_decimal_not_binary(self):
        # 0.1 must not expand to 0.1000000000000000055511151231257827
        assert normalize_value(0.1) == "0.100000"

    def test_nested_mapping_recurses(self):
        assert normalize_value({"a": {"b": 2.5}}) == {"a": {"b": "2.500000"}}

    def test_list_recurses(self):
        assert normalize_value([1, None]) == [1, "null"]

    @pytest.mark.parametrize("value", [True, False])
    def test_boolean_refused(self, value):
        with pytest.raises(CanonicalizationError, match="bool"):
            normalize_value(value)

    def test_boolean_refused_when_nested(self):
        with pytest.raises(CanonicalizationError):
            normalize_value({"ok": True})

    def test_unknown_type_refused(self):
        with pytest.raises(CanonicalizationError):
            normalize_value(object())


# ══════════════════════════════════════════════════════════════════════════
class TestMoneyAndTime:
    def test_money_scales_to_minor_units(self):
        assert normalize_money(1.2) == 1_200_000

    def test_money_accepts_int(self):
        assert normalize_money(3) == 3_000_000

    def test_money_six_decimals_ok(self):
        assert normalize_money("0.000001") == 1

    def test_money_beyond_precision_refused(self):
        with pytest.raises(ValueError, match="precision"):
            normalize_money("0.0000001")

    def test_money_refuses_bool(self):
        with pytest.raises(ValueError, match="boolean"):
            normalize_money(True)

    def test_timestamp_fixed_scale(self):
        assert normalize_timestamp(1.5) == "1.500000"

    def test_timestamp_int(self):
        assert normalize_timestamp(4) == "4.000000"

    def test_timestamp_refuses_bool(self):
        with pytest.raises(ValueError):
            normalize_timestamp(False)


# ══════════════════════════════════════════════════════════════════════════
class TestDigests:
    def test_payload_digest_is_128_hex(self):
        d = payload_digest({"a": 1})
        assert len(d) == 128 and int(d, 16) >= 0

    def test_payload_digest_key_order_irrelevant(self):
        assert payload_digest({"a": 1, "b": 2}) == payload_digest(
            {"b": 2, "a": 1})

    def test_payload_digest_value_sensitive(self):
        assert payload_digest({"a": 1}) != payload_digest({"a": 2})

    def test_payload_digest_float_and_string_agree(self):
        assert payload_digest({"a": 1.5}) == payload_digest({"a": "1.500000"})

    def test_payload_digest_empty(self):
        assert len(payload_digest({})) == 128

    def test_state_digest_stable(self):
        assert state_digest({"s": "x"}) == state_digest({"s": "x"})

    def test_state_digest_differs(self):
        assert state_digest({"s": "x"}) != state_digest({"s": "y"})

    def test_snapshot_requires_string_keys(self):
        with pytest.raises(CanonicalizationError):
            normalize_snapshot({1: "x"})

    def test_snapshot_requires_mapping(self):
        with pytest.raises(CanonicalizationError):
            normalize_snapshot([("a", 1)])

    def test_canonical_bytes_sorted(self):
        assert canonical_bytes({"b": 1, "a": 2}) == b'{"a":2,"b":1}'


# ══════════════════════════════════════════════════════════════════════════
def _body(**kw):
    base = dict(
        plane="custody", object_type="escrow_hold", object_id="HLD-1",
        realm_id="rlm_x", event_sequence=0, chain_length=1,
        event_type="HOLD_SETTLED", actor_type="system",
        actor_id="svc_custodian", actor_assertion_digest=DIGEST,
        occurred_at=10.5, payload={"amount_minor": 5},
        prev_leaf_hash=GENESIS_PREV, old_state={"s": "held"},
        new_state={"s": "settled"}, key_id="key-1", key_class="custody_hot",
    )
    base.update(kw)
    return base


class TestEnvelope:
    def test_complete_envelope(self):
        body = build_envelope(**_body())
        assert body["envelope_version"] == "HARMOS-SEAL-EVENT-V1"
        assert body["algorithm_id"] == "MLDSA87"
        assert body["digest_algorithm"] == "SHA-512"
        assert body["occurred_at"] == "10.500000"

    def test_envelope_carries_no_raw_float(self):
        body = build_envelope(**_body())
        assert all(not isinstance(v, float) for v in body.values())

    def test_old_and_new_state_hashed(self):
        body = build_envelope(**_body())
        assert body["old_state_hash"] == state_digest({"s": "held"})
        assert body["new_state_hash"] == state_digest({"s": "settled"})

    def test_causal_refs_are_signed(self):
        with_refs = build_envelope(**_body(causal_refs=[
            {"stream_id": "s1", "event_sequence": 2, "leaf_hash": DIGEST}]))
        without = build_envelope(**_body())
        assert with_refs["payload_digest"] != without["payload_digest"]

    def test_deal_id_carries_the_object_id(self):
        assert build_envelope(**_body())["deal_id"] == "HLD-1"

    def test_field_set_matches_the_transcript_schema(self):
        from harmos.lib.seal.envelope import REQUIRED_EVENT_FIELDS
        assert set(build_envelope(**_body())) == REQUIRED_EVENT_FIELDS

    def test_unknown_plane_refused(self):
        with pytest.raises(SealPayloadError, match="plane"):
            build_envelope(**_body(plane="nope"))

    def test_every_declared_plane_accepted(self):
        for plane in PLANES:
            build_envelope(**_body(plane=plane))

    def test_unknown_actor_type_refused(self):
        with pytest.raises(SealPayloadError, match="actor_type"):
            build_envelope(**_body(actor_type="robot"))

    def test_every_declared_actor_type_accepted(self):
        for actor in ACTOR_TYPES:
            build_envelope(**_body(actor_type=actor))

    def test_sequence_zero_needs_genesis_prev(self):
        with pytest.raises(SealPayloadError, match="genesis"):
            build_envelope(**_body(prev_leaf_hash="b" * 128))

    def test_sequence_above_zero_needs_hex_prev(self):
        with pytest.raises(SealPayloadError):
            build_envelope(**_body(event_sequence=1, chain_length=2,
                                   prev_leaf_hash="short"))

    def test_bad_assertion_digest_refused(self):
        with pytest.raises(SealPayloadError, match="assertion"):
            build_envelope(**_body(actor_assertion_digest="xyz"))

    def test_negative_sequence_refused(self):
        with pytest.raises(SealPayloadError):
            build_envelope(**_body(event_sequence=-1))

    def test_zero_chain_length_refused(self):
        with pytest.raises(SealPayloadError):
            build_envelope(**_body(chain_length=0))

    def test_boolean_in_payload_refused(self):
        with pytest.raises(CanonicalizationError):
            build_envelope(**_body(payload={"paid": True}))


class TestLeaf:
    def test_leaf_matches_deal_formula(self):
        body = build_envelope(**_body())
        expected = merkle_leaf(GENESIS_PREV, "HOLD_SETTLED",
                              canonical_bytes(body).decode(), 10.5)
        assert leaf_hash(body, 10.5) == expected

    def test_leaf_is_128_hex(self):
        body = build_envelope(**_body())
        assert len(leaf_hash(body, 10.5)) == 128

    def test_leaf_changes_with_body(self):
        one = build_envelope(**_body())
        two = build_envelope(**_body(payload={"amount_minor": 6}))
        assert leaf_hash(one, 10.5) != leaf_hash(two, 10.5)
