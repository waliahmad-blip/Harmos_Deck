"""Receipt v2 Merkle inclusion.

Covers the one gap test_receipt_v2_dynamic.py leaves open. Odd-leaf
promotion is asserted three ways: the pinned root, the step count of the
promoted leaf, and a duplication counter tree. Promotion means the odd
leaf carries no self-sibling step, so duplication both changes the root
and adds a step. Also asserts tampered leaf and tampered step rejection,
wire round-trip, empty and single-leaf boundaries, and merkle_root inside
the signed bytes. No facade imports, no database, no network.
"""

import secrets

import pytest

from harmos.lib.merkle import EMPTY_ROOT, MerkleProof, MerkleTree, PQCSigner, leaf_hash
from harmos.lib.receipt_v2 import (
    AssuranceProfile,
    AttestationBacking,
    SignatureScheme,
    sign_receipt_v2,
    verify_receipt_v2,
)

LEAVES = [b"alpha", b"beta", b"gamma"]

# Root observed during Merkle discovery: promotion, not duplication.
PROMOTED_ROOT_HEX = (
    "dacb779c3152c73493295970d80dc6a818f9b2c956040fece8b6830af06b90ec"
    "8d429fbeefc239b9856f25ed816035062e0db5649ec79f90c6daeb3c34d55ccb"
)

PROFILE = AssuranceProfile(SignatureScheme.MLDSA87, AttestationBacking.SOFTWARE_MODELLED)


def _b(value):
    return bytes.fromhex(value) if isinstance(value, str) else value


def _root_from(proof):
    """Root computed from the proof alone, independent of tree.root naming."""
    return _b(proof.root_from())


@pytest.fixture()
def signer() -> PQCSigner:
    return PQCSigner(secrets.token_hex(32))


@pytest.fixture()
def tree() -> MerkleTree:
    t = MerkleTree(LEAVES)
    assert len(LEAVES) == 3
    return t


@pytest.fixture()
def duplicated() -> MerkleTree:
    return MerkleTree([b"alpha", b"beta", b"gamma", b"gamma"])


def test_promoted_root_is_pinned(tree):
    proof = tree.prove(0)
    assert proof.steps, "proof has no steps: vacuous"
    assert tree.root.hex() == PROMOTED_ROOT_HEX
    assert tree.root_hex == PROMOTED_ROOT_HEX
    assert _root_from(proof).hex() == PROMOTED_ROOT_HEX


def test_promotion_not_duplication(tree, duplicated):
    # Promotion: the odd leaf has no sibling at its level, so no step.
    # Duplication would pair it with a copy and add one.
    assert len(tree.prove(2).steps) == 1
    assert len(duplicated.prove(2).steps) == 2
    assert _root_from(tree.prove(0)) == _b(PROMOTED_ROOT_HEX)
    assert _root_from(duplicated.prove(0)) != _b(PROMOTED_ROOT_HEX)


def test_inclusion_proof_for_every_leaf(tree):
    for index in range(len(LEAVES)):
        proof = tree.prove(index)
        assert proof.steps, f"empty proof for leaf {index}"
        assert proof.verify(tree.root_hex) is True, f"leaf {index} failed hex root"
        assert proof.verify(tree.root) is True, f"leaf {index} failed bytes root"
        assert _root_from(proof) == tree.root


def test_promoted_leaf_rejects_duplicated_root(tree, duplicated):
    assert tree.prove(2).verify(duplicated.root_hex) is False
    assert tree.prove(2).verify(duplicated.root) is False


def test_proof_wire_round_trip(tree):
    wire = tree.prove(1).to_wire()
    assert isinstance(wire, dict)
    assert wire["index"] == 1
    assert wire["steps"], "wire proof has no steps"
    rebuilt = MerkleProof.from_wire(wire)
    assert rebuilt.verify(tree.root_hex) is True
    assert rebuilt.verify(tree.root) is True


def test_tampered_leaf_fails(tree):
    other = MerkleTree([b"alpha", b"beta", b"delta"])
    assert other.prove(2).verify(tree.root_hex) is False
    assert tree.prove(2).verify(other.root_hex) is False
    assert _root_from(other.prove(0)) != tree.root


def test_tampered_step_fails(tree):
    wire = tree.prove(0).to_wire()
    side, digest = wire["steps"][0]
    flipped = digest[:-1] + ("0" if digest[-1] != "0" else "1")
    assert flipped != digest
    wire["steps"][0] = [side, flipped]
    assert MerkleProof.from_wire(wire).verify(tree.root_hex) is False


def test_empty_and_single_leaf_roots():
    assert MerkleTree().root == EMPTY_ROOT
    one = MerkleTree([b"alpha"])
    proof = one.prove(0)
    assert proof.steps == ()
    assert one.root == leaf_hash(b"alpha")
    assert proof.verify(one.root) is True
    assert proof.verify(EMPTY_ROOT) is False


def test_merkle_root_is_inside_signed_bytes(signer, tree):
    root_hex = tree.root_hex
    assert root_hex == PROMOTED_ROOT_HEX
    assert len(root_hex) == 128, "SHA-512 digest is 128 hex characters"

    receipt = sign_receipt_v2(
        signer,
        receipt_id="receipt-merkle",
        nonce="nonce-merkle",
        manifest_hash="m" * 64,
        merkle_root=root_hex,
        profile=PROFILE,
    )
    assert receipt["merkle_root"] == root_hex
    assert verify_receipt_v2(receipt) is True

    mutated = dict(receipt)
    mutated["merkle_root"] = "0" * len(root_hex)
    assert mutated["merkle_root"] != root_hex
    assert verify_receipt_v2(mutated) is False
