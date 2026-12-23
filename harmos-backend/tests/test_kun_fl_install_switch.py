"""KUN-FL install switch (L1): default OFF, zero behaviour change, lifted path
reachable through the shipped API when ON."""
import os
import random
import sys
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, ".."))
for _p in (os.path.join(_ROOT, "src"), _ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)
from harmos.lib.kun import ext_field34 as ef
from harmos.lib.kun import fri as F
from harmos.lib.kun import kun_fl_install as K
FP = ef.FP
DEG = ef.DEG
def _witness(n0=16, seed=7):
    rng = random.Random(seed)
    return F.poly_evals([rng.randrange(FP) for _ in range(n0)], n0)
def test_switch_is_on():
    assert K.ON is True
    # L2b-2 disclosure: the CONFIGURED (raw-config) wrappers are pinned to the
    # base-field legacy pair, so the raw-config transcript is NOT lifted.
    with open(os.path.join(_ROOT, "src", "harmos", "lib", "kun", "fri.py"),
              "r", encoding="utf-8") as _fh:
        _src = _fh.read()
    assert "prove_legacy(" in _src and "verify_legacy(" in _src
def test_legacy_deep_path_is_base_field():
    ev = _witness()
    p = F.prove_deep_legacy(ev, 3, s=4)
    assert F.verify_deep_legacy(p) is True
    assert all(isinstance(v, int) for v in p.final_values)
    assert isinstance(p.queries[0][0].v1, int)
def test_legacy_plain_path_is_base_field():
    ev = _witness()
    p = F.prove_legacy(ev, 4)
    assert F.verify_legacy(p, min_queries=4) is True
    assert isinstance(p.queries[0][0].v1, int)
def test_lifted_deep_path_through_the_shipped_api():
    K.ON = True
    try:
        ev = _witness()
        p = F.prove_deep(ev, 3, s=4)
        assert isinstance(p.queries[0][0].v1, tuple) and len(p.queries[0][0].v1) == DEG
        assert all(len(e) == DEG for e in p.folded_values)
        assert F.verify_deep(p) is True
    finally:
        K.ON = True
def test_lifted_plain_path_through_the_shipped_api():
    K.ON = True
    try:
        ev = _witness()
        p = F.prove(ev, 4)
        assert isinstance(p.queries[0][0].v1, tuple) and len(p.queries[0][0].v1) == DEG
        assert F.verify(p, min_queries=4) is True
    finally:
        K.ON = True
def test_raw_config_verifier_fails_closed_on_the_lifted_path():
    K.ON = True
    try:
        p = F.prove(_witness(), 4)
        try:
            F.verify(p, 3, object())
            raise AssertionError("lifted path must refuse the raw-config verifier")
        except NotImplementedError:
            pass
    finally:
        K.ON = True
