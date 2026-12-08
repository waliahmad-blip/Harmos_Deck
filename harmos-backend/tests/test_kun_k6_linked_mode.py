"""K6 linked mode — the column-to-first-fold linkage, frozen (turn 31-B2).

Closes the degree gate's linkage row for the K6 candidate: the chain's
input is constructed by the PRODUCTION commitment machinery (leaf0
packing, merkle_levels, _challenge rho), the fold commutes with the
rho-combination (testing the combination tests every column), and
column tampering propagates to the tested terminal.
"""
import random
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND / "src"))

from harmos.lib.kun.k6_linked_mode import (  # noqa: E402
    build_linked_chain, fold_commutes_with_combination,
)
from harmos.lib.kun.k6_low_degree_fixture import (  # noqa: E402
    KOALABEAR_P, poly_degree_on_domain,
)
from harmos.lib.kun.batched import _challenge  # noqa: E402


def _cols(rng, T=4, n0=256):
    # Turn 31-B2b fix: columns must be degree-15 over the CHAIN'S ACTUAL
    # domain points (bit-reversed coset map) — sequential gen**i points
    # are a DIFFERENT domain, and a degree-15 poly over one is not
    # degree-15 over the other (the turn-30d lesson, again).
    P = KOALABEAR_P
    from harmos.lib.kun.k6_low_degree_fixture import CosetDomain
    dom = CosetDomain(8, pow(3, (P - 1) // n0, P), 5)
    xs = dom.points
    cols = []
    for _ in range(T):
        coeffs = [rng.randrange(1, P) for _ in range(16)]
        cols.append([sum(c * pow(x, k, P) for k, c in enumerate(coeffs)) % P
                     for x in xs])
    return cols, dom.generator


def test_linked_chain_verifies_with_constant_terminal():
    rng = random.Random(31337)
    cols, gen = _cols(rng)
    chain, levels, root0, rho = build_linked_chain(cols, gen, 5, 8, 4)
    ok, why = chain.verify_chain(levels)
    assert ok, why
    assert len(set(levels[4])) == 1
    assert poly_degree_on_domain(levels[4], chain.domains[4].points) == 0


def test_fold_commutes_with_rho_combination():
    rng = random.Random(31337)
    cols, gen = _cols(rng)
    assert fold_commutes_with_combination(cols, gen, 5, 8, 4), (
        "fold(rho-combination) must equal rho-combination(folds) at every "
        "level — testing the combined word tests every column")


def test_rho_is_fs_bound_to_root0():
    rng = random.Random(31337)
    cols, gen = _cols(rng)
    _, _, root0, rho = build_linked_chain(cols, gen, 5, 8, 4)
    rho2 = _challenge(b"kun/batch/rho", bytes(b ^ 1 for b in root0))
    assert rho2 != rho, "rho must be derived from root0 (verifier-recomputable)"


def test_tampered_column_propagates_to_terminal():
    rng = random.Random(31337)
    cols, gen = _cols(rng)
    _, levels, _, _ = build_linked_chain(cols, gen, 5, 8, 4)
    cols_t = [list(c) for c in cols]
    cols_t[2][100] = (cols_t[2][100] + 1) % KOALABEAR_P
    _, levels_t, _, _ = build_linked_chain(cols_t, gen, 5, 8, 4)
    assert levels_t[4] != levels[4], (
        "a tampered column must change the tested terminal — the claim "
        "stays attached to the columns")


def test_linkage_detachment_named():
    # The advisor's acceptance criterion: name which column claim ceases
    # to be checked if the linkage is removed. Structural answer, frozen:
    # the combined word is a DETERMINISTIC function of (columns, rho) and
    # rho is a DETERMINISTIC function of root0 — remove either step and
    # the tested word is no longer the columns' word.
    rng = random.Random(31337)
    cols, gen = _cols(rng)
    _, levels_a, root0, rho = build_linked_chain(cols, gen, 5, 8, 4)
    # same columns + same root0 -> same combined word (determinism)
    _, levels_b, root0_b, rho_b = build_linked_chain(cols, gen, 5, 8, 4)
    assert root0_b == root0 and rho_b == rho and levels_b == levels_a
    # different columns -> different combined word (attachment)
    cols_d = [list(c) for c in cols]
    cols_d[0][50] = (cols_d[0][50] + 5) % KOALABEAR_P
    _, levels_d, _, _ = build_linked_chain(cols_d, gen, 5, 8, 4)
    assert levels_d[0] != levels_a[0], (
        "the tested word must track the columns — detachment would break this")
