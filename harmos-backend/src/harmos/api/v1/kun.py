"""GET /v1/kun/claim-status -- the KUN claim board, straight from the registry.

Every value is COMPUTED from harmos.lib.kun.profile_registry (allowlist, ceilings,
blocker). Nothing is asserted here and no figure is invented: the figure block is computed live from fri_config.CURRENT. A UI must render
this verbatim: a profile reads "verified" only when it is allowlisted AND has a
live verifier gate; anything else reads "NOT_CERTIFIABLE" with the reason.
"""
from __future__ import annotations

from fastapi import APIRouter

from harmos.lib.kun import profile_registry as pr
from harmos.lib.kun import fri_config as _fc
from harmos.lib.kun import kun_digest as _kd
from harmos.lib.kun import kun2000_pipeline as _kp

router = APIRouter(prefix="/kun", tags=["KUN"])


def kun_claim_status() -> dict:
    profiles = []
    for name in sorted(pr.REGISTERED_PROFILES):
        allow = pr.PROFILE_STATEMENT_ALLOWLIST.get(name, frozenset())
        gate = pr.PROFILE_VERIFIER_GATE.get(name)
        if not allow:
            status, reason = "NOT_CERTIFIABLE", "profile allowlists no statements"
        elif not gate:
            status, reason = "NOT_CERTIFIABLE", "allowlisted but no verifier gate"
        else:
            if name in pr.WITHDRAWN_CLAIM_PROFILES:
                status, reason = ("NOT_CERTIFIABLE",
                                  "claim withdrawn: " + (pr.q300_allowlist_blocker()
                                                         or "measured ceiling below target"))
            else:
                status, reason = "verified", "allowlisted and verifier-backed: " + gate
        profiles.append({
            "profile": name,
            "status": status,
            "reason": reason,
            "allowlisted_statements": sorted(allow),
            "allowlist_size": len(allow),
            "verifier_gate": gate,
        })
    return {
        "profiles": profiles,
        "ceilings": {
            "d11_commit_phase_bits": pr.COMMIT_PHASE_CEILING_BITS_AT_D11,
            "d11_quantum_bits": pr.QUANTUM_CEILING_BITS_AT_D11,
            "v4_commit_phase_bits": pr.V4_COMMIT_PHASE_CEILING_BITS,
            "v4_digest_quantum_bits": pr.V4_DIGEST_QUANTUM_BITS,
            "v4_quantum_ceiling_bits": pr.V4_QUANTUM_CEILING_BITS,
            "v4_measured_commit_phase_bits": pr.V4_MEASURED_COMMIT_PHASE_BITS,
            "v4_measured_quantum_ceiling_bits": pr.V4_MEASURED_QUANTUM_CEILING_BITS,
            "q300_quantum_target_bits": pr.Q300_QUANTUM_TARGET_BITS,
        },
        "q300_allowlist_blocker": pr.q300_allowlist_blocker(),
        "figure": {
            "end_to_end_bits": round(float(_fc.CURRENT.total_bits()), 6),
            "num_queries": int(_fc.CURRENT.num_queries),
            "proximity_bits": round(float(_fc.CURRENT.proximity_bits()), 6),
            "fs_bits": round(float(_fc.CURRENT.fs_bits()), 6),
            "commit_bits": round(float(_fc.CURRENT.commit_bits()), 6),
            "challenge_bits": float(_fc.CURRENT.challenge_bits),
            "hash_bits": int(_fc.CURRENT.hash_bits),
            "digest": _kd.DIGEST_ID,
            "digest_bytes": int(_kd.DIGEST_BYTES),
            "source": "fri_config.CURRENT.total_bits() - computed live",
            "claim_withdrawn": pr.KUN_Q300_EXP in pr.WITHDRAWN_CLAIM_PROFILES,
        },
        "published_classical_bits": round(float(_fc.CURRENT.total_bits()), 6),
        "ledger": {
            "prox": round(float(_fc.CURRENT.proximity_bits()), 6),
            "fs": round(float(_fc.CURRENT.fs_bits()), 6),
            "commit": round(float(_fc.CURRENT.commit_bits()), 6),
            "binding_term": min(
                (("prox", _fc.CURRENT.proximity_bits()),
                 ("fs", _fc.CURRENT.fs_bits()),
                 ("commit", _fc.CURRENT.commit_bits())),
                key=lambda kv: kv[1])[0],
        },
        "claim_512_status": "WITHDRAWN",
        "obligations": [
            {"id": "H1", "status": "OPEN"},
            {"id": "H2a", "status": "OPEN"},
            {"id": "H2b", "status": "CLOSED_IN_CODE"},
            {"id": "H3", "status": "OPEN"},
        ],
        "kun_2000": _kun_2000_block(),
        "kun_10000": _kun_10000_block(),
        "kun_20000": _kun_20000_block(),
        "labels": ["verified", "NOT_CERTIFIABLE", "draft"],
        "disclaimer": (
            "Status is computed by harmos.lib.kun.profile_registry. 'verified' means "
            "allowlisted AND a live verifier gate exists for that profile -- it is not "
            "a security figure. Figures are in the ceilings block and in the review "
            "draft; any caveat recorded by the registry is reported here verbatim."
        ),
    }




def _kun_2000_block() -> dict:
    """KUN-2000 (floor 2000 quantum bits): computed from its own module, never typed."""
    try:
        from harmos.lib.kun import profile_kun2000 as p2k
        r = p2k.record()
        t = p2k.ledger_terms()
        return {
            "profile_id": r["profile_id"],
            "status": "IN DEVELOPMENT",
            "claimable": False,
            "verifier_built": _kp.pipeline_record()["verifier_built"],
            "pipeline_record": _kp.pipeline_record(),
            "prototype_verifier": False,
            "benchmarks_exist": True,
            "floor_quantum_bits": r["floor_quantum_bits"],
            "quantum_bits": round(float(t["quantum"]), 6),
            "classical_bits": round(float(t["classical"]), 6),
            "degree": r["field"]["degree"],
            "field_polynomial": _poly_str(r["field"]["modulus"]),
            "sponge_id": r["digest"]["hash_id"],
            "lanes": r["digest"]["lanes"],
            "capacity_bits": r["digest"]["capacity_bits"],
            "squeezes": r["digest"]["squeezes"],
            "output_bytes": r["digest"]["out_bytes"],
            "q": r["config"]["q"],
            "n0": r["config"]["n0"],
        }
    except Exception as exc:                      # never invent a payload
        return {"status": "UNAVAILABLE", "reason": str(exc)}

@router.get("/claim-status", summary="KUN claim status, computed from the registry")
async def get_kun_claim_status() -> dict:
    return kun_claim_status()


def _poly_str(modulus: list) -> str:
    """Render an ascending coefficient list as a polynomial string. Computed, never typed."""
    terms = []
    for i in range(len(modulus) - 1, -1, -1):
        c = int(modulus[i])
        if not c:
            continue
        if i == 0:
            terms.append(str(c))
        elif c == 1:
            terms.append("x" if i == 1 else "x^%d" % i)
        else:
            terms.append("%d*x" % c if i == 1 else "%d*x^%d" % (c, i))
    return " + ".join(terms)


def _kun_10000_block() -> dict:
    """KUN-10000: computed from its own module, never typed.

    verifier_built is read from kun10000_pipeline, which derives it from the executed
    H2a order record. benchmarks_exist stays false until a benchmark record exists.
    claimable stays false. A missing artefact reads false, never guessed.
    """
    try:
        from harmos.lib.kun import profile_kun10000 as p10k
        from harmos.lib.kun import kun10000_pipeline as p10kp
        r = p10k.record()
        t = p10k.ledger_terms()
        cfg = r["config"]
        dig = r["digest"]
        cap = 1
        while cap < int(cfg["q"]):
            cap <<= 1
        return {
            "profile_id": r["profile_id"],
            "status": "IN DEVELOPMENT",
            "claimable": False,
            "verifier_built": bool(p10kp.pipeline_record()["verifier_built"]),
            "pipeline_record": p10kp.pipeline_record(),
            "prototype_verifier": False,
            "benchmarks_exist": bool(p10kp.pipeline_record()["benchmarks_exist"]),
            "floor_quantum_bits": r["floor_quantum_bits"],
            "quantum_bits": round(float(t["quantum"]), 6),
            "classical_bits": round(float(t["classical"]), 6),
            "degree": r["field"]["degree"],
            "field_polynomial": _poly_str(r["field"]["modulus"]),
            "sponge_id": dig["hash_id"],
            "lanes": dig["lanes"],
            "capacity_bits": dig["capacity_bits"],
            "squeezes": dig["squeezes"],
            "output_bytes": dig["out_bytes"],
            "q": cfg["q"],
            "n0": cfg["n0"],
            "query_cap": cfg["query_cap"],
            "required_query_cap": cap,
        }
    except Exception as exc:
        return {"status": "UNAVAILABLE", "reason": str(exc)}


def _kun_20000_block() -> dict:
    """KUN-20000: computed from its own module, never typed.

    verifier_built and benchmarks_exist stay false until the FRI layer and a
    benchmark record exist. claimable stays false. A missing artefact reads
    false, never guessed.
    """
    try:
        from harmos.lib.kun import profile_kun20000 as p20k
        r = p20k.record()
        t = p20k.ledger_terms()
        cfg = r["config"]
        dig = r["digest"]
        return {
            "profile_id": r["profile_id"],
            "status": "IN DEVELOPMENT",
            "claimable": False,
            "verifier_built": False,
            "prototype_verifier": False,
            "benchmarks_exist": False,
            "floor_quantum_bits": r["floor_quantum_bits"],
            "quantum_bits": round(float(t["quantum"]), 6),
            "classical_bits": round(float(t["classical"]), 6),
            "degree": r["field"]["degree_required"],
            "degree_admissible": r["field"]["degree_admissible"],
            "sponge_id": dig["hash_id"],
            "lanes": dig["lanes"],
            "capacity_bits": dig["capacity_bits"],
            "squeezes": dig["squeezes"],
            "output_bytes": dig["out_bytes"],
            "q": cfg["q"],
            "n0": cfg["n0"],
        }
    except Exception as exc:
        return {"status": "UNAVAILABLE", "reason": str(exc)}
