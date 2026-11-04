#!/usr/bin/env python3
"""Build the conservation circuit and verify it against the committed pins.

Usage
-----
    python scripts/build_conservation_circuit.py --check
    python scripts/build_conservation_circuit.py --out /tmp/conservation-build
    python scripts/build_conservation_circuit.py --check --verbose

This is a developer build tool, not a service, and nothing in the application
imports it. It exports the circuit to ONNX, compiles it with ezkl, derives the
proving and verification keys, and then checks the verification key and the
structured reference string against the digests pinned in
``artifacts/manifest.json``.

Determinism contract (measured twice on the reference machine, 2026-11-04)
-------------------------------------------------------------------------
* ``onnx -> compiled`` is NOT byte-stable. Two compiles of the same graph with
  the same settings produce different compiled-circuit digests, so nothing may
  compare that digest against a stored constant.
* ``compiled -> vk`` IS byte-stable: the committed compiled circuit and a
  freshly recompiled one both derive the same verification key. The acceptance
  test for a rebuild is ``sha256(artifacts/vk.key) == manifest["vk_sha256"]``
  and nothing else.
* ``circuits/settings.json`` is a COMMITTED INPUT. It carries a fixed
  ``timestamp``, so regenerating it with gen_settings or recalibrating it
  changes its bytes and can change the verification key, which would
  invalidate the committed vk, both proof fixtures and the manifest pins. This
  tool validates that file and refuses to write it.

Exporter mode is part of the contract
-------------------------------------
The committed graph came from the legacy TorchScript exporter: opset 17,
``ReduceSum`` + ``Sub`` + ``Constant``, float32 inputs ``amounts[1,4]`` and
``claimed_total[1,1]``. The export below pins ``dynamo=False`` and
``opset_version=17``. If the verification-key digest stops matching, suspect
the exporter mode first: a graph traced through the dynamo path does not
reproduce the committed circuit, and re-running this tool will not fix that.

Honest framing
--------------
BN254 is not a post-quantum curve, and this proof says nothing about quantum
adversaries. Ledger permanence comes from hash anchoring plus post-quantum
signatures around the ledger, not from the proof material built here.

Network
-------
This script performs no network access of any kind. The structured reference
string is a local, git-ignored file authenticated by a pinned SHA-256 digest;
when it is missing the build fails instead of fetching a replacement.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
import tempfile
import warnings
from collections.abc import Mapping
from importlib.metadata import PackageNotFoundError, version as distribution_version
from pathlib import Path
from typing import Any, Optional

LOGGER_NAME = "harmos.build_conservation_circuit"
LOG = logging.getLogger(LOGGER_NAME)

# Repository layout. These constants are part of the tool's surface: keep the
# names, operators grep for them and other scripts expect them to exist.
ROOT = Path(__file__).resolve().parent.parent
CIRCUITS = ROOT / "circuits"
ARTIFACTS = ROOT / "artifacts"
MANIFEST = ARTIFACTS / "manifest.json"
SETTINGS = CIRCUITS / "settings.json"
SRS = CIRCUITS / "kzg.srs"

# Graph contract: two float32 inputs, one float32 output, opset 17.
ONNX_OPSET = 17
INPUT_NAMES = ("amounts", "claimed_total")
OUTPUT_NAMES = ("residual",)
AMOUNTS_SHAPE = (1, 4)
TOTAL_SHAPE = (1, 1)

# Scales measured on the reference machine; a fallback for manifests that do
# not carry the expected values themselves.
MEASURED_INPUT_SCALE = 8
MEASURED_PARAM_SCALE = 8

JSON_READ_LIMIT = 1 << 20
HASH_CHUNK = 1 << 20
REQUIRED_MANIFEST_KEYS = ("vk_sha256", "vk_bytes", "srs_sha256", "srs_bytes")


class BuildError(RuntimeError):
    """Base class for every failure this build tool reports."""


class ManifestError(BuildError):
    """artifacts/manifest.json is unreadable or structurally wrong."""


class SettingsMismatchError(BuildError):
    """circuits/settings.json is unusable or disagrees with the pins."""


class ExportError(BuildError):
    """The torch export did not produce the committed graph."""


class CompileError(BuildError):
    """ezkl.compile_circuit failed or produced nothing."""


class SetupError(BuildError):
    """ezkl.setup failed, or the structured reference string is unavailable."""


class PinMismatchError(BuildError):
    """A built artifact does not match the pinned digest or size."""


def _sha256_file(path: Path) -> str:
    """Return the lowercase hex SHA-256 of ``path``, streamed."""
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(HASH_CHUNK), b""):
                digest.update(chunk)
    except OSError as exc:
        raise BuildError(f"cannot hash {path}: {exc}") from exc
    return digest.hexdigest()


def _read_json_capped(
    path: Path, limit: int, error: type[BuildError]
) -> dict[str, Any]:
    """Read a JSON object from ``path``, refusing anything above ``limit`` bytes."""
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise error(f"cannot read {path}: {exc}") from exc
    if size > limit:
        raise error(f"{path} is {size} bytes, above the {limit} byte read cap")
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise error(f"cannot read {path}: {exc}") from exc
    try:
        payload = json.loads(raw.decode("utf-8"))
    except UnicodeDecodeError as exc:
        raise error(f"{path} is not valid UTF-8: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise error(f"{path} is not valid JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise error(f"{path} holds {type(payload).__name__}, expected a JSON object")
    return payload


def load_manifest(path: Path = MANIFEST) -> dict[str, Any]:
    """Load artifacts/manifest.json and validate the pin fields we rely on."""
    manifest = _read_json_capped(path, JSON_READ_LIMIT, ManifestError)
    missing = [key for key in REQUIRED_MANIFEST_KEYS if key not in manifest]
    if missing:
        raise ManifestError(f"{path} is missing required key(s): {', '.join(missing)}")
    for key in ("vk_sha256", "srs_sha256"):
        value = manifest[key]
        if not isinstance(value, str) or not value.strip():
            raise ManifestError(f"{path}: {key} must be a non-empty hex digest")
    for key in ("vk_bytes", "srs_bytes"):
        value = manifest[key]
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            raise ManifestError(f"{path}: {key} must be a positive integer byte count")
    curve = manifest.get("curve")
    if isinstance(curve, str) and curve.strip().upper() != "BN254":
        raise ManifestError(f"{path}: curve is {curve!r}, this tool reproduces BN254 only")
    return manifest


def _expected_scale(manifest: Mapping[str, Any], key: str, measured: int) -> int:
    """Return the pinned scale for ``key``, falling back to the measured value."""
    sources = (("run_args", manifest.get("run_args")), ("manifest", manifest))
    for source_name, source in sources:
        if isinstance(source, Mapping) and key in source:
            value = source[key]
            if isinstance(value, int) and not isinstance(value, bool):
                return value
            raise ManifestError(
                f"manifest {source_name}.{key} must be an integer, found {value!r}"
            )
    LOG.debug("manifest carries no %s, using the measured reference %d", key, measured)
    return measured


def _version_key(value: str) -> Optional[tuple[int, int, int]]:
    """Reduce a version string to a comparable (major, minor, patch) triple."""
    numbers: list[int] = []
    for part in value.strip().split(".")[:3]:
        digits = ""
        for character in part:
            if not character.isdigit():
                break
            digits += character
        if not digits:
            return None
        numbers.append(int(digits))
    if len(numbers) != 3:
        return None
    return numbers[0], numbers[1], numbers[2]


def _installed_ezkl_version() -> Optional[str]:
    """Best-effort version of the installed ezkl, or None when undiscoverable."""
    try:
        import ezkl
    except ImportError:
        return None
    declared = getattr(ezkl, "__version__", None)
    if isinstance(declared, str) and declared.strip():
        return declared
    try:
        return distribution_version("ezkl")
    except PackageNotFoundError:
        return None


def _check_engine_version(
    manifest: Mapping[str, Any], settings: Mapping[str, Any], path: Path
) -> None:
    """Cross-check the pinned engine against the settings and the installed ezkl.

    A mismatch between the committed settings version and the pinned engine is
    a repository inconsistency and fails the build. A drift in the locally
    installed ezkl is only a warning: the verification-key pin is what decides,
    and it catches real drift a few seconds later anyway.
    """
    engine = manifest.get("engine")
    if not isinstance(engine, str):
        LOG.debug("manifest carries no engine pin, skipping the version cross-check")
        return
    parts = engine.split()
    if len(parts) != 2 or parts[0].lower() != "ezkl":
        LOG.debug("manifest engine %r is not of the form 'ezkl X.Y.Z', skipping", engine)
        return
    pinned = _version_key(parts[1])
    if pinned is None:
        LOG.debug("pinned engine version %r is not parseable, skipping", parts[1])
        return
    declared = settings.get("version")
    if isinstance(declared, str):
        declared_key = _version_key(declared)
        if declared_key is not None and declared_key != pinned:
            raise SettingsMismatchError(
                f"{path}: version {declared!r} disagrees with the pinned engine "
                f"{parts[1]!r}"
            )
    installed = _installed_ezkl_version()
    if installed is None:
        LOG.debug("installed ezkl version is undiscoverable, skipping the runtime check")
        return
    installed_key = _version_key(installed)
    if installed_key is not None and installed_key != pinned:
        LOG.warning(
            "installed ezkl is %r but the pinned engine is %r: the verification key "
            "is engine-version bound, so a digest mismatch here is expected",
            installed,
            parts[1],
        )


def validate_settings(
    manifest: Mapping[str, Any], path: Path = SETTINGS
) -> dict[str, int]:
    """Validate circuits/settings.json against the pins. Never regenerate it."""
    settings = _read_json_capped(path, JSON_READ_LIMIT, SettingsMismatchError)
    run_args = settings.get("run_args")
    if not isinstance(run_args, Mapping):
        raise SettingsMismatchError(f"{path} has no run_args object")

    expected = {
        "input_scale": _expected_scale(manifest, "input_scale", MEASURED_INPUT_SCALE),
        "param_scale": _expected_scale(manifest, "param_scale", MEASURED_PARAM_SCALE),
    }
    actual: dict[str, int] = {}
    for key, pinned_value in expected.items():
        value = run_args.get(key)
        if not isinstance(value, int) or isinstance(value, bool):
            raise SettingsMismatchError(
                f"{path}: run_args.{key} must be an integer, found {value!r}"
            )
        if value != pinned_value:
            raise SettingsMismatchError(
                f"{path}: run_args.{key}={value} disagrees with the pinned "
                f"{key}={pinned_value}. A different scale yields a different "
                "verification key, and settings.json is a committed input this "
                "tool never regenerates."
            )
        actual[key] = value

    logrows = run_args.get("logrows")
    if not isinstance(logrows, int) or isinstance(logrows, bool):
        raise SettingsMismatchError(
            f"{path}: run_args.logrows must be an integer, found {logrows!r}"
        )
    actual["logrows"] = logrows

    _check_engine_version(manifest, settings, path)
    return actual


def _import_torch() -> Any:
    """Import torch lazily so a missing dependency is a typed build failure."""
    try:
        import torch
    except ImportError as exc:
        raise ExportError(f"torch is not importable, cannot export: {exc}") from exc
    return torch


def _import_ezkl() -> Any:
    """Import ezkl lazily so a missing dependency is a typed build failure."""
    try:
        import ezkl
    except ImportError as exc:
        raise BuildError(f"ezkl is not importable, cannot build: {exc}") from exc
    return ezkl


def export_onnx(destination: Path) -> Path:
    """Export the conservation model to ONNX with the legacy exporter."""
    torch = _import_torch()

    class Conservation(torch.nn.Module):
        """residual = sum(amounts, dim=1, keepdim=True) - claimed_total."""

        def forward(self, amounts, claimed_total):
            return amounts.sum(dim=1, keepdim=True) - claimed_total

    amounts = torch.ones(AMOUNTS_SHAPE, dtype=torch.float32)
    claimed_total = torch.zeros(TOTAL_SHAPE, dtype=torch.float32)
    destination.parent.mkdir(parents=True, exist_ok=True)

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            torch.onnx.export(
                Conservation(),
                (amounts, claimed_total),
                str(destination),
                export_params=True,
                opset_version=ONNX_OPSET,
                do_constant_folding=True,
                input_names=list(INPUT_NAMES),
                output_names=list(OUTPUT_NAMES),
                dynamo=False,
            )
    except TypeError as exc:
        raise ExportError(
            "torch.onnx.export rejected the legacy-exporter call (dynamo=False); "
            f"this torch build cannot reproduce the committed graph: {exc}"
        ) from exc
    except (RuntimeError, ValueError) as exc:
        raise ExportError(f"torch.onnx.export failed: {exc}") from exc

    if not destination.is_file() or destination.stat().st_size == 0:
        raise ExportError(f"torch.onnx.export wrote no graph to {destination}")
    return destination


def _verify_onnx(path: Path) -> None:
    """Load the exported graph and confirm it carries the committed interface."""
    try:
        import onnx
    except ImportError as exc:
        raise ExportError(f"onnx is not importable, cannot inspect: {exc}") from exc

    try:
        model = onnx.load(str(path))
        onnx.checker.check_model(model)
    except Exception as exc:  # onnx and protobuf raise unrelated exception types
        raise ExportError(f"exported graph at {path} failed validation: {exc}") from exc

    inputs = [item.name for item in model.graph.input]
    outputs = [item.name for item in model.graph.output]
    ops = sorted({node.op_type for node in model.graph.node})

    if tuple(inputs) != INPUT_NAMES:
        raise ExportError(f"exported inputs are {inputs}, expected {list(INPUT_NAMES)}")
    if tuple(outputs) != OUTPUT_NAMES:
        raise ExportError(f"exported outputs are {outputs}, expected {list(OUTPUT_NAMES)}")
    LOG.debug("onnx graph inputs=%s outputs=%s ops=%s", inputs, outputs, ",".join(ops))


def compile_circuit(onnx_path: Path, compiled_path: Path, settings_path: Path) -> Path:
    """Compile the graph with ezkl. The compiled bytes are not reproducible."""
    ezkl = _import_ezkl()
    compiled_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        ezkl.compile_circuit(str(onnx_path), str(compiled_path), str(settings_path))
    except Exception as exc:  # the engine surfaces failures as assorted types
        raise CompileError(f"ezkl.compile_circuit failed: {exc}") from exc
    if not compiled_path.is_file() or compiled_path.stat().st_size == 0:
        raise CompileError(f"ezkl.compile_circuit wrote nothing to {compiled_path}")
    return compiled_path


def setup_keys(
    compiled_path: Path, vk_path: Path, pk_path: Path, srs_path: Path
) -> Path:
    """Derive the proving and verification keys against the local SRS."""
    ezkl = _import_ezkl()
    if not srs_path.is_file():
        raise SetupError(
            f"structured reference string {srs_path} is missing. It is a local, "
            "git-ignored input authenticated by a pinned digest; this tool never "
            "downloads it, restore the operator's copy and re-run."
        )
    vk_path.parent.mkdir(parents=True, exist_ok=True)
    pk_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        ezkl.setup(
            str(compiled_path), str(vk_path), str(pk_path), srs_path=str(srs_path)
        )
    except Exception as exc:  # the engine surfaces failures as assorted types
        raise SetupError(f"ezkl.setup failed: {exc}") from exc
    if not vk_path.is_file() or vk_path.stat().st_size == 0:
        raise SetupError(f"ezkl.setup produced no verification key at {vk_path}")
    return vk_path


def verify_pins(
    vk_path: Path, srs_path: Path, manifest: Mapping[str, Any]
) -> dict[str, Any]:
    """Check the built artifacts against the pinned digests and sizes."""
    observed: dict[str, Any] = {}
    artifacts = (
        ("verification key", vk_path, "vk_sha256", "vk_bytes"),
        ("structured reference string", srs_path, "srs_sha256", "srs_bytes"),
    )
    for label, path, digest_key, size_key in artifacts:
        if not path.is_file():
            raise PinMismatchError(f"{label} is missing at {path}")
        size = path.stat().st_size
        if size != manifest[size_key]:
            raise PinMismatchError(
                f"{label} at {path} is {size} bytes, manifest pins {manifest[size_key]}"
            )
        digest = _sha256_file(path)
        if digest != manifest[digest_key]:
            raise PinMismatchError(
                f"{label} at {path} has sha256 {digest}, "
                f"manifest pins {manifest[digest_key]}"
            )
        observed[digest_key] = digest
        observed[size_key] = size
    return observed


def build(
    workspace: Path, settings_path: Path, srs_path: Path, manifest: Mapping[str, Any]
) -> dict[str, Any]:
    """Run the pipeline in a workspace directory and return the pin observations."""
    workspace.mkdir(parents=True, exist_ok=True)
    onnx_path = workspace / "conservation.onnx"
    compiled_path = workspace / "conservation.compiled"
    vk_path = workspace / "vk.key"
    pk_path = workspace / "pk.key"

    export_onnx(onnx_path)
    _verify_onnx(onnx_path)
    LOG.info("onnx exported path=%s bytes=%d", onnx_path, onnx_path.stat().st_size)

    compile_circuit(onnx_path, compiled_path, settings_path)
    LOG.info(
        "circuit compiled path=%s bytes=%d sha256=%s (digest is not stable "
        "across rebuilds and is never compared to a pinned value)",
        compiled_path,
        compiled_path.stat().st_size,
        _sha256_file(compiled_path),
    )

    setup_keys(compiled_path, vk_path, pk_path, srs_path)
    LOG.info("keys derived vk=%s vk_bytes=%d", vk_path, vk_path.stat().st_size)

    return verify_pins(vk_path, srs_path, manifest)


def configure_logging(verbose: bool) -> None:
    """Send the build log to stdout so a summary line is grep-able."""
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)
    logger.propagate = False
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
    handler = logging.StreamHandler(stream=sys.stdout)
    handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    logger.addHandler(handler)


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    """Parse the command line: --check is the default, --out is the real build."""
    parser = argparse.ArgumentParser(
        prog="build_conservation_circuit.py",
        description=(
            "Export, compile and set up the conservation circuit, then check the "
            "verification key and the structured reference string against the "
            "digests pinned in artifacts/manifest.json."
        ),
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--check",
        action="store_true",
        help="build into a temporary directory, check the pins, write nothing",
    )
    mode.add_argument(
        "--out",
        metavar="DIR",
        default=None,
        help="write the build outputs into DIR instead of a temporary directory",
    )
    parser.add_argument("--verbose", action="store_true", help="log at DEBUG level")
    return parser.parse_args(argv)


def _warn_if_tracked(destination: Path) -> None:
    """Warn when a real build lands in a tracked artifact directory."""
    for tracked, label in ((CIRCUITS, "circuits"), (ARTIFACTS, "artifacts")):
        if destination == tracked.resolve():
            LOG.warning(
                "writing outputs into tracked %s/: the compiled circuit is not "
                "byte-stable, so do not commit what lands here",
                label,
            )


def run(argv: Optional[list[str]] = None) -> int:
    """Execute the build and return a process exit code."""
    args = parse_args(argv)
    configure_logging(args.verbose)

    try:
        manifest = load_manifest()
        scales = validate_settings(manifest)
        LOG.info(
            "settings validated path=%s input_scale=%d param_scale=%d logrows=%d",
            SETTINGS,
            scales["input_scale"],
            scales["param_scale"],
            scales["logrows"],
        )

        mode = "check" if args.out is None else "build"
        if args.out is None:
            with tempfile.TemporaryDirectory(prefix="harmos-conservation-") as scratch:
                summary = build(Path(scratch), SETTINGS, SRS, manifest)
        else:
            destination = Path(args.out).expanduser()
            if not destination.is_absolute():
                destination = Path.cwd() / destination
            destination = destination.resolve()
            _warn_if_tracked(destination)
            summary = build(destination, SETTINGS, SRS, manifest)

        LOG.info(
            "pins_ok mode=%s vk_sha256=%s vk_bytes=%d srs_sha256=%s srs_bytes=%d",
            mode,
            summary["vk_sha256"],
            summary["vk_bytes"],
            summary["srs_sha256"],
            summary["srs_bytes"],
        )
        return 0
    except BuildError as exc:
        LOG.error("%s: %s", type(exc).__name__, exc)
        return 1
    except Exception:
        LOG.exception("unexpected failure while building the conservation circuit")
        return 1


def main() -> int:
    """Console entry point."""
    return run(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())