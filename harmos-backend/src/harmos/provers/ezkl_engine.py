"""EZKL engine for the conservation circuit.

The proof attests the arithmetic; the verifier enforces the claim. A valid
proof of a non-zero residual is still a rejection, because conservation means
the residual is zero. BN254 is not post-quantum and this module never says so.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import ezkl

ROOT = Path(__file__).resolve().parents[3]
CIRCUITS = ROOT / "circuits"
ARTIFACTS = ROOT / "artifacts"

COMPILED = CIRCUITS / "conservation.compiled"
SETTINGS = CIRCUITS / "settings.json"
SRS = CIRCUITS / "kzg.srs"
VK = ARTIFACTS / "vk.key"
PK = ARTIFACTS / "pk.key"


class ConservationError(RuntimeError):
    """The batch does not balance, or the proof does not verify."""


@dataclass(frozen=True)
class ConservationProof:
    verified: bool
    residual: str
    proof_path: Path

    @property
    def balanced(self) -> bool:
        return self.verified and self.residual == "0"


def _residual_from(proof_path: Path) -> str:
    payload = json.loads(proof_path.read_text(encoding="utf-8"))
    outputs = payload.get("pretty_public_inputs", {}).get("rescaled_outputs") or []
    if not outputs or not outputs[0]:
        raise ConservationError("proof carries no public output")
    return str(outputs[0][0])


def prove(amounts: list[float], claimed_total: float, proof_path: Path) -> ConservationProof:
    """Prove the arithmetic. Judgement belongs to verify, not here."""
    witness_input = proof_path.with_suffix(".input.json")
    witness_input.write_text(
        json.dumps({"input_data": [list(amounts), [claimed_total]]}),
        encoding="utf-8",
    )
    witness = proof_path.with_suffix(".witness.json")
    ezkl.gen_witness(str(witness_input), str(COMPILED), str(witness), vk_path=str(VK), srs_path=str(SRS))
    ezkl.prove(str(witness), str(COMPILED), str(PK), str(proof_path), srs_path=str(SRS))
    return verify(proof_path)


def verify(proof_path: Path) -> ConservationProof:
    """A conservation proof verifies AND has a zero residual. Both, or it is not one."""
    ok = bool(ezkl.verify(str(proof_path), str(SETTINGS), str(VK), srs_path=str(SRS)))
    return ConservationProof(verified=ok, residual=_residual_from(proof_path), proof_path=proof_path)
