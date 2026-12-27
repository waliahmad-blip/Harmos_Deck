"""H2a per-site order lemma for KUN-2000 (Branch B, no delta).

Invariants:
  - Every challenge draw reads only committed roots, public round/query indices
    and the domain tags in profile_kun2000; no future commitment is read.
  - The canonical query-index derivation is enforced at verification time by
    kun2000_verifier_path.assert_canonical_query_indices.
  - Deterministic, fail closed, generator derived; no ambient state.
  - Order enforcement is an implementation fact, not a Fiat-Shamir security claim.
"""
from __future__ import annotations

from blake3 import blake3
import json
import pathlib
from typing import Any, Dict

from harmos.lib.kun import challenge_sites128 as CS
from harmos.lib.kun import fri2000
from harmos.lib.kun import kun2000_verifier_path as VP
from harmos.lib.kun import profile_kun2000 as P

RECORD_PATH = pathlib.Path(__file__).resolve().parents[4] / "dev" / "kun" / "h2a_order_2000_record.json"
LEGACY_TAGS = (b"kun/fri/deep/v4", b"HARMOS-FRI-LEAF\x00", b"HARMOS-FRI-NODE\x00")


class H2AOrderError(ValueError):
    """Named error for a rejected H2a order-lemma input."""


def draw_sites() -> Dict[str, Dict[str, Any]]:
    """List the KUN-2000 draw sites with their committed-prefix inputs."""
    return {
        "rho_base": {"tag": CS.TAG_RHO.decode(), "inputs": ["root0"],
                     "source": "harmos.lib.kun.challenge_sites128.rho_base"},
        "rho_q": {"tag": CS.TAG_RHO.decode(), "inputs": ["root0", "idx0"],
                  "source": "harmos.lib.kun.challenge_sites128.rho_q"},
        "alpha": {"tag": CS.TAG_ALPHA.decode(), "inputs": ["chain_root", "k"],
                  "source": "harmos.lib.kun.challenge_sites128.alpha"},
        "fri_alpha": {"tag": P.DEEP_DOMAIN.decode(), "inputs": ["roots[-1]", "k"],
                      "source": "harmos.lib.kun.fri2000._alpha"},
        "query_indices": {"tag": P.DEEP_DOMAIN.decode(), "inputs": ["roots", "n0", "q"],
                          "source": "harmos.lib.kun.fri2000._indices"},
    }


def check_order(proof: Dict[str, Any]) -> Dict[str, Any]:
    """Enforce shape and canonical Fiat-Shamir query-index derivation."""
    VP.assert_proof_shape(proof, P.Q_PROOF)
    VP.assert_canonical_query_indices(proof)
    return {"order_held": True, "q_proof": P.Q_PROOF, "domain": P.DEEP_DOMAIN.decode()}


def order_record() -> Dict[str, Any]:
    """Return the deterministic, generator-derived H2a order record."""
    mine = {P.DEEP_DOMAIN, P.LEAF_PREFIX, P.NODE_PREFIX, CS.TAG_RHO, CS.TAG_ALPHA}
    rec = {
        "profile_id": P.PROFILE_ID,
        "branch": "B",
        "draw_sites": draw_sites(),
        "domain_tags_disjoint_from_legacy": mine.isdisjoint(LEGACY_TAGS),
        "enforced_at_verification": True,
        "enforcement_source": "harmos.lib.kun.kun2000_verifier_path.assert_canonical_query_indices",
        "q_proof": P.Q_PROOF,
        "n0": P.N0,
        "claimable": False,
        "scope": "H2a per-site order lemma instantiated for KUN-2000; no delta, no FS security claim",
    }
    payload = json.dumps(rec, sort_keys=True, separators=(",", ":"), default=str)
    rec["record_hash"] = blake3(payload.encode("utf-8")).hexdigest()
    return rec


def write_order_record() -> Dict[str, Any]:
    """Write the canonical H2a order record next to the other dev/kun records."""
    rec = order_record()
    RECORD_PATH.write_text(json.dumps(rec, sort_keys=True, indent=2) + "\n")
    return rec


def read_order_record() -> Dict[str, Any]:
    """Read the on-disk H2a order record with a named error on failure."""
    try:
        return json.loads(RECORD_PATH.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        raise H2AOrderError("h2a_order_record_unreadable") from exc
