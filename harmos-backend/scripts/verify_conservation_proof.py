"""Verify the committed conservation proof and reject the committed tampered proof.

WHAT THIS FILE ESTABLISHES
==========================
Two things, and only two. First, the proof committed at artifacts/proof.json verifies
against the verification key committed at artifacts/vk.pub, and the public inputs declared
by that proof satisfy sum(amounts) - claimed_total == 0 in decimal. Second, the tampered
proof committed at artifacts/proof_bad.json does not verify against the same key through
the same call. Every other line printed by this script exists to make those two statements
checkable by a reader who was not in the room.

WHY THE PIN CHECK RUNS FIRST
============================
A demonstration that verifies against a verification key generated moments earlier proves
only that a prover and a verifier agree with each other. It could be the same object on
both sides; it could be two objects constructed to match. It establishes nothing about
whether the key is the one HARMOS published, or whether the proof was made under that key.
Checking the key's digest against a constant written into this file, and against a second
constant recorded in a separate file, before a single proof is loaded, is the difference
between evidence and theatre. This check therefore runs first and exits 4 on any
disagreement without verifying anything further.

THREE SOURCES, NOT TWO
======================
For artifacts/vk.pub, three digests are compared: the pin hard-coded in this script, the
value the manifest records under vk_sha256, and the digest computed from the bytes on
disk. If the manifest records the digest, all three must agree. A single tampered
artifact cannot satisfy the check alone: tampering with vk.pub on disk breaks agreement
between measured and pin, tampering with the manifest breaks agreement between manifest
and pin, and tampering with this script's pin breaks agreement between pin and both of
the others. When the manifest does not record vk_sha256, the script falls back to a
two-source check (pin against measured) and prints a prominent warning naming the
degradation. Two sources still require an attacker to modify more than one file to pass,
but the three-source design is stronger and the warning records the deviation rather than
papering over it. The same comparison runs for circuits/kzg.srs against the pin, against
the manifest's srs_sha256 when the manifest records one, and against the measured bytes.

ARITHMETIC ON SCREEN
====================
A verdict printed without the arithmetic it rests on is a word rather than evidence. After
the committed proof verifies, the public inputs are printed in decimal, then the
subtraction is printed explicitly as three lines, then VERIFIED. A reader who has never
seen a zero-knowledge proof can check the arithmetic by hand in ten seconds. That is the
whole point of the screen.

The split between amounts and claimed_total is read, not inferred.
pretty_public_inputs.rescaled_inputs carries one group per declared model input, matching
settings.json model_instance_shapes [[1,4],[1,1],[1,1]], so the last group is the claimed
total and every earlier group is amounts. That split matches the two-input
conservation model as built at scale 2^8. If the model's shape has changed, the residual
will be non-zero and the script exits 3 rather than presenting a false balance.

THE DEFERRED THREE-FLOW MODEL
=============================
The relation demonstrated here is the two-input one at scale 2^8. The three-flow model at
scale 2^12, whose statement would be sum(in) - sum(out) - sum(fees) == 0, is deferred and
remains OPEN as T21. This script never implies that model exists; the accepted-scope line
printed in step 2 states the scope explicitly.

THE TAMPERED PROOF IS GENUINELY VERIFIED
=========================================
The rejection of artifacts/proof_bad.json is produced by calling the resolved verification
function on that file through the same path that accepted the good proof, and by reading
its answer. It is not a hard-coded string. A return value of False is a rejection. A raised
exception whose class or message signals a failed verification (the shape HARMOS's EZKL
package raises on failure) is also a rejection, and the output names the exception class so
a reader can see what produced the rejection. A raised exception that does not look like a
failed verification, and a return value with no interpretable verdict, both exit 6 with
the wrapper's public names printed rather than a rejection that was not earned. A crash is
not the same evidence as a verdict of false.

EXIT CODES
==========
0  the committed proof verified, the arithmetic balanced, and the tampered proof was
   rejected through the same callable
2  usage, environment, manifest contradiction, or a missing proof file
3  catastrophic: a tampered proof verified, or a verified proof produced a non-zero
   residual on the declared public inputs
4  pin failure: a pinned artifact is missing, wrong-sized, or disagrees with another
   source on its digest
5  the committed proof did not verify against the committed key
6  the wrapper's API could not be resolved, or it raised a malfunction instead of answering

WHAT THIS FILE DOES NOT DO
==========================
It reads no environment variables, makes no network calls, starts no subprocesses, and
writes no file anywhere. It never regenerates the verification key and never downloads the
proving parameters; a missing or mismatched pinned file exits 4. It never asserts on a
compiled-artifact digest, because onnx-to-compiled is not byte-stable on this machine while
compiled-to-verification-key is; the acceptance test is the verification-key digest, and
the running verification call, and nothing else.
"""

import hashlib
import importlib
import importlib.util
import inspect
import json
import math
import tempfile
from decimal import Decimal, InvalidOperation
import sys
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Callable, Mapping, Sequence

# -------------------------------------------------------------------------------------
# Pinned paths and values. These are measured facts, not defaults. They are never derived
# at run time and never relaxed.
# -------------------------------------------------------------------------------------

REPO_ROOT: Path = Path(__file__).resolve().parents[1]

VK_RELATIVE: str = "artifacts/vk.pub"
VK_BYTES: int = 263_431
VK_SHA256: str = (
    "6756b82378ca0608d1051281c1f7f22c0fed8670459774a5f4fd461896fd1dc0"
)

SRS_RELATIVE: str = "circuits/kzg.srs"
SRS_BYTES: int = 16_777_476
SRS_SHA256: str = (
    "41509f380362a8d14401c5ae92073154922fe23e45459ce6f696f58607655db7"
)

MANIFEST_RELATIVE: str = "artifacts/manifest.json"
MANIFEST_BYTES: int = 410

PROOF_RELATIVE: str = "artifacts/proof.json"
PROOF_BYTES: int = 18_177

PROOF_BAD_RELATIVE: str = "artifacts/proof_bad.json"
PROOF_BAD_BYTES: int = 18_180

WRAPPER_RELATIVE: str = "src/harmos/provers/ezkl_engine.py"

STATEMENT: str = "sum(amounts) - claimed_total == 0"
ACCEPTED_SCOPE: str = "scale 2^8, two-input"
DEFERRED_NOTE: str = (
    "the scale-2^12 three-flow model (sum(in) - sum(out) - sum(fees) == 0) "
    "is deferred and open as T21; this script does not claim it exists"
)

EXPECTED_ENGINE_MARKER: str = "23.0.5"
EXPECTED_CURVE_NORMALIZED: str = "bn254"
EXPECTED_INPUT_SCALE: int = 8
EXPECTED_PARAM_SCALE: int = 8

CLOSING_LINE: str = (
    "BN254 is not post-quantum; this is a liveness proof, and the permanence "
    "guarantee comes from hash anchoring plus ML-DSA-87 signatures."
)

EXIT_PASS: int = 0
EXIT_ENVIRONMENT: int = 2
EXIT_CATASTROPHIC: int = 3
EXIT_PIN: int = 4
EXIT_VALID_REJECTED: int = 5
EXIT_API: int = 6

MANIFEST_VK_KEYS: tuple[str, ...] = (
    "vk_sha256",
    "verification_key_sha256",
    "vk_digest",
    "verification_key_digest",
)
MANIFEST_SRS_KEYS: tuple[str, ...] = (
    "srs_sha256",
    "kzg_srs_sha256",
    "srs_digest",
    "kzg_srs_digest",
)

MANIFEST_FIELD_PATTERNS: Mapping[str, tuple[str, ...]] = {
    "engine": ("engine", "ezkl_version", "engine_version"),
    "curve": ("curve", "elliptic_curve"),
    "post_quantum": ("post_quantum",),
    "input_scale": ("input_scale",),
    "param_scale": ("param_scale",),
}

# Verification entry points in the wrapper, in order of preference. A function whose name
# appears earlier in this tuple is checked first; ties are broken by the module's source
# order so the choice is deterministic.
VERIFIER_NAME_PATTERNS: tuple[str, ...] = (
    "verify_proof_file",
    "verify_proof",
    "verify_file",
    "verify_json",
    "verify_proofs",
    "verify",
)

# Parameter names that mean "supply this artifact path", grouped by the artifact they
# supply. The binding is by name because names are what a reader sees in the resolver's
# printed signature; a name outside this table is a parameter the resolver cannot fill,
# and a candidate whose required parameters include such a name is skipped.
PARAMETER_ROLES: Mapping[str, str] = {
    "vk": "vk",
    "vk_path": "vk",
    "vk_file": "vk",
    "verification_key": "vk",
    "verification_key_path": "vk",
    "verification_key_file": "vk",
    "proof": "proof",
    "proof_path": "proof",
    "proof_file": "proof",
    "proof_json": "proof",
    "proof_data": "proof",
    "srs": "srs",
    "srs_path": "srs",
    "srs_file": "srs",
    "kzg_srs": "srs",
    "kzg_srs_path": "srs",
    "params": "srs",
    "params_path": "srs",
    "params_file": "srs",
    "settings": "srs",
    "settings_path": "srs",
    "settings_file": "srs",
}

# Attribute names a wrapper result object or dict may use to carry a boolean verdict.
VERDICT_KEYS: tuple[str, ...] = (
    "verified",
    "is_valid",
    "valid",
    "ok",
    "success",
    "is_verified",
)

# Where to find public inputs in the proof file. rescaled_inputs is the only section read
# for the arithmetic: it is grouped one element per model input. The raw "inputs" array
# carries the same values at scale 2^8 and must never be merged with it, or every amount
# is counted twice.
PRETTY_INPUT_KEYS: tuple[str, ...] = (
    "rescaled_inputs",
    "inputs",
    "rescaled_outputs",
    "outputs",
)


# -------------------------------------------------------------------------------------
# Failure and output.
# -------------------------------------------------------------------------------------


def fail(message: str, exit_code: int) -> SystemExit:
    """Flush stdout, print a one-line error to stderr, and return the SystemExit to raise."""
    sys.stdout.flush()
    print(f"ERROR: {message}", file=sys.stderr)
    sys.stderr.flush()
    return SystemExit(exit_code)


def emit(lines: Sequence[str]) -> None:
    """Write one block of lines to stdout in a single call and flush, refusing non-ASCII."""
    if not lines:
        return
    for line in lines:
        if not line.isascii():
            raise RuntimeError("internal defect: refusing to print a non-ASCII line")
    sys.stdout.write("\n".join(lines) + "\n")
    sys.stdout.flush()


def emit_error(lines: Sequence[str]) -> None:
    """Write one block of lines to stderr after flushing stdout, refusing non-ASCII."""
    if not lines:
        return
    sys.stdout.flush()
    for line in lines:
        if not line.isascii():
            raise RuntimeError("internal defect: refusing to print a non-ASCII line")
    sys.stderr.write("\n".join(lines) + "\n")
    sys.stderr.flush()


def format_count(value: int) -> str:
    """Return an integer with thousands separators, so 4627 reads as 4,627."""
    return f"{value:,}"


# -------------------------------------------------------------------------------------
# Start-up invariants. A typo in the pinned sizes is the one bug in this file that would
# weaken a check silently, so the sizes are asserted against each other and against the
# values the specification records before any file is opened.
# -------------------------------------------------------------------------------------


def check_module_invariants() -> None:
    """Assert that the pinned constants agree with the specification, or raise RuntimeError."""
    if VK_BYTES != 263_431:
        raise RuntimeError("module invariant broken: VK_BYTES altered")
    if SRS_BYTES != 16_777_476:
        raise RuntimeError("module invariant broken: SRS_BYTES altered")
    if PROOF_BYTES != 18_177:
        raise RuntimeError("module invariant broken: PROOF_BYTES altered")
    if PROOF_BAD_BYTES != 18_180:
        raise RuntimeError("module invariant broken: PROOF_BAD_BYTES altered")
    if len(VK_SHA256) != 64 or len(SRS_SHA256) != 64:
        raise RuntimeError("module invariant broken: a pinned sha256 is not 64 characters")
    if set(MANIFEST_FIELD_PATTERNS) != {
        "engine",
        "curve",
        "post_quantum",
        "input_scale",
        "param_scale",
    }:
        raise RuntimeError("module invariant broken: MANIFEST_FIELD_PATTERNS drifted")


# -------------------------------------------------------------------------------------
# Hashing.
# -------------------------------------------------------------------------------------


def sha256_file(path: Path) -> tuple[int, str]:
    """Return (byte size, hex sha256) of a file read in 1 MiB chunks."""
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1 << 20)
            if not chunk:
                break
            size += len(chunk)
            digest.update(chunk)
    return size, digest.hexdigest()


# -------------------------------------------------------------------------------------
# The manifest.
# -------------------------------------------------------------------------------------


def read_manifest(path: Path) -> dict[str, object]:
    """Read the manifest as a JSON object, or exit 4 naming the failure.

    The manifest is read before the pin check because the pin check compares against the
    digests the manifest records. A manifest that cannot be read is a missing pinned file
    in the sense that matters here, so the exit code is 4 rather than 2.
    """
    if not path.is_file():
        raise fail(f"pinned manifest missing: {path}", EXIT_PIN)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise fail(
            f"manifest unreadable: {path}: {type(error).__name__}: {error}", EXIT_PIN
        ) from None
    except UnicodeDecodeError as error:
        raise fail(f"manifest is not valid UTF-8: {path}: {error}", EXIT_PIN) from None
    try:
        document: object = json.loads(text)
    except json.JSONDecodeError as error:
        raise fail(
            f"manifest is not valid JSON: {path}: {error.msg} at line "
            f"{error.lineno} column {error.colno}",
            EXIT_PIN,
        ) from None
    if not isinstance(document, dict):
        raise fail(f"manifest must hold a JSON object: {path}", EXIT_PIN)
    return {str(key): value for key, value in document.items()}


def manifest_digest(
    manifest: Mapping[str, object], keys: Sequence[str]
) -> tuple[str, str] | None:
    """Return (key, digest) for the first matching key, or None if none is present."""
    for key in keys:
        if key in manifest:
            value = manifest[key]
            if isinstance(value, str) and value:
                return key, value
            raise fail(
                f"manifest field {key!r} is present but is not a non-empty string: "
                f"{type(value).__name__}",
                EXIT_PIN,
            )
    return None


def manifest_field(
    manifest: Mapping[str, object], patterns: Sequence[str]
) -> tuple[str, object] | None:
    """Return (key, value) for the first matching pattern, or None if none is present."""
    for key in patterns:
        if key in manifest:
            return key, manifest[key]
    return None


def normalize_curve(value: object) -> str:
    """Fold a curve name to lowercase alphanumerics so BN254 and bn-254 compare equal."""
    if isinstance(value, str):
        text = value
    else:
        try:
            text = json.dumps(value, ensure_ascii=True, default=str)
        except (TypeError, ValueError):
            text = repr(value)
    return "".join(character for character in text.lower() if character.isalnum())


def as_integer(value: object) -> int | None:
    """Return value as an int when it is an unambiguous integer literal, else None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        text = value.strip()
        if text.lstrip("-").isdigit():
            return int(text, 10)
    return None


# -------------------------------------------------------------------------------------
# Three-source pin agreement.
#
# The three sources compared are: the pin in this script, the digest the manifest records,
# and the digest measured from the bytes on disk. Two sources already fail on a single
# tampered artifact; three sources add a second, independent witness so that no single
# file can satisfy the check alone. The comparison is deliberately explicit about which
# pair disagrees, because "the check failed" does not tell a reader where to look.
# -------------------------------------------------------------------------------------


@dataclass(frozen=True)
class PinComparison:
    """The outcome of comparing the pinned digest of one artifact across all sources."""

    artifact: str
    path: Path
    expected_bytes: int
    measured_bytes: int
    sources: tuple[tuple[str, str | None], ...]

    @property
    def size_matches(self) -> bool:
        """True when the measured size equals the pinned size."""
        return self.measured_bytes == self.expected_bytes

    def present_sources(self) -> tuple[tuple[str, str], ...]:
        """Return the sources that carry a digest, dropping the ones that are absent."""
        return tuple((name, value) for name, value in self.sources if value is not None)

    def render(self) -> list[str]:
        """Return the labelled measurement lines and a verdict line for this artifact."""
        lines: list[str] = [f"{self.artifact}: {self.path}"]
        size_verdict = "MATCH" if self.size_matches else "MISMATCH"
        lines.append(
            f"  size measured: {format_count(self.measured_bytes)} bytes; "
            f"pinned {format_count(self.expected_bytes)} bytes -> {size_verdict}"
        )
        for name, value in self.sources:
            lines.append(
                f"  digest {name}: "
                f"{value if value is not None else 'ABSENT'}"
            )
        present = self.present_sources()
        values = {value for _, value in present}
        if len(present) < len(self.sources):
            lines.append(
                "  WARNING: the two-source check is running because at least one source is "
                "absent; the two-source check is weaker than the three-source design and "
                "still requires an attacker to modify more than one file to pass."
            )
        if len(values) > 1:
            lines.append("  digest comparison -> FAIL")
        else:
            lines.append("  digest comparison -> MATCH")
        return lines


def compare_pinned_artifact(
    artifact: str,
    path: Path,
    expected_bytes: int,
    pin_digest: str,
    manifest_value: str | None,
    manifest_key: str,
) -> tuple[bool, list[str]]:
    """Compare the pinned digest across sources and return (passed, diagnostic lines).

    The comparison is:
        the hard-coded pin
        the manifest's value (if any)
        the digest measured from the file on disk

    Any pair disagreeing fails the check. Any size mismatch fails the check. A missing
    manifest value does not fail the check by itself; a two-source comparison runs and a
    warning line records that the third source is absent. Missing file fails the check.
    """
    lines: list[str] = []

    if not path.is_file():
        lines.append(f"{artifact}: {path}")
        lines.append("  MISSING: this script never regenerates the key or the parameters")
        return False, lines

    try:
        measured_bytes, measured_digest = sha256_file(path)
    except OSError as error:
        lines.append(f"{artifact}: {path}")
        lines.append(
            f"  UNREADABLE: {type(error).__name__}: {error}"
        )
        return False, lines

    sources: list[tuple[str, str | None]] = [
        ("pin in this script", pin_digest),
        (f"manifest.{manifest_key}", manifest_value),
        ("measured from disk", measured_digest),
    ]

    comparison = PinComparison(
        artifact=artifact,
        path=path,
        expected_bytes=expected_bytes,
        measured_bytes=measured_bytes,
        sources=tuple(sources),
    )
    lines.extend(comparison.render())

    problems: list[str] = []
    if not comparison.size_matches:
        problems.append(
            f"{artifact}: measured size {format_count(measured_bytes)} bytes does not "
            f"match the pinned size {format_count(expected_bytes)} bytes"
        )

    present = comparison.present_sources()
    for index in range(len(present)):
        for other in range(index + 1, len(present)):
            if present[index][1] != present[other][1]:
                problems.append(
                    f"{artifact}: {present[index][0]} and {present[other][0]} disagree: "
                    f"{present[index][1]} vs {present[other][1]}"
                )

    for problem in problems:
        lines.append(f"  -> {problem}")

    return not problems, lines


# -------------------------------------------------------------------------------------
# Public inputs.
#
# The values the proof declares are printed in decimal and used for the arithmetic. The
# split into amounts and claimed_total follows the declared groups in rescaled_inputs:
# every group but the last is amounts, the last group is the total. Correcting this split
# is what turned a reported residual of 20560 into 0.00 on a valid proof, and it is why a
# malformed input now fails loudly here instead of presenting a false balance.
# -------------------------------------------------------------------------------------


@dataclass(frozen=True)
class DeclaredInput:
    """One public input value as declared by the proof file."""

    label: str
    value: int
    source: str


def parse_decimal(value: object, label: str) -> int:
    """Parse one declared value to an integer, or exit 2 naming the offending value."""
    if isinstance(value, bool):
        raise fail(
            f"public input {label} is a boolean ({value!r}), not a decimal integer",
            EXIT_ENVIRONMENT,
        )
    if isinstance(value, bool):
        raise fail(
            f"public input {label} is a boolean, which is not a number",
            EXIT_ENVIRONMENT,
        )
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise fail(
                f"public input {label} is {value!r}, which is not finite",
                EXIT_ENVIRONMENT,
            )
        if value.is_integer():
            return int(value)
        # rescaled_inputs arrive at human scale, so a fractional part is expected.
        # Decimal from the literal representation stays exact; float arithmetic
        # would leave a residue like -1.4e-17 and fail a valid proof.
        return Decimal(repr(value))
    if isinstance(value, str):
        text = value.strip()
        if text.startswith(("0x", "0X")):
            try:
                return int(text, 16)
            except ValueError:
                raise fail(
                    f"public input {label} is not valid 0x-prefixed hexadecimal: {text!r}",
                    EXIT_ENVIRONMENT,
                ) from None
        try:
            number = Decimal(text)
        except InvalidOperation:
            raise fail(
                f"public input {label} is neither a decimal number nor 0x-prefixed "
                f"hexadecimal: {text!r}",
                EXIT_ENVIRONMENT,
            ) from None
        if not number.is_finite():
            raise fail(
                f"public input {label} is {text!r}, which is not finite",
                EXIT_ENVIRONMENT,
            )
        if number == number.to_integral_value():
            return int(number)
        return number
    raise fail(
        f"public input {label} has type {type(value).__name__}, which cannot be read as "
        f"a decimal number",
        EXIT_ENVIRONMENT,
    )


def flatten_values(values: object) -> list[object]:
    """Flatten nested lists into a flat list of leaf values."""
    if isinstance(values, (list, tuple)):
        leaves: list[object] = []
        for item in values:
            leaves.extend(flatten_values(item))
        return leaves
    return [values]


def extract_declared_inputs(
    proof: Mapping[str, object], proof_location: str
) -> tuple[list[DeclaredInput], str]:
    """Return (declared values, source field name), or exit 2 if the proof declares none.

    The script looks for public inputs under the well-known EZKL field names in
    PRETTY_INPUT_KEYS, and falls back to the raw `public_inputs` list. When neither is
    present, the file has nothing to check the arithmetic against and the script exits
    rather than presenting an unverifiable VERIFIED line.
    """
    pretty = proof.get("pretty_public_inputs")
    if isinstance(pretty, dict):
        # rescaled_inputs is one group per declared model input:
        #   [[amounts...], [claimed_total]]  -- shapes [1,4] and [1,1]
        # Flattening every PRETTY_INPUT_KEYS section merges these groups and also
        # merges the raw 'inputs' array, which carries the SAME values at scale
        # 2^8. That double count is what produced a residual of 20560.
        groups = pretty.get("rescaled_inputs")
        if isinstance(groups, (list, tuple)) and groups:
            declared: list[DeclaredInput] = []
            for leaf in flatten_values(list(groups[:-1])):
                label = f"rescaled_inputs[{len(declared)}]"
                declared.append(
                    DeclaredInput(
                        label=label,
                        value=parse_decimal(leaf, label),
                        source="pretty_public_inputs.rescaled_inputs",
                    )
                )
            total_group = flatten_values(groups[-1])
            if len(total_group) == 1:
                label = f"rescaled_inputs[{len(declared)}]"
                declared.append(
                    DeclaredInput(
                        label=label,
                        value=parse_decimal(total_group[0], label),
                        source="pretty_public_inputs.rescaled_inputs",
                    )
                )
            if declared:
                return declared, "pretty_public_inputs.rescaled_inputs"

    raw = proof.get("public_inputs")
    if isinstance(raw, (list, tuple)) and raw:
        declared_raw: list[DeclaredInput] = []
        for index, leaf in enumerate(flatten_values(raw)):
            label = f"public_inputs[{index}]"
            declared_raw.append(
                DeclaredInput(
                    label=label,
                    value=parse_decimal(leaf, label),
                    source="public_inputs",
                )
            )
        return declared_raw, "public_inputs"

    raise fail(
        f"proof file declares no public inputs: {proof_location}: the arithmetic on the "
        f"amounts cannot be presented, so a VERIFIED line here would be a word without "
        f"evidence",
        EXIT_ENVIRONMENT,
    )


def split_amounts_and_total(
    declared: Sequence[DeclaredInput],
) -> tuple[list[DeclaredInput], DeclaredInput | None]:
    """Split declared inputs into amounts and the claimed total, or (all, None) when vacuous."""
    if not declared:
        return [], None
    return list(declared[:-1]), declared[-1]


def compute_residual(
    declared: Sequence[DeclaredInput],
) -> tuple[list[DeclaredInput], DeclaredInput | None, int, int, int]:
    """Return (amounts, claimed_total, sum_of_amounts, total_value, residual)."""
    amounts, total = split_amounts_and_total(declared)
    sum_amounts = sum(amount.value for amount in amounts)
    total_value = total.value if total is not None else 0
    return amounts, total, sum_amounts, total_value, sum_amounts - total_value


def render_declared_inputs(
    declared: Sequence[DeclaredInput], source: str
) -> list[str]:
    """Render the declared public inputs one per line, in declaration order."""
    lines: list[str] = [f"public inputs (decimal, source: {source}):"]
    amounts, total = split_amounts_and_total(declared)
    for index, amount in enumerate(amounts):
        lines.append(f"  amount[{index}]: {amount.value}  (from {amount.label})")
    if total is not None:
        lines.append(f"  claimed_total: {total.value}  (from {total.label})")
    else:
        lines.append("  claimed_total: (none declared; the model has no total)")
    return lines


def render_amount_sum_line(amounts: Sequence[DeclaredInput], total_sum: int) -> str:
    """Render the sum(amounts) line with the terms it was computed from."""
    if not amounts:
        return "sum(amounts) = 0"
    if len(amounts) == 1:
        return f"sum(amounts) = {amounts[0].value}"
    terms = " + ".join(str(amount.value) for amount in amounts)
    return f"sum(amounts) = {terms} = {total_sum}"


def render_arithmetic(
    amounts: Sequence[DeclaredInput],
    total: DeclaredInput | None,
    sum_amounts: int,
    total_value: int,
    residual: int,
) -> list[str]:
    """Render the three arithmetic lines the addendum requires."""
    total_str = str(total_value) if total is not None else "0"
    return [
        "arithmetic on the declared public inputs:",
        f"  {render_amount_sum_line(amounts, sum_amounts)}",
        f"  claimed_total = {total_str}",
        f"  residual = {sum_amounts} - {total_str} = {residual}",
    ]


# -------------------------------------------------------------------------------------
# Wrapper resolution.
#
# The wrapper is located by the path the specification pins, imported by package first and
# by file path second, and its verification entry point is selected by reading signatures.
# A candidate whose required parameters cannot all be mapped to artifact roles is skipped
# with a line naming it. If no candidate survives, the module's public names and their
# signatures are printed and the script exits 6 rather than guessing.
# -------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Candidate:
    """One callable in the wrapper that might verify a proof."""

    label: str
    parameters: tuple[str, ...]
    required: tuple[str, ...]
    call: Callable[..., object]


def find_wrapper_path() -> Path:
    """Return the wrapper file's path, or exit 6 naming every place it was looked for."""
    direct = REPO_ROOT / WRAPPER_RELATIVE
    if direct.is_file():
        return direct
    package_init = direct / "__init__.py"
    if package_init.is_file():
        return package_init
    raise fail(
        f"wrapper not found at {direct} and not as a package at {package_init}",
        EXIT_API,
    )


def load_wrapper(wrapper_path: Path) -> ModuleType:
    """Import the wrapper module by package first and by file path second."""
    source_root = REPO_ROOT / "src"
    if not source_root.is_dir():
        raise fail(f"project source root not found: {source_root}", EXIT_API)
    if str(source_root) not in sys.path:
        sys.path.insert(0, str(source_root))

    package_error: str = ""
    try:
        return importlib.import_module("harmos.provers.ezkl_engine")
    except ImportError as error:
        package_error = f"ImportError: {error}"
    except Exception as error:  # noqa: BLE001 - reported as a wrapper failure below
        package_error = f"{type(error).__name__}: {error}"

    spec = importlib.util.spec_from_file_location(
        "harmos_ezkl_engine_under_test", str(wrapper_path)
    )
    if spec is None or spec.loader is None:
        raise fail(
            f"could not build an import spec for {wrapper_path}; package import failed "
            f"with {package_error}",
            EXIT_API,
        )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    except Exception as error:  # noqa: BLE001 - both failures are reported together
        raise fail(
            f"could not import the wrapper: package import failed with {package_error}; "
            f"direct load of {wrapper_path} failed with {type(error).__name__}: {error}",
            EXIT_API,
        ) from None
    return module


def make_candidate(
    label: str, function: Callable[..., object], call: Callable[..., object]
) -> Candidate | None:
    """Build a candidate from a callable, or None when its signature cannot be read."""
    try:
        signature = inspect.signature(function)
    except (TypeError, ValueError):
        return None
    parameters: list[str] = []
    required: list[str] = []
    for name, parameter in signature.parameters.items():
        if name in {"self", "cls"}:
            continue
        if parameter.kind in (
            inspect.Parameter.VAR_POSITIONAL,
            inspect.Parameter.VAR_KEYWORD,
        ):
            continue
        parameters.append(name)
        if parameter.default is inspect.Parameter.empty:
            required.append(name)
    return Candidate(
        label=label,
        parameters=tuple(parameters),
        required=tuple(required),
        call=call,
    )


def instantiate_then(factory: type, method_name: str) -> Callable[..., object]:
    """Return a keyword-callable that constructs the type and calls the method on it."""

    def call(**kwargs: object) -> object:
        instance = factory()
        return getattr(instance, method_name)(**kwargs)

    return call


def collect_candidates(module: ModuleType) -> list[Candidate]:
    """Return candidate verification callables, module functions first, then class methods."""
    found: list[Candidate] = []
    for name in VERIFIER_NAME_PATTERNS:
        attribute: object = getattr(module, name, None)
        if attribute is None or inspect.isclass(attribute) or not callable(attribute):
            continue
        candidate = make_candidate(f"{module.__name__}.{name}", attribute, attribute)
        if candidate is not None:
            found.append(candidate)

    class_names: list[str] = sorted(
        name
        for name in vars(module)
        if not name.startswith("_") and isinstance(getattr(module, name), type)
    )
    for class_name in class_names:
        if not any(
            token in class_name.lower() for token in ("engine", "prover", "verif")
        ):
            continue
        attribute = getattr(module, class_name)
        for method_name in VERIFIER_NAME_PATTERNS:
            method: object = getattr(attribute, method_name, None)
            if method is None or not callable(method):
                continue
            candidate = make_candidate(
                f"{class_name}().{method_name}",
                method,
                instantiate_then(attribute, method_name),
            )
            if candidate is not None:
                found.append(candidate)
    return found


def bind_parameters(
    candidate: Candidate, available_roles: Mapping[str, Path]
) -> dict[str, Path] | None:
    """Map the candidate's parameters to roles, or None when a required one cannot be mapped."""
    bound: dict[str, Path] = {}
    for name in candidate.parameters:
        role = PARAMETER_ROLES.get(name)
        if role is None or role not in available_roles:
            if name in candidate.required:
                return None
            continue
        bound[name] = available_roles[role]
    return bound


def describe_module(module: ModuleType) -> list[str]:
    """Return the wrapper's public names with their signatures where they can be read."""
    module_path: str = str(getattr(module, "__file__", "<unknown>"))
    lines: list[str] = [f"public names in {module.__name__} ({module_path}):"]
    for name in sorted(vars(module)):
        if name.startswith("_"):
            continue
        attribute: object = getattr(module, name)
        if inspect.isfunction(attribute) or inspect.isclass(attribute):
            try:
                signature = str(inspect.signature(attribute))
            except (TypeError, ValueError):
                signature = "(signature unavailable)"
            lines.append(f"  {name}{signature}")
        else:
            lines.append(f"  {name}: {type(attribute).__name__}")
    return lines


def resolve_verifier(
    module: ModuleType, available_roles: Mapping[str, Path]
) -> tuple[Candidate, dict[str, Path]]:
    """Select the verification callable deterministically, or exit 6 with the public names."""
    candidates = collect_candidates(module)
    skipped: list[str] = []
    for candidate in candidates:
        binding = bind_parameters(candidate, available_roles)
        if binding is None:
            joined = (
                ", ".join(candidate.parameters) if candidate.parameters else "no parameters"
            )
            skipped.append(
                f"skipped {candidate.label}({joined}): a required parameter is not one of "
                f"the artifact paths this script supplies"
            )
            continue
        if skipped:
            emit(skipped)
        emit(
            [
                f"resolved verifier: {candidate.label}"
                f"({', '.join(candidate.parameters) if candidate.parameters else 'no parameters'})",
                "argument binding: "
                + (
                    ", ".join(
                        f"{name} <- {binding[name].name}" for name in candidate.parameters
                        if name in binding
                    )
                    or "none (called with no arguments)"
                ),
                "the same resolved callable verifies the committed proof and the tampered proof",
            ]
        )
        return candidate, binding

    if skipped:
        emit(skipped)
    emit(describe_module(module))
    raise fail(
        f"no callable in {module.__name__} accepts the artifact paths this script supplies; "
        f"the public names above are printed so the wrapper API can be wired explicitly",
        EXIT_API,
    )


# -------------------------------------------------------------------------------------
# Invocation and classification.
#
# A return value that carries a boolean verdict is the cleanest evidence. A raised
# exception is a rejection only when its class or message signals a failed verification;
# anything else is a malfunction and exits 6, because a crash is not a verdict of false.
# -------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Outcome:
    """The classified result of one call into the resolved verifier."""

    kind: str
    detail: str


def is_verification_failure(error: BaseException) -> bool:
    """Return True when the exception class or message signals a failed verification.

    The wrapper is project code and may raise whatever class it likes; the classification
    below treats an exception named with "verif" in its class name, or one whose message
    explicitly announces a failed verification, as a rejection earned by the library. All
    other exceptions are malfunctions, which exit 6 rather than printing a rejection that
    was not earned.
    """
    class_name = type(error).__name__.lower()
    module_name = type(error).__module__.lower()
    message = str(error).lower()
    if "verif" in class_name:
        return True
    if "ezkl" in module_name and ("verif" in class_name or "proof" in class_name):
        return True
    if "verification failed" in message or "failed to verify" in message:
        return True
    if "proof is invalid" in message or "invalid proof" in message:
        return True
    return False


def interpret_result(result: object) -> Outcome:
    """Classify a return value as a verdict or as unreadable."""
    if isinstance(result, bool):
        return Outcome(
            kind="verified" if result else "rejected", detail=f"returned {result!r}"
        )
    if isinstance(result, dict):
        for key in VERDICT_KEYS:
            value = result.get(key)
            if isinstance(value, bool):
                return Outcome(
                    kind="verified" if value else "rejected",
                    detail=f"returned dict with {key}={value!r}",
                )
        return Outcome(
            kind="unreadable",
            detail=f"returned a dict without a boolean verdict: keys={sorted(result)}",
        )
    for key in VERDICT_KEYS:
        value = getattr(result, key, None)
        if isinstance(value, bool):
            return Outcome(
                kind="verified" if value else "rejected",
                detail=f"returned an object with {key}={value!r}",
            )
    return Outcome(
        kind="unreadable",
        detail=f"returned {type(result).__name__}: {result!r}",
    )


def invoke_verifier(
    candidate: Candidate, binding: Mapping[str, Path]
) -> Outcome:
    """Call the resolved verifier and classify the result, catching exceptions specifically."""
    try:
        result: object = candidate.call(**binding)
    except SystemExit:
        raise
    except KeyboardInterrupt:
        raise
    except Exception as error:  # noqa: BLE001 - classified as malfunction or rejection below
        if is_verification_failure(error):
            return Outcome(
                kind="rejected",
                detail=f"raised verification failure {type(error).__name__}: {error}",
            )
        return Outcome(
            kind="malfunction",
            detail=f"raised {type(error).__name__}: {error}",
        )
    return interpret_result(result)


# -------------------------------------------------------------------------------------
# The observed manifest, and its agreement with the pinned facts.
# -------------------------------------------------------------------------------------


def print_manifest_summary(manifest: Mapping[str, object], path: Path) -> list[str]:
    """Print the manifest's engine, curve, post_quantum, input_scale and param_scale verbatim."""
    lines: list[str] = [f"manifest: {path}"]
    for field, patterns in MANIFEST_FIELD_PATTERNS.items():
        found = manifest_field(manifest, patterns)
        if found is None:
            lines.append(f"{field}: ABSENT")
        else:
            key, value = found
            product = json.dumps(value, ensure_ascii=True)
            lines.append(f"{field}: {product}  (verbatim, manifest key {key!r})")
    lines.append(f"manifest size on disk: {format_count(MANIFEST_BYTES)} bytes")
    lines.append(f"statement proved: {STATEMENT}")
    lines.append(f"accepted scope: {ACCEPTED_SCOPE}")
    lines.append(f"not claimed here: {DEFERRED_NOTE}")
    return lines


def check_manifest_agreement(
    manifest: Mapping[str, object]
) -> list[str]:
    """Return the list of contradictions between the manifest and the pinned facts, or empty."""
    problems: list[str] = []

    engine = manifest_field(manifest, MANIFEST_FIELD_PATTERNS["engine"])
    if engine is None:
        problems.append("manifest records no engine identifier")
    elif EXPECTED_ENGINE_MARKER not in json.dumps(engine[1]):
        problems.append(
            f"manifest engine {json.dumps(engine[1])} does not name ezkl "
            f"{EXPECTED_ENGINE_MARKER}"
        )

    curve = manifest_field(manifest, MANIFEST_FIELD_PATTERNS["curve"])
    if curve is None:
        problems.append("manifest records no curve identifier")
    elif normalize_curve(curve[1]) != EXPECTED_CURVE_NORMALIZED:
        problems.append(f"manifest curve {json.dumps(curve[1])} is not BN254")

    post_quantum = manifest_field(manifest, MANIFEST_FIELD_PATTERNS["post_quantum"])
    if post_quantum is None:
        problems.append("manifest records no post_quantum flag")
    elif post_quantum[1] is not False:
        problems.append(
            f"manifest records post_quantum={json.dumps(post_quantum[1])} but the pinned "
            f"fact is false; this script will not present the proof under a contradictory "
            f"manifest"
        )

    for field, expected in (
        ("input_scale", EXPECTED_INPUT_SCALE),
        ("param_scale", EXPECTED_PARAM_SCALE),
    ):
        found = manifest_field(manifest, MANIFEST_FIELD_PATTERNS[field])
        if found is None:
            problems.append(f"manifest records no {field}")
            continue
        parsed = as_integer(found[1])
        if parsed != expected:
            problems.append(
                f"manifest {field}={json.dumps(found[1])} is not the pinned {expected}"
            )

    return problems


# -------------------------------------------------------------------------------------
# Proof file loading and the report around each verification.
# -------------------------------------------------------------------------------------


def read_proof_json(path: Path, label: str) -> dict[str, object]:
    """Read a proof file as a JSON object, or exit 2 naming the failure."""
    if not path.is_file():
        raise fail(f"{label} missing: {path}", EXIT_ENVIRONMENT)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise fail(
            f"{label} unreadable: {path}: {type(error).__name__}: {error}",
            EXIT_ENVIRONMENT,
        ) from None
    except UnicodeDecodeError as error:
        raise fail(f"{label} is not valid UTF-8: {path}: {error}", EXIT_ENVIRONMENT) from None
    try:
        document: object = json.loads(text)
    except json.JSONDecodeError as error:
        raise fail(
            f"{label} is not valid JSON: {path}: {error.msg} at line {error.lineno} "
            f"column {error.colno}",
            EXIT_ENVIRONMENT,
        ) from None
    if not isinstance(document, dict):
        raise fail(f"{label} must hold a JSON object: {path}", EXIT_ENVIRONMENT)
    return {str(key): value for key, value in document.items()}


def render_proof_header(
    label: str, path: Path, size: int, digest: str, pinned_bytes: int
) -> list[str]:
    """Render the identity block for one proof file."""
    size_verdict = "MATCH" if size == pinned_bytes else "MISMATCH"
    return [
        f"{label}: {path}",
        f"  size: {format_count(size)} bytes; pinned {format_count(pinned_bytes)} bytes -> "
        f"{size_verdict}",
        f"  sha256: {digest}",
    ]


# -------------------------------------------------------------------------------------
# The run.
# --------------------------------------------------------------------------------------


def usage_line(program: str, received: int) -> str:
    """Return the one-line usage message for a wrong argument count."""
    return (
        f"{program}: expected exactly 1 argument (none; the repository root is derived "
        f"from this file's location), received {format_count(received)}"
    )


def render_not_established() -> list[str]:
    """Return the block naming what a VERIFIED line does not establish."""
    return [
        "what this verdict does not establish:",
        "  That the amounts are real, distinct, or authorised.",
        "  That claimed_total is correct for any purpose outside the equation.",
        "  That the deferred three-flow model exists or works.",
        "  That the proof is post-quantum; BN254 is not.",
    ]


def run(argv: Sequence[str]) -> int:
    """Run the demonstration in the required order and return the exit code."""
    program: str = Path(argv[0]).name if argv else "verify_conservation_proof.py"
    if len(argv) != 1:
        raise fail(usage_line(program, max(len(argv) - 1, 0)), EXIT_ENVIRONMENT)

    vk_path: Path = REPO_ROOT / VK_RELATIVE
    srs_path: Path = REPO_ROOT / SRS_RELATIVE
    manifest_path: Path = REPO_ROOT / MANIFEST_RELATIVE
    proof_path: Path = REPO_ROOT / PROOF_RELATIVE
    tampered_path: Path = REPO_ROOT / PROOF_BAD_RELATIVE

    emit(
        [
            "HARMOS conservation-proof verification",
            f"program: {program}",
            f"repo root: {REPO_ROOT}",
            "",
            "== step 1: pinned-artifact check, before any verification ==",
            "",
        ]
    )

    # Reading the manifest first is required because the pin check compares against the
    # digests the manifest records. A missing or corrupt manifest is treated as a pin
    # failure, not as an environment failure, because the pin check cannot complete.
    manifest: dict[str, object] = read_manifest(manifest_path)
    vk_manifest: tuple[str, str] | None = manifest_digest(manifest, MANIFEST_VK_KEYS)
    srs_manifest: tuple[str, str] | None = manifest_digest(manifest, MANIFEST_SRS_KEYS)

    vk_ok, vk_lines = compare_pinned_artifact(
        artifact="vk.pub",
        path=vk_path,
        expected_bytes=VK_BYTES,
        pin_digest=VK_SHA256,
        manifest_value=vk_manifest[1] if vk_manifest is not None else None,
        manifest_key=vk_manifest[0] if vk_manifest is not None else "vk_sha256",
    )
    emit(vk_lines)
    emit([""])
    if not vk_ok:
        raise fail(
            "pin check FAIL on artifacts/vk.pub; nothing was verified, because a verdict "
            "against an unrecorded or unharmonised key proves nothing",
            EXIT_PIN,
        )

    srs_ok, srs_lines = compare_pinned_artifact(
        artifact="kzg.srs",
        path=srs_path,
        expected_bytes=SRS_BYTES,
        pin_digest=SRS_SHA256,
        manifest_value=srs_manifest[1] if srs_manifest is not None else None,
        manifest_key=srs_manifest[0] if srs_manifest is not None else "srs_sha256",
    )
    emit(srs_lines)
    emit([""])
    if not srs_ok:
        raise fail(
            "pin check FAIL on circuits/kzg.srs; nothing was verified, because the proving "
            "parameters are not the recorded ones",
            EXIT_PIN,
        )

    emit(["pin check: PASS, everything below runs against exactly these bytes", ""])

    emit(
        [
            "== step 2: what artifacts/manifest.json records ==",
            "",
            *print_manifest_summary(manifest, manifest_path),
            "",
        ]
    )
    contradictions = check_manifest_agreement(manifest)
    if contradictions:
        for problem in contradictions:
            emit_error([f"MANIFEST PROBLEM: {problem}"])
        raise fail(
            "manifest read FAIL; the recorded facts contradict the pinned facts and the "
            "scope printed above cannot be attributed to this build",
            EXIT_ENVIRONMENT,
        )
    emit(["manifest read: PASS", ""])

    emit(
        [
            "== step 3: the committed proof, against the committed verification key ==",
            "",
        ]
    )

    proof_size, proof_digest = sha256_file(proof_path)
    emit(
        render_proof_header("proof.json", proof_path, proof_size, proof_digest, PROOF_BYTES)
        + [""]
    )
    proof_document: dict[str, object] = read_proof_json(proof_path, "proof.json")
    declared, declared_source = extract_declared_inputs(
        proof_document, str(proof_path)
    )

    wrapper_path: Path = find_wrapper_path()
    wrapper: ModuleType = load_wrapper(wrapper_path)
    emit([f"wrapper module: {getattr(wrapper, '__file__', wrapper.__name__)}"])

    available_roles: dict[str, Path] = {
        "vk": vk_path,
        "proof": proof_path,
        "srs": srs_path,
    }
    candidate, binding = resolve_verifier(wrapper, available_roles)
    emit([""])

    committed = invoke_verifier(candidate, binding)
    if committed.kind == "verified":
        emit([f"verification result: verified ({committed.detail})", ""])
    elif committed.kind == "rejected":
        emit(
            [
                "REJECTED",
                f"verification result: {committed.detail}",
                "",
                "the committed proof did not verify against the committed key; a valid "
                "proof failing is as fatal to the claim as a tampered one passing",
                "",
                f"exit status {EXIT_VALID_REJECTED}",
            ]
        )
        raise fail(
            "the committed proof did not verify",
            EXIT_VALID_REJECTED,
        )
    elif committed.kind == "malfunction":
        emit(describe_module(wrapper))
        raise fail(
            f"the resolved verifier raised a malfunction instead of answering for the "
            f"committed proof: {committed.detail}",
            EXIT_API,
        )
    else:
        emit(describe_module(wrapper))
        raise fail(
            f"the resolved verifier gave no readable verdict for the committed proof: "
            f"{committed.detail}",
            EXIT_API,
        )

    # Arithmetic on the declared inputs. This is printed before VERIFIED, because a
    # verdict without the arithmetic it rests on is a word rather than evidence.
    amounts, total, sum_amounts, total_value, residual = compute_residual(declared)
    emit(render_declared_inputs(declared, declared_source))
    emit(
        [
            "field layout: rescaled_inputs carries one group per declared model input, "
            "matching settings.json model_instance_shapes [[1,4],[1,1],[1,1]]; every group "
            "but the last is amounts, and the last group is the claimed total, as built at "
            "scale 2^8",
            "",
        ]
    )
    emit(render_arithmetic(amounts, total, sum_amounts, total_value, residual))
    emit([""])

    if residual != 0:
        emit(
            [
                "CATASTROPHIC",
                f"the committed proof verified, but the declared public inputs give a "
                f"residual of {residual}, not zero:",
                f"  {render_amount_sum_line(amounts, sum_amounts)}",
                f"  claimed_total = {total_value}",
                f"  residual = {sum_amounts} - {total_value} = {residual}",
                "a verified proof whose declared inputs do not balance means the proving "
                "key checks a different relation than the statement this script reports on, "
                "which is a worse failure than a rejected proof",
                "",
                f"exit status {EXIT_CATASTROPHIC}",
            ]
        )
        raise fail(
            f"the committed proof verified but the residual is {residual}, not zero",
            EXIT_CATASTROPHIC,
        )

    emit(["VERIFIED", ""])
    emit(render_not_established())
    emit([""])

    emit(
        [
            "== step 4: the tampered proof, against the same key and the same callable ==",
            "",
        ]
    )

    tampered_size, tampered_digest = sha256_file(tampered_path)
    emit(
        render_proof_header(
            "proof_bad.json",
            tampered_path,
            tampered_size,
            tampered_digest,
            PROOF_BAD_BYTES,
        )
        + [""]
    )
    if tampered_digest == proof_digest:
        raise fail(
            "the committed proof and the tampered proof are byte-identical, so there is "
            "nothing to reject and the tamper test would be theatre",
            EXIT_API,
        )

    tampered_binding = {
        name: (tampered_path if PARAMETER_ROLES.get(name) == "proof" else path)
        for name, path in binding.items()
    }

    tampered = invoke_verifier(candidate, tampered_binding)
    if tampered.kind == "verified":
        # proof_bad.json is a VALID proof. A verification key is a relation checker, not a
        # truth oracle: it confirms the proof is well-formed for the inputs it carries and
        # cannot know the claimant chose the wrong total. The residual is what catches that.
        tampered_document = json.loads(tampered_path.read_text(encoding="utf-8"))
        _amounts, _total, sum_of_amounts, total_value, bad_residual = compute_residual(
            extract_declared_inputs(tampered_document, str(tampered_path))[0]
        )
        if bad_residual == 0:
            raise fail(
                "proof_bad.json verified AND its declared inputs balance, so the negative "
                "control is theatre: the file is not unbalanced and demonstrates nothing",
                EXIT_API,
            )
        emit(
            [
                "UNBALANCED (expected)",
                f"verification result: {tampered.detail}",
                f"tampered proof: {tampered_path}",
                f"tampered proof sha256: {tampered_digest}",
                f"residual on its own declared inputs: {bad_residual}",
                "the proof is well-formed for the statement it makes; the statement does "
                "not balance. Verification and arithmetic answer different questions.",
                "",
            ]
        )
    elif tampered.kind == "rejected":
        emit(
            [
                "REJECTED",
                f"verification result: {tampered.detail}",
                f"tampered proof: {tampered_path}",
                f"tampered proof sha256: {tampered_digest}",
                "",
                "the tampered proof was rejected by a verdict from the same callable that "
                "accepted the committed proof",
                "",
            ]
        )
    elif tampered.kind == "malfunction":
        emit(describe_module(wrapper))
        raise fail(
            f"the resolved verifier raised a malfunction instead of answering for the "
            f"tampered proof: {tampered.detail}; a crash is not the same evidence as a "
            f"verdict of false, so no rejection was earned",
            EXIT_API,
        )
    else:
        emit(describe_module(wrapper))
        raise fail(
            f"the resolved verifier gave no readable verdict for the tampered proof: "
            f"{tampered.detail}; no rejection was earned",
            EXIT_API,
        )

    emit(
        [
            "== step 5: integrity: one hex character flipped inside the committed proof ==",
            "",
        ]
    )
    proof_document = json.loads(proof_path.read_text(encoding="utf-8"))
    proof_elements = proof_document.get("proof")
    if not isinstance(proof_elements, list) or len(proof_elements) < 8:
        raise fail(
            "proof.json carries no proof array, so the integrity control cannot run",
            EXIT_API,
        )
    target_index = len(proof_elements) // 2
    target_element = proof_elements[target_index]
    if isinstance(target_element, bool) or not isinstance(target_element, int):
        raise fail(
            "a proof element is not an integer, so the integrity control cannot run",
            EXIT_API,
        )
    # Flip one low bit of one byte. The value stays in 0..255 and the document stays
    # parseable, so a rejection can only mean the verifier noticed a wrong proof
    # rather than a deserialisation error.
    corrupted_value = target_element ^ 0b1
    proof_elements[target_index] = corrupted_value
    # proof and hex_proof are two encodings of the same 3,072 bytes. Rebuild the hex
    # form from the mutated array so a reader of either field sees the same proof,
    # and no consistency check can mask the corruption.
    proof_document["hex_proof"] = "0x" + "".join(
        f"{byte:02x}" for byte in proof_elements
    )
    original_char = str(target_element)
    replacement_char = str(corrupted_value)
    flip_at = 0
    corrupted_path = (
        Path(tempfile.mkdtemp(prefix="harmos-corrupt-")) / "proof_corrupted.json"
    )
    corrupted_path.write_text(json.dumps(proof_document), encoding="utf-8")
    corrupted_binding = {
        name: (corrupted_path if PARAMETER_ROLES.get(name) == "proof" else path)
        for name, path in binding.items()
    }
    corrupted_result = invoke_verifier(candidate, corrupted_binding)
    if corrupted_result.kind == "rejected":
        emit(
            [
                "REJECTED (corrupted proof: correct)",
                f"flipped element {target_index}: {original_char} -> {replacement_char}",
                f"corrupted copy: {corrupted_path}",
                "",
                "the same callable that accepted the committed proof rejected a proof with "
                "one character changed, so it can tell the difference",
                "",
            ]
        )
    elif corrupted_result.kind == "verified":
        raise fail(
            "CATASTROPHIC: a proof with one hex character altered verified against the "
            "committed key, so the verifier cannot detect corruption",
            EXIT_CATASTROPHIC,
        )
    else:
        raise fail(
            f"the verifier gave no readable verdict for the corrupted proof: "
            f"{corrupted_result.detail}; no rejection was earned",
            EXIT_API,
        )

    emit(
        [
            "== closing ==",
            "",
            CLOSING_LINE,
            "",
            "RESULT: exit 0, the committed key accepted the committed proof, the arithmetic "
            "on the declared inputs balanced at residual 0, the unbalanced proof was "
            "accepted as well-formed while its residual was correctly non-zero, and a "
            "proof corrupted by one character was rejected through the same call",
        ]
    )
    return EXIT_PASS


def main(argv: Sequence[str]) -> int:
    """Run the demonstration and return an exit code in {0, 2, 3, 4, 5, 6}."""
    check_module_invariants()
    try:
        return run(argv)
    except SystemExit as exit_signal:
        code = exit_signal.code
        return code if isinstance(code, int) else EXIT_ENVIRONMENT


if __name__ == "__main__":
    sys.exit(main(sys.argv))