"""Build the three-flow conservation circuit at fixed-point scale 2^12.

This script supersedes the pinned, committed scale-2^8 two-input circuit and
must not overwrite it.  The circuit now has three flows instead of two:
sum(amounts_in) - sum(amounts_out) - sum(fees) == 0.  Each flow carries four
values, and the fixed-point scale is 2^12 because amounts are represented in
1/4096 units.

EZKL here provides liveness/conservation proofs on BN254.  It is not
post-quantum.  Permanence comes from hash anchoring plus post-quantum
signatures, not from the proof system alone.

The acceptance test is the sha256 of vk.key.  It is never a compiled-circuit
digest because onnx -> compiled is not byte-stable on this machine while
compiled -> vk is.

This is an offline build script.  It calls ezkl directly, rather than the
request-serving wrappers in src/harmos/provers/ezkl_engine.py, because its job
is to produce artifacts, not to serve requests.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import inspect
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import torch
from torch import nn

BACKEND_ROOT = Path(__file__).resolve().parents[1]
STAGING = BACKEND_ROOT / "staging" / "t21"
CIRCUITS = BACKEND_ROOT / "circuits"
SOURCE_SETTINGS = CIRCUITS / "settings.json"
SRS_PATH = CIRCUITS / "kzg.srs"

ONNX_PATH = STAGING / "conservation_3flow.onnx"
SETTINGS_PATH = STAGING / "settings.json"
COMPILED_PATH = STAGING / "conservation_3flow.compiled"
WITNESS_BALANCED = STAGING / "witness_balanced.json"
WITNESS_BAD = STAGING / "witness_bad.json"
VK_PATH = STAGING / "vk.key"
PK_PATH = STAGING / "pk.key"

INPUT_SCALE = 12
PARAM_SCALE = 12

# Bound arithmetic:
#   each amount is a fixed-point integer in [0, 2^20)
#   4 inputs: sum(in) <= 4 * 2^20 = 2^22
#   4 outputs + 4 fees: sum(out) + sum(fees) <= 8 * 2^20 = 2^23
#   residual = sum(in) - sum(out) - sum(fees), so residual is in
#   [-2^23, 2^22]; use the conservative symmetric bound [-2^23, 2^23].
#   At input_scale 12 the lookup range covers scaled integer values, so
#   lookup_range = [-2^23, 2^23].
#   inclusive span = 2^23 + 2^23 + 1 = 2^24 + 1
#   logrows = ceil(log2(span)) = 25
AMOUNT_LIMIT = 1 << 20
IN_FLOWS = 4
OUT_FLOWS = 4
FEE_FLOWS = 4
SUM_IN_MAX = IN_FLOWS * AMOUNT_LIMIT
SUM_OUT_FEES_MAX = (OUT_FLOWS + FEE_FLOWS) * AMOUNT_LIMIT
RESIDUAL_MIN = -SUM_OUT_FEES_MAX
RESIDUAL_MAX = SUM_IN_MAX
SYMMETRIC_BOUND = 1 << 23
LOOKUP_MIN = -SYMMETRIC_BOUND
LOOKUP_MAX = SYMMETRIC_BOUND
LOOKUP_SPAN = LOOKUP_MAX - LOOKUP_MIN + 1
LOGROWS = (LOOKUP_SPAN - 1).bit_length()
INT64_HEADROOM = 1 << 62

PREVIOUS_VK_SHA256 = (
    "6756b82378ca0608d1051281c1f7f22c0fed8670459774a5f4fd461896fd1dc0"
)
SRS_SHA256 = "41509f380362a8d14401c5ae92073154922fe23e45459ce6f696f58607655db7"
SRS_SIZE = 16_777_476

# Existing circuits/settings.json is read and its schema preserved.  Only the
# derived numeric fields are changed:
#   input_scale 8 -> 12
#   param_scale 8 -> 12
#   logrows 17 -> 25
#   lookup_range [-32768, 32768] -> [-8388608, 8388608]
#   model_input_scales 8-based -> [12, 12, 12] when present
#   model_output_scales 8-based -> [12] when present
# All other keys and values are left untouched.
SETTINGS_UPDATES: dict[str, Any] = {
    "input_scale": INPUT_SCALE,
    "param_scale": PARAM_SCALE,
    "logrows": LOGROWS,
    "lookup_range": [LOOKUP_MIN, LOOKUP_MAX],
    "model_input_scales": [INPUT_SCALE, INPUT_SCALE, INPUT_SCALE],
    "model_output_scales": [INPUT_SCALE],
}

BALANCED_INPUTS = (
    [100.0, 200.0, 300.0, 400.0],
    [50.0, 100.0, 150.0, 200.0],
    [125.0, 125.0, 125.0, 125.0],
)
BAD_INPUTS = (
    [100.0, 200.0, 300.0, 400.0],
    [50.0, 100.0, 150.0, 200.0],
    [100.0, 100.0, 100.0, 100.0],
)


def _abort(message: str, code: int = 1) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(code)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _assert_headroom() -> None:
    largest = max(SUM_IN_MAX, SUM_OUT_FEES_MAX, abs(RESIDUAL_MIN), RESIDUAL_MAX)
    if largest >= INT64_HEADROOM:
        _abort(f"int64 headroom exceeded: {largest} >= {INT64_HEADROOM}", 1)


def _assert_srs() -> None:
    if not SRS_PATH.is_file():
        _abort(f"missing SRS: {SRS_PATH}", 1)
    size = SRS_PATH.stat().st_size
    if size != SRS_SIZE:
        _abort(f"SRS size mismatch: {size} != {SRS_SIZE}", 1)
    digest = _sha256_file(SRS_PATH)
    if digest != SRS_SHA256:
        _abort(f"SRS sha256 mismatch: {digest} != {SRS_SHA256}", 1)


def _git_ignore_verdict() -> tuple[bool, str]:
    try:
        proc = subprocess.run(
            ["git", "check-ignore", "-q", "staging/t21/"],
            cwd=str(BACKEND_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError as exc:
        return False, f"git not found: {exc}"

    if proc.returncode == 0:
        return True, ""
    if proc.returncode == 1:
        return False, proc.stderr.strip() or "git check-ignore reported not ignored"
    return False, (
        f"git check-ignore failed with {proc.returncode}: {proc.stderr.strip()}"
    )


def _print_gitignore_instruction(detail: str) -> None:
    print("staging/t21/ is not ignored by git", file=sys.stderr)
    print("Add this line to .gitignore:", file=sys.stderr)
    print("staging/t21/", file=sys.stderr)
    if detail:
        print(detail, file=sys.stderr)


def _require_ignored() -> None:
    ignored, detail = _git_ignore_verdict()
    if ignored:
        return
    _print_gitignore_instruction(detail)
    raise SystemExit(2)


def _derivation_lines() -> list[str]:
    return [
        "derivation:",
        f"  amount_limit = 2^20 = {AMOUNT_LIMIT}",
        f"  sum(in) <= 4 * 2^20 = 2^22 = {SUM_IN_MAX}",
        f"  sum(out) + sum(fees) <= 8 * 2^20 = 2^23 = {SUM_OUT_FEES_MAX}",
        f"  residual in [{RESIDUAL_MIN}, {RESIDUAL_MAX}]",
        f"  conservative symmetric bound = [{LOOKUP_MIN}, {LOOKUP_MAX}]",
        f"  inclusive span = {LOOKUP_MAX} - ({LOOKUP_MIN}) + 1 = {LOOKUP_SPAN}",
        f"  logrows = ceil(log2({LOOKUP_SPAN})) = {LOGROWS}",
        f"  input_scale bits = {INPUT_SCALE}, param_scale bits = {PARAM_SCALE}",
    ]


def _print_check(ignored: bool, detail: str) -> None:
    print(f"backend root: {BACKEND_ROOT}")
    print(f"staging: {STAGING}")
    print(f"source settings: {SOURCE_SETTINGS}")
    print(f"srs: {SRS_PATH}")
    print(f"onnx: {ONNX_PATH}")
    print(f"settings: {SETTINGS_PATH}")
    print(f"compiled: {COMPILED_PATH}")
    print(f"witness balanced: {WITNESS_BALANCED}")
    print(f"witness bad: {WITNESS_BAD}")
    print(f"vk: {VK_PATH}")
    print(f"pk: {PK_PATH}")
    print(f"logrows: {LOGROWS}")
    print(f"lookup_range: [{LOOKUP_MIN}, {LOOKUP_MAX}]")
    for line in _derivation_lines():
        print(line)
    print(f"git ignore verdict: {'ignored' if ignored else 'not ignored'}")
    if not ignored:
        print("required .gitignore line: staging/t21/")
        if detail:
            print(detail)


def _change_path(path: str, key: str) -> str:
    return f"{path}.{key}" if path else key


def _apply_updates(
    node: Any,
    path: str,
    changes: list[tuple[str, Any, Any]],
    found: set[str],
) -> None:
    if isinstance(node, dict):
        for key in list(node.keys()):
            child = node[key]
            child_path = _change_path(path, key)
            if key in SETTINGS_UPDATES:
                old = copy.deepcopy(child)
                node[key] = copy.deepcopy(SETTINGS_UPDATES[key])
                changes.append((child_path, old, copy.deepcopy(node[key])))
                found.add(key)
            else:
                _apply_updates(child, child_path, changes, found)
    elif isinstance(node, list):
        for index, child in enumerate(node):
            _apply_updates(child, f"{path}[{index}]", changes, found)


def _emit_settings() -> None:
    if not SOURCE_SETTINGS.is_file():
        _abort(f"missing source settings: {SOURCE_SETTINGS}", 2)

    try:
        settings = json.loads(SOURCE_SETTINGS.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        _abort(f"invalid JSON in {SOURCE_SETTINGS}: {exc}", 2)

    changes: list[tuple[str, Any, Any]] = []
    found: set[str] = set()
    _apply_updates(settings, "", changes, found)

    required = {"input_scale", "param_scale", "logrows", "lookup_range"}
    missing = required - found
    if missing:
        _abort(f"source settings missing required keys: {sorted(missing)}", 2)

    SETTINGS_PATH.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")


FLOW_SIGN_MASK = (
    1.0, 1.0, 1.0, 1.0,
    -1.0, -1.0, -1.0, -1.0,
    -1.0, -1.0, -1.0, -1.0,
)


class Conservation3Flow(nn.Module):
    def forward(self, flows: torch.Tensor) -> torch.Tensor:
        # One input of twelve fixed-point values: four in, four out, four fees.
        # The sign mask folds sum(in) - sum(out) - sum(fees) into a single
        # reduction, keeping the graph in the Constant -> Mul -> ReduceSum shape
        # that ezkl's loader accepts. Multiplication by +/-1 is scale-preserving,
        # so the scaled statement holds iff the raw one does.
        mask = torch.tensor(FLOW_SIGN_MASK, dtype=flows.dtype)
        return torch.sum(flows * mask, dim=1, keepdim=True)


def _emit_onnx() -> None:
    model = Conservation3Flow().eval()
    dummy_inputs = (torch.zeros(1, 12),)
    try:
        torch.onnx.export(
            model,
            dummy_inputs,
            str(ONNX_PATH),
            export_params=True,
            opset_version=17,
            do_constant_folding=True,
            input_names=["flows"],
            output_names=["residual"],
            dynamo=False,
        )
    except TypeError as exc:
        _abort(f"torch.onnx.export signature error: {exc}", 2)


def _emit() -> None:
    _require_ignored()
    STAGING.mkdir(parents=True, exist_ok=True)
    _emit_settings()
    _emit_onnx()


def _witness_payload(
    amounts_in: list[float],
    amounts_out: list[float],
    fees: list[float],
) -> dict[str, Any]:
    # One row of twelve: the model takes in/out/fees as a single tensor and
    # separates them with the sign mask, so the payload carries one array and
    # one shape instead of three.
    if not (len(amounts_in) == len(amounts_out) == len(fees) == 4):
        _abort("witness vectors must be four flows each", 2)
    flows = [*amounts_in, *amounts_out, *fees]
    return {
        "input_data": [flows],
        "input_shapes": [[1, 12]],
    }


def _call_ezkl(name: str, *args: Any, **kwargs: Any) -> None:
    try:
        import ezkl
    except ImportError as exc:
        _abort(f"cannot import ezkl: {exc}", 2)

    try:
        fn = getattr(ezkl, name)
    except AttributeError as exc:
        _abort(f"ezkl has no callable {name}: {exc}", 2)

    try:
        signature = inspect.signature(fn)
    except (TypeError, ValueError) as exc:
        _abort(f"cannot inspect ezkl.{name}: {exc}", 2)

    try:
        signature.bind(*args, **kwargs)
    except TypeError as exc:
        print(f"TypeError binding ezkl.{name}: {exc}", file=sys.stderr)
        raise SystemExit(2)

    fn(*args, **kwargs)


def _gen_witness(data_path: Path, witness_path: Path) -> None:
    _assert_srs()
    _call_ezkl("gen_witness", str(data_path), str(ONNX_PATH), str(witness_path))


def _emit_witness() -> None:
    _require_ignored()
    STAGING.mkdir(parents=True, exist_ok=True)
    if not ONNX_PATH.is_file():
        _abort(f"missing ONNX model: {ONNX_PATH}; run --emit first", 2)

    cases = (
        (BALANCED_INPUTS, WITNESS_BALANCED),
        (BAD_INPUTS, WITNESS_BAD),
    )
    for inputs, witness_path in cases:
        amounts_in, amounts_out, fees = inputs
        payload = _witness_payload(amounts_in, amounts_out, fees)
        with tempfile.NamedTemporaryFile(
            "w",
            suffix=".json",
            prefix="witness_input_",
            dir=str(STAGING),
            delete=False,
            encoding="utf-8",
        ) as handle:
            json.dump(payload, handle)
            handle.write("\n")
            handle.flush()
            data_path = Path(handle.name)

        try:
            _gen_witness(data_path, witness_path)
        finally:
            data_path.unlink(missing_ok=True)


def _compile() -> None:
    _require_ignored()
    STAGING.mkdir(parents=True, exist_ok=True)
    if not ONNX_PATH.is_file():
        _abort(f"missing ONNX model: {ONNX_PATH}; run --emit first", 2)
    if not SETTINGS_PATH.is_file():
        _abort(f"missing settings: {SETTINGS_PATH}; run --emit first", 2)

    _assert_srs()
    _call_ezkl(
        "compile_circuit",
        str(ONNX_PATH),
        str(COMPILED_PATH),
        str(SETTINGS_PATH),
    )


def _setup() -> None:
    _require_ignored()
    STAGING.mkdir(parents=True, exist_ok=True)
    if not ONNX_PATH.is_file():
        _abort(f"missing ONNX model: {ONNX_PATH}; run --emit first", 2)
    if not WITNESS_BALANCED.is_file():
        _abort(
            f"missing balanced witness: {WITNESS_BALANCED}; run --witness first",
            2,
        )

    _assert_srs()
    _call_ezkl(
        "setup",
        str(ONNX_PATH),
        str(VK_PATH),
        str(PK_PATH),
        srs_path=str(SRS_PATH),
        witness_path=str(WITNESS_BALANCED),
    )


def _print_vk_summary() -> None:
    if not VK_PATH.is_file():
        _abort(f"missing vk: {VK_PATH}", 1)

    digest = _sha256_file(VK_PATH)
    size = VK_PATH.stat().st_size

    print(f"new vk sha256: {digest}")
    print(f"new vk bytes: {size}")
    print(f"previous: {PREVIOUS_VK_SHA256}")
    print(f"logrows: {LOGROWS}")
    print(f"lookup_range: [{LOOKUP_MIN}, {LOOKUP_MAX}]")

    if digest == PREVIOUS_VK_SHA256:
        print("no change produced", file=sys.stderr)
        raise SystemExit(1)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build the three-flow conservation circuit under staging/t21/."
    )
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--emit", action="store_true")
    parser.add_argument("--witness", action="store_true")
    parser.add_argument("--compile", action="store_true")
    parser.add_argument("--setup", action="store_true")
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args(argv)

    _assert_headroom()
    ignored, detail = _git_ignore_verdict()

    if args.check:
        _print_check(ignored, detail)
        if not ignored:
            return 2
        return 0

    if not ignored:
        _print_gitignore_instruction(detail)
        return 2

    do_emit = args.emit or args.all
    do_witness = args.witness or args.all
    do_compile = args.compile or args.all
    do_setup = args.setup or args.all

    if not any([do_emit, do_witness, do_compile, do_setup]):
        parser.print_help(sys.stderr)
        return 2

    if do_emit:
        _emit()
    if do_witness:
        _emit_witness()
    if do_compile:
        _compile()
    if do_setup:
        _setup()
        _print_vk_summary()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())