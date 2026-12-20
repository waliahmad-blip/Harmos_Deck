# tests/test_kun_b3_r1cs_fanin.py
"""Direct fan-in tests for batched_r1cs synth_witness (R2 layout contract).

Closes the blind spot: the k6b1 battery exercises batched.py, not
batched_r1cs.py, so the R2 rho/alpha layout collision class (alpha base
at idx_rho + 11 = 12, stride 11) had no direct test. These pin the layout
contract, rho/alpha index disjointness, witness satisfaction on both
ground-truth shapes, tamper negatives, and the structural fingerprint.
"""
from __future__ import annotations

import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parents[1] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from harmos.lib.kun import batched_r1cs as b

P = 2130706433

# Ground truth from the R2 differential (Python oracle == Rust, a06705a).
FP_442 = (
    "e0e7ce3d9bae75da9f9b0b37f42227453c2f98f95940293cb05e376fa759135389"
    "eeaebe610b259e4ee969a748e31030be8bb499e852aa06a7be59171930d739"
)
COUNTS_442 = (1353, 200, 1553)
COUNTS_424 = (1023, 202, 1225)
NVARS_442 = 2860
NVARS_424 = 1498


def _rho_det(T: int) -> tuple[int, ...]:
    return tuple(((T * 31 + 7) + cc * (T * 13 + 11)) % P for cc in range(11))


def _alphas_det(r: int) -> list[tuple[int, ...]]:
    return [tuple((k * 101 + 5 + cc * 100) % P for cc in range(11)) for k in range(r)]


def test_layout_contract_442():
    L = b.make_layout(4, 4, 2)
    assert L.idx_one == 0
    assert L.idx_rho == 1
    assert L.base_alpha == 12
    assert L.base_rp == 34
    assert L.n_vars == NVARS_442


def test_layout_contract_424():
    L = b.make_layout(4, 2, 4)
    assert L.idx_one == 0
    assert L.idx_rho == 1
    assert L.base_alpha == 12
    assert L.n_vars == NVARS_424


def test_rho_alpha_index_disjoint_442():
    # The R2 collision class: alpha block used to start at 5 and overlap
    # rho[4..10]. Pin the index ranges disjoint, stride 11.
    L = b.make_layout(4, 4, 2)
    rho_block = set(range(L.idx_rho, L.idx_rho + 11))
    alpha_block = set()
    for k in range(2):
        alpha_block |= set(range(L.base_alpha + 11 * k, L.base_alpha + 11 * k + 11))
    assert rho_block.isdisjoint(alpha_block)
    assert L.base_alpha == L.idx_rho + 11


def test_synth_witness_values_442():
    L, w = b.synth_witness(4, 4, 2)
    assert len(w) == L.n_vars == NVARS_442
    assert w[L.idx_one] == 1
    rho = _rho_det(4)
    assert tuple(w[L.idx_rho:L.idx_rho + 11]) == rho
    alphas = _alphas_det(2)
    for k in range(2):
        assert tuple(w[L.base_alpha + 11 * k:L.base_alpha + 11 * k + 11]) == alphas[k]
    # rhopow[0] = (1, 0, ..., 0)
    assert w[L.base_rp] == 1
    assert all(w[L.base_rp + cc] == 0 for cc in range(1, 11))


def test_synth_witness_satisfies_442():
    L, w = b.synth_witness(4, 4, 2)
    cs = b.build_cs(4, 4, 2)[1]
    assert b.counts(cs) == COUNTS_442
    assert b.satisfy(L, cs, w)


def test_synth_witness_satisfies_424():
    L, w = b.synth_witness(4, 2, 4)
    cs = b.build_cs(4, 2, 4)[1]
    assert b.counts(cs) == COUNTS_424
    assert b.satisfy(L, cs, w)


def test_tampered_rho_coeff_breaks_satisfaction():
    L, w = b.synth_witness(4, 4, 2)
    cs = b.build_cs(4, 4, 2)[1]
    assert b.satisfy(L, cs, w)
    w[L.idx_rho + 3] = (w[L.idx_rho + 3] + 1) % P
    assert not b.satisfy(L, cs, w)


def test_tampered_alpha_coeff_breaks_satisfaction():
    L, w = b.synth_witness(4, 4, 2)
    cs = b.build_cs(4, 4, 2)[1]
    assert b.satisfy(L, cs, w)
    w[L.base_alpha + 11 + 2] = (w[L.base_alpha + 11 + 2] + 1) % P
    assert not b.satisfy(L, cs, w)


def test_fingerprint_pinned_442():
    assert b.structural_fingerprint(4, 4, 2) == FP_442
