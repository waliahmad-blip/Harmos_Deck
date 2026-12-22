"""3.1: the bounded-memory runner must pass a small file and FAIL a tiny limit."""
import importlib.util
import pathlib
import sys

_TOOL = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "bounded_suite.py"
_SPEC = importlib.util.spec_from_file_location("bounded_suite", str(_TOOL))
_M = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_M)

SMALL = str(pathlib.Path(__file__).resolve().parent / "test_kun_q300_scope.py")


def test_small_file_passes_under_a_generous_limit():
    r = _M.run_one(sys.executable, SMALL, limit_mb=4096, timeout=300)
    assert r["ok"] is True, r["tail"][-400:]
    assert r["rc"] == 0


def test_a_tiny_limit_actually_bites():
    r = _M.run_one(sys.executable, SMALL, limit_mb=32, timeout=300)
    assert r["ok"] is False, "a 32 MB address-space limit must stop a pytest process"
    assert r["rc"] != 0
