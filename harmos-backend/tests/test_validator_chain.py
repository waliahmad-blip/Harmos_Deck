"""Validator key chain: Genesis signs Synod, Synod quorum signs validators, Conduit loads.

Keys are generated per test from random seeds. No seed is stored.
"""

import secrets

import pytest

from harmos.lib.merkle import PQCSigner
from harmos.lib.validator_chain import (
    SYNOD_CONTEXT,
    VALIDATOR_CONTEXT,
    ChainError,
    SignedSet,
    build_synod_set,
    build_validator_set,
    load_into_engine,
    sign_set,
    verify_chain,
)
from harmos.services.conduit_service import MAX_EPOCH, PBFTFederationEngine, ValidatorKeyRecord


def _signer() -> PQCSigner:
    return PQCSigner(secrets.token_hex(32))


@pytest.fixture()
def world():
    genesis = _signer()
    synod = [_signer() for _ in range(5)]
    nodes = {node: _signer() for node in ("node_1", "node_2", "node_3", "node_4")}
    records = [
        ValidatorKeyRecord(
            voter_id=node,
            public_key_hex=signer.public_key_hex,
            valid_from_epoch=0,
            valid_until_epoch=MAX_EPOCH,
        )
        for node, signer in nodes.items()
    ]
    synod_body = build_synod_set(0, [s.public_key_hex for s in synod], threshold=3)
    synod_signed = sign_set(synod_body, [genesis], SYNOD_CONTEXT)
    validator_body = build_validator_set(1, records)
    validator_signed = sign_set(validator_body, synod[:3], VALIDATOR_CONTEXT)
    return {
        "genesis": genesis,
        "synod": synod,
        "nodes": nodes,
        "records": records,
        "synod_signed": synod_signed,
        "validator_signed": validator_signed,
    }


def test_full_chain_verifies_and_loads_into_conduit(world):
    loaded = verify_chain(world["synod_signed"], world["validator_signed"],
                          world["genesis"].public_key_hex)
    assert {r.voter_id for r in loaded} == {"node_1", "node_2", "node_3", "node_4"}

    engine = PBFTFederationEngine(
        local_node_id="node_1",
        local_jurisdiction="CH-ZURICH",
        validator_ids=sorted(world["nodes"]),
        min_jurisdictions=2,
        private_key_hex=secrets.token_hex(32),
    )
    assert load_into_engine(engine, loaded) == 4

    # Canonical registry: signature under HARMOS-SIG-V2:conduit:vote verifies.
    signature = world["nodes"]["node_2"].sign(
        b"PREPARE:msg", context=PBFTFederationEngine._CTX_VOTE
    )
    assert engine._verify_signature(
        "node_2", "PREPARE:msg", PBFTFederationEngine._CTX_VOTE, 0, signature
    ) is True

    # Retired legacy context must never verify — no fallback, fail closed.
    legacy_sig = world["nodes"]["node_2"].sign(
        b"PREPARE:msg", context=b"HARMOS-CONDUIT-V2:PREPARE"
    )
    assert engine._verify_signature(
        "node_2", "PREPARE:msg", PBFTFederationEngine._CTX_VOTE, 0, legacy_sig
    ) is False


def test_wrong_genesis_root_is_refused(world):
    other_root = _signer()
    with pytest.raises(ChainError, match="Genesis root"):
        verify_chain(world["synod_signed"], world["validator_signed"],
                     other_root.public_key_hex)


def test_validator_set_below_quorum_is_refused(world):
    short = sign_set(build_validator_set(1, world["records"]), world["synod"][:2],
                     VALIDATOR_CONTEXT)
    with pytest.raises(ChainError, match="required"):
        verify_chain(world["synod_signed"], short, world["genesis"].public_key_hex)


def test_validator_set_signed_by_non_member_counts_for_nothing(world):
    outsider = [_signer() for _ in range(3)]
    forged = sign_set(build_validator_set(1, world["records"]), outsider, VALIDATOR_CONTEXT)
    with pytest.raises(ChainError, match="required"):
        verify_chain(world["synod_signed"], forged, world["genesis"].public_key_hex)


def test_tampered_validator_key_breaks_the_quorum(world):
    body = world["validator_signed"].body
    tampered_body = {**body, "validators": [dict(v) for v in body["validators"]]}
    tampered_body["validators"][0]["public_key_hex"] = _signer().public_key_hex
    tampered = SignedSet(body=tampered_body, signatures=world["validator_signed"].signatures)
    with pytest.raises(ChainError, match="required"):
        verify_chain(world["synod_signed"], tampered, world["genesis"].public_key_hex)


def test_synod_signature_cannot_stand_in_for_validator_signature(world):
    # A Synod set signature is made under SYNOD_CONTEXT. It must not verify as a
    # validator-set signature, because the contexts differ.
    cross = sign_set(build_validator_set(1, world["records"]), world["synod"][:3],
                     SYNOD_CONTEXT)
    with pytest.raises(ChainError, match="required"):
        verify_chain(world["synod_signed"], cross, world["genesis"].public_key_hex)


def test_revoked_record_loads_as_revoked(world):
    revoked = [
        ValidatorKeyRecord(
            voter_id=r.voter_id,
            public_key_hex=r.public_key_hex,
            valid_from_epoch=r.valid_from_epoch,
            valid_until_epoch=r.valid_until_epoch,
            revoked=(r.voter_id == "node_3"),
        )
        for r in world["records"]
    ]
    signed = sign_set(build_validator_set(1, revoked), world["synod"][:3], VALIDATOR_CONTEXT)
    loaded = verify_chain(world["synod_signed"], signed, world["genesis"].public_key_hex)
    engine = PBFTFederationEngine(
        local_node_id="node_1",
        local_jurisdiction="CH-ZURICH",
        validator_ids=sorted(world["nodes"]),
        min_jurisdictions=2,
        private_key_hex=secrets.token_hex(32),
    )
    load_into_engine(engine, loaded)
    # Canonical context: the refusal must come from REVOCATION, not from a
    # retired context string. The old version of this test signed under the
    # legacy context, so it passed even if revocation enforcement died.
    signature = world["nodes"]["node_3"].sign(
        b"PREPARE:msg", context=PBFTFederationEngine._CTX_VOTE)
    assert engine._verify_signature(
        "node_3", "PREPARE:msg", PBFTFederationEngine._CTX_VOTE, 0, signature) is False
    # Control: the same key, same context, before revocation, verifies —
    # proving the refusal above is the revocation gate firing.
    live_engine = PBFTFederationEngine(
        local_node_id="node_1",
        local_jurisdiction="CH-ZURICH",
        validator_ids=sorted(world["nodes"]),
        min_jurisdictions=2,
        private_key_hex=secrets.token_hex(32),
    )
    load_into_engine(live_engine, world["records"])
    assert live_engine._verify_signature(
        "node_3", "PREPARE:msg", PBFTFederationEngine._CTX_VOTE, 0, signature) is True


def test_threshold_out_of_range_is_refused():
    with pytest.raises(ChainError):
        build_synod_set(0, [_signer().public_key_hex], threshold=2)


def test_dev_root_is_refused_in_production(world, monkeypatch):
    from harmos.config import settings
    monkeypatch.setattr(settings, "ENV", "production")
    with pytest.raises(ChainError, match="production"):
        verify_chain(world["synod_signed"], world["validator_signed"],
                     world["genesis"].public_key_hex)


def test_prod_root_is_accepted_in_production(world, monkeypatch):
    from harmos.config import settings
    monkeypatch.setattr(settings, "ENV", "production")
    loaded = verify_chain(world["synod_signed"], world["validator_signed"],
                          world["genesis"].public_key_hex, root_key_class="PROD")
    assert len(loaded) == 4
