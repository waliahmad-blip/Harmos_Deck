import pytest

from harmos.lib.kun import fri as F


def _wrong(root: bytes) -> bytes:
    return bytes([root[0] ^ 1]) + root[1:]


def test_bound_proof_verifies_only_with_statement():
    evals = F.poly_evals([1, 2, 3, 5], 16)
    root = F.deep_statement_commitment_base(evals)
    proof = F.prove_deep(evals, 8, s=2, statement_root=root)
    assert proof.deep_statement == root
    assert F.verify_deep(proof, statement_root=root)
    assert F.verify_deep(proof) is False
    assert F.verify_deep(proof, statement_root=_wrong(root)) is False


def test_prover_rejects_lying_statement_root():
    evals = F.poly_evals([1, 2, 3, 5], 16)
    root = F.deep_statement_commitment_base(evals)
    with pytest.raises(ValueError):
        F.prove_deep(evals, 8, s=2, statement_root=_wrong(root))


def test_legacy_unbound_proof_still_verifies_without_statement():
    evals = F.poly_evals([1, 2, 3, 5], 16)
    proof = F.prove_deep(evals, 8, s=2)
    assert proof.deep_statement == b""
    assert F.verify_deep(proof)
    assert F.verify_deep(proof, statement_root=F.deep_statement_commitment_base(evals)) is False


# --- KUN-FL L2b-2: pin this file to the BASE-FIELD legacy entry points ---
# kun_fl_install.ON is now True, so the shipped names route to the LIFTED path.
# These files characterise BASE-FIELD semantics; each is pinned to the *_legacy
# twin on every object the file actually binds.
import sys as _l2_sys
import pytest as _l2_pytest


def _l2b2_targets():
    _g = globals()
    _c = [_l2_sys.modules.get("harmos.lib.kun.fri")]
    for _n in ("fri", "_fri", "F", "module"):
        _c.append(_g.get(_n))
    _ld = _g.get("_load_py")
    if callable(_ld):
        try:
            _c.append(_ld())
        except Exception:
            pass
    for _o in list(_g.values()):
        if hasattr(_o, "prove_legacy") and hasattr(_o, "verify_legacy"):
            _c.append(_o)
    _seen, _out = set(), []
    for _o in _c:
        if _o is None or id(_o) in _seen:
            continue
        if hasattr(_o, "prove_legacy") and hasattr(_o, "verify_legacy"):
            _seen.add(id(_o))
            _out.append(_o)
    return _out


@_l2_pytest.fixture(autouse=True)
def _l2b2_pin_base_field_legacy(monkeypatch):
    for _o in _l2b2_targets():
        for _b in ("prove", "verify", "prove_deep", "verify_deep"):
            _leg = getattr(_o, _b + "_legacy", None)
            if _leg is not None:
                monkeypatch.setattr(_o, _b, _leg, raising=False)
