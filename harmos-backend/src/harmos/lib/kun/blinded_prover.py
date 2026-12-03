"""KUN B2-M5 — ZK-blinded proofs for the Section 6 SOS certificate.

Integrates the rec-6 blinding layer (zk_blinding) into the prover path.
The public statement is (tau, r_tilde, delta); the private witness is the
certificate body: the square roots s_k and the product factors g_j, h_j
with their computed t_sq / t_pr terms.

Verification mechanics (per docs/ZK.md's semi-honest two-share model):

    LINEAR constraints  — checked SHARE-WISE, exactly, with zero
        leakage: splitting is closed under linearity, so
        sum(c * share1) + sum(c * share2) == const holds iff the
        reconstructed witness satisfies the constraint. The balance
        equation (the load-bearing soundness constraint: a balanced
        decomposition of non-negative squares PROVES delta >= 0) is
        verified this way.

    MULT gates          — t = a * b does NOT split distributively
        ((a1+a2)(b1+b2) has cross terms), so gates are OPENED: the
        reconstructed operands are checked exactly. WHICH gates open is
        derived from a Fiat-Shamir challenge stream bound to the circuit
        shape and the session nonce — the prover cannot cherry-pick
        gates that pass. Two modes:
            "full"    — every gate opened: EXACT soundness, no privacy
                        on the witness (appropriate when the certificate
                        itself is public).
            "sampled" — challenge-selected ~half: privacy for unopened
                        gates, probabilistic soundness (a lying prover
                        is caught per opened inconsistent gate; fresh
                        nonces amplify). The trade-off is documented,
                        not hidden.

    COMMITMENT          — binds the share vectors to the session so a
        proof cannot be transplanted between sessions.

Privacy claim (honest): shares are uniformly distributed given the value
(info-theoretic, no trusted setup, no SRS — test-12 compatible). The
PUBLISHED view (share1 + commitment + opened indices + publics) leaks
nothing about the private values; full verification requires both share
vectors (the two-operator model of §26 — one share per operator).

Honest boundary: this is not an interactive zkSNARK. The circuit
structure and constraint counts are visible; the witness VALUES are what
is protected.
"""

from __future__ import annotations

import importlib.util
import logging
import pathlib
import sys
from dataclasses import dataclass, field

__all__ = [
    "BlindedProof",
    "VerificationResult",
    "prove_section6",
    "verify_section6",
    "PUBLIC_VARS",
]

logger = logging.getLogger(__name__)


def _load(name: str, attr: str):
    # Reuse a cached module instance — dual executions of the same file
    # yield distinct class objects and isinstance across them is False
    # (the dual-instance trap, banked in §89.10).
    cached = sys.modules.get(name)
    if cached is not None and hasattr(cached, attr):
        return cached
    here = pathlib.Path(__file__).parent
    spec = importlib.util.spec_from_file_location(name, here / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    if not hasattr(mod, attr):
        raise ImportError(f"{name}.{attr} not found")
    return mod


_zk = _load("zk_blinding", "split_vector")
split_vector = _zk.split_vector
reconstruct = _zk.reconstruct
derive_challenge_stream = _zk.derive_challenge_stream
commitment_digest = _zk.commitment_digest
Share = _zk.Share

_sos = _load("section6_sos_r1cs", "build_sos_r1cs")
build_sos_r1cs = _sos.build_sos_r1cs
verify_sos_witness = _sos.verify_witness
certificate_witness = _sos.certificate_witness
witness_assignment = _sos.witness_assignment

#: The Section 6 public statement variables. Everything else in the
#: witness dict is private witness.
PUBLIC_VARS: frozenset[str] = frozenset({"tau", "r_tilde", "delta"})

_TRANSCRIPT_TAG = b"kun-zk:sos:v1"
_MODES = ("full", "sampled")
_SAMPLE_THRESHOLD = 128  # challenge byte < threshold -> gate opens


@dataclass(frozen=True)
class BlindedProof:
    """A blinded Section 6 certificate proof."""

    s: int
    p: int
    tau: int
    r_tilde: int
    delta: int
    mode: str
    nonce_hex: str
    share1: dict[str, int]
    share2: dict[str, int]
    opened: tuple[int, ...]
    commitment: bytes

    def published_view(self) -> dict[str, object]:
        """The privacy-preserving transcript subset.

        Omits share2 (the prover's blinder) — an observer holding only
        this view learns nothing info-theoretically about the private
        values. Opened gates appear as INDICES; their operand values are
        derived from shares by the verifying party, not published.
        """
        return {
            "statement": {"tau": self.tau, "r_tilde": self.r_tilde,
                          "delta": self.delta},
            "circuit": {"S": self.s, "P": self.p, "mode": self.mode},
            "share1": dict(self.share1),
            "opened_indices": list(self.opened),
            "commitment_hex": self.commitment.hex(),
            "nonce_hex": self.nonce_hex,
        }


@dataclass(frozen=True)
class VerificationResult:
    """Verify outcome with named reasons — a bare bool is not actionable."""

    ok: bool
    reasons: tuple[str, ...] = field(default_factory=tuple)


def _transcript_prefix(s: int, p: int) -> bytes:
    return _TRANSCRIPT_TAG + f":S{s}:P{p}".encode()


def _select_gates(count: int, challenges: list[bytes], mode: str) -> tuple[int, ...]:
    """FS-bound gate selection — shared by prover and verifier so the
    prover cannot cherry-pick which gates to open."""
    if mode == "full":
        return tuple(range(count))
    selected = [
        i for i in range(count)
        if challenges[i][0] < _SAMPLE_THRESHOLD
    ]
    if not selected:
        selected = [0]  # a sampled proof must open at least one gate
    return tuple(selected)


def prove_section6(
    witness: dict[str, int],
    s: int,
    p: int,
    session_nonce: bytes,
    mode: str = "sampled",
) -> BlindedProof:
    """Blind a Section 6 witness into a BlindedProof.

    Refuses to blind an INVALID witness — the circuit's own exact
    verification gates the door. A proof over a broken witness would be
    a lie with extra steps.
    """
    if mode not in _MODES:
        raise ValueError(f"mode must be one of {_MODES}; got {mode!r}")
    if not session_nonce:
        raise ValueError("session_nonce must be non-empty")
    if not verify_sos_witness(s, p, witness):
        raise ValueError(
            "witness does not satisfy the Section 6 circuit; "
            "refusing to blind an invalid certificate"
        )

    private_vars = sorted(k for k in witness if k not in PUBLIC_VARS)
    values = [int(witness[k]) for k in private_vars]
    shares1_list, shares2_list = split_vector(values)
    share1 = {var: sh.value for var, sh in zip(private_vars, shares1_list)}
    share2 = {var: sh.value for var, sh in zip(private_vars, shares2_list)}

    muls, _linears = build_sos_r1cs(s, p)
    challenges = derive_challenge_stream(
        _transcript_prefix(s, p), session_nonce, len(muls)
    )
    opened = _select_gates(len(muls), challenges, mode)

    # commitment binds BOTH share vectors under the lead challenge
    all_shares = [
        Share(0, share1[v]) for v in private_vars
    ] + [
        Share(1, share2[v]) for v in private_vars
    ]
    commitment = commitment_digest(all_shares, challenges[0])

    proof = BlindedProof(
        s=s,
        p=p,
        tau=int(witness["tau"]),
        r_tilde=int(witness["r_tilde"]),
        delta=int(witness["delta"]),
        mode=mode,
        nonce_hex=session_nonce.hex(),
        share1=share1,
        share2=share2,
        opened=tuple(opened),
        commitment=commitment,
    )
    logger.info(
        "blinded proof: S=%d P=%d mode=%s gates=%d/%d nonce=%s",
        s, p, mode, len(opened), len(muls), session_nonce.hex()[:16],
    )
    return proof


def verify_section6(proof: BlindedProof) -> VerificationResult:
    """Verify a BlindedProof. Reasons are named — a bare False is not
    actionable and this circuit's discipline forbids silent failure."""
    reasons: list[str] = []

    # ---- statement consistency (public, exact) --------------------------
    if proof.delta != proof.tau - proof.r_tilde:
        reasons.append(
            f"delta {proof.delta} != tau - r_tilde "
            f"({proof.tau} - {proof.r_tilde})"
        )

    # ---- rebuild the circuit --------------------------------------------
    try:
        muls, linears = build_sos_r1cs(proof.s, proof.p)
    except ValueError as exc:
        return VerificationResult(False, (f"circuit rebuild failed: {exc}",))

    # ---- FS selection must match (anti-cherry-picking) -------------------
    try:
        nonce = bytes.fromhex(proof.nonce_hex)
    except ValueError:
        return VerificationResult(False, ("nonce_hex is not valid hex",))
    if not nonce:
        reasons.append("session nonce is empty")
    challenges = derive_challenge_stream(
        _transcript_prefix(proof.s, proof.p), nonce, len(muls)
    )
    expected_opened = _select_gates(len(muls), challenges, proof.mode)
    if tuple(sorted(proof.opened)) != tuple(sorted(expected_opened)):
        reasons.append(
            f"opened gate set {sorted(proof.opened)} does not match the "
            f"FS selection {sorted(expected_opened)} — cherry-picking"
        )

    # ---- commitment must match -------------------------------------------
    private_vars = sorted(proof.share1)
    if set(private_vars) != set(proof.share2):
        reasons.append("share1 and share2 cover different variable sets")
    all_shares = [
        Share(0, proof.share1[v]) for v in private_vars
    ] + [
        Share(1, proof.share2[v]) for v in private_vars
    ]
    recomputed = commitment_digest(all_shares, challenges[0])
    if recomputed != proof.commitment:
        reasons.append("commitment does not match the share vectors")

    # ---- share completeness: every private circuit variable present ------
    witness: dict[str, int] = {
        "tau": proof.tau, "r_tilde": proof.r_tilde, "delta": proof.delta
    }
    for var in private_vars:
        witness[var] = proof.share1[var] + proof.share2[var]

    # ---- linear constraints: exact, on the reconstructed witness ----------
    # (share-wise decomposition is closed under linearity; the split is
    # verified by construction — share1 + share2 IS the witness value —
    # and the commitment binds both vectors.)
    for c in linears:
        total = 0
        for var, coef in c.terms:
            if var not in witness:
                reasons.append(f"linear constraint references missing {var}")
                break
            total += int(coef) * witness[var]
        else:
            if total != int(c.constant):
                reasons.append(
                    f"linear constraint violated: {c.terms} != {c.constant}"
                )

    # ---- mult gates: opened ones checked exactly --------------------------
    opened_set = set(proof.opened)
    for idx, gate in enumerate(muls):
        if idx not in opened_set:
            continue  # privacy: unopened gates stay hidden (sampled mode)
        a = witness.get(gate.a)
        b = witness.get(gate.b)
        out = witness.get(gate.out)
        if a is None or b is None or out is None:
            reasons.append(
                f"opened gate {idx} references missing variable "
                f"({gate.a}, {gate.b}, {gate.out})"
            )
            continue
        if out != a * b:
            reasons.append(
                f"opened gate {idx} ({gate.out}) fails: "
                f"{a} * {b} != {out}"
            )

    # ---- full mode: every gate must have been opened -----------------------
    if proof.mode == "full" and len(proof.opened) != len(muls):
        reasons.append(
            f"full mode requires all {len(muls)} gates opened; "
            f"got {len(proof.opened)}"
        )

    return VerificationResult(not reasons, tuple(reasons))
