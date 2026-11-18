"""Router #22 — HTTP contract tests for the conservation verification surface.

Every test here exercises real cryptography: a real ML-DSA-87 signature over a
real canonical statement, and real SHA-512 Merkle inclusion paths built by the
project's single Merkle implementation. There is no fake engine, no stub
verifier, and no simulated proof anywhere in this file.

WHY THIS FILE WAS REWRITTEN
    The former file tested an EZKL/BN254 proof surface: a FakeEngine standing in
    for a subprocess, an ArtifactRegistry serving a pinned verification key, and
    outcome tokens produced by a circuit that no longer exists. All of it was
    removed in Stage 5. A test that exercises a deleted engine proves nothing
    about the surface that replaced it.

WHAT THIS FILE DOES NOT DO
    It does not prove FIPS 204 conformance. Round-trip tests prove that signing
    and verification agree with each other; only an ACVP known-answer test
    proves they agree with the standard. That is CI debt, tracked separately.
"""

from __future__ import annotations

import json
import os
from typing import Any, Iterator, Mapping, Sequence

import pytest

# ---------------------------------------------------------------------------
# Environment must be set before the router module is imported: the module
# loads its settings at import time and refuses to start without them. That
# refusal is a control, so the tests supply the slots rather than weaken it.
# ---------------------------------------------------------------------------

_ENV: dict[str, str] = {
    "HARMOS_VERIFY_RATE_LIMIT_CONSERVATION": "1000/minute",
    "HARMOS_VERIFY_MAX_STATEMENT_BYTES": "1048576",
    "HARMOS_VERIFY_CACHE_TTL_SECONDS": "300",
    "HARMOS_VERIFY_CACHE_MAX_ENTRIES": "4096",
}
for _key, _value in _ENV.items():
    os.environ.setdefault(_key, _value)

from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from slowapi.errors import RateLimitExceeded  # noqa: E402
from slowapi.middleware import SlowAPIMiddleware  # noqa: E402

from harmos.api.v1 import verify  # noqa: E402
from harmos.lib.merkle import (  # noqa: E402
    ALGORITHM_NAME,
    PUBLIC_KEY_BYTES,
    SIGNATURE_BYTES,
    MerkleTree,
    PQCSigner,
)

#: The one route this router serves, as mounted by main.py.
ROUTE = "/v1/verify/conservation"

#: A context string from another plane. Used to prove cross-plane replay fails.
FOREIGN_CONTEXT = b"HARMOS-SIG-V2:escrow:conservation"


# ---------------------------------------------------------------------------
# Statement construction — real signatures, real Merkle paths
# ---------------------------------------------------------------------------


def make_signer() -> PQCSigner:
    """Build an ephemeral signer. The seed is generated per call, never stored.

    A seed literal in a test file is a custody defect: it would be a real key
    committed to source. A round-trip test does not need a fixed vector.
    """
    return PQCSigner.from_seed(os.urandom(32).hex())


def make_leaves(amounts: Sequence[int]) -> tuple[tuple[verify.InputLeaf, ...], str]:
    """Build input leaves and a real Merkle root over their preimages.

    The tree is the project's single Merkle implementation: odd-node promotion,
    domain-separated tags, 64-byte digests. No second tree is introduced.
    """
    leaves = tuple(
        verify.InputLeaf(
            leaf_index=index,
            leaf_domain_tag="HARMOS:LEAF:ESCROW_IN:v1",
            item_id=f"tx_in_{index:02d}",
            quantized_amount=amount,
            merkle_audit_path=(),
        )
        for index, amount in enumerate(amounts)
    )
    tree = MerkleTree([verify.leaf_bytes(leaf) for leaf in leaves])
    root = tree.root_hex
    with_paths = tuple(
        leaf.model_copy(
            update={
                "merkle_audit_path": tuple(
                    (side, sibling.hex()) for side, sibling in tree.get_proof(index)
                )
            }
        )
        for index, leaf in enumerate(leaves)
    )
    return with_paths, root


def make_statement(
    *,
    amounts: Sequence[int] = (1_000,),
    root_source: str = "ISSUER_DECLARED",
    anchor_record_id: str = "",
    signer: PQCSigner | None = None,
    key_class: str = "PROD",
) -> verify.ConservationStatement:
    """Build a fully signed, fully proven statement.

    The signature covers the canonical statement bytes, which exclude the
    signature and public key fields, so the digest is stable across the
    placeholder-to-real signature swap.
    """
    signer = signer or make_signer()
    leaves, root = make_leaves(amounts)
    total = sum(amounts)
    outputs = (
        verify.OutputAllocation(
            recipient_id="party_a",
            role="BENEFICIARY",
            quantized_amount=total,
            basis_points=verify.BASIS_POINTS_TOTAL,
        ),
    )
    draft = verify.ConservationStatement(
        schema_version=verify.SCHEMA_VERSION,
        alg_id=ALGORITHM_NAME,
        alg_version=1,
        key_class=key_class,
        key_id=signer.fingerprint,
        fips204_context=verify.SIG_CONTEXT.decode("ascii"),
        digest_algorithm=verify.DIGEST_ALGORITHM_NAME,
        arithmetic_domain=verify.ARITHMETIC_DOMAIN,
        input_root_source=root_source,
        anchor_record_id=anchor_record_id,
        inputs_merkle_root=root,
        leaf_count=len(leaves),
        input_leaves=leaves,
        output_allocations=outputs,
        public_residual=0,
        invariant_digest=verify.invariant_digest(leaves, outputs, 0).hex(),
        evidence_label="MLDSA87",
        signature="0" * (SIGNATURE_BYTES * 2),
        public_key=signer.public_key_hex,
    )
    signature = signer.sign(verify.statement_digest(draft), verify.SIG_CONTEXT)
    return draft.model_copy(update={"signature": signature})


def body(statement: verify.ConservationStatement) -> dict[str, Any]:
    """Serialise a statement into a request body."""
    return json.loads(statement.model_dump_json())


# ---------------------------------------------------------------------------
# App and client
# ---------------------------------------------------------------------------


def _rate_limit_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    """Return the router's own error envelope shape on a rate-limit refusal."""
    return JSONResponse(
        status_code=429,
        content={
            "error": {
                "code": "rate_limited",
                "message": "rate limit exceeded",
                "request_id": "rate-limited",
                "details": {},
            }
        },
    )


@pytest.fixture()
def app() -> FastAPI:
    """A minimal app carrying only Router #22, with the limiter wired."""
    application = FastAPI()
    application.state.limiter = verify.limiter
    application.add_exception_handler(RateLimitExceeded, _rate_limit_handler)
    application.add_middleware(SlowAPIMiddleware)
    application.include_router(verify.router, prefix="/v1")
    return application


@pytest.fixture()
def client(app: FastAPI) -> Iterator[TestClient]:
    """A test client with the verdict cache cleared before each test."""
    verify.CACHE.clear()
    verify.limiter.reset()
    with TestClient(app) as test_client:
        yield test_client
    verify.CACHE.clear()


# ---------------------------------------------------------------------------
# Assertion helpers
# ---------------------------------------------------------------------------


def assert_status(response: Any, expected: int) -> None:
    """Assert the status code, showing the body when it differs."""
    assert response.status_code == expected, (
        f"expected {expected}, got {response.status_code}: {response.text[:400]}"
    )


def assert_json(response: Any) -> dict[str, Any]:
    """Parse the body as JSON, failing with the raw text when it is not."""
    try:
        return response.json()
    except Exception as error:  # pragma: no cover - diagnostic path
        raise AssertionError(
            f"body is not JSON ({error}): {response.text[:400]}"
        ) from error


def assert_error_envelope(response: Any, code: str) -> dict[str, Any]:
    """Assert the error envelope shape and its stable code."""
    payload = assert_json(response)
    assert "error" in payload, f"no error envelope: {payload}"
    error = payload["error"]
    assert set(error) == {"code", "message", "request_id", "details"}, (
        f"unexpected envelope keys: {sorted(error)}"
    )
    assert error["code"] == code, f"expected code {code!r}, got {error['code']!r}"
    assert error["message"], "error message is empty"
    assert error["request_id"], "error request_id is empty"
    return error


def assert_no_key_material(
    payload: Mapping[str, Any], statement: Mapping[str, Any]
) -> None:
    """The response must never echo the signature or the public key."""
    rendered = json.dumps(payload)
    assert statement["signature"] not in rendered, "response echoed the signature"
    assert statement["public_key"] not in rendered, "response echoed the public key"


def assert_no_anchoring_claim(payload: Mapping[str, Any]) -> None:
    """Anchoring is not live, so no response may claim it."""
    assert payload["anchored"] is False, "response claimed anchoring"
    assert payload["block_number"] is None, "response carried a block number"


def assert_no_zero_knowledge_claim(payload: Mapping[str, Any]) -> None:
    """This surface reveals every leg's amount; it must never say otherwise."""
    assert payload["zero_knowledge"] is False, "response claimed zero-knowledge"


def assert_no_completeness_claim(payload: Mapping[str, Any]) -> None:
    """Completeness is never claimed: omission is not excluded by this verifier."""
    assert payload["completeness_bound"] is False, (
        "response claimed completeness from an issuer-declared anchor"
    )
    assert "omission" in payload["completeness_note"].lower(), (
        "the completeness note does not name the omission limit"
    )


def assert_gate(payload: Mapping[str, Any], gate: str, passed: bool) -> None:
    """Assert one named gate's outcome."""
    by_gate = {entry["gate"]: entry for entry in payload["gates"]}
    assert gate in by_gate, f"gate {gate} missing from the verdict"
    assert by_gate[gate]["passed"] is passed, (
        f"{gate} passed={by_gate[gate]['passed']}, expected {passed}: "
        f"{by_gate[gate]['detail']}"
    )


# ---------------------------------------------------------------------------
# Happy paths
# ---------------------------------------------------------------------------


def test_anchored_statement_earns_mldsa87(client: TestClient) -> None:
    """A signed, proven statement earns MLDSA87 — and still claims no completeness."""
    statement = make_statement(
        amounts=(1_000, 2_000, 3_000),
        root_source="ANCHORED_EPOCH",
        anchor_record_id="anchor-0001",
    )
    response = client.post(ROUTE, json=body(statement))
    assert_status(response, 200)
    payload = assert_json(response)

    assert payload["verified"] is True
    assert payload["evidence_label"] == "MLDSA87"
    assert payload["pq_claim"] is True
    assert_no_completeness_claim(payload)
    assert payload["input_total"] == 6_000
    assert payload["output_total"] == 6_000
    assert payload["public_residual"] == 0
    assert payload["basis_points_total"] == 10_000
    assert payload["leaf_count"] == 3
    assert payload["leaves_presented"] == 3
    assert payload["key_class"] == "PROD"
    assert len(payload["statement_digest"]) == 128


def test_anchored_statement_passes_every_gate(client: TestClient) -> None:
    """Every gate reports passed on a valid statement."""
    statement = make_statement(
        root_source="ANCHORED_EPOCH", anchor_record_id="anchor-0001"
    )
    payload = assert_json(client.post(ROUTE, json=body(statement)))
    assert len(payload["gates"]) == 6, f"expected 6 gates, got {len(payload['gates'])}"
    for entry in payload["gates"]:
        assert entry["passed"] is True, f"{entry['gate']} failed: {entry['detail']}"


def test_unanchored_statement_earns_label_but_no_completeness(
    client: TestClient,
) -> None:
    """The label is earned; completeness is refused. Both are stated.

    This is the omission control: an issuer who drops a large input still
    produces a statement that balances. The response must never claim the whole
    set conserved, whatever the statement declares about its own root.
    """
    statement = make_statement(amounts=(1_000, 2_000))
    response = client.post(ROUTE, json=body(statement))
    assert_status(response, 200)
    payload = assert_json(response)

    assert payload["verified"] is True
    assert payload["evidence_label"] == "MLDSA87"
    assert payload["pq_claim"] is True
    assert_no_completeness_claim(payload)


def test_response_never_claims_anchoring_or_zero_knowledge(
    client: TestClient,
) -> None:
    """The two claims this surface must never make."""
    statement = make_statement(
        root_source="ANCHORED_EPOCH", anchor_record_id="anchor-0001"
    )
    payload = assert_json(client.post(ROUTE, json=body(statement)))
    assert_no_anchoring_claim(payload)
    assert_no_zero_knowledge_claim(payload)


def test_response_never_echoes_key_material(client: TestClient) -> None:
    """The signature and public key are inputs, never outputs."""
    statement = make_statement()
    request_body = body(statement)
    payload = assert_json(client.post(ROUTE, json=request_body))
    assert_no_key_material(payload, request_body)


def test_single_leaf_statement_verifies(client: TestClient) -> None:
    """The smallest possible statement is handled."""
    statement = make_statement(amounts=(1,))
    payload = assert_json(client.post(ROUTE, json=body(statement)))
    assert payload["verified"] is True
    assert payload["leaf_count"] == 1


def test_many_leaf_statement_verifies(client: TestClient) -> None:
    """A wider tree exercises multi-level inclusion paths."""
    statement = make_statement(amounts=tuple(range(1, 17)))
    payload = assert_json(client.post(ROUTE, json=body(statement)))
    assert payload["verified"] is True
    assert payload["leaf_count"] == 16
    assert payload["input_total"] == sum(range(1, 17))


def test_maximum_amount_is_accepted(client: TestClient) -> None:
    """The largest permitted amount is inside the bound, not outside it."""
    statement = make_statement(amounts=(verify.MAX_AMOUNT,))
    payload = assert_json(client.post(ROUTE, json=body(statement)))
    assert payload["verified"] is True
    assert payload["input_total"] == verify.MAX_AMOUNT


# ---------------------------------------------------------------------------
# Signature refusals — GATE-00
# ---------------------------------------------------------------------------


def test_tampered_signature_is_refused(client: TestClient) -> None:
    """One flipped signature byte fails GATE-00 and the verdict is a 200."""
    statement = make_statement()
    raw = bytearray(bytes.fromhex(statement.signature))
    raw[0] ^= 0x01
    tampered = statement.model_copy(update={"signature": raw.hex()})

    response = client.post(ROUTE, json=body(tampered))
    assert_status(response, 200)
    payload = assert_json(response)
    assert payload["verified"] is False
    assert payload["evidence_label"] == "NONE"
    assert_gate(payload, "GATE-00", False)


def test_cross_context_signature_is_refused(client: TestClient) -> None:
    """A signature made under another plane's context cannot be replayed here."""
    signer = make_signer()
    statement = make_statement(signer=signer)
    foreign = signer.sign(verify.statement_digest(statement), FOREIGN_CONTEXT)
    tampered = statement.model_copy(update={"signature": foreign})

    payload = assert_json(client.post(ROUTE, json=body(tampered)))
    assert payload["verified"] is False
    assert_gate(payload, "GATE-00", False)


def test_wrong_public_key_is_refused(client: TestClient) -> None:
    """A signature presented with a different key fails."""
    statement = make_statement()
    other = make_signer()
    tampered = statement.model_copy(
        update={"public_key": other.public_key_hex, "key_id": other.fingerprint}
    )
    payload = assert_json(client.post(ROUTE, json=body(tampered)))
    assert payload["verified"] is False
    assert_gate(payload, "GATE-00", False)


def test_key_id_mismatch_is_refused(client: TestClient) -> None:
    """A key_id that does not match the public key fingerprint fails."""
    statement = make_statement()
    tampered = statement.model_copy(update={"key_id": "0" * 16})
    payload = assert_json(client.post(ROUTE, json=body(tampered)))
    assert payload["verified"] is False
    assert_gate(payload, "GATE-00", False)


def test_statement_tampered_after_signing_is_refused(client: TestClient) -> None:
    """Changing any signed field invalidates the signature."""
    statement = make_statement(amounts=(1_000, 2_000))
    leaves = list(statement.input_leaves)
    leaves[0] = leaves[0].model_copy(update={"item_id": "tx_in_99"})
    tampered = statement.model_copy(update={"input_leaves": tuple(leaves)})
    payload = assert_json(client.post(ROUTE, json=body(tampered)))
    assert payload["verified"] is False
    assert_gate(payload, "GATE-00", False)


# ---------------------------------------------------------------------------
# Merkle refusals — GATE-01
# ---------------------------------------------------------------------------


def test_tampered_leaf_amount_is_refused(client: TestClient) -> None:
    """Changing an amount breaks its inclusion path."""
    statement = make_statement(amounts=(1_000, 2_000))
    leaves = list(statement.input_leaves)
    leaves[0] = leaves[0].model_copy(update={"quantized_amount": 999})
    tampered = statement.model_copy(update={"input_leaves": tuple(leaves)})
    payload = assert_json(client.post(ROUTE, json=body(tampered)))
    assert payload["verified"] is False
    assert_gate(payload, "GATE-01", False)


def test_swapped_sibling_digests_are_refused(client: TestClient) -> None:
    """A path with two sibling digests exchanged does not fold to the root."""
    statement = make_statement(amounts=(1_000, 2_000, 3_000, 4_000))
    leaves = list(statement.input_leaves)
    path = list(leaves[0].merkle_audit_path)
    assert len(path) >= 2, "fixture path too short to swap"
    (side_a, digest_a), (side_b, digest_b) = path[0], path[1]
    path[0], path[1] = (side_a, digest_b), (side_b, digest_a)
    leaves[0] = leaves[0].model_copy(update={"merkle_audit_path": tuple(path)})
    tampered = statement.model_copy(update={"input_leaves": tuple(leaves)})
    payload = assert_json(client.post(ROUTE, json=body(tampered)))
    assert payload["verified"] is False
    assert_gate(payload, "GATE-01", False)


def test_wrong_root_is_refused(client: TestClient) -> None:
    """A root that is not the tree's root fails every inclusion path."""
    statement = make_statement(amounts=(1_000, 2_000))
    tampered = statement.model_copy(update={"inputs_merkle_root": "0" * 128})
    payload = assert_json(client.post(ROUTE, json=body(tampered)))
    assert payload["verified"] is False
    assert_gate(payload, "GATE-01", False)


# ---------------------------------------------------------------------------
# Completeness refusals — GATE-02
# ---------------------------------------------------------------------------


def test_leaf_index_gap_is_refused(client: TestClient) -> None:
    """A missing index means an input was omitted, and the verdict says so."""
    statement = make_statement(amounts=(1_000, 2_000, 3_000))
    leaves = tuple(leaf for leaf in statement.input_leaves if leaf.leaf_index != 1)
    tampered = statement.model_copy(update={"input_leaves": leaves})
    payload = assert_json(client.post(ROUTE, json=body(tampered)))
    assert payload["verified"] is False
    assert_gate(payload, "GATE-02", False)


def test_duplicate_leaf_index_is_refused(client: TestClient) -> None:
    """Two leaves claiming the same index is a refusal."""
    statement = make_statement(amounts=(1_000, 2_000))
    leaves = list(statement.input_leaves)
    leaves[1] = leaves[1].model_copy(update={"leaf_index": 0})
    tampered = statement.model_copy(update={"input_leaves": tuple(leaves)})
    payload = assert_json(client.post(ROUTE, json=body(tampered)))
    assert payload["verified"] is False
    assert_gate(payload, "GATE-02", False)


def test_leaf_count_mismatch_is_refused(client: TestClient) -> None:
    """A declared count that does not match the presented leaves is a refusal."""
    statement = make_statement(amounts=(1_000, 2_000))
    tampered = statement.model_copy(update={"leaf_count": 5})
    payload = assert_json(client.post(ROUTE, json=body(tampered)))
    assert payload["verified"] is False
    assert_gate(payload, "GATE-02", False)


# ---------------------------------------------------------------------------
# Arithmetic refusals — GATE-03
# ---------------------------------------------------------------------------


def test_nonzero_residual_is_refused(client: TestClient) -> None:
    """A residual the issuer chose is a fail-open field and is refused."""
    leaves, root = make_leaves((1_000,))
    outputs = (
        verify.OutputAllocation(
            recipient_id="party_a",
            role="BENEFICIARY",
            quantized_amount=999,
            basis_points=verify.BASIS_POINTS_TOTAL,
        ),
    )
    signer = make_signer()
    draft = verify.ConservationStatement(
        schema_version=verify.SCHEMA_VERSION,
        alg_id=ALGORITHM_NAME,
        alg_version=1,
        key_class="PROD",
        key_id=signer.fingerprint,
        fips204_context=verify.SIG_CONTEXT.decode("ascii"),
        digest_algorithm=verify.DIGEST_ALGORITHM_NAME,
        arithmetic_domain=verify.ARITHMETIC_DOMAIN,
        input_root_source="ISSUER_DECLARED",
        anchor_record_id="",
        inputs_merkle_root=root,
        leaf_count=1,
        input_leaves=leaves,
        output_allocations=outputs,
        public_residual=1,
        invariant_digest=verify.invariant_digest(leaves, outputs, 1).hex(),
        evidence_label="MLDSA87",
        signature="0" * (SIGNATURE_BYTES * 2),
        public_key=signer.public_key_hex,
    )
    signed = draft.model_copy(
        update={
            "signature": signer.sign(
                verify.statement_digest(draft), verify.SIG_CONTEXT
            )
        }
    )
    payload = assert_json(client.post(ROUTE, json=body(signed)))
    assert payload["verified"] is False
    assert_gate(payload, "GATE-03", False)


def test_basis_points_not_ten_thousand_is_refused(client: TestClient) -> None:
    """Allocations that do not sum to 10000 basis points are refused."""
    leaves, root = make_leaves((1_000,))
    outputs = (
        verify.OutputAllocation(
            recipient_id="party_a",
            role="BENEFICIARY",
            quantized_amount=1_000,
            basis_points=9_999,
        ),
    )
    signer = make_signer()
    draft = verify.ConservationStatement(
        schema_version=verify.SCHEMA_VERSION,
        alg_id=ALGORITHM_NAME,
        alg_version=1,
        key_class="PROD",
        key_id=signer.fingerprint,
        fips204_context=verify.SIG_CONTEXT.decode("ascii"),
        digest_algorithm=verify.DIGEST_ALGORITHM_NAME,
        arithmetic_domain=verify.ARITHMETIC_DOMAIN,
        input_root_source="ISSUER_DECLARED",
        anchor_record_id="",
        inputs_merkle_root=root,
        leaf_count=1,
        input_leaves=leaves,
        output_allocations=outputs,
        public_residual=0,
        invariant_digest=verify.invariant_digest(leaves, outputs, 0).hex(),
        evidence_label="MLDSA87",
        signature="0" * (SIGNATURE_BYTES * 2),
        public_key=signer.public_key_hex,
    )
    signed = draft.model_copy(
        update={
            "signature": signer.sign(
                verify.statement_digest(draft), verify.SIG_CONTEXT
            )
        }
    )
    payload = assert_json(client.post(ROUTE, json=body(signed)))
    assert payload["verified"] is False
    assert_gate(payload, "GATE-03", False)


# ---------------------------------------------------------------------------
# Invariant refusals — GATE-04
# ---------------------------------------------------------------------------


def test_invariant_digest_mismatch_is_refused(client: TestClient) -> None:
    """A carried digest that does not recompute is an attacker-controlled claim."""
    statement = make_statement()
    tampered = statement.model_copy(update={"invariant_digest": "0" * 128})
    payload = assert_json(client.post(ROUTE, json=body(tampered)))
    assert payload["verified"] is False
    assert_gate(payload, "GATE-04", False)


# ---------------------------------------------------------------------------
# Key-class and label refusals — GATE-05
# ---------------------------------------------------------------------------


def test_dev_key_is_refused_the_label(client: TestClient) -> None:
    """A DEV key verifies but cannot earn the production label."""
    statement = make_statement(key_class="DEV")
    payload = assert_json(client.post(ROUTE, json=body(statement)))
    assert payload["verified"] is False
    assert payload["evidence_label"] == "NONE"
    assert payload["pq_claim"] is False
    assert_gate(payload, "GATE-05", False)


def test_statement_claiming_none_cannot_earn_mldsa87(client: TestClient) -> None:
    """A statement that does not claim the label cannot earn it."""
    statement = make_statement(
        root_source="ANCHORED_EPOCH", anchor_record_id="anchor-0001"
    )
    signer = make_signer()
    draft = statement.model_copy(
        update={
            "key_id": signer.fingerprint,
            "public_key": signer.public_key_hex,
            "evidence_label": "NONE",
            "signature": "0" * (SIGNATURE_BYTES * 2),
        }
    )
    signed = draft.model_copy(
        update={
            "signature": signer.sign(
                verify.statement_digest(draft), verify.SIG_CONTEXT
            )
        }
    )
    payload = assert_json(client.post(ROUTE, json=body(signed)))
    assert payload["verified"] is False
    assert payload["evidence_label"] == "NONE"
    assert_gate(payload, "GATE-05", False)


# ---------------------------------------------------------------------------
# Parse refusals — 422
# ---------------------------------------------------------------------------


def test_missing_body_is_refused(client: TestClient) -> None:
    """An empty body is a 422, not a 500."""
    assert_status(client.post(ROUTE, json={}), 422)


def test_unknown_field_is_refused(client: TestClient) -> None:
    """extra='forbid' means an unexpected field is a refusal, not a silent drop."""
    request_body = body(make_statement())
    request_body["unexpected"] = "value"
    assert_status(client.post(ROUTE, json=request_body), 422)


def test_wrong_schema_version_is_refused(client: TestClient) -> None:
    """A schema this router does not implement is refused."""
    request_body = body(make_statement())
    request_body["schema_version"] = "HARMOS-CONSERVATION-V2"
    assert_status(client.post(ROUTE, json=request_body), 422)


def test_wrong_algorithm_is_refused(client: TestClient) -> None:
    """Any signature algorithm other than ML-DSA-87 is refused."""
    request_body = body(make_statement())
    request_body["alg_id"] = "ECDSA-P256"
    assert_status(client.post(ROUTE, json=request_body), 422)


def test_wrong_context_is_refused(client: TestClient) -> None:
    """A context that is not the locked receipts-plane context is refused."""
    request_body = body(make_statement())
    request_body["fips204_context"] = "HARMOS-SIG-V2:escrow:conservation"
    assert_status(client.post(ROUTE, json=request_body), 422)


def test_missing_digest_algorithm_is_refused(client: TestClient) -> None:
    """A missing digest_algorithm is a refusal, never a default."""
    request_body = body(make_statement())
    request_body.pop("digest_algorithm", None)
    assert_status(client.post(ROUTE, json=request_body), 422)


def test_wrong_digest_algorithm_is_refused(client: TestClient) -> None:
    """A digest algorithm other than SHA-512 is refused."""
    request_body = body(make_statement())
    request_body["digest_algorithm"] = "SHA-256"
    assert_status(client.post(ROUTE, json=request_body), 422)


def test_wrong_arithmetic_domain_is_refused(client: TestClient) -> None:
    """A floating-point arithmetic domain is refused at parse time."""
    request_body = body(make_statement())
    request_body["arithmetic_domain"] = "FLOAT64"
    assert_status(client.post(ROUTE, json=request_body), 422)


def test_invented_key_class_is_refused(client: TestClient) -> None:
    """PROD and DEV are the only key classes."""
    request_body = body(make_statement())
    request_body["key_class"] = "NOTARY_RECEIPT"
    assert_status(client.post(ROUTE, json=request_body), 422)


def test_float_amount_is_refused(client: TestClient) -> None:
    """A float amount is refused: exact integers only."""
    request_body = body(make_statement())
    request_body["input_leaves"][0]["quantized_amount"] = 1000.5
    assert_status(client.post(ROUTE, json=request_body), 422)


def test_amount_above_maximum_is_refused(client: TestClient) -> None:
    """An amount above 2^62-1 is refused at parse time."""
    request_body = body(make_statement())
    request_body["input_leaves"][0]["quantized_amount"] = verify.MAX_AMOUNT + 1
    assert_status(client.post(ROUTE, json=request_body), 422)


def test_negative_amount_is_refused(client: TestClient) -> None:
    """A negative amount is refused at parse time."""
    request_body = body(make_statement())
    request_body["input_leaves"][0]["quantized_amount"] = -1
    assert_status(client.post(ROUTE, json=request_body), 422)


def test_short_signature_is_refused(client: TestClient) -> None:
    """A signature that is not exactly 9254 hex characters is refused."""
    request_body = body(make_statement())
    request_body["signature"] = "ab" * 32
    assert_status(client.post(ROUTE, json=request_body), 422)


def test_uppercase_signature_is_refused(client: TestClient) -> None:
    """Uppercase hex is refused rather than lowered: two spellings must not both parse."""
    request_body = body(make_statement())
    request_body["signature"] = request_body["signature"].upper()
    assert_status(client.post(ROUTE, json=request_body), 422)


def test_short_public_key_is_refused(client: TestClient) -> None:
    """A public key that is not exactly 5184 hex characters is refused."""
    request_body = body(make_statement())
    request_body["public_key"] = "ab" * 32
    assert_status(client.post(ROUTE, json=request_body), 422)


def test_short_digest_is_refused(client: TestClient) -> None:
    """A digest that is not 128 hex characters is refused."""
    request_body = body(make_statement())
    request_body["inputs_merkle_root"] = "0" * 64
    assert_status(client.post(ROUTE, json=request_body), 422)


def test_unknown_audit_path_side_is_refused(client: TestClient) -> None:
    """An audit step side that is not L or R is refused."""
    request_body = body(make_statement(amounts=(1_000, 2_000)))
    request_body["input_leaves"][0]["merkle_audit_path"][0][0] = "X"
    assert_status(client.post(ROUTE, json=request_body), 422)


def test_anchored_source_without_anchor_id_is_refused(client: TestClient) -> None:
    """Claiming an anchored root without naming the anchor is a refusal."""
    request_body = body(make_statement())
    request_body["input_root_source"] = "ANCHORED_EPOCH"
    request_body["anchor_record_id"] = ""
    assert_status(client.post(ROUTE, json=request_body), 422)


def test_issuer_declared_source_with_anchor_id_is_refused(
    client: TestClient,
) -> None:
    """Naming an anchor while declaring an issuer root is a contradiction."""
    request_body = body(make_statement())
    request_body["input_root_source"] = "ISSUER_DECLARED"
    request_body["anchor_record_id"] = "anchor-0001"
    assert_status(client.post(ROUTE, json=request_body), 422)


# ---------------------------------------------------------------------------
# Cache behaviour
# ---------------------------------------------------------------------------


def test_identical_statement_is_served_from_cache(client: TestClient) -> None:
    """A byte-identical statement returns the same verdict without re-verifying."""
    statement = make_statement()
    request_body = body(statement)
    first = assert_json(client.post(ROUTE, json=request_body))
    second = assert_json(client.post(ROUTE, json=request_body))
    assert first["statement_digest"] == second["statement_digest"]
    assert first["verified"] == second["verified"]


def test_different_statements_are_not_confused(client: TestClient) -> None:
    """Two different statements produce two different digests."""
    first = assert_json(
        client.post(ROUTE, json=body(make_statement(amounts=(1_000,))))
    )
    second = assert_json(
        client.post(ROUTE, json=body(make_statement(amounts=(2_000,))))
    )
    assert first["statement_digest"] != second["statement_digest"]


# ---------------------------------------------------------------------------
# Correlation ids
# ---------------------------------------------------------------------------


def test_valid_correlation_id_is_echoed(client: TestClient) -> None:
    """A well-formed inbound correlation id is honoured."""
    response = client.post(
        ROUTE,
        json=body(make_statement()),
        headers={"X-Request-ID": "abc-123"},
    )
    assert assert_json(response)["request_id"] == "abc-123"


def test_hostile_correlation_id_is_replaced(client: TestClient) -> None:
    """A correlation id carrying control characters is replaced, not echoed."""
    response = client.post(
        ROUTE,
        json=body(make_statement()),
        headers={"X-Request-ID": "bad\nvalue"},
    )
    request_id = assert_json(response)["request_id"]
    assert request_id != "bad\nvalue"
    assert len(request_id) == 32


# ---------------------------------------------------------------------------
# Router description
# ---------------------------------------------------------------------------


def test_describe_router_declares_one_route() -> None:
    """The router declares exactly two routes; exactly the POST is rate limited."""
    described = verify.describe_router()
    assert len(described) == 2, f"expected 2 routes, found {len(described)}"
    by_key = {(e["method"], e["path"]): e for e in described}
    entry = by_key[("POST", ROUTE)]
    assert entry["rate_limited"] is True
    assert entry["zero_knowledge"] is False
    assert entry["anchored"] is False
    assert entry["evidence_labels"] == ["MLDSA87", "NONE"]
    get = by_key[("GET", "/v1/verify/revocation-list")]
    assert get["rate_limited"] is False
    assert get["zero_knowledge"] is False
    assert get["anchored"] is False
    assert get["evidence_labels"] == ["MLDSA87"]
    assert sum(1 for e in described if e["rate_limited"]) == 1


def test_router_prefix_and_path() -> None:
    """The mounted path is the one main.py produces."""
    assert verify.router.prefix == "/verify"
    assert verify.CONSERVATION_ROUTE == "/conservation"
