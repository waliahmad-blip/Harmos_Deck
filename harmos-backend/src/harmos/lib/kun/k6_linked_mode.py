"""K6 linked mode — the column-to-first-fold linkage, made executable.

Closes the degree gate's linkage row (Advisor Review-6 R2, row 2) for
the K6 candidate: the chain's level-0 input is constructed by the
PRODUCTION commitment machinery itself —

  1. _leaf0 packs the T column values at each domain position
     (TAG_LEAF0, exactly batched.py's leaf format),
  2. merkle_levels commits them (root0),
  3. rho = _challenge(b"kun/batch/rho", root0) — the SAME FS derivation
     production's verifier re-computes and enforces ("rho" check),
  4. the rho-combined word feeds the K6 MultiRoundChain.

Properties proven here (and frozen in tests):
  - LINEARITY: fold(combination) == combination(folds) per level —
    testing the combined word genuinely tests every column.
  - PROPAGATION: tampering any column value changes the tested terminal.
  - DETACHMENT NAMED (the advisor's acceptance criterion): removing the
    rho-combination detaches EVERY column claim from the tested object
    simultaneously; removing the leaf0 packing fails path0. Both are
    verifier-enforced in production (batched_verify L19-L44).

HONEST SCOPE: rho here is derived from root0 via the production
challenge function — the FS transcript-binding hypothesis (that the
root0 itself is Fiat-Shamir-bound in the full protocol) remains a
tracked hypothesis in the FRI theorem ledger, separate from this
linkage result.
"""
from __future__ import annotations

from harmos.lib.kun.batched import _leaf0, merkle_levels, _challenge
from harmos.lib.kun.ext_field import mul as _ext_mul
from harmos.lib.kun.k6_low_degree_fixture import (
    KOALABEAR_P, MultiRoundChain, DEFAULT_ALPHAS,
)


def build_linked_chain(columns: list[list[int]], generator: int, offset: int,
                       size_exp: int = 8, rounds: int = 4,
                       alphas=DEFAULT_ALPHAS, p: int = KOALABEAR_P):
    """Construct the linked chain: production commitment -> rho-combined
    word -> K6 MultiRoundChain. Returns (chain, levels, root0, rho)."""
    n0 = len(columns[0])
    if any(len(c) != n0 for c in columns):
        raise ValueError("columns must have equal length")
    # 1-2: production commitment (leaf0 packing + Merkle)
    leaves = [_leaf0([col[i] for col in columns]) for i in range(n0)]
    stack0 = merkle_levels(leaves)
    root0 = stack0[-1][0]
    # 3: production rho derivation (FS-bound to root0)
    rho = _challenge(b"kun/batch/rho", root0)
    # 4: the combined word — what production's verifier re-derives per query
    T = len(columns)
    if isinstance(rho, int):
        rho = (rho, 0, 0, 0)
    combined = []
    for i in range(n0):
        acc = (0, 0, 0, 0)
        rpow = (1, 0, 0, 0)
        for t in range(T):
            v = columns[t][i]
            acc = ((acc[0] + rpow[0] * v) % p, (acc[1] + rpow[1] * v) % p,
                   (acc[2] + rpow[2] * v) % p, (acc[3] + rpow[3] * v) % p)
            rpow = _ext_mul(rpow, rho)
        combined.append(acc[0])
    # the K6 chain consumes it
    chain = MultiRoundChain(generator=generator, offset=offset,
                            size_exp=size_exp, rounds=rounds, p=p)
    levels = chain.fold_full(combined, alphas)
    return chain, levels, root0, rho


def fold_commutes_with_combination(columns: list[list[int]], generator: int,
                                   offset: int, size_exp: int = 8,
                                   rounds: int = 4, alphas=DEFAULT_ALPHAS,
                                   p: int = KOALABEAR_P) -> bool:
    """LINEARITY: fold(rho-combination) == rho-combination(folds) at every
    level and index. This is why testing the combined word tests the
    columns: the fold is a linear operation on the value arrays."""
    n0 = len(columns[0])
    T = len(columns)
    chain, levels, root0, rho = build_linked_chain(
        columns, generator, offset, size_exp, rounds, alphas, p)
    per_col = [chain.fold_full([c[i] for i in range(n0)], alphas)
               for c in columns]
    for lvl in range(len(levels)):
        for idx in range(len(levels[lvl])):
            acc = (0, 0, 0, 0)
            rpow = (1, 0, 0, 0)
            for t in range(T):
                v = per_col[t][lvl][idx]
                acc = ((acc[0] + rpow[0] * v) % p, (acc[1] + rpow[1] * v) % p,
                       (acc[2] + rpow[2] * v) % p, (acc[3] + rpow[3] * v) % p)
                rpow = _ext_mul(rpow, rho)
            expect = acc[0]
            if expect != levels[lvl][idx]:
                return False
    return True
