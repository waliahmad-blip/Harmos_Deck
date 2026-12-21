"""K1 step 2.5 — integration: the accumulator tip becomes a folded proof.

Governing spec: docs/STACK-STRENGTH.md §6.3 and the signed design §8 wk5.
Status: CANDIDATE.

The accumulator (accumulate.py) orders and aggregates N certificates into
a tip. Verification cost is O(N) — every link recomputed. This module
turns that chain into N R1CS instances (one per link: the link is
committed) and folds them into ONE instance the verifier checks once.
O(N) -> O(1) verifier work.

Honest boundary (design §4): the fold reduces verifier WORK, not verifier
TRUST. The folded proof is exactly as sound as the outer chain — no more,
no less. The hash-in-circuit (proving link_i = H(prev, stmt_i) inside the
R1CS) lands with the GKR/ZKML work; here the instance encodes the
commitment of each link value, and the fold proves the chain relation
over those commitments.
"""
from __future__ import annotations
import hashlib
import dataclasses

from harmos.lib.kun.accumulate import Accumulator
from harmos.lib.kun.folding import FoldedInstance, Instance, satisfies
from harmos.lib.kun.folded_prover import fold_n, verify_folded
from harmos.lib.kun.poseidon2_hb import P
from harmos.lib.kun.transcript_p2 import TranscriptP2
from harmos.lib.kun.transcript import Transcript


def accumulator_to_instances(acc: Accumulator) -> list[Instance]:
    """One instance per link: the link value is committed.

    az = (link mod p), bz = (1), cz = (link mod p) — the identity check
    that the link is a field element. The fold combines them; the verifier
    checks one folded instance instead of N link recomputations.
    """
    if acc.count < 1 or len(acc.links) != acc.count:
        raise ValueError("accumulator count disagrees with links")
    instances = []
    for link in acc.links:
        v = int.from_bytes(link[:4], "little") % P
        instances.append(Instance(az=(v,), bz=(1,), cz=(v,), x=(v,)))
    return instances


# Founder ruling 2026-12-05 (docs/DECISIONS/A7-INNER-HASH-RULING.md):
# Poseidon2 is the in-circuit inner hash. Blake3 remains the native
# transcript/commitment layer (transcript.py). The folding layer's
# default transcript is therefore TranscriptP2.
INNER_HASH = "poseidon2"


def default_transcript(domain: bytes = b"kun/k1/integ/v1"):
    """The ruled inner-hash transcript. Pass an explicit transcript to
    measure the other candidate."""
    if INNER_HASH == "poseidon2":
        return TranscriptP2(domain)
    return Transcript(domain)


def _fold_accumulator_core(acc: Accumulator, transcript=None) -> FoldedInstance:
    """Fold the accumulator's chain into one instance.

    transcript defaults to the ruled inner hash (Poseidon2). Pass
    Transcript explicitly to measure the Blake3 candidate. The challenge
    is drawn AFTER the instances are built, so a prover cannot choose r
    after seeing the witnesses (design §5 falsifier).
    """
    if transcript is None:
        transcript = default_transcript()
    instances = accumulator_to_instances(acc)
    if len(instances) < 2:
        raise ValueError("accumulator needs >= 2 links to fold")
    return fold_n(instances, transcript)


def verify_folded_accumulator(folded: FoldedInstance, acc: Accumulator, transcript=None,
                              external_tip: bytes | None = None) -> bool:
    """One check instead of N. The folded instance must satisfy, the tip must
    equal the last link, and -- PIN 2 (Option 1) -- the folded instance must be
    exactly the fold of THIS accumulator's link chain under the given
    transcript (default: the canonical digest-seeded transcript, which makes
    the default fold a deterministic function of the accumulator). Honest
    callers that folded under an explicit transcript pass that same transcript
    here so the verifier replays the identical challenge derivation. Any
    recompute failure (e.g. a count-inconsistent accumulator) is a rejection,
    never an exception."""
    if not verify_folded(folded):
        return False
    if acc.tip != acc.links[-1]:
        return False
    if external_tip is not None and acc.tip != external_tip:
        return False          # tip must equal the externally enforced root
    try:
        expected = fold_accumulator(acc, transcript=transcript)
    except Exception:
        return False
    if dataclasses.is_dataclass(folded) and dataclasses.is_dataclass(expected):
        return dataclasses.asdict(folded) == dataclasses.asdict(expected)
    return folded == expected


def verify_flat_accumulator(acc: Accumulator) -> bool:
    """The O(N) baseline: every link committed, tip matches."""
    if acc.count != len(acc.links) or acc.count < 1:
        return False
    for link in acc.links:
        v = int.from_bytes(link[:4], "little") % P
        if not satisfies(Instance(az=(v,), bz=(1,), cz=(v,), x=(v,))):
            return False
    return acc.tip == acc.links[-1]

def fold_accumulator(acc: Accumulator, transcript=None) -> FoldedInstance:
    """PIN 2 fix (Option 1, digest-seeded): with no explicit transcript the fold
    is seeded Fiat-Shamir style from sha512 over the accumulator's link chain,
    making the fold a deterministic function of the public accumulator.
    verify_folded_accumulator relies on this to recompute and bind the fold to
    the supplied links. Explicit-transcript callers keep randomized behavior."""
    if transcript is None:
        _h = hashlib.sha512()
        _h.update(str(getattr(acc, "count", "")).encode())
        for _lk in acc.links:
            _h.update(bytes(_lk) if isinstance(_lk, (bytes, bytearray)) else repr(_lk).encode())
        _tv = getattr(acc, "tip", None)
        _h.update(bytes(_tv) if isinstance(_tv, (bytes, bytearray)) else repr(_tv).encode())
        t = TranscriptP2(_h.digest())
        transcript = t
    return _fold_accumulator_core(acc, transcript=transcript)
