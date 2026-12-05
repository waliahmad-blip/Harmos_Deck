"""Nova-style folded R1CS — the combination function (K1 step 2.1).

Governing spec: docs/STACK-STRENGTH.md §6.3 (K1 folding, design signed).
Status: CANDIDATE — ADOPTED after the Rust differential + floor test.

Fold two instances of the same circuit:
    Az = Az1 + r*Az2
    Bz = Bz1 + r*Bz2
    T  = Az1∘Bz2 + Az2∘Bz1          (cross-term, element-wise)
    Cz = Cz1 + r*Cz2 + r²*T
    x  = x1 + r*x2

The folded instance satisfies Az∘Bz == Cz iff both originals did:
    (Az1+r*Az2)∘(Bz1+r*Bz2) = Az1∘Bz1 + r*T + r²*Az2∘Bz2
                            = Cz1 + r*T + r²*Cz2 = Cz_folded
"""
from __future__ import annotations
from dataclasses import dataclass
from harmos.lib.kun.poseidon2_hb import P


@dataclass(frozen=True)
class Instance:
    az: tuple[int, ...]
    bz: tuple[int, ...]
    cz: tuple[int, ...]
    x: tuple[int, ...]


@dataclass(frozen=True)
class FoldedInstance:
    az: tuple[int, ...]
    bz: tuple[int, ...]
    cz: tuple[int, ...]
    x: tuple[int, ...]
    t: tuple[int, ...]


def fold(acc: Instance | FoldedInstance, i2: Instance, r: int, p: int = P) -> FoldedInstance:
    # Design §2: folding requires instances of the SAME structure. Refuse
    # loudly rather than IndexError halfway through the combination.
    if len(acc.az) != len(i2.az) or len(acc.bz) != len(i2.bz) or len(acc.cz) != len(i2.cz):
        raise ValueError(
            f"instances must share structure: acc={len(acc.az)}/{len(acc.bz)}/{len(acc.cz)} "
            f"i2={len(i2.az)}/{len(i2.bz)}/{len(i2.cz)}")
    n = len(acc.az)
    az = tuple((acc.az[k] + r * i2.az[k]) % p for k in range(n))
    bz = tuple((acc.bz[k] + r * i2.bz[k]) % p for k in range(n))
    t = tuple((acc.az[k] * i2.bz[k] + i2.az[k] * acc.bz[k]) % p for k in range(n))
    r2 = (r * r) % p
    # STACK-STRENGTH §6.3: the random linear combination is only as hard
    # as the hardest component. Expanding (Az1+r*Az2)∘(Bz1+r*Bz2):
    #   = Az1∘Bz1 + r*(Az1∘Bz2 + Az2∘Bz1) + r²*(Az2∘Bz2)
    #   = Cz1     + r*T                  + r²*Cz2
    # The r and r² coefficients attach to T and Cz2 respectively — NOT
    # the other way round. (First landing had them swapped; every folded
    # instance failed satisfaction while every flat one passed.)
    cz = tuple((acc.cz[k] + r * t[k] + r2 * i2.cz[k]) % p for k in range(n))
    x = tuple((acc.x[k] + r * i2.x[k]) % p for k in range(len(acc.x)))
    return FoldedInstance(az=az, bz=bz, cz=cz, x=x, t=t)


def satisfies(inst: Instance | FoldedInstance, p: int = P) -> bool:
    return all((a * b - c) % p == 0 for a, b, c in zip(inst.az, inst.bz, inst.cz))
