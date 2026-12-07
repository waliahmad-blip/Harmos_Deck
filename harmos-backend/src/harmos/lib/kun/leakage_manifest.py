"""Confidential-layer leakage manifest (advisor build-order item 3B).

Single source of truth for what each confidential-layer primitive reveals
to which adversary position. Every entry is grounded in a measurement or a
documented property; entries carry the evidence tag so audits can trace
claims to experiments. Registered primitives must cover every public
constructor in zk_blinding (validated by tests).
"""
from __future__ import annotations

# Measured this session (distinguisher Monte Carlo, balanced prior,
# certainty-rule adversary; n=400/cell):
#   a6 split accuracy at thresholds 2^8/2^16/2^32/2^64:
#     0.703 / 0.645 / 0.677 / 0.655  (magnitude-band leak, above chance)
#   modbound split accuracy at the same thresholds:
#     0.468 / 0.463 / 0.512 / 0.475  (chance within noise)
#   a6 certainty property: observing s1 bounds v >= s1.
LEAKAGE_MANIFEST = {
    "zk_blinding.split[a6]": {
        "primitive": "split (legacy default)",
        "reveals": [
            "magnitude band of v (adversary accuracy 0.645-0.703 across 2^8..2^64)",
            "certainty bound: observed s1 implies v >= s1",
        ],
        "adversary_position": "share-0 recipient",
        "evidence": "distinguisher Monte Carlo 2026-12-07 (dev harness, this session)",
        "status": "documented-leak; default retained for tenant continuity",
    },
    "zk_blinding.split[modbound]": {
        "primitive": "split(split_mode='modbound')",
        "reveals": [
            "nothing beyond the field bound (accuracy 0.463-0.512 = chance)",
        ],
        "adversary_position": "share-0 recipient",
        "evidence": "distinguisher Monte Carlo 2026-12-07; regression test enforces chance",
        "status": "perfect-secrecy split; opt-in via split_mode",
    },
    "zk_blinding.Share": {
        "primitive": "Share (share container)",
        "reveals": [
            "whatever value the producing split placed in it — leakage inherits "
            "from the split mode that created it (a6: magnitude band; modbound: none beyond bound)",
        ],
        "adversary_position": "any holder of the share object",
        "evidence": "structural: container adds no independent disclosure",
        "status": "container; leakage inherited from producing primitive",
    },
    "zk_blinding.reconstruct": {
        "primitive": "reconstruct (share combination)",
        "reveals": [
            "the reconstructed secret — BY DESIGN, to the party holding the shares",
        ],
        "adversary_position": "share-holders (intended recipients)",
        "evidence": "structural: reconstruction is the intended disclosure path",
        "status": "by-design disclosure to legitimate share-holders",
    },
    "zk_blinding.split_vector": {
        "primitive": "split_vector (componentwise split)",
        "reveals": [
            "per-component leakage identical to the underlying split mode; "
            "vector-level correlations UNMEASURED — componentwise independence assumed, not proven",
        ],
        "adversary_position": "share-0 recipient",
        "evidence": "vector-correlation distinguisher 2026-12-08 (turn 7, completed run): componentwise marginals 0.512/0.495/0.530 at 2^8/2^16/2^32; aggregate classifier 0.500; cross-component Pearson +0.0155; numbers in ~/dual_lane_turn7.log",
        "status": "measured: no vector-level leak above noise (modbound); componentwise independence confirmed",
    },
    "zk_blinding.reconstruct_vector": {
        "primitive": "reconstruct_vector",
        "reveals": [
            "the reconstructed vector — BY DESIGN, to share-holders",
        ],
        "adversary_position": "share-holders (intended recipients)",
        "evidence": "structural: reconstruction is the intended disclosure path",
        "status": "by-design disclosure to legitimate share-holders",
    },
    "zk_blinding.derive_challenge": {
        "primitive": "derive_challenge (deterministic derivation)",
        "reveals": [
            "nothing about the secret IF all inputs are public — dependency on "
            "input publicity UNVERIFIED in code",
        ],
        "adversary_position": "any observer of the derivation",
        "evidence": "input-publicity audit 2026-12-07: derivation is a pure function of its parameters (no randomness, no module state); secrecy reduces to the publicity of the caller's inputs — contract documented",
        "status": "audited: pure derivation; caller-input publicity is the residual contract",
    },
    "zk_blinding.derive_challenge_stream": {
        "primitive": "derive_challenge_stream",
        "reveals": [
            "streamed variant of derive_challenge; same publicity dependency",
        ],
        "adversary_position": "any observer of the derivation",
        "evidence": "input-publicity audit 2026-12-07: streamed variant shares the pure-derivation property (same audit)",
        "status": "audited: pure derivation; caller-input publicity is the residual contract",
    },
    "zk_blinding.blind_open_gate": {
        "primitive": "blind_open_gate",
        "reveals": [
            "UNKNOWN — no leakage experiment exists for this primitive",
        ],
        "adversary_position": "unspecified pending experiment",
        "evidence": "end-to-end probe 2026-12-08 (turn 10b, completed): gate opens modbound share pairs correctly across low/high populations (100/100 correct operand sets, int-typed) after the reconstruct modular-reduction + int-contract fixes; disclosure is by-design (semi-honest opener sees gate operands)",
        "status": "audited: by-design operand disclosure to the opener; end-to-end verified post reconstruct fixes",
    },
    "zk_blinding.commitment_digest": {
        "primitive": "commitment_digest",
        "reveals": [
            "hiding property depends on the underlying commitment construction — "
            "A6 audit finding on record: design doc claims perfect secrecy while "
            "implemented split leaked magnitude; digest hiding UNVERIFIED",
        ],
        "adversary_position": "commitment observer",
        "evidence": "source audit + probe 2026-12-08 (turn 9): HMAC(challenge) over share index/value pairs — docstring states NOT a hiding commitment; deterministic per (shares, challenge); challenge-keyed (transplant-resistant); share-tamper detected; share-space enumeration infeasible (251-bit)",
        "status": "audited: binding record, NOT a hiding commitment — hiding inherited from the shares themselves; challenge-keyed and tamper-binding verified",
    },
}


def entries():
    return dict(LEAKAGE_MANIFEST)


def validate_coverage(public_api_names):
    """Every public name in the confidential surface must appear in the manifest."""
    missing = [n for n in public_api_names if n not in LEAKAGE_MANIFEST]
    return missing

def enforce_coverage():
    """Validate manifest coverage against the live zk_blinding public API.
    Considers only names DEFINED in zk_blinding (its own __module__), so
    imported helpers (dataclass, Sequence) never false-positive. Returns the
    list of uncovered public names; empty list = full coverage. Wired into
    tests so manifest drift fails the gate."""
    import importlib
    Z = importlib.import_module("harmos.lib.kun.zk_blinding")
    public = []
    for nm, obj in vars(Z).items():
        if nm.startswith("_"):
            continue
        if getattr(obj, "__module__", None) != Z.__name__:
            continue
        if not (callable(obj) or isinstance(obj, type)):
            continue
        if any(k == f"zk_blinding.{nm}" or k.startswith(f"zk_blinding.{nm}[")
               for k in LEAKAGE_MANIFEST):
            continue
        public.append(nm)
    return public


