"""Fold N instances, verify once — the Python reference (K1 step 2.2).

Governing spec: docs/STACK-STRENGTH.md §6.3. Status: CANDIDATE.
Differential vs flat: verify_folded(fold_n(instances)) must agree with
verify_flat(instances) on every input class — accept iff all originals
accept. The challenge r is drawn from the transcript AFTER absorbing the
instance commitments, so a prover cannot choose r after seeing witnesses
(design §5 falsifier).
"""
from __future__ import annotations
from harmos.lib.kun.folding import FoldedInstance, Instance, fold, satisfies
from harmos.lib.kun.poseidon2_hb import P
from harmos.lib.kun.transcript import Transcript


def fold_n(instances: list[Instance], transcript: Transcript, p: int = P) -> FoldedInstance:
    if len(instances) < 2:
        raise ValueError("fold_n needs >= 2 instances")
    acc = FoldedInstance(
        az=instances[0].az, bz=instances[0].bz,
        cz=instances[0].cz, x=instances[0].x,
        t=tuple(0 for _ in instances[0].az),
    )
    for inst in instances[1:]:
        r = transcript.challenge_field()
        acc = fold(acc, inst, r, p)
    return acc


def verify_folded(folded: FoldedInstance, p: int = P) -> bool:
    return satisfies(folded, p)


def verify_flat(instances: list[Instance], p: int = P) -> bool:
    return all(satisfies(i, p) for i in instances)
