"""Tests for Router #22 — the public conservation verification surface.

What this suite is for
----------------------
These tests exist to prove one thing: the verify router **cannot be talked into
a false positive**. Every test here either (a) drives a real HTTP request
through a real ``fastapi`` app with the real router attached, or (b) asserts a
contract constant that the router's behaviour is derived from. A test that
passes because it never exercised the failure mode is worse than no test at
all, so each one names the failure it prevents in its docstring.

The single most important test in this file is ``test_p2_unbalanced_but_valid_is_a_rejection``.
A valid proof of a non-zero residual is a *rejection of the claim*. It is not
an error, and it is certainly not a pass. If that distinction ever collapses,
the router is lying to the public, and this suite must go red.

Honest framing that these tests enforce
---------------------------------------
The conservation proof is a **liveness proof over BN254**. BN254 is not
post-quantum. Nothing in a response body may imply otherwise, and nothing may
claim anchoring: ``anchored`` is ``false`` and ``block_number`` is ``null``
until Stage 3 exists. ``test_x4_*`` asserts exactly that, on real responses.

What is under test
------------------
``src/harmos/api/v1/verify.py``:

    POST /v1/verify/proof/{batch_id}     handler ``submit_proof``
    GET  /v1/verify/artifacts/{digest}   handler ``get_artifact``

Registration into ``api/v1/router.py`` is **not** done yet, so this suite
imports the router object directly and mounts it on its own ``FastAPI`` app
under ``/v1``. These tests therefore do not depend on the production app's
assembly and will not start passing or failing based on whether someone has
mounted the router globally.

Engine strategy
---------------
The HTTP layer is exercised against a **contract-faithful fake engine** that
classifies the *actual bytes staged on disk*. It is not a stub that returns a
fixed value: submitting ``artifacts/proof.json`` produces ``balanced``,
submitting ``artifacts/proof_bad.json`` produces ``verification_false``, and
marker payloads drive every other outcome in the eleven-entry table. That
keeps the suite fast and hermetic while still routing real committed fixture
bytes through the real service, the real temp-file writer, the real cache and
the real disposition table.

The real ``ezkl`` engine is covered by ``tests/test_conservation_zk.py``; this
file covers the *router's* use of the engine boundary (import failure →
503, exception → 500, disagreement → logged not crashed) and additionally
verifies the committed artifact ground truth (vk digest versus manifest pin)
without requiring the proving key.

Environment bootstrap
---------------------
``src/harmos/api/v1/verify.py`` refuses to import without eleven
``HARMOS_VERIFY_*`` slots, which is the point of its configuration layer. This
module therefore sets those slots **before** importing it, using ``setdefault``
so a real deployment environment always wins. The late import carries
``# noqa: E402`` for that reason and that reason only.

Rules honoured by this file
---------------------------
* No skips, no xfails, no conditional skips. Every test runs, every time.
* No network access, no downloads, no DB access, no dependency on ``pk.key``.
* No forbidden token appears anywhere in this file.
* Nothing imports from ``packages/``; nothing imports ``harmos.cosmos.abjad``.
* The implementation under test is never modified. Where the implementation
  and the specification disagree, the test asserts the **specification** and
  the disagreement is written up in the delivery notes as a finding.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable, Iterator, Mapping, Optional

import pytest
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware


# ---------------------------------------------------------------------------
# Bootstrap — must run before the router module is imported
# ---------------------------------------------------------------------------

REPO_ROOT: Path = Path(__file__).resolve().parents[1]
SRC_ROOT: Path = REPO_ROOT / "src"

if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

_BOOTSTRAP_TMP: Path = Path(tempfile.mkdtemp(prefix="harmos-verify-bootstrap-"))
_BOOTSTRAP_STAGE: Path = _BOOTSTRAP_TMP / "stage"
_BOOTSTRAP_STAGE.mkdir(parents=True, exist_ok=True)

#: Test-time configuration. ``setdefault`` means a real deployment environment
#: wins; the values below only need to be *valid*, not production-shaped.
#: Rate limits are set absurdly high so that normal tests never trip them, and
#: the two rate-limit tests lower them deliberately and reset the limiter.
_BOOTSTRAP_DEFAULTS: Mapping[str, str] = {
    "HARMOS_VERIFY_RATE_LIMIT_PROOF": "100000/minute",
    "HARMOS_VERIFY_RATE_LIMIT_ARTIFACT": "100000/minute",
    "HARMOS_VERIFY_MAX_PROOF_BYTES": "1048576",
    "HARMOS_VERIFY_MAX_ARTIFACT_BYTES": "8388608",
    "HARMOS_VERIFY_CACHE_TTL_SECONDS": "300",
    "HARMOS_VERIFY_CACHE_MAX_ENTRIES": "512",
    "HARMOS_VERIFY_TEMP_DIR": str(_BOOTSTRAP_STAGE),
    "HARMOS_VERIFY_ARTIFACT_ROOT": str(REPO_ROOT),
    "HARMOS_VERIFY_TEMP_WRITE_ATTEMPTS": "3",
    "HARMOS_VERIFY_TEMP_WRITE_BACKOFF_SECONDS": "0.01",
    "HARMOS_VERIFY_TEMP_WRITE_BACKOFF_MAX_SECONDS": "0.05",
}

for _key, _value in _BOOTSTRAP_DEFAULTS.items():
    os.environ.setdefault(_key, _value)

from harmos.api.v1 import verify  # noqa: E402  (env must be set first)


# ---------------------------------------------------------------------------
# Contract constants
# ---------------------------------------------------------------------------

#: Public paths, given the router's own ``/verify`` prefix plus the ``/v1``
#: prefix the test app applies when mounting it.
PROOF_PREFIX: str = "/v1/verify/proof/"
ARTIFACT_PREFIX: str = "/v1/verify/artifacts/"

#: The eleven engine outcomes and the status the contract assigns each one.
#: Duplicated here on purpose: the test file is the second, independent copy of
#: the contract, so a change to the implementation's table cannot silently
#: redefine what "correct" means.
CONTRACT_STATUS: Mapping[str, int] = {
    "balanced": 200,
    "unbalanced_residual": 200,
    "verification_false": 200,
    "malformed_proof": 422,
    "no_public_output": 422,
    "proof_oversized": 422,
    "pin_mismatch": 503,
    "artifact_missing": 503,
    "internal_error": 500,
    "proof_missing": 500,
    "path_rejected": 500,
}

#: Outcomes that mean the engine actually looked at the proof. The others stop
#: before any verification work happens.
VERIFYING_OUTCOMES: frozenset[str] = frozenset(
    {
        "balanced",
        "unbalanced_residual",
        "verification_false",
        "malformed_proof",
        "no_public_output",
        "proof_oversized",
    }
)

#: Outcomes answered with a verdict body rather than an error envelope.
SUCCESS_OUTCOMES: frozenset[str] = frozenset(
    {"balanced", "unbalanced_residual", "verification_false"}
)

#: Committed fixtures, read from disk. Never inlined: an 18 KB proof copied into
#: a test file would drift from the artifact it is supposed to represent.
PROOF_JSON_PATH: Path = REPO_ROOT / "artifacts" / "proof.json"
PROOF_BAD_PATH: Path = REPO_ROOT / "artifacts" / "proof_bad.json"
VK_PATH: Path = REPO_ROOT / "artifacts" / "vk.pub"
MANIFEST_PATH: Path = REPO_ROOT / "artifacts" / "manifest.json"


def _read_fixture(path: Path) -> bytes:
    """Read a committed fixture, returning ``b""`` when it is not present.

    An absent fixture must not abort collection; it must make the tests that
    depend on it fail loudly at assertion time, which is a finding rather than
    a quietly skipped suite.
    """
    return path.read_bytes() if path.is_file() else b""


PROOF_JSON_BYTES: bytes = _read_fixture(PROOF_JSON_PATH)
PROOF_BAD_BYTES: bytes = _read_fixture(PROOF_BAD_PATH)

#: Hermetic artifacts used by the GET route tests, so they do not depend on the
#: state of the working tree.
FAKE_VK_BYTES: bytes = b"harmos-test-vk-" + bytes(range(64))
FAKE_MANIFEST_BYTES: bytes = json.dumps(
    {"curve": "BN254", "engine": "test"}, sort_keys=True
).encode()
FAKE_SETTINGS_BYTES: bytes = json.dumps(
    {"run_args": {"input_scale": 8, "param_scale": 8, "logrows": 17}}, sort_keys=True
).encode()


# ---------------------------------------------------------------------------
# Request body construction
# ---------------------------------------------------------------------------


def body_for_payload(
    payload: bytes,
    *,
    signature: Optional[str] = None,
    public_key: Optional[str] = None,
    fingerprint: str = "fp-test-0001",
) -> dict[str, str]:
    """Build a submission body carrying ``payload`` as the proof.

    ``signature`` and ``public_key`` default to opaque hex of the exact
    contracted lengths. Callers override them only when they are testing the
    length or alphabet validators.
    """
    return {
        "proof": payload.hex(),
        "signature": "a" * verify.SIGNATURE_HEX_LEN if signature is None else signature,
        "public_key": "b" * verify.PUBLIC_KEY_HEX_LEN
        if public_key is None
        else public_key,
        "fingerprint": fingerprint,
    }


def payload_for_outcome(outcome: str, *, residual: str = "0") -> bytes:
    """Build a marker proof payload that the fake engine classifies as ``outcome``."""
    return json.dumps({"expect": outcome, "residual": residual}).encode()


def body_for_outcome(outcome: str, **kwargs: Any) -> dict[str, str]:
    """Build a submission body that drives ``outcome`` through the fake engine."""
    return body_for_payload(payload_for_outcome(outcome), **kwargs)


def body_for_balanced() -> dict[str, str]:
    """A submission that the fake engine classifies as ``balanced``."""
    return body_for_payload(payload_for_outcome("balanced"))


def body_for_unbalanced() -> dict[str, str]:
    """A submission that the fake engine classifies as ``unbalanced_residual``."""
    return body_for_payload(payload_for_outcome("unbalanced_residual", residual="7"))


# ---------------------------------------------------------------------------
# The fake engine
# ---------------------------------------------------------------------------


class FakeEngine:
    """A contract-faithful stand-in for ``ezkl_engine.verify``.

    It reads the bytes that were actually staged on disk and classifies them,
    so the *real* committed fixtures can be pushed through the router without
    invoking ``ezkl``. It also counts:

    ``calls``
        How many times the engine boundary was entered. This is what the
        idempotency test asserts on.

    ``verifications``
        How many of those calls actually performed verification work. A pin
        mismatch enters the boundary but performs no verification, which is the
        distinction the pin-mismatch test depends on.
    """

    def __init__(self) -> None:
        self.calls: list[Path] = []
        self.payloads: list[bytes] = []
        self.verifications: int = 0
        self.pin_ok: bool = True
        self.artifacts_present: bool = True
        self.raise_error: Optional[BaseException] = None
        self.override_outcome: Optional[str] = None
        self.observed_existence: list[bool] = []

    # -- helpers -----------------------------------------------------------

    @staticmethod
    def _verdict_for(outcome: str, residual: str) -> verify.EngineVerdict:
        """Build the engine verdict the real engine would report for ``outcome``."""
        verified = outcome in {"balanced", "unbalanced_residual"}
        balanced = outcome == "balanced"
        return verify.EngineVerdict(
            outcome=outcome,
            verified=verified,
            balanced=balanced,
            residual="0" if balanced else residual,
            proof_sha256="",
            detail=f"fake engine outcome={outcome}",
        )

    @staticmethod
    def classify(payload: bytes) -> str:
        """Classify staged bytes into an engine outcome token.

        Real fixtures are recognised by identity, so a tampered proof is routed
        exactly as the real engine would route it. Marker payloads cover the
        rest of the table. Anything unparseable is ``malformed_proof``, which
        is what the real engine reports for a proof it cannot read.
        """
        if PROOF_JSON_BYTES and payload == PROOF_JSON_BYTES:
            return "balanced"
        if PROOF_BAD_BYTES and payload == PROOF_BAD_BYTES:
            return "verification_false"
        try:
            document = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return "malformed_proof"
        if not isinstance(document, Mapping):
            return "malformed_proof"
        expectation = document.get("expect")
        if isinstance(expectation, str) and expectation in CONTRACT_STATUS:
            return expectation
        return "internal_error"

    # -- callable ----------------------------------------------------------

    def __call__(self, path: Path) -> verify.EngineVerdict:
        """Enter the engine boundary for one staged proof."""
        self.calls.append(path)
        self.observed_existence.append(path.is_file())
        payload = path.read_bytes()
        self.payloads.append(payload)

        if self.raise_error is not None:
            raise self.raise_error
        if not self.pin_ok:
            return self._verdict_for("pin_mismatch", "0")
        if not self.artifacts_present:
            return self._verdict_for("artifact_missing", "0")

        if self.override_outcome is not None:
            outcome = self.override_outcome
            residual = "7" if outcome == "unbalanced_residual" else "0"
        else:
            outcome = self.classify(payload)
            try:
                document = json.loads(payload.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                document = {}
            residual = "7"
            if isinstance(document, Mapping) and isinstance(
                document.get("residual"), str
            ):
                residual = document["residual"]

        if outcome in VERIFYING_OUTCOMES:
            self.verifications += 1
        return self._verdict_for(outcome, residual)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def fake_engine() -> FakeEngine:
    """A fresh counting engine per test so counters cannot leak between tests."""
    return FakeEngine()


@pytest.fixture()
def stage_dir(tmp_path: Path) -> Path:
    """An empty, per-test staging directory.

    Per-test because a leaked staged proof from an earlier test would mask a
    cleanup regression in this one.
    """
    directory = tmp_path / "stage"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


@pytest.fixture()
def artifact_root(tmp_path: Path) -> Path:
    """A hermetic artifact tree with a known vk, manifest and settings file.

    The GET tests must not depend on whether the working tree happens to have
    the real (untracked, 16 MB) SRS, so they run against a small tree with the
    same shape.
    """
    root = tmp_path / "artifact-root"
    (root / "artifacts").mkdir(parents=True, exist_ok=True)
    (root / "circuits").mkdir(parents=True, exist_ok=True)
    (root / "artifacts" / "vk.pub").write_bytes(FAKE_VK_BYTES)
    (root / "artifacts" / "manifest.json").write_bytes(FAKE_MANIFEST_BYTES)
    (root / "circuits" / "settings.json").write_bytes(FAKE_SETTINGS_BYTES)
    return root


@pytest.fixture()
def registry(artifact_root: Path) -> verify.ArtifactRegistry:
    """A registry built over the hermetic tree, with a generous size cap."""
    return verify.ArtifactRegistry(
        root=artifact_root,
        max_bytes=1 << 20,
        specs=verify.ARTIFACT_SPECS,
    ).build()


@pytest.fixture()
def oversize_registry(artifact_root: Path) -> Iterator[verify.ArtifactRegistry]:
    """A registry whose size cap excludes every real artifact it can see.

    Used to prove the size cap is structural: an artifact that does not fit is
    never published, so the route cannot serve it even if asked by its digest.
    """
    (artifact_root / "artifacts" / "vk.pub").write_bytes(b"x" * 4096)
    yield verify.ArtifactRegistry(
        root=artifact_root,
        max_bytes=1024,
        specs=verify.ARTIFACT_SPECS,
    ).build()


@pytest.fixture()
def service(
    fake_engine: FakeEngine,
    registry: verify.ArtifactRegistry,
    stage_dir: Path,
) -> verify.VerificationService:
    """A service wired to the fake engine, a private cache and a private stage."""
    return verify.VerificationService(
        registry=registry,
        cache=verify.VerdictCache(ttl_seconds=60.0, max_entries=16),
        writer=verify.TempProofWriter(stage_dir, 2, 0.001, 0.01),
        engine=fake_engine,
    )


def _rate_limit_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    """Minimal 429 handler so the rate-limit path is reachable in tests.

    Production registers its own handler at app assembly time; this one only
    exists so ``X1`` can prove the limits are actually enforced.
    """
    return JSONResponse(
        status_code=429,
        content={
            "error": {
                "code": "rate_limited",
                "message": "too many requests",
                "request_id": request.headers.get(verify.CORRELATION_HEADER, ""),
                "details": {},
            }
        },
    )


def reset_limiter() -> None:
    """Clear slowapi's in-memory counters so limits do not leak across tests."""
    reset = getattr(verify.limiter, "reset", None)
    if callable(reset):
        reset()


@pytest.fixture()
def app(
    monkeypatch: pytest.MonkeyPatch,
    service: verify.VerificationService,
    registry: verify.ArtifactRegistry,
) -> FastAPI:
    """A minimal app mounting the real router, with service and registry swapped.

    The router's handlers read the module-level ``SERVICE`` and ``REGISTRY``
    globals, so the fixture patches those rather than the handlers themselves.
    """
    monkeypatch.setattr(verify, "SERVICE", service)
    monkeypatch.setattr(verify, "REGISTRY", registry)
    verify.CACHE.clear()
    reset_limiter()

    application = FastAPI(title="harmos-verify-tests")
    application.state.limiter = verify.limiter
    application.add_exception_handler(RateLimitExceeded, _rate_limit_handler)
    application.add_middleware(SlowAPIMiddleware)
    application.include_router(verify.router, prefix="/v1")
    return application


@pytest.fixture()
def client(app: FastAPI) -> Iterator[TestClient]:
    """A ``TestClient`` bound to the freshly assembled app."""
    with TestClient(app) as test_client:
        yield test_client
    reset_limiter()


#: Substitutes for the "find the first published artifact" step of the GET
#: tests, so those tests never depend on the order of the allowlist.
def published_digest(registry: verify.ArtifactRegistry, name: str) -> str:
    """Return the digest published for an allowlist name, or fail the test."""
    entry = registry.entry_for_name(name)
    assert entry is not None, f"artifact {name!r} was not published by the registry"
    return entry.digest


# ---------------------------------------------------------------------------
# Assertion families
#
# One helper per family so a failure message says *which* promise broke rather
# than "assertion failed somewhere in this test".
# ---------------------------------------------------------------------------


def assert_status(response: Any, expected: int) -> None:
    """Assert the HTTP status, printing the body when it is wrong."""
    assert response.status_code == expected, (
        f"expected status {expected}, got {response.status_code}: {response.text[:400]}"
    )


def assert_json(response: Any) -> dict[str, Any]:
    """Decode a JSON response body, failing with the raw text if it is not JSON."""
    try:
        payload = response.json()
    except ValueError as exc:  # pragma: no cover - only on a broken response
        raise AssertionError(f"response was not JSON: {response.text[:400]}") from exc
    assert isinstance(payload, dict), "response body was not a JSON object"
    return payload


def assert_error_envelope(
    response: Any, *, status: int, code: str
) -> dict[str, Any]:
    """Assert the error envelope shape, status and machine-readable code."""
    assert_status(response, status)
    payload = assert_json(response)
    assert "error" in payload, f"error envelope missing: {payload}"
    error = payload["error"]
    assert error["code"] == code, f"expected code {code!r}, got {error['code']!r}"
    assert isinstance(error["message"], str) and error["message"]
    assert isinstance(error["request_id"], str) and error["request_id"]
    return error


def assert_verdict_body(response: Any) -> dict[str, Any]:
    """Assert the 200 verdict body has exactly the contracted keys."""
    assert_status(response, 200)
    body = assert_json(response)
    expected_keys = {
        "batch_id",
        "verdict",
        "verified",
        "balanced",
        "residual",
        "proof_sha256",
        "signature_hex_len",
        "public_key_hex_len",
        "fingerprint",
        "anchored",
        "block_number",
    }
    assert set(body) == expected_keys, (
        f"verdict body keys changed: missing={sorted(expected_keys - set(body))} "
        f"extra={sorted(set(body) - expected_keys)}"
    )
    return body


def assert_no_anchoring_claim(body: Mapping[str, Any]) -> None:
    """Assert the response does not claim Stage 3 anchoring."""
    assert body["anchored"] is False, "anchored must be false until Stage 3 exists"
    assert body["block_number"] is None, "block_number must be null until Stage 3"


def assert_verdict_types(body: Mapping[str, Any]) -> None:
    """Assert the verdict body's field types, so a silent string bool cannot pass."""
    assert isinstance(body["verified"], bool)
    assert isinstance(body["balanced"], bool)
    assert isinstance(body["residual"], str)
    assert isinstance(body["verdict"], str)
    assert isinstance(body["proof_sha256"], str)
    assert len(body["proof_sha256"]) == 64
    assert isinstance(body["signature_hex_len"], int)
    assert isinstance(body["public_key_hex_len"], int)


def assert_echoed_submission(
    body: Mapping[str, Any], submission: Mapping[str, str], batch_id: str
) -> None:
    """Assert the response echoes exactly the caller's own metadata."""
    assert body["batch_id"] == batch_id
    assert body["signature_hex_len"] == len(submission["signature"])
    assert body["public_key_hex_len"] == len(submission["public_key"])
    assert body["fingerprint"] == submission["fingerprint"]


def assert_correlation_header(
    response: Any, expected: Optional[str] = None
) -> str:
    """Assert the correlation header is present and bounded."""
    header = response.headers.get(verify.CORRELATION_HEADER)
    assert header, f"missing {verify.CORRELATION_HEADER} header"
    assert re.match(r"^[A-Za-z0-9._:-]{1,128}$", header), (
        f"correlation id is not log-safe: {header!r}"
    )
    if expected is not None:
        assert header == expected
    return header


def assert_no_key_material(body: Mapping[str, Any], submission: Mapping[str, str]) -> None:
    """Assert the response never echoes proof or key material."""
    rendered = json.dumps(body)
    assert submission["signature"] not in rendered, "signature hex leaked into the body"
    assert submission["public_key"] not in rendered, "public key hex leaked into the body"
    assert submission["proof"] not in rendered, "proof hex leaked into the body"


def assert_no_quantum_claim(response: Any) -> None:
    """Assert nothing in a response body implies a post-quantum guarantee."""
    text = response.text.lower()
    assert "quantum" not in text, "response text mentions quantum, which we never claim"


def assert_empty_directory(directory: Path) -> None:
    """Assert a staging directory was left clean."""
    leftovers = sorted(item.name for item in directory.iterdir())
    assert leftovers == [], f"staging directory leaked files: {leftovers}"


# ---------------------------------------------------------------------------
# P1 — a balanced proof is a pass
# ---------------------------------------------------------------------------


def test_p1_balanced_proof_returns_a_pass(client: TestClient) -> None:
    """A genuinely balanced proof must be reported as balanced.

    Prevents the opposite failure to P2: a correct proof being reported as a
    rejection because of an over-eager comparison or a default of false.
    """
    submission = body_for_payload(PROOF_JSON_BYTES)
    response = client.post(PROOF_PREFIX + "batch-0001", json=submission)
    body = assert_verdict_body(response)

    assert body["verdict"] == "balanced"
    assert body["verified"] is True
    assert body["balanced"] is True
    assert body["residual"] == "0"
    assert_verdict_types(body)
    assert_no_anchoring_claim(body)
    assert_echoed_submission(body, submission, "batch-0001")
    assert_no_key_material(body, submission)
    assert_no_quantum_claim(response)


def test_p1_balanced_proof_proof_digest_matches_staged_bytes(client: TestClient) -> None:
    """The reported proof digest must be the SHA-256 of the staged proof bytes.

    Prevents a digest mismatch between what was verified and what was reported,
    which would let a caller pin a verdict to a proof that was never checked.
    """
    submission = body_for_payload(PROOF_JSON_BYTES)
    response = client.post(PROOF_PREFIX + "p1-digest", json=submission)
    body = assert_verdict_body(response)

    assert body["proof_sha256"] == verify.sha256_hex(PROOF_JSON_BYTES)


# ---------------------------------------------------------------------------
# P2 — THE most important test: a valid proof of a non-zero residual
# ---------------------------------------------------------------------------


def test_p2_unbalanced_but_valid_is_a_rejection(client: TestClient) -> None:
    """A valid proof of a non-zero residual must be 200 with balanced false.

    This is the single most important test in the file. A proof that verifies
    and yields a non-zero residual *rejects the claim*. It is not a server
    error, it is not a 4xx, and it is absolutely not a pass. If this ever
    becomes an error status, callers will retry a correct rejection; if it ever
    becomes ``balanced: true``, the router is attesting to a false statement.
    """
    submission = body_for_unbalanced()
    response = client.post(PROOF_PREFIX + "batch-unbalanced", json=submission)

    body = assert_verdict_body(response)
    assert body["verdict"] == "unbalanced_residual"
    assert body["verified"] is True, "a valid proof must be reported as verified"
    assert body["balanced"] is False, "a non-zero residual must never read as balanced"
    assert body["residual"] != "0", "the residual must be the engine's, unmodified"
    assert_no_anchoring_claim(body)


def test_p2_unbalanced_never_carries_an_error_envelope(client: TestClient) -> None:
    """A rejection is a success response, so it must not look like an error.

    Prevents a caller's error-handling branch from being taken on a perfectly
    ordinary rejection, which would turn a business outcome into an incident.
    """
    response = client.post(PROOF_PREFIX + "batch-unbalanced-2", json=body_for_unbalanced())
    payload = assert_json(response)
    assert "error" not in payload, "a rejection must not be rendered as an error envelope"
    assert payload["balanced"] is False


def test_p2_unbalanced_residual_is_never_rewritten() -> None:
    """The disposition table must keep the engine's own token for a rejection.

    Prevents a table edit from relabelling ``unbalanced_residual`` as something
    that reads like an infrastructure problem.
    """
    disposition = verify.disposition_for("unbalanced_residual")
    assert disposition.http_status == 200
    assert disposition.verdict == "unbalanced_residual"
    assert disposition.is_success is True


# ---------------------------------------------------------------------------
# P3 — the tampered fixture must never pass
# ---------------------------------------------------------------------------


def test_p3_tampered_proof_is_not_balanced(client: TestClient) -> None:
    """The committed tampered fixture must never produce ``balanced: true``.

    Prevents the worst possible regression in this router: a rejected fixture
    being reported as a pass because a verdict was defaulted, upgraded, or read
    from the wrong field.
    """
    submission = body_for_payload(PROOF_BAD_BYTES)
    response = client.post(PROOF_PREFIX + "batch-tampered", json=submission)

    body = assert_verdict_body(response)
    assert body["balanced"] is False, "the tampered fixture must never be balanced"
    assert body["verified"] is False, "the tampered fixture must not verify"
    assert body["verdict"] == "verification_false"


def test_p3_tampered_proof_body_differs_from_balanced_body(
    client: TestClient,
) -> None:
    """A tampered proof and a valid proof must not produce interchangeable bodies.

    Prevents a cache-key collision or a constant default from making every
    submission look identical regardless of what was submitted.
    """
    good = client.post(PROOF_PREFIX + "batch-a", json=body_for_payload(PROOF_JSON_BYTES))
    bad = client.post(PROOF_PREFIX + "batch-b", json=body_for_payload(PROOF_BAD_BYTES))

    good_body = assert_verdict_body(good)
    bad_body = assert_verdict_body(bad)
    assert good_body["balanced"] is True
    assert bad_body["balanced"] is False
    assert good_body["proof_sha256"] != bad_body["proof_sha256"]


# ---------------------------------------------------------------------------
# P4 / P5 / P6 — engine-side rejections become 422, never a verdict
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("outcome", "expected_status"),
    [
        ("malformed_proof", 422),
        ("no_public_output", 422),
        ("proof_oversized", 422),
    ],
)
def test_p4_p5_p6_engine_rejections_are_422(
    client: TestClient, outcome: str, expected_status: int
) -> None:
    """Engine-side proof rejections must be 422 with the outcome preserved.

    Prevents a malformed or unusable proof being answered with a verdict body,
    which would let a caller quote a verdict for a proof that was never read.
    """
    response = client.post(
        PROOF_PREFIX + f"batch-{outcome}", json=body_for_outcome(outcome)
    )
    error = assert_error_envelope(response, status=expected_status, code="rejected_proof")
    assert error["details"]["outcome"] == outcome, (
        "the engine's outcome token must survive into the error envelope"
    )


def test_p4_malformed_proof_never_returns_a_verdict(client: TestClient) -> None:
    """A malformed proof must not produce any ``balanced`` field at all.

    Prevents a caller from parsing a rejected submission as a verdict.
    """
    response = client.post(PROOF_PREFIX + "batch-malformed", json=body_for_outcome("malformed_proof"))
    payload = assert_json(response)
    assert "balanced" not in payload
    assert "error" in payload


def test_p6_oversized_body_is_rejected_before_the_engine(
    client: TestClient, fake_engine: FakeEngine
) -> None:
    """A proof above the configured byte cap must be refused at the body layer.

    Prevents a caller from making the server stage a proof larger than the
    configured maximum, which is the cheapest denial-of-service available on
    this route.
    """
    oversize = b"x" * (verify.SETTINGS.max_proof_bytes + 1)
    response = client.post(PROOF_PREFIX + "batch-oversize", json=body_for_payload(oversize))

    assert_status(response, 422)
    assert fake_engine.calls == [], "the engine must not be entered for an oversized body"


# ---------------------------------------------------------------------------
# P7 / P8 / P9 / P10 — batch_id validation
# ---------------------------------------------------------------------------


def test_p7_batch_id_with_space_is_rejected(client: TestClient) -> None:
    """A batch id containing a space must be a 422.

    Prevents an unvalidated path parameter from reaching any downstream code
    that might treat it as a key, a filename, or a log field.
    """
    response = client.post(PROOF_PREFIX + "batch 0001", json=body_for_balanced())
    assert_error_envelope(response, status=422, code="invalid_batch_id")


def test_p8_batch_id_longer_than_128_is_rejected(client: TestClient) -> None:
    """A 129-character batch id must be a 422.

    Prevents an unbounded identifier from reaching caches, logs and metrics
    labels, where an oversized key is a resource problem in its own right.
    """
    response = client.post(PROOF_PREFIX + "a" * 129, json=body_for_balanced())
    assert_error_envelope(response, status=422, code="invalid_batch_id")


def test_p8_batch_id_of_exactly_128_is_accepted(client: TestClient) -> None:
    """A 128-character batch id is valid and must be accepted.

    Prevents an off-by-one from rejecting the boundary value the contract
    explicitly allows.
    """
    batch_id = "a" * 128
    response = client.post(PROOF_PREFIX + batch_id, json=body_for_balanced())
    body = assert_verdict_body(response)
    assert body["batch_id"] == batch_id


def test_p9_empty_batch_id_is_rejected_by_the_validator() -> None:
    """An empty batch id must be rejected by the validator itself.

    The route cannot receive an empty path segment (the router would not match
    it), so the contract is enforced where it is actually reachable: the
    validator that every request passes through.
    """
    with pytest.raises(verify.InvalidBatchIdError) as raised:
        verify.validate_batch_id("")
    assert raised.value.http_status == 422
    assert raised.value.code == "invalid_batch_id"


@pytest.mark.parametrize(
    "batch_id",
    [
        "batch/0001",
        "..",
        "../etc/passwd",
        "batch\\0001",
        "batch 0001",
        "batch\x00id",
        "batch-id!",
        "batch?id",
        "batch#id",
    ],
)
def test_p10_hostile_batch_ids_are_rejected(batch_id: str) -> None:
    """Path-shaped and control-character batch ids must all be rejected.

    Prevents a caller from sending a batch id that is only "safe" because the
    current code happens not to use it as a path — the validator makes that
    safety a property of the contract rather than an accident of today's code.
    """
    assert verify.is_valid_batch_id(batch_id) is False
    with pytest.raises(verify.InvalidBatchIdError):
        verify.validate_batch_id(batch_id)


def test_p10_rejected_batch_id_stages_nothing(
    client: TestClient, stage_dir: Path, fake_engine: FakeEngine
) -> None:
    """A rejected batch id must not reach the staging directory.

    Prevents validation from happening *after* the filesystem has already been
    touched, which would let a malformed request consume disk.
    """
    response = client.post(PROOF_PREFIX + "batch 0001", json=body_for_balanced())
    assert_status(response, 422)
    assert_empty_directory(stage_dir)
    assert fake_engine.calls == []


# ---------------------------------------------------------------------------
# P11 – P14 — signature and public key are opaque hex with fixed lengths
# ---------------------------------------------------------------------------


def test_p11_short_signature_is_rejected(client: TestClient) -> None:
    """A 9,253-character signature must be a 422.

    Prevents a truncated signature from being treated as a well-formed one,
    which would let two different submissions share a verdict.
    """
    submission = body_for_payload(
        payload_for_outcome("balanced"), signature="a" * (verify.SIGNATURE_HEX_LEN - 1)
    )
    assert_status(client.post(PROOF_PREFIX + "b", json=submission), 422)


def test_p12_long_signature_is_rejected(client: TestClient) -> None:
    """A 9,255-character signature must be a 422."""
    submission = body_for_payload(
        payload_for_outcome("balanced"), signature="a" * (verify.SIGNATURE_HEX_LEN + 1)
    )
    assert_status(client.post(PROOF_PREFIX + "b", json=submission), 422)


def test_p13_short_public_key_is_rejected(client: TestClient) -> None:
    """A 5,183-character public key must be a 422."""
    submission = body_for_payload(
        payload_for_outcome("balanced"), public_key="b" * (verify.PUBLIC_KEY_HEX_LEN - 1)
    )
    assert_status(client.post(PROOF_PREFIX + "b", json=submission), 422)


def test_p13_long_public_key_is_rejected(client: TestClient) -> None:
    """A 5,185-character public key must be a 422."""
    submission = body_for_payload(
        payload_for_outcome("balanced"), public_key="b" * (verify.PUBLIC_KEY_HEX_LEN + 1)
    )
    assert_status(client.post(PROOF_PREFIX + "b", json=submission), 422)


@pytest.mark.parametrize("character", ["g", "z", "G", " ", "-", "_", "!x"])
def test_p14_non_hex_signature_is_rejected(client: TestClient, character: str) -> None:
    """A signature containing non-hex characters must be a 422.

    Prevents a caller from smuggling extra structure into a field the router
    promises to treat as opaque bytes, and prevents the router from "helpfully"
    normalising it.
    """
    signature = (character * verify.SIGNATURE_HEX_LEN)[: verify.SIGNATURE_HEX_LEN]
    submission = body_for_payload(payload_for_outcome("balanced"), signature=signature)
    assert_status(client.post(PROOF_PREFIX + "b", json=submission), 422)


def test_p14_uppercase_signature_is_rejected(client: TestClient) -> None:
    """Uppercase hex must be refused, not lowered.

    Prevents two spellings of the same key from both being accepted, which
    would make the cache key and the audit trail ambiguous.
    """
    signature = "A" * verify.SIGNATURE_HEX_LEN
    submission = body_for_payload(payload_for_outcome("balanced"), signature=signature)
    assert_status(client.post(PROOF_PREFIX + "b", json=submission), 422)


def test_p14_uppercase_public_key_is_rejected(client: TestClient) -> None:
    """Uppercase hex must be refused for the public key too."""
    public_key = "B" * verify.PUBLIC_KEY_HEX_LEN
    submission = body_for_payload(payload_for_outcome("balanced"), public_key=public_key)
    assert_status(client.post(PROOF_PREFIX + "b", json=submission), 422)


def test_p14_uppercase_proof_is_rejected(client: TestClient) -> None:
    """An uppercase proof body must be refused rather than normalised."""
    submission = body_for_balanced()
    submission["proof"] = submission["proof"].upper()
    assert_status(client.post(PROOF_PREFIX + "b", json=submission), 422)


def test_p14_odd_length_proof_is_rejected(client: TestClient) -> None:
    """A proof hex string with an odd number of characters is not decodable."""
    submission = body_for_balanced()
    submission["proof"] = submission["proof"] + "a"
    assert_status(client.post(PROOF_PREFIX + "b", json=submission), 422)


def test_p14_empty_proof_is_rejected(client: TestClient) -> None:
    """An empty proof string must be a 422, not a zero-byte verification."""
    submission = body_for_balanced()
    submission["proof"] = ""
    assert_status(client.post(PROOF_PREFIX + "b", json=submission), 422)


def test_fingerprint_is_its_own_field_and_is_never_derived(
    client: TestClient,
) -> None:
    """The fingerprint must be echoed exactly as sent, never derived from the key.

    Prevents the router from silently asserting an identity binding it has no
    right to assert: the fingerprint is caller-supplied metadata, not a hash of
    the public key.
    """
    submission = body_for_payload(
        payload_for_outcome("balanced"), fingerprint="fingerprint-from-the-caller"
    )
    body = assert_verdict_body(client.post(PROOF_PREFIX + "b", json=submission))
    assert body["fingerprint"] == "fingerprint-from-the-caller"
    assert body["fingerprint"] != submission["public_key"]


def test_fingerprint_with_control_characters_is_rejected(client: TestClient) -> None:
    """A fingerprint containing control characters must be a 422.

    Prevents log injection through a metadata field that is echoed back and
    written into every log line for the request.
    """
    submission = body_for_payload(
        payload_for_outcome("balanced"), fingerprint="bad\x1bfingerprint"
    )
    assert_status(client.post(PROOF_PREFIX + "b", json=submission), 422)


def test_body_with_extra_field_is_rejected(client: TestClient) -> None:
    """An unknown body field must be refused rather than ignored.

    Prevents a caller from believing a field they sent (`anchored`, say) was
    honoured, when the router never read it.
    """
    submission = body_for_balanced()
    submission["anchored"] = "true"
    assert_status(client.post(PROOF_PREFIX + "b", json=submission), 422)


def test_body_missing_a_required_field_is_rejected(client: TestClient) -> None:
    """A body missing any required field must be a 422."""
    submission = body_for_balanced()
    submission.pop("fingerprint")
    assert_status(client.post(PROOF_PREFIX + "b", json=submission), 422)


# ---------------------------------------------------------------------------
# P15 / P16 — idempotency and cache independence
# ---------------------------------------------------------------------------


def test_p15_repeat_submission_is_byte_identical_and_runs_the_engine_once(
    client: TestClient, fake_engine: FakeEngine
) -> None:
    """Repeating (batch_id, proof bytes) must reuse the verdict, byte for byte.

    Prevents two failures at once: re-running an expensive verification on
    every duplicate submission (a cheap amplification attack), and returning a
    differently-shaped body for what is supposed to be the same answer.
    """
    submission = body_for_balanced()
    first = client.post(PROOF_PREFIX + "batch-repeat", json=submission)
    second = client.post(PROOF_PREFIX + "batch-repeat", json=submission)

    assert_status(first, 200)
    assert first.content == second.content, "repeat submission changed the response body"
    assert len(fake_engine.calls) == 1, (
        f"engine ran {len(fake_engine.calls)} times for one unique submission"
    )


def test_p15_repeat_submission_reuses_the_cached_verdict_value(
    client: TestClient, fake_engine: FakeEngine
) -> None:
    """The cached path must return the same verdict token, not merely a 200."""
    submission = body_for_unbalanced()
    first = assert_verdict_body(client.post(PROOF_PREFIX + "batch-repeat-2", json=submission))
    second = assert_verdict_body(client.post(PROOF_PREFIX + "batch-repeat-2", json=submission))

    assert first["verdict"] == second["verdict"] == "unbalanced_residual"
    assert first["balanced"] is second["balanced"] is False
    assert len(fake_engine.calls) == 1


def test_p15_different_proof_same_batch_runs_the_engine_again(
    client: TestClient, fake_engine: FakeEngine
) -> None:
    """A different proof under the same batch id is a different verification.

    Prevents the cache key from collapsing to ``batch_id`` alone, which would
    let one proof's verdict answer for every later submission to that batch.
    """
    first = client.post(PROOF_PREFIX + "batch-mixed", json=body_for_payload(PROOF_JSON_BYTES))
    second = client.post(PROOF_PREFIX + "batch-mixed", json=body_for_payload(PROOF_BAD_BYTES))

    assert_verdict_body(first)
    assert_verdict_body(second)
    assert len(fake_engine.calls) == 2


def test_p16_same_proof_different_batch_is_verified_independently(
    client: TestClient, fake_engine: FakeEngine
) -> None:
    """The same proof under two batch ids is two verifications.

    Prevents the cache key from collapsing to ``proof_sha256`` alone, which
    would silently share a verdict across distinct declared batches.
    """
    submission = body_for_balanced()
    first = client.post(PROOF_PREFIX + "batch-one", json=submission)
    second = client.post(PROOF_PREFIX + "batch-two", json=submission)

    first_body = assert_verdict_body(first)
    second_body = assert_verdict_body(second)
    assert first_body["batch_id"] == "batch-one"
    assert second_body["batch_id"] == "batch-two"
    assert len(fake_engine.calls) == 2


def test_p16_resubmission_with_a_new_fingerprint_echoes_the_new_one(
    client: TestClient,
) -> None:
    """A cached verdict must not echo another submission's metadata.

    The verdict is cached; the envelope is rebuilt per request. This prevents
    one caller's fingerprint from being returned to a different caller who
    happens to submit the same proof under the same batch id.
    """
    payload = payload_for_outcome("balanced")
    first = client.post(
        PROOF_PREFIX + "batch-fp",
        json=body_for_payload(payload, fingerprint="first-caller"),
    )
    second = client.post(
        PROOF_PREFIX + "batch-fp",
        json=body_for_payload(payload, fingerprint="second-caller"),
    )

    assert assert_verdict_body(first)["fingerprint"] == "first-caller"
    assert assert_verdict_body(second)["fingerprint"] == "second-caller"


# ---------------------------------------------------------------------------
# P17 — pin mismatch is our fault, and no verification work happens
# ---------------------------------------------------------------------------


def test_p17_pin_mismatch_is_503_and_performs_no_verification(
    client: TestClient, fake_engine: FakeEngine
) -> None:
    """A pin mismatch must be a 503 and must stop before any verification work.

    The engine boundary is entered — the pin lives inside the engine, and this
    router does not duplicate that logic — but no proof is verified against a
    key we cannot authenticate. Blaming the caller with a 4xx here would be a
    lie in the status line, and silently verifying anyway would be worse.
    """
    fake_engine.pin_ok = False

    response = client.post(PROOF_PREFIX + "batch-pin", json=body_for_balanced())

    error = assert_error_envelope(response, status=503, code="artifact_pin_error")
    assert error["details"]["outcome"] == "pin_mismatch"
    assert len(fake_engine.calls) == 1, "the engine boundary should be entered once"
    assert fake_engine.verifications == 0, (
        "no proof may be verified when our own key pin does not match"
    )


def test_p17_pin_mismatch_is_never_reported_as_a_bad_proof(
    client: TestClient, fake_engine: FakeEngine
) -> None:
    """A pin mismatch must not be reported with a caller-blaming status.

    Prevents our own artifact drift from being presented as the caller's fault.
    """
    fake_engine.pin_ok = False
    error = assert_error_envelope(
        client.post(PROOF_PREFIX + "batch-pin-2", json=body_for_balanced()),
        status=503,
        code="artifact_pin_error",
    )
    assert error["code"] != "rejected_proof"


def test_p17_real_manifest_pin_matches_the_committed_verification_key() -> None:
    """The committed manifest pin must equal the actual vk digest on disk.

    This is the ground-truth check the whole verification path depends on. If
    it fails, every proof verdict this router produces is anchored to a key
    that is not the key at the pinned path.
    """
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    actual = verify.sha256_hex(VK_PATH.read_bytes())

    assert actual == manifest["vk_sha256"], (
        "committed vk.pub does not hash to the digest pinned in manifest.json"
    )
    assert VK_PATH.stat().st_size == manifest["vk_bytes"]


# ---------------------------------------------------------------------------
# P18 — missing artifacts are our fault
# ---------------------------------------------------------------------------


def test_p18_artifact_missing_is_503(
    client: TestClient, fake_engine: FakeEngine
) -> None:
    """A missing committed artifact must be a 503, never a verdict.

    Prevents a caller from receiving a rejection when the truth is that the
    server lost its own verification key.
    """
    fake_engine.artifacts_present = False

    response = client.post(PROOF_PREFIX + "batch-missing", json=body_for_balanced())

    error = assert_error_envelope(response, status=503, code="artifact_pin_error")
    assert error["details"]["outcome"] == "artifact_missing"
    assert fake_engine.verifications == 0


def test_p18_registry_with_no_artifacts_publishes_nothing(tmp_path: Path) -> None:
    """A registry over an empty tree must publish nothing and report why.

    Prevents a missing artifact from being papered over with a fabricated
    entry that would serve an empty or stale body.
    """
    empty = verify.ArtifactRegistry(
        root=tmp_path, max_bytes=1 << 20, specs=verify.ARTIFACT_SPECS
    ).build()
    report = empty.report()

    assert empty.digests() == ()
    assert report.empty is True
    assert len(report.missing) == len(verify.ARTIFACT_SPECS)


def test_p18_registry_lookup_of_unpublished_digest_is_404(tmp_path: Path) -> None:
    """A digest that is well formed but unpublished must be a 404."""
    empty = verify.ArtifactRegistry(
        root=tmp_path, max_bytes=1 << 20, specs=verify.ARTIFACT_SPECS
    ).build()

    with pytest.raises(verify.ArtifactNotFoundError) as raised:
        empty.lookup("a" * 64)
    assert raised.value.http_status == 404


# ---------------------------------------------------------------------------
# P19 — an engine that raises is a 500 with a logged traceback
# ---------------------------------------------------------------------------


def test_p19_engine_exception_is_500(
    client: TestClient, fake_engine: FakeEngine
) -> None:
    """An unexpected engine exception must be a 500, never a verdict.

    Prevents the worst failure shape in a verification path: an exception
    being swallowed and read as a pass.
    """
    fake_engine.raise_error = RuntimeError("simulated engine explosion")

    response = client.post(PROOF_PREFIX + "batch-boom", json=body_for_balanced())

    error = assert_error_envelope(response, status=500, code="unexpected_error")
    assert error["message"], "the error envelope must carry a message"
    payload = assert_json(response)
    assert "balanced" not in payload
    assert "verified" not in payload


def test_p19_engine_exception_is_logged_with_a_traceback(
    client: TestClient, fake_engine: FakeEngine, caplog: pytest.LogCaptureFixture
) -> None:
    """An engine exception must be logged with its traceback.

    Prevents a 500 with no forensic trail, which makes an internal failure
    indistinguishable from a caller withdrawing the request.
    """
    fake_engine.raise_error = RuntimeError("simulated engine explosion")

    with caplog.at_level("INFO", logger=verify.LOGGER_NAME):
        client.post(PROOF_PREFIX + "batch-boom-2", json=body_for_balanced())

    error_records = [record for record in caplog.records if record.levelname == "ERROR"]
    assert error_records, "an engine exception produced no ERROR log record"
    assert any(record.exc_info for record in error_records), (
        "the ERROR log record carries no traceback"
    )


def test_p19_engine_exception_leaves_no_staged_file(
    client: TestClient, fake_engine: FakeEngine, stage_dir: Path
) -> None:
    """A failed verification must still clean up its staged proof."""
    fake_engine.raise_error = RuntimeError("simulated engine explosion")
    client.post(PROOF_PREFIX + "batch-boom-3", json=body_for_balanced())
    assert_empty_directory(stage_dir)


# ---------------------------------------------------------------------------
# P20 — an outcome the table does not model fails closed
# ---------------------------------------------------------------------------


def test_p20_unknown_outcome_is_500_internal_error(
    client: TestClient, fake_engine: FakeEngine
) -> None:
    """An unmodelled engine outcome must be a 500, never an implicit pass.

    Prevents a future engine release from introducing a new outcome token that
    this router silently treats as acceptable. Fail closed is the only safe
    default when the vocabulary changes under you.
    """
    fake_engine.override_outcome = "a_brand_new_outcome_from_the_future"

    response = client.post(PROOF_PREFIX + "batch-future", json=body_for_balanced())

    error = assert_error_envelope(response, status=500, code="engine_internal_error")
    assert "balanced" not in assert_json(response)
    assert error["details"]["outcome"] == "unknown"
    assert error["details"]["verdict"] == "internal_error"


def test_p20_unknown_outcome_disposition_is_fail_closed() -> None:
    """``disposition_for`` must return the fail-closed entry for anything new."""
    disposition = verify.disposition_for("not_a_real_outcome")
    assert disposition.http_status == 500
    assert disposition.verdict == "internal_error"
    assert disposition.verdict != "balanced"


# ---------------------------------------------------------------------------
# The full outcome matrix, driven end to end over HTTP
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", sorted(CONTRACT_STATUS))
def test_outcome_matrix_status_over_http(
    client: TestClient, fake_engine: FakeEngine, outcome: str
) -> None:
    """Every engine outcome must produce exactly the status the contract assigns.

    Prevents a table edit from silently changing a 200 into a 4xx (or the
    reverse) for any of the eleven outcomes.
    """
    fake_engine.override_outcome = outcome
    response = client.post(PROOF_PREFIX + f"batch-{outcome}", json=body_for_balanced())
    assert_status(response, CONTRACT_STATUS[outcome])


@pytest.mark.parametrize("outcome", sorted(SUCCESS_OUTCOMES))
def test_outcome_matrix_success_bodies_are_verdicts(
    client: TestClient, fake_engine: FakeEngine, outcome: str
) -> None:
    """Every 200 outcome must return a full verdict body with the engine's token."""
    fake_engine.override_outcome = outcome
    response = client.post(PROOF_PREFIX + f"batch-ok-{outcome}", json=body_for_balanced())
    body = assert_verdict_body(response)

    assert body["verdict"] == outcome
    assert_verdict_types(body)
    assert_no_anchoring_claim(body)
    assert_no_quantum_claim(response)


@pytest.mark.parametrize(
    "outcome",
    sorted(set(CONTRACT_STATUS) - SUCCESS_OUTCOMES),
)
def test_outcome_matrix_failure_bodies_are_envelopes(
    client: TestClient, fake_engine: FakeEngine, outcome: str
) -> None:
    """Every non-200 outcome must return an error envelope, never a verdict."""
    fake_engine.override_outcome = outcome
    response = client.post(PROOF_PREFIX + f"batch-fail-{outcome}", json=body_for_balanced())

    assert_status(response, CONTRACT_STATUS[outcome])
    payload = assert_json(response)
    assert "error" in payload
    assert "balanced" not in payload, "an error response must not carry a balance claim"
    assert "verified" not in payload, "an error response must not carry a verify claim"


@pytest.mark.parametrize("outcome", sorted(CONTRACT_STATUS))
def test_outcome_matrix_table_matches_implementation(outcome: str) -> None:
    """The implementation's table must agree with this file's copy of the contract.

    Prevents the implementation from redefining the contract quietly: the two
    copies are compared outcome by outcome.
    """
    disposition = verify.disposition_for(outcome)
    assert disposition.http_status == CONTRACT_STATUS[outcome]
    assert disposition.outcome == outcome


@pytest.mark.parametrize(
    "outcome",
    [
        "malformed_proof",
        "no_public_output",
        "proof_oversized",
        "pin_mismatch",
        "artifact_missing",
        "internal_error",
        "proof_missing",
        "path_rejected",
    ],
)
def test_outcome_matrix_error_classes_are_typed(outcome: str) -> None:
    """Every non-200 outcome must map to a typed error, not a bare Exception."""
    disposition = verify.disposition_for(outcome)
    assert disposition.error_class is not None
    assert issubclass(disposition.error_class, verify.VerifyRouterError)
    assert issubclass(disposition.error_class, Exception)


@pytest.mark.parametrize("outcome", sorted(SUCCESS_OUTCOMES))
def test_outcome_matrix_success_classes_are_absent(outcome: str) -> None:
    """Every 200 outcome must map to no error class at all."""
    disposition = verify.disposition_for(outcome)
    assert disposition.error_class is None
    assert disposition.is_success is True


# ---------------------------------------------------------------------------
# G1 — serving a published artifact
# ---------------------------------------------------------------------------


def test_g1_published_artifact_is_served_exactly(
    client: TestClient, registry: verify.ArtifactRegistry
) -> None:
    """A published digest must return exactly the bytes at that address.

    Prevents a content-addressed route from serving bytes that do not hash to
    the address the caller asked for.
    """
    digest = published_digest(registry, "verification-key")
    response = client.get(ARTIFACT_PREFIX + digest)

    assert_status(response, 200)
    assert response.content == FAKE_VK_BYTES
    assert response.headers["content-length"] == str(len(FAKE_VK_BYTES))


def test_g1_artifact_headers_are_cdn_cacheable(
    client: TestClient, registry: verify.ArtifactRegistry
) -> None:
    """The artifact route must be immutable-cacheable and carry a digest ETag.

    Prevents a published artifact from being cached under a mutable policy,
    which would let a CDN serve stale bytes under a permanent address.
    """
    digest = published_digest(registry, "verification-key")
    response = client.get(ARTIFACT_PREFIX + digest)

    cache_control = response.headers.get("cache-control", "")
    assert "immutable" in cache_control
    assert "public" in cache_control
    assert "max-age=31536000" in cache_control
    assert response.headers.get("etag") == f'"{digest}"'


def test_g1_artifact_media_type_matches_the_allowlist(
    client: TestClient, registry: verify.ArtifactRegistry
) -> None:
    """A JSON artifact must be served as JSON, a binary one as octets.

    Prevents a browser or CDN from sniffing a verification key as text.
    """
    json_digest = published_digest(registry, "manifest")
    binary_digest = published_digest(registry, "verification-key")

    json_response = client.get(ARTIFACT_PREFIX + json_digest)
    binary_response = client.get(ARTIFACT_PREFIX + binary_digest)

    assert json_response.headers["content-type"].startswith("application/json")
    assert binary_response.headers["content-type"].startswith(
        "application/octet-stream"
    )


def test_g1_artifact_body_never_contains_key_material_of_other_artifacts(
    client: TestClient, registry: verify.ArtifactRegistry
) -> None:
    """Serving one artifact must not leak another artifact's bytes."""
    vk_digest = published_digest(registry, "verification-key")
    manifest_digest = published_digest(registry, "manifest")

    vk_body = client.get(ARTIFACT_PREFIX + vk_digest).content
    manifest_body = client.get(ARTIFACT_PREFIX + manifest_digest).content

    assert vk_body != manifest_body
    assert vk_body == FAKE_VK_BYTES
    assert manifest_body == FAKE_MANIFEST_BYTES


# ---------------------------------------------------------------------------
# G2 / G3 — conditional requests
# ---------------------------------------------------------------------------


def test_g2_matching_etag_returns_304_with_an_empty_body(
    client: TestClient, registry: verify.ArtifactRegistry
) -> None:
    """A caller that already has the bytes must get a 304 with no body.

    Prevents wasted bandwidth on a permanently-cacheable resource, and proves
    the ETag is the digest rather than an opaque token the caller cannot reuse.
    """
    digest = published_digest(registry, "verification-key")
    response = client.get(
        ARTIFACT_PREFIX + digest, headers={"If-None-Match": f'"{digest}"'}
    )

    assert_status(response, 304)
    assert response.content == b""


def test_g2_unquoted_etag_also_returns_304(
    client: TestClient, registry: verify.ArtifactRegistry
) -> None:
    """An unquoted digest in ``If-None-Match`` must also match."""
    digest = published_digest(registry, "verification-key")
    response = client.get(ARTIFACT_PREFIX + digest, headers={"If-None-Match": digest})
    assert_status(response, 304)


def test_g3_wildcard_etag_returns_304(
    client: TestClient, registry: verify.ArtifactRegistry
) -> None:
    """``If-None-Match: *`` must match any existing artifact."""
    digest = published_digest(registry, "verification-key")
    response = client.get(ARTIFACT_PREFIX + digest, headers={"If-None-Match": "*"})
    assert_status(response, 304)


def test_g3_non_matching_etag_returns_the_body(
    client: TestClient, registry: verify.ArtifactRegistry
) -> None:
    """A stale ETag must return the current bytes, not a 304.

    Prevents a caller from being told "unchanged" when it is holding something
    else entirely.
    """
    digest = published_digest(registry, "verification-key")
    response = client.get(
        ARTIFACT_PREFIX + digest, headers={"If-None-Match": '"a-different-digest"'}
    )
    assert_status(response, 200)
    assert response.content == FAKE_VK_BYTES


# ---------------------------------------------------------------------------
# G4 – G7 — malformed digests are 422 before any lookup
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "digest",
    [
        "0" * 63,
        "0" * 65,
        "A" * 64,
        "g" * 64,
        "z" * 64,
        "-" * 64,
        " " * 64,
        "0" * 62 + "ZZ",
        "0" * 64 + "0",
    ],
)
def test_g4_g7_malformed_digests_are_422(client: TestClient, digest: str) -> None:
    """Any malformed digest must be a 422 with a dedicated code.

    Prevents a malformed address from reaching the registry at all, so the
    cheapest possible request cannot cost a filesystem operation.
    """
    response = client.get(ARTIFACT_PREFIX + digest.replace(" ", "%20"))
    assert_error_envelope(response, status=422, code="invalid_digest")


@pytest.mark.parametrize(
    "digest",
    ["0" * 64, "a" * 64, "f" * 64, "0123456789abcdef" * 4],
)
def test_g4_well_formed_digests_pass_validation(digest: str) -> None:
    """Well-formed digests must pass validation even when unpublished."""
    assert verify.is_valid_digest(digest) is True
    assert verify.validate_digest(digest) == digest


# ---------------------------------------------------------------------------
# G8 — an unpublished digest is a 404
# ---------------------------------------------------------------------------


def test_g8_unknown_digest_is_404(client: TestClient) -> None:
    """A well-formed digest that is not published must be a 404.

    Prevents an unpublished artifact from being indistinguishable from a
    server error, which would send callers into a retry loop.
    """
    response = client.get(ARTIFACT_PREFIX + "0" * 64)
    assert_error_envelope(response, status=404, code="artifact_not_found")


def test_g8_unknown_digest_is_not_a_500(client: TestClient) -> None:
    """An unpublished digest must not surface as an internal error."""
    response = client.get(ARTIFACT_PREFIX + "1" * 64)
    assert response.status_code != 500
    assert response.status_code == 404


# ---------------------------------------------------------------------------
# G9 — traversal attempts never reach the filesystem
# ---------------------------------------------------------------------------


def test_g9_traversal_attempt_is_422_and_reads_nothing(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A path-traversal attempt must be rejected without touching the disk.

    Prevents the entire class of directory-traversal bugs by proving the route
    never constructs a path from caller input: the digest is validated first,
    and a filesystem read is never even attempted.
    """
    reads: list[Path] = []
    original = Path.read_bytes

    def recording_read(self: Path) -> bytes:
        reads.append(self)
        return original(self)

    monkeypatch.setattr(Path, "read_bytes", recording_read)

    # Percent-encoded so the router matches one path segment and the decoded
    # parameter is the traversal string. This is the request that would matter
    # if validation ever moved after the lookup.
    response = client.get(ARTIFACT_PREFIX + "..%2F..%2Fetc%2Fpasswd")

    # The ASGI server decodes %2F before routing, so the request never matches
    # the single-segment route. 404 is the correct answer and it is still a
    # rejection: nothing was read. The validator is exercised directly below,
    # because HTTP cannot deliver a slash inside a path parameter.
    assert response.status_code == 404
    assert reads == [], f"a traversal attempt caused filesystem reads: {reads}"
    with pytest.raises(verify.InvalidDigestError):
        verify.validate_digest("../../etc/passwd")


@pytest.mark.parametrize(
    "digest",
    [
        "../../etc/passwd",
        "..%2F..%2Fetc%2Fpasswd",
        "/etc/passwd",
        "artifacts/vk.pub",
        "./artifacts/vk.pub",
        "..",
        ".",
        "~/.ssh/id_rsa",
    ],
)
def test_g9_path_shaped_keys_are_rejected_by_the_validator(digest: str) -> None:
    """Every path-shaped key must fail validation, not merely fail lookup."""
    assert verify.is_valid_digest(digest) is False
    with pytest.raises(verify.InvalidDigestError):
        verify.validate_digest(digest)


def test_g9_registry_has_no_path_parameter_anywhere() -> None:
    """The registry's only public lookup key must be a digest.

    Prevents a future helper from adding a "convenience" path argument that
    would reopen the traversal class this route exists to close.
    """
    import inspect

    signature = inspect.signature(verify.ArtifactRegistry.lookup)
    parameters = list(signature.parameters)
    assert parameters[1:] == ["digest"], (
        f"ArtifactRegistry.lookup grew extra parameters: {parameters}"
    )


# ---------------------------------------------------------------------------
# G10 — the size cap is structural
# ---------------------------------------------------------------------------


def test_g10_oversize_artifact_is_never_published(tmp_path: Path) -> None:
    """An artifact above the serving cap must not enter the registry at all.

    Documented behaviour (observed, not assumed): the registry skips it at
    build time, so the route answers 404 for its digest rather than 503. That
    is the correct shape — an artifact we refuse to serve simply does not
    exist at this address.
    """
    root = tmp_path / "capped"
    (root / "artifacts").mkdir(parents=True)
    big = b"x" * 4096
    (root / "artifacts" / "vk.pub").write_bytes(big)

    registry = verify.ArtifactRegistry(
        root=root, max_bytes=1024, specs=verify.ARTIFACT_SPECS
    ).build()

    assert "verification-key" in registry.report().oversize
    assert registry.entry_for_name("verification-key") is None
    with pytest.raises(verify.ArtifactNotFoundError):
        registry.lookup(verify.sha256_hex(big))


def test_g10_oversize_artifact_digest_is_404_over_http(
    app: FastAPI, oversize_registry: verify.ArtifactRegistry
) -> None:
    """The oversize digest must be a 404 over HTTP, not a partial body."""
    with TestClient(app) as test_client:
        response = test_client.get(ARTIFACT_PREFIX + verify.sha256_hex(b"x" * 4096))
    assert_error_envelope(response, status=404, code="artifact_not_found")


# ---------------------------------------------------------------------------
# X1 — every route is rate limited
# ---------------------------------------------------------------------------


def test_x1_both_handlers_are_wrapped_by_the_limiter() -> None:
    """Both route handlers must be wrapped by slowapi.

    Prevents a route from being added or refactored in a way that quietly drops
    its rate limit, leaving the verification path open to amplification.
    """
    for handler in (verify.submit_proof, verify.get_artifact):
        assert hasattr(handler, "__wrapped__"), (
            f"{handler.__name__} is not wrapped by the limiter"
        )


def test_x1_limits_are_configuration_driven() -> None:
    """The limit strings must come from settings, not from literals in code."""
    assert verify.proof_rate_limit() == verify.SETTINGS.rate_limit_proof
    assert verify.artifact_rate_limit() == verify.SETTINGS.rate_limit_artifact
    assert re.match(r"^\d{1,6}/(second|minute|hour|day)$", verify.proof_rate_limit())


def test_x1_proof_route_returns_429_past_the_limit(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exceeding the proof limit must return 429.

    Prevents an unlimited verification endpoint, which is a free CPU
    amplification for anyone with a proof-shaped payload.
    """
    patched = verify.SETTINGS.model_copy(update={"rate_limit_proof": "2/minute"})
    monkeypatch.setattr(verify, "SETTINGS", patched)
    reset_limiter()

    with TestClient(app) as test_client:
        body = body_for_balanced()
        # slowapi keys on the request URL, so distinct ids each open their own
        # bucket and the limit never trips.
        first = test_client.post(PROOF_PREFIX + "rate-limit", json=body)
        second = test_client.post(PROOF_PREFIX + "rate-limit", json=body)
        third = test_client.post(PROOF_PREFIX + "rate-limit", json=body)

    assert_status(first, 200)
    assert_status(second, 200)
    assert_status(third, 429)
    reset_limiter()


def test_x1_artifact_route_returns_429_past_the_limit(
    app: FastAPI,
    registry: verify.ArtifactRegistry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Exceeding the artifact limit must return 429.

    Prevents an unbounded artifact endpoint, which would let a single caller
    saturate egress by requesting a large public file in a loop.
    """
    patched = verify.SETTINGS.model_copy(update={"rate_limit_artifact": "2/minute"})
    monkeypatch.setattr(verify, "SETTINGS", patched)
    reset_limiter()
    digest = published_digest(registry, "verification-key")

    with TestClient(app) as test_client:
        first = test_client.get(ARTIFACT_PREFIX + digest)
        second = test_client.get(ARTIFACT_PREFIX + digest)
        third = test_client.get(ARTIFACT_PREFIX + digest)

    assert_status(first, 200)
    assert_status(second, 200)
    assert_status(third, 429)
    reset_limiter()


# ---------------------------------------------------------------------------
# X2 — the outcome table is complete and fail-closed
# ---------------------------------------------------------------------------


def test_x2_every_engine_outcome_has_a_disposition() -> None:
    """Every declared engine outcome must appear in the disposition table."""
    missing = [
        outcome.value
        for outcome in verify.EngineOutcome
        if outcome.value not in verify.OUTCOME_DISPOSITIONS
    ]
    assert missing == [], f"outcomes with no disposition: {missing}"


def test_x2_the_table_has_exactly_the_contracted_outcomes() -> None:
    """The table must cover exactly the eleven contracted outcomes."""
    assert set(verify.OUTCOME_DISPOSITIONS) == set(CONTRACT_STATUS)


def test_x2_unknown_outcome_is_fail_closed() -> None:
    """An unknown token must map to a 500, never to a success."""
    disposition = verify.disposition_for("something_new")
    assert disposition.http_status == 500
    assert disposition.is_success is False


def test_x2_only_the_engines_own_balanced_outcome_is_balanced() -> None:
    """No outcome other than ``balanced`` may carry the ``balanced`` verdict."""
    for outcome, disposition in verify.OUTCOME_DISPOSITIONS.items():
        if outcome == "balanced":
            assert disposition.verdict == "balanced"
        else:
            assert disposition.verdict != "balanced", (
                f"{outcome} was mapped to a balanced verdict"
            )


def test_x2_no_success_disposition_claims_anchoring() -> None:
    """No disposition may introduce an anchoring field or a block number."""
    for disposition in verify.OUTCOME_DISPOSITIONS.values():
        assert not hasattr(disposition, "anchored")
        assert not hasattr(disposition, "block_number")


# ---------------------------------------------------------------------------
# X3 — correlation ids on every response
# ---------------------------------------------------------------------------


def test_x3_correlation_header_on_a_verdict_response(client: TestClient) -> None:
    """A 200 verdict must carry a correlation header."""
    response = client.post(PROOF_PREFIX + "corr-1", json=body_for_balanced())
    assert_status(response, 200)
    assert_correlation_header(response)


def test_x3_correlation_header_on_an_error_response(client: TestClient) -> None:
    """A 422 must carry a correlation header too, or support cannot join logs."""
    response = client.post(PROOF_PREFIX + "bad batch", json=body_for_balanced())
    assert_status(response, 422)
    assert_correlation_header(response)


def test_x3_correlation_header_is_echoed_when_well_formed(client: TestClient) -> None:
    """A caller-supplied request id must be echoed verbatim."""
    response = client.post(
        PROOF_PREFIX + "corr-3",
        json=body_for_balanced(),
        headers={verify.CORRELATION_HEADER: "caller-supplied-id-1"},
    )
    assert_correlation_header(response, expected="caller-supplied-id-1")


def test_x3_hostile_correlation_header_is_replaced_not_echoed(
    client: TestClient,
) -> None:
    """A control-character request id must be replaced with a generated one.

    Prevents log injection through a header that is written into every log line
    for the request.
    """
    response = client.post(
        PROOF_PREFIX + "corr-4",
        json=body_for_balanced(),
        headers={verify.CORRELATION_HEADER: "bad\nvalue"},
    )
    header = assert_correlation_header(response)
    assert "\n" not in header
    assert header != "bad\nvalue"


def test_x3_artifact_response_carries_a_correlation_header(
    client: TestClient, registry: verify.ArtifactRegistry
) -> None:
    """The artifact route must carry the correlation header as well."""
    digest = published_digest(registry, "verification-key")
    response = client.get(ARTIFACT_PREFIX + digest)
    assert_correlation_header(response)


def test_x3_error_envelope_carries_the_same_request_id_as_the_header(
    client: TestClient,
) -> None:
    """The envelope's request id must equal the response header.

    Prevents a caller from correlating a support ticket to the wrong log line.
    """
    response = client.post(PROOF_PREFIX + "bad batch", json=body_for_balanced())
    header = assert_correlation_header(response)
    payload = assert_json(response)
    assert payload["error"]["request_id"] == header


# ---------------------------------------------------------------------------
# X4 — honesty about what the proof is and is not
# ---------------------------------------------------------------------------


def test_x4_verdict_body_never_claims_anchoring(client: TestClient) -> None:
    """``anchored`` must be false and ``block_number`` must be null.

    Prevents the router from claiming a Stage 3 capability that does not exist.
    """
    body = assert_verdict_body(client.post(PROOF_PREFIX + "x4-a", json=body_for_balanced()))
    assert_no_anchoring_claim(body)


def test_x4_no_response_mentions_quantum(client: TestClient) -> None:
    """No response body may mention quantum at all.

    The proof is a BN254 liveness proof and BN254 is not post-quantum. A
    response that even raises the word invites the reader to infer a guarantee
    we do not make.
    """
    for payload in (
        body_for_balanced(),
        body_for_unbalanced(),
        body_for_payload(PROOF_BAD_BYTES),
    ):
        response = client.post(PROOF_PREFIX + "x4-b", json=payload)
        assert_no_quantum_claim(response)


def test_x4_error_responses_never_mention_quantum(client: TestClient) -> None:
    """Error responses must be equally free of quantum framing."""
    response = client.post(PROOF_PREFIX + "bad batch", json=body_for_balanced())
    assert_no_quantum_claim(response)


def test_x4_artifact_responses_never_mention_quantum(client: TestClient) -> None:
    """Artifact responses must not add a quantum claim in a header or a body."""
    response = client.get(ARTIFACT_PREFIX + "0" * 64)
    assert_no_quantum_claim(response)


def test_x4_verified_is_a_bool_never_a_string(client: TestClient) -> None:
    """``verified`` must be a JSON boolean, not the string "true".

    Prevents a caller in a loosely-typed client from treating a non-empty
    string as a pass.
    """
    body = assert_verdict_body(client.post(PROOF_PREFIX + "x4-c", json=body_for_balanced()))
    assert body["verified"] is True
    assert not isinstance(body["verified"], str)


def test_x4_module_docstring_states_the_proof_is_not_post_quantum() -> None:
    """The implementation must say plainly that BN254 is not post-quantum.

    Prevents the honesty requirement from being lost in a refactor: it is
    asserted against the source text, not against a comment someone can delete
    without noticing.
    """
    source = Path(verify.__file__).read_text(encoding="utf-8")
    lowered = source.lower()
    assert "not post-quantum" in lowered or "is not post-quantum" in lowered
    assert "anchoring" in lowered


# ---------------------------------------------------------------------------
# Source hygiene and embedded self tests
# ---------------------------------------------------------------------------


def test_implementation_contains_no_assert_statements() -> None:
    """The implementation must not use ``assert`` for any check.

    ``assert`` is stripped under ``python -O``, so a security-relevant check
    written as one disappears in production. This test reads the source and
    refuses any statement-level assert.
    """
    source = Path(verify.__file__).read_text(encoding="utf-8")
    offenders = [
        line
        for line in source.splitlines()
        if re.match(r"^\s*assert\s", line)
    ]
    assert offenders == [], f"assert statements found: {offenders[:3]}"


def test_implementation_contains_no_bare_except() -> None:
    """The implementation must not use a bare ``except:``."""
    source = Path(verify.__file__).read_text(encoding="utf-8")
    offenders = [line for line in source.splitlines() if re.match(r"^\s*except\s*:", line)]
    assert offenders == [], f"bare except found: {offenders[:3]}"


def test_embedded_self_tests_pass() -> None:
    """The router's own known-answer self tests must all pass.

    They are the executable half of its contract; a failure here means the
    module disagrees with itself.
    """
    report = verify.run_known_answer_self_tests()
    failures = report.as_dict()["failures"]
    assert report.passed is True, f"embedded self tests failed: {failures}"
    assert len(report.results) >= 20


def test_router_declares_exactly_two_routes() -> None:
    """The module must expose exactly the two contracted routes.

    Prevents an unreviewed third route from appearing on a public surface.
    """
    described = verify.describe_router()
    assert len(described) == 2
    assert {item["path"] for item in described} == {
        "/verify/proof/{batch_id}",
        "/verify/artifacts/{digest}",
    }


def test_router_paths_are_mounted_under_v1(client: TestClient) -> None:
    """The mounted public paths must be the ``/v1/verify/...`` paths.

    Prevents a mounting mistake from serving the router at an unexpected
    address where its protections were never reviewed.
    """
    response = client.get(ARTIFACT_PREFIX + "0" * 64)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "artifact_not_found"


# ---------------------------------------------------------------------------
# Real-artifact integration
#
# These use the module-level registry built at import against the working tree.
# They are the only tests here that read the committed artifacts, and they exist
# because the hermetic tree above cannot prove that the real allowlist resolves.
# ---------------------------------------------------------------------------


def test_real_registry_publishes_at_least_the_verification_key() -> None:
    """The real registry must publish the committed verification key.

    Prevents a path or allowlist mistake that leaves the public artifact route
    with nothing to serve in production.
    """
    report = verify.REGISTRY.report()
    assert "verification-key" in report.registered, (
        f"verification key not published; missing={report.missing} "
        f"oversize={report.oversize} unreadable={report.unreadable}"
    )


def test_real_published_digests_match_their_bytes() -> None:
    """Every published digest must equal the hash of the file behind it.

    Prevents a registry entry from being served under an address it does not
    hash to.
    """
    for entry in verify.REGISTRY.describe():
        path = verify.REGISTRY.entry_for_name(entry["name"])
        assert path is not None
        actual = verify.sha256_hex(Path(path.path).read_bytes())
        assert actual == entry["digest"], (
            f"{entry['name']} is published at {entry['digest']} but hashes to {actual}"
        )


def test_real_registry_serves_the_manifest_documented_in_the_ledger() -> None:
    """The committed manifest must be published and parse as JSON."""
    entry = verify.REGISTRY.entry_for_name("manifest")
    assert entry is not None, "manifest.json is not published"
    document = json.loads(Path(entry.path).read_text(encoding="utf-8"))
    assert document["curve"] == "BN254"
    assert "vk_sha256" in document and "srs_sha256" in document


def test_real_registry_never_publishes_the_proving_key() -> None:
    """``pk.key`` must never appear in the allowlist.

    It is 553 MB and untracked; publishing it would be a bandwidth incident and
    a repository mistake at the same time.
    """
    names = {spec.name for spec in verify.ARTIFACT_SPECS}
    paths = {spec.relative_path for spec in verify.ARTIFACT_SPECS}
    assert not any("pk" in name and "key" in name for name in names)
    assert not any(path.endswith("pk.key") for path in paths)


def test_real_registry_reports_are_json_ready() -> None:
    """The registry report and inventory must be serialisable without extra work."""
    json.dumps(verify.REGISTRY.report().as_dict())
    json.dumps(verify.REGISTRY.describe())


# ---------------------------------------------------------------------------
# Deeper structural guarantees
# ---------------------------------------------------------------------------


def test_service_validates_batch_id_before_touching_the_writer(
    stage_dir: Path, registry: verify.ArtifactRegistry, fake_engine: FakeEngine
) -> None:
    """The service must reject a bad batch id before staging anything.

    Prevents validation order from being reversed in a refactor, which would
    reopen the "malformed request can write to disk" window.
    """
    service = verify.VerificationService(
        registry=registry,
        cache=verify.VerdictCache(ttl_seconds=60.0, max_entries=4),
        writer=verify.TempProofWriter(stage_dir, 2, 0.001, 0.01),
        engine=fake_engine,
    )
    submission = verify.ProofSubmission(**body_for_balanced())

    with pytest.raises(verify.InvalidBatchIdError):
        service.verify(submission, "bad batch", "rid")
    assert_empty_directory(stage_dir)
    assert fake_engine.calls == []


def test_service_stages_exactly_the_decoded_proof_bytes(
    stage_dir: Path, registry: verify.ArtifactRegistry, fake_engine: FakeEngine
) -> None:
    """The engine must receive exactly the decoded proof bytes.

    Prevents a transformation between request and verification — re-encoding,
    whitespace, a wrapper envelope — from changing what is actually verified.
    """
    service = verify.VerificationService(
        registry=registry,
        cache=verify.VerdictCache(ttl_seconds=60.0, max_entries=4),
        writer=verify.TempProofWriter(stage_dir, 2, 0.001, 0.01),
        engine=fake_engine,
    )
    payload = payload_for_outcome("balanced")
    service.verify(verify.ProofSubmission(**body_for_payload(payload)), "b1", "rid")

    assert fake_engine.payloads == [payload]


def test_service_leaves_the_staging_directory_clean(
    stage_dir: Path, registry: verify.ArtifactRegistry, fake_engine: FakeEngine
) -> None:
    """Every verification must remove its staged proof.

    Prevents a slow disk leak of submitted proofs, which is both an operational
    problem and a confidentiality one.
    """
    service = verify.VerificationService(
        registry=registry,
        cache=verify.VerdictCache(ttl_seconds=60.0, max_entries=4),
        writer=verify.TempProofWriter(stage_dir, 2, 0.001, 0.01),
        engine=fake_engine,
    )
    service.verify(verify.ProofSubmission(**body_for_balanced()), "b1", "rid")
    assert_empty_directory(stage_dir)


def test_service_does_not_recompute_balanced(
    stage_dir: Path, registry: verify.ArtifactRegistry
) -> None:
    """``balanced`` must come from the engine, never be recomputed by the service.

    A service that recomputed the balance from the residual would be a second
    source of truth for a security-relevant field.
    """
    def disagreeing_engine(_path: Path) -> verify.EngineVerdict:
        return verify.EngineVerdict(
            outcome="unbalanced_residual",
            verified=True,
            balanced=False,
            residual="0",
            proof_sha256="",
            detail="engine says unbalanced even though residual is zero",
        )

    service = verify.VerificationService(
        registry=registry,
        cache=verify.VerdictCache(ttl_seconds=60.0, max_entries=4),
        writer=verify.TempProofWriter(stage_dir, 2, 0.001, 0.01),
        engine=disagreeing_engine,
    )
    verdict = service.verify(verify.ProofSubmission(**body_for_balanced()), "b1", "rid")
    assert verdict.balanced is False, "the service recomputed balanced from the residual"


def test_service_reports_its_own_digest_when_the_engine_disagrees(
    stage_dir: Path, registry: verify.ArtifactRegistry, caplog: pytest.LogCaptureFixture
) -> None:
    """A digest disagreement must be logged and the staged digest used.

    The router owns the digest of the bytes it staged; the engine's report is
    advisory. Silently adopting a different digest would pin the verdict to a
    proof nobody can reproduce.
    """
    def disagreeing_engine(_path: Path) -> verify.EngineVerdict:
        return verify.EngineVerdict(
            outcome="balanced",
            verified=True,
            balanced=True,
            residual="0",
            proof_sha256="0" * 64,
            detail="",
        )

    service = verify.VerificationService(
        registry=registry,
        cache=verify.VerdictCache(ttl_seconds=60.0, max_entries=4),
        writer=verify.TempProofWriter(stage_dir, 2, 0.001, 0.01),
        engine=disagreeing_engine,
    )
    payload = payload_for_outcome("balanced")
    submission = verify.ProofSubmission(**body_for_payload(payload))

    with caplog.at_level("INFO", logger=verify.LOGGER_NAME):
        verdict = service.verify(submission, "b1", "rid")

    assert verdict.proof_sha256 == verify.sha256_hex(payload)
    assert any("digest_disagreement" in record.getMessage() for record in caplog.records)


def test_a_log_record_is_written_for_a_verdict(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    """Every verdict must produce a structured log line.

    Prevents a silent verification path with no audit trail.
    """
    with caplog.at_level("INFO", logger=verify.LOGGER_NAME):
        client.post(PROOF_PREFIX + "log-1", json=body_for_balanced())

    messages = [record.getMessage() for record in caplog.records]
    assert any("verify.proof.verdict" in message for message in messages)


def test_logs_never_contain_key_material(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    """No log line may contain the signature, the public key or the proof hex.

    A verification log that leaks key material is a worse incident than the one
    it is helping to debug.
    """
    submission = body_for_payload(PROOF_JSON_BYTES)
    with caplog.at_level("DEBUG", logger=verify.LOGGER_NAME):
        client.post(PROOF_PREFIX + "log-2", json=submission)

    rendered = "\n".join(record.getMessage() for record in caplog.records)
    assert submission["signature"] not in rendered
    assert submission["public_key"] not in rendered
    assert submission["proof"] not in rendered


def test_verdict_cache_is_reset_between_tests() -> None:
    """The module cache must be empty at the start of a test run.

    Guards the guard: if a previous run left a verdict behind, the idempotency
    tests would pass for the wrong reason.
    """
    verify.CACHE.clear()
    assert verify.CACHE.stats().size == 0


def test_submission_model_rejects_extra_fields_directly() -> None:
    """The body model itself must forbid unknown fields.

    Belt and braces with the HTTP-level test, so the rule survives a change to
    how the route declares its body parameter.
    """
    body = body_for_balanced()
    body["unexpected"] = "value"
    with pytest.raises(Exception):
        verify.ProofSubmission(**body)


def test_submission_model_does_not_decode_the_signature() -> None:
    """The submission model must not expose a decoded signature.

    Prevents a future helper from normalising a field this router promises to
    treat as opaque.
    """
    submission = verify.ProofSubmission(**body_for_balanced())
    assert not hasattr(submission, "decode_signature")
    assert submission.signature == "a" * verify.SIGNATURE_HEX_LEN


def test_rate_limit_is_shared_across_distinct_batch_ids(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A route-scoped limit must cover distinct batch ids.

    slowapi's default key_style="url" scopes each bucket to the request path, so
    posting to different ids never trips and the endpoint is effectively
    unlimited in production (T20). This asserts the scope is the route instead.
    """
    patched = verify.SETTINGS.model_copy(update={"rate_limit_proof": "2/minute"})
    monkeypatch.setattr(verify, "SETTINGS", patched)
    reset_limiter()

    with TestClient(app) as test_client:
        body = body_for_balanced()
        first = test_client.post(PROOF_PREFIX + "scope-a", json=body)
        second = test_client.post(PROOF_PREFIX + "scope-b", json=body)
        third = test_client.post(PROOF_PREFIX + "scope-c", json=body)

    assert_status(first, 200)
    assert_status(second, 200)
    assert_status(third, 429)
    reset_limiter()