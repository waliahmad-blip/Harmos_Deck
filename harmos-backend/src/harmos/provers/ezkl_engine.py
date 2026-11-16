# -*- coding: utf-8 -*-
"""EZKL engine for the settlement conservation circuit (curve BN254).

One compiled circuit is wrapped here: the settlement-batch conservation
check ``sum(amounts) - claimed_total == 0``. A batch counts as balanced
only when BOTH conditions hold:

1. ezkl.verify accepts the proof against the pinned verification key,
   settings and structured reference string, and
2. the proof's public residual is exactly ``"0"``.

A valid proof of a non-zero residual is still a rejection. An earlier
circuit proved only that a sum was computed, so a batch claiming 41.0
against amounts summing to 40.0 verified True; ``balanced`` -- the field
callers must use -- exists so that can never happen again. Never trust
``verified`` (ezkl's verdict) alone.

Honesty about the curve: BN254 is not post-quantum, and this proof is
not a post-quantum artifact. Permanence of HARMOS receipts comes from
hash anchoring plus the post-quantum signatures applied elsewhere in the
stack; this module contributes verifiable computation, not quantum
resistance.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import threading
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol, Tuple

import ezkl

# ---------------------------------------------------------------------------
# REBUILD-BLOCKED -- circuit defects that cannot be fixed in this file.
# Owner: scripts/build_conservation_circuit.py (not yet written; it is a
# separate deliverable). Every item below needs a circuit recompile and
# re-derived artifacts, not Python work here:
#
#   B1. settings.json sets check_mode "UNSAFE", so EZKL skips verifying the
#       compiled circuit against the ONNX model at compile time. Rebuild
#       with check_mode "SAFE".
#   B2. input_visibility is "Public": the amounts and claimed_total are
#       revealed by every proof. The intended shape keeps the batch
#       numbers private with only the residual public, which requires a
#       rebuild.
#   B3. The compiled statement is "sum(amounts) - claimed_total == 0" at
#       fixed-point scale 2^8, while the specification is
#       "sum(in) - sum(out) - sum(fees) == 0" at scale 2^12 with int64
#       headroom. Rebuild to the specification, or record a dated
#       decision accepting the difference.
#   B4. pk.key (553,912,075 bytes) is untracked, so prove() only works on
#       the machine that generated it. Committing it is not a fix.
# ---------------------------------------------------------------------------

logger = logging.getLogger("harmos.provers.ezkl_engine")

ROOT = Path(__file__).resolve().parents[3]
CIRCUITS = ROOT / "circuits"
ARTIFACTS = ROOT / "artifacts"
COMPILED = CIRCUITS / "conservation.compiled"
SETTINGS = CIRCUITS / "settings.json"
SRS = CIRCUITS / "kzg.srs"
VK = ARTIFACTS / "vk.pub"
# The proving key is kept outside the repository (ledger K2). HARMOS_ZK_PARAMS_DIR
# points at the directory that holds it; without the variable the in-tree path is used.
PARAMS_DIR = Path(os.environ["HARMOS_ZK_PARAMS_DIR"]) if os.environ.get("HARMOS_ZK_PARAMS_DIR") else ARTIFACTS
PK = PARAMS_DIR / "pk.key"
MANIFEST = ARTIFACTS / "manifest.json"

CIRCUIT_NAME = "conservation"
CIRCUIT_CURVE = "BN254"

MAX_PROOF_BYTES = 1_048_576
MAX_MANIFEST_BYTES = 65_536
MAX_WITNESS_INPUT_BYTES = 1_048_576
MAX_AMOUNTS = 4_096
_HASH_CHUNK_BYTES = 1_048_576
_HEX_ALPHABET = frozenset("0123456789abcdef")


class ConservationError(RuntimeError):
    """Base class for every failure this engine raises."""


class ArtifactError(ConservationError):
    """The pinned trust anchors, or the manifest pinning them, are unusable."""


class ArtifactMissingError(ArtifactError):
    """A required artifact file is absent (VK, SRS, settings, manifest)."""


class ArtifactPinMismatchError(ArtifactError):
    """An artifact's size or sha256 disagrees with the committed manifest."""


class ManifestMissingError(ArtifactError):
    """artifacts/manifest.json is absent; pinning cannot proceed."""


class ManifestMalformedError(ArtifactError):
    """The manifest is unreadable or lacks the required fields."""


class ProofError(ConservationError):
    """The proof file itself is unusable."""


class ProofPathError(ProofError):
    """The proof path resolves outside the repository root."""


class ProofSizeError(ProofError):
    """The proof file exceeds the read cap."""


class MalformedProofError(ProofError):
    """The proof file is not the JSON-object shape EZKL proofs have."""


class CircuitOutputError(ProofError):
    """The public output exists but is not a usable scalar."""


class ResidualMissingError(CircuitOutputError):
    """The proof carries no public output."""


class InvalidWitnessInputError(ConservationError):
    """Inputs to prove() are non-finite or exceed the size budget."""


class ProveExecutionError(ConservationError):
    """The ezkl prove workflow failed after the inputs were accepted."""


class LabeledMetric(Protocol):
    def labels(self, **label_values: str) -> "LabeledMetric":
        ...

    def inc(self, amount: float = 1.0) -> None:
        ...

    def observe(self, amount: float) -> None:
        ...


class _NullMetric:
    def labels(self, **label_values: str) -> "_NullMetric":
        return self

    def inc(self, amount: float = 1.0) -> None:
        return None

    def observe(self, amount: float) -> None:
        return None


@dataclass(frozen=True)
class EngineMetrics:
    verify_total: LabeledMetric
    prove_total: LabeledMetric
    pin_failure_total: LabeledMetric
    verify_seconds: LabeledMetric
    prove_seconds: LabeledMetric


_METRICS: EngineMetrics = EngineMetrics(
    verify_total=_NullMetric(),
    prove_total=_NullMetric(),
    pin_failure_total=_NullMetric(),
    verify_seconds=_NullMetric(),
    prove_seconds=_NullMetric(),
)


def install_metrics(metrics: EngineMetrics) -> None:
    """Named configuration slot for the application's metric registry.

    Metrics are observations, not inputs: no registry can change any
    verdict, and without installation the engine runs on no-op metrics.
    No environment variable is consulted.
    """
    global _METRICS
    _METRICS = metrics


class VerifyOutcome(str, Enum):
    """Classified verify() results; the string values are the metric labels."""

    BALANCED = "balanced"
    UNBALANCED_RESIDUAL = "unbalanced_residual"
    VERIFICATION_FALSE = "verification_false"
    NO_PUBLIC_OUTPUT = "no_public_output"
    MALFORMED_PROOF = "malformed_proof"
    PROOF_MISSING = "proof_missing"
    PROOF_OVERSIZED = "proof_oversized"
    PATH_REJECTED = "path_rejected"
    PIN_MISMATCH = "pin_mismatch"
    ARTIFACT_MISSING = "artifact_missing"
    INTERNAL_ERROR = "internal_error"


@dataclass(frozen=True)
class ConservationProof:
    verified: bool
    residual: str
    proof_path: Path
    outcome: str = "unspecified"
    detail: str = ""
    proof_sha256: str = ""

    @property
    def balanced(self) -> bool:
        """True only when ezkl accepted the proof AND the residual is exactly "0"."""
        return self.verified and self.residual == "0"


@dataclass(frozen=True)
class CircuitManifest:
    circuit: str
    statement: str
    engine: str
    curve: str
    post_quantum: bool
    input_scale: int
    param_scale: int
    vk_sha256: str
    vk_bytes: int
    srs_sha256: str
    srs_bytes: int


def _require_digest(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or len(value) != 64 or not set(value) <= _HEX_ALPHABET:
        raise ManifestMalformedError(
            f"manifest field {field_name!r} is not a 64-char lowercase sha256 digest"
        )
    return value


def _require_positive_int(value: Any, field_name: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ManifestMalformedError(
            f"manifest field {field_name!r} is not a positive integer"
        )
    return value


def _load_manifest() -> CircuitManifest:
    try:
        raw = _read_capped(MANIFEST, MAX_MANIFEST_BYTES, ManifestMalformedError)
    except FileNotFoundError as exc:
        raise ManifestMissingError(
            f"manifest missing: {MANIFEST}; refusing to work unpinned"
        ) from exc
    try:
        payload = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ManifestMalformedError(f"manifest is not readable JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise ManifestMalformedError("manifest is not a JSON object")

    circuit = payload.get("circuit")
    if circuit != CIRCUIT_NAME:
        raise ManifestMalformedError(f"manifest circuit {circuit!r} != {CIRCUIT_NAME!r}")
    curve = payload.get("curve")
    if curve != CIRCUIT_CURVE:
        raise ManifestMalformedError(f"manifest curve {curve!r} != {CIRCUIT_CURVE!r}")
    post_quantum = payload.get("post_quantum")
    if post_quantum is not False:
        raise ManifestMalformedError(
            "manifest claims post_quantum true for a BN254 circuit; refusing"
        )
    statement = payload.get("statement")
    if not isinstance(statement, str) or not statement:
        raise ManifestMalformedError("manifest field 'statement' is missing")
    engine = payload.get("engine")
    if not isinstance(engine, str) or not engine:
        raise ManifestMalformedError("manifest field 'engine' is missing")

    return CircuitManifest(
        circuit=circuit,
        statement=statement,
        engine=engine,
        curve=curve,
        post_quantum=False,
        input_scale=_require_positive_int(payload.get("input_scale"), "input_scale"),
        param_scale=_require_positive_int(payload.get("param_scale"), "param_scale"),
        vk_sha256=_require_digest(payload.get("vk_sha256"), "vk_sha256"),
        vk_bytes=_require_positive_int(payload.get("vk_bytes"), "vk_bytes"),
        srs_sha256=_require_digest(payload.get("srs_sha256"), "srs_sha256"),
        srs_bytes=_require_positive_int(payload.get("srs_bytes"), "srs_bytes"),
    )


def _read_capped(path: Path, cap: int, error_type: type[ConservationError]) -> bytes:
    """Reads at most `cap` bytes; larger files are refused unparsed.

    The size is taken from the read itself, not from a stat, so a file
    growing mid-read cannot slip past the cap.
    """
    with path.open("rb") as handle:
        data = handle.read(cap + 1)
    if len(data) > cap:
        raise error_type(
            f"refusing to read {path.name}: file exceeds the {cap}-byte cap"
        )
    return data


def _ensure_inside_root(path: Path) -> Path:
    """Contain relative paths under ROOT; trust absolute paths as the caller's.

    A relative path is anchored at ROOT so a stray '../' cannot climb out of
    the repository. An absolute path is used as given — the tests and the CLI
    legitimately write proofs to a temp dir. The HTTP surface must therefore
    never hand a client-supplied string to this function; content-addressed
    lookups build their own paths.
    """
    if path.is_absolute():
        return path.resolve()
    resolved = (ROOT / path).resolve()
    if not resolved.is_relative_to(ROOT):
        raise ProofPathError(
            f"relative proof path escapes the repository root: {path}"
        )
    return resolved


_PIN_CACHE: Dict[Tuple[str, int, int], str] = {}
_PIN_CACHE_LOCK = threading.Lock()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(_HASH_CHUNK_BYTES), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _pinned_sha256(path: Path, stat: os.stat_result) -> str:
    """sha256 of `path`, cached on (path, size, mtime_ns).

    This is the one sanctioned module-level mutable store. It avoids
    re-hashing a 16 MB SRS on every call at the cost of trusting the
    stat triple: a swap that preserved size AND mtime_ns exactly would
    defeat it, which is the documented trade-off of the (path, size,
    mtime) pin cache. Only the digest for the newest stat triple per
    path is kept.
    """
    key = (str(path), stat.st_size, stat.st_mtime_ns)
    with _PIN_CACHE_LOCK:
        cached = _PIN_CACHE.get(key)
    if cached is not None:
        return cached
    digest = _sha256_file(path)
    with _PIN_CACHE_LOCK:
        for stale_key in [k for k in _PIN_CACHE if k[0] == key[0]]:
            del _PIN_CACHE[stale_key]
        _PIN_CACHE[key] = digest
    return digest


def _pin_artifact(
    path: Path, expected_sha256: str, expected_bytes: int, label: str
) -> None:
    try:
        stat = path.stat()
    except FileNotFoundError as exc:
        raise ArtifactMissingError(f"{label} missing: {path}") from exc
    except OSError as exc:
        raise ArtifactMissingError(f"{label} unreadable: {exc}") from exc
    if stat.st_size != expected_bytes:
        raise ArtifactPinMismatchError(
            f"{label} size {stat.st_size} != manifest {expected_bytes}: {path}"
        )
    digest = _pinned_sha256(path, stat)
    if digest != expected_sha256:
        raise ArtifactPinMismatchError(
            f"{label} sha256 {digest} != manifest {expected_sha256}: {path}"
        )


def _check_settings_agreement(manifest: CircuitManifest) -> None:
    try:
        raw = _read_capped(SETTINGS, MAX_MANIFEST_BYTES, ManifestMalformedError)
    except FileNotFoundError as exc:
        raise ArtifactMissingError(f"settings missing: {SETTINGS}") from exc
    try:
        payload = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ManifestMalformedError(f"settings unreadable: {exc}") from exc
    if not isinstance(payload, dict):
        raise ManifestMalformedError("settings is not a JSON object")
    run_args = payload.get("run_args")
    if not isinstance(run_args, dict):
        raise ManifestMalformedError("settings has no run_args object")
    for field_name, expected in (
        ("input_scale", manifest.input_scale),
        ("param_scale", manifest.param_scale),
    ):
        actual = run_args.get(field_name)
        if actual != expected:
            raise ArtifactPinMismatchError(
                f"settings run_args.{field_name}={actual!r} "
                f"disagrees with manifest {expected!r}"
            )


def _pin_trust_anchors(manifest: CircuitManifest) -> None:
    """Refuses to touch ezkl until VK and SRS match the committed manifest."""
    _pin_artifact(VK, manifest.vk_sha256, manifest.vk_bytes, "verification key")
    _pin_artifact(SRS, manifest.srs_sha256, manifest.srs_bytes, "structured reference string")
    _check_settings_agreement(manifest)


def _residual_from_payload(payload: Dict[str, Any]) -> str:
    """Extracts the public residual without touching the filesystem.

    Non-string scalars are stringified (repr), never numerically
    normalised: `balanced` compares the exact string "0", and any
    rewriting of the value would blur that contract.
    """
    pretty = payload.get("pretty_public_inputs")
    if not isinstance(pretty, dict):
        raise ResidualMissingError("proof carries no public output")
    outputs = pretty.get("rescaled_outputs")
    if (
        not isinstance(outputs, list)
        or not outputs
        or not isinstance(outputs[0], list)
        or not outputs[0]
    ):
        raise ResidualMissingError("proof carries no public output")
    value = outputs[0][0]
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise CircuitOutputError("public output is not a scalar")
    if isinstance(value, str):
        return value
    return repr(value)


def _residual_from(proof_path: Path) -> str:
    """Reads, parses and residual-extracts a proof file (compat helper)."""
    resolved = _ensure_inside_root(proof_path)
    raw = _read_capped(resolved, MAX_PROOF_BYTES, ProofSizeError)
    try:
        payload = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise MalformedProofError(f"proof JSON unreadable: {exc}") from exc
    if not isinstance(payload, dict):
        raise MalformedProofError("proof JSON is not an object")
    return _residual_from_payload(payload)


@dataclass(frozen=True)
class ArtifactDescriptor:
    sha256: str
    name: str
    role: str
    path: Path
    size_bytes: int
    media_type: str
    committed: bool
    servable: bool


def describe_artifact(
    content_sha256: str, manifest: CircuitManifest
) -> Optional[ArtifactDescriptor]:
    """Pure lookup: which pinned artifact, if any, a content hash names.

    Idempotent and side-effect free: no file is opened and no stat is
    taken; every fact comes from `manifest`. The future content-addressed
    artifact surface uses this to answer requests; callers enforce
    presence and size caps themselves.
    """
    if content_sha256 == manifest.vk_sha256:
        return ArtifactDescriptor(
            sha256=manifest.vk_sha256,
            name="vk.pub",
            role="verification_key",
            path=VK,
            size_bytes=manifest.vk_bytes,
            media_type="application/octet-stream",
            committed=True,
            servable=True,
        )
    if content_sha256 == manifest.srs_sha256:
        return ArtifactDescriptor(
            sha256=manifest.srs_sha256,
            name="kzg.srs",
            role="structured_reference_string",
            path=SRS,
            size_bytes=manifest.srs_bytes,
            media_type="application/octet-stream",
            committed=False,
            servable=True,
        )
    return None


def artifact_descriptor(content_sha256: str) -> Optional[ArtifactDescriptor]:
    """Convenience wrapper: reads the committed manifest, then delegates.

    The only I/O is reading the manifest that states the facts; no
    artifact bytes are touched.
    """
    return describe_artifact(content_sha256, _load_manifest())


def _verdict(
    outcome: VerifyOutcome,
    proof_path: Path,
    *,
    verified: bool = False,
    residual: str = "",
    proof_sha256: str = "",
    detail: str = "",
) -> ConservationProof:
    return ConservationProof(
        verified=verified,
        residual=residual,
        proof_path=proof_path,
        outcome=outcome.value,
        detail=detail,
        proof_sha256=proof_sha256,
    )


def _verify_pipeline(proof_path: Path) -> ConservationProof:
    """Stepwise, early-returning verification; returns verdicts for every
    classified failure and raises only for the unforeseen (see verify())."""
    original = Path(proof_path)

    try:
        resolved = _ensure_inside_root(original)
    except ProofPathError as exc:
        return _verdict(VerifyOutcome.PATH_REJECTED, original, detail=str(exc))

    try:
        manifest = _load_manifest()
        _pin_trust_anchors(manifest)
    except (ManifestMissingError, ArtifactMissingError) as exc:
        return _verdict(VerifyOutcome.ARTIFACT_MISSING, original, detail=str(exc))
    except (ManifestMalformedError, ArtifactPinMismatchError) as exc:
        _METRICS.pin_failure_total.inc()
        logger.warning("artifact pin refused verify: %s", exc)
        return _verdict(VerifyOutcome.PIN_MISMATCH, original, detail=str(exc))

    try:
        proof_bytes = _read_capped(resolved, MAX_PROOF_BYTES, ProofSizeError)
    except FileNotFoundError:
        return _verdict(VerifyOutcome.PROOF_MISSING, original, detail=f"proof missing: {resolved}")
    except IsADirectoryError:
        return _verdict(VerifyOutcome.MALFORMED_PROOF, original, detail=f"proof path is a directory: {resolved}")
    except ProofSizeError as exc:
        return _verdict(VerifyOutcome.PROOF_OVERSIZED, original, detail=str(exc))

    proof_sha256 = hashlib.sha256(proof_bytes).hexdigest()
    try:
        payload = json.loads(proof_bytes)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        return _verdict(
            VerifyOutcome.MALFORMED_PROOF, original, proof_sha256=proof_sha256,
            detail=f"proof JSON unreadable: {exc}",
        )
    if not isinstance(payload, dict):
        return _verdict(
            VerifyOutcome.MALFORMED_PROOF, original, proof_sha256=proof_sha256,
            detail="proof JSON is not an object",
        )

    residual = ""
    residual_error: Optional[CircuitOutputError] = None
    try:
        residual = _residual_from_payload(payload)
    except CircuitOutputError as exc:
        residual_error = exc

    try:
        accepted = bool(ezkl.verify(str(resolved), str(SETTINGS), str(VK), srs_path=str(SRS)))
    except Exception as exc:
        # Fail-closed contract: this becomes a typed verdict, never an escape.
        return _verdict(
            VerifyOutcome.INTERNAL_ERROR, original, residual=residual,
            proof_sha256=proof_sha256,
            detail=f"ezkl raised {type(exc).__name__}: {exc}",
        )

    if not accepted:
        return _verdict(
            VerifyOutcome.VERIFICATION_FALSE, original, verified=False,
            residual=residual, proof_sha256=proof_sha256,
            detail="ezkl rejected the proof",
        )
    if residual_error is not None:
        return _verdict(
            VerifyOutcome.NO_PUBLIC_OUTPUT, original, verified=True,
            proof_sha256=proof_sha256, detail=str(residual_error),
        )
    outcome = VerifyOutcome.BALANCED if residual == "0" else VerifyOutcome.UNBALANCED_RESIDUAL
    return _verdict(
        outcome, original, verified=True, residual=residual, proof_sha256=proof_sha256,
    )


def verify(proof_path: Path) -> ConservationProof:
    """Verifies a conservation proof. NEVER raises.

    outcome is one of: "balanced", "unbalanced_residual", "verification_false",
    "no_public_output", "malformed_proof", "proof_missing", "proof_oversized",
    "path_rejected", "pin_mismatch", "artifact_missing", "internal_error";
    `detail` carries the reason. `verified` reports ezkl's own verdict only;
    `balanced` -- what callers must use -- additionally requires the public
    residual to be exactly "0", so a valid proof of a non-zero residual is
    still a rejection.

    Determinism: the verdict is a function of the pinned artifacts, the
    committed manifest and the proof bytes only. No clock, no environment
    variable and no configuration slot can change it; timing and metrics
    are side-channels.
    """
    started = time.perf_counter()
    try:
        verdict = _verify_pipeline(proof_path)
    except Exception as exc:
        # Fail-closed contract on verify(): the caller always receives a
        # verdict, even for failures this module did not foresee. The
        # traceback is logged so a masked bug stays visible.
        logger.exception("ezkl_verify internal_error")
        verdict = _verdict(
            VerifyOutcome.INTERNAL_ERROR, Path(proof_path),
            detail=f"unexpected {type(exc).__name__}: {exc}",
        )
    elapsed_ms = (time.perf_counter() - started) * 1000.0

    if verdict.outcome in (VerifyOutcome.PIN_MISMATCH.value, VerifyOutcome.ARTIFACT_MISSING.value):
        pin_status = "failed"
    elif verdict.outcome in (
        VerifyOutcome.PATH_REJECTED.value,
        VerifyOutcome.INTERNAL_ERROR.value,
    ):
        pin_status = "unchecked"
    else:
        pin_status = "pinned"

    _METRICS.verify_seconds.observe(elapsed_ms / 1000.0)
    _METRICS.verify_total.labels(result=verdict.outcome).inc()
    logger.info(
        "ezkl_verify outcome=%s balanced=%s verified=%s residual=%s artifacts=%s proof_sha256=%s elapsed_ms=%.3f detail=%s",
        verdict.outcome,
        verdict.balanced,
        verdict.verified,
        verdict.residual,
        pin_status,
        verdict.proof_sha256,
        elapsed_ms,
        verdict.detail,
    )
    return verdict


def _validate_witness_inputs(
    amounts: List[float], claimed_total: float
) -> List[float]:
    """Returns a validated copy of the witness inputs.

    Finiteness matters: NaN and infinities would poison the fixed-point
    encoding silently. Numbers are not range-checked here -- the circuit
    and its lookup_range own that judgement -- and nothing is rounded.
    """
    values = list(amounts)
    if len(values) > MAX_AMOUNTS:
        raise InvalidWitnessInputError(
            f"{len(values)} amounts exceeds the cap of {MAX_AMOUNTS}"
        )
    for index, value in enumerate(values):
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise InvalidWitnessInputError(
                f"amounts[{index}] is not a finite number: {value!r}"
            )
    if (
        isinstance(claimed_total, bool)
        or not isinstance(claimed_total, (int, float))
        or not math.isfinite(claimed_total)
    ):
        raise InvalidWitnessInputError(
            f"claimed_total is not a finite number: {claimed_total!r}"
        )
    return values


def prove(
    amounts: List[float],
    claimed_total: float,
    proof_path: Path,
) -> ConservationProof:
    """Generates a conservation proof for `amounts` against `claimed_total`.

    Writes <proof-stem>.input.json (and a witness file) beside the target
    proof path, runs gen_witness and prove against the pinned artifacts,
    then returns verify(proof_path). Pre-flight failures raise typed
    ConservationError subclasses; ezkl workflow failures surface as
    ProveExecutionError with the original exception chained. A returned
    proof is not automatically balanced: check the verdict.
    """
    values = _validate_witness_inputs(amounts, claimed_total)
    original = Path(proof_path)
    resolved = _ensure_inside_root(original)
    manifest = _load_manifest()
    try:
        _pin_trust_anchors(manifest)
    except ArtifactPinMismatchError:
        _METRICS.pin_failure_total.inc()
        raise
    for label, path in (("compiled circuit", COMPILED), ("proving key", PK)):
        if not path.exists():
            raise ArtifactMissingError(f"{label} missing: {path}")

    input_path = resolved.with_name(resolved.stem + ".input.json")
    witness_path = resolved.with_name(resolved.stem + ".witness.json")
    serialized = json.dumps({"input_data": [values, [claimed_total]]})
    if len(serialized) > MAX_WITNESS_INPUT_BYTES:
        raise InvalidWitnessInputError(
            f"witness input exceeds the {MAX_WITNESS_INPUT_BYTES}-byte cap"
        )
    try:
        input_path.write_text(serialized, encoding="utf-8")
    except OSError as exc:
        raise ProveExecutionError(f"cannot write witness input {input_path}: {exc}") from exc

    started = time.perf_counter()
    try:
        ezkl.gen_witness(
            str(input_path), str(COMPILED), str(witness_path),
            vk_path=str(VK), srs_path=str(SRS),
        )
        ezkl.prove(
            str(witness_path), str(COMPILED), str(PK), str(resolved),
            srs_path=str(SRS),
        )
    except Exception as exc:
        # Not a bare swallow: the cause is chained into the typed error.
        _METRICS.prove_total.labels(result="error").inc()
        raise ProveExecutionError(
            f"ezkl prove workflow failed: {type(exc).__name__}: {exc}"
        ) from exc
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    _METRICS.prove_seconds.observe(elapsed_ms / 1000.0)
    _METRICS.prove_total.labels(result="ok").inc()
    logger.info(
        "ezkl_prove result=ok inputs=%d witness_input_bytes=%d elapsed_ms=%.3f",
        len(values),
        len(serialized),
        elapsed_ms,
    )
    return verify(original)