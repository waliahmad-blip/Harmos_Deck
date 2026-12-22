"""3.7: no test_kun_* file may write to a file at all.

KUN tests are pure readers of the committed records. If this goes red, a KUN
test started writing - check it is not writing to a tracked path.
"""
import importlib.util
import pathlib

_TOOL = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "test_write_audit.py"
_SPEC = importlib.util.spec_from_file_location("test_write_audit", str(_TOOL))
_M = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_M)


def test_no_kun_test_writes_anything():
    rec = _M.audit_record("tests")
    assert rec["kun_files_with_writes"] == {}, rec["kun_files_with_writes"]
    assert rec["kun_write_sites"] == {}


def test_audit_tool_finds_the_known_writers():
    # the audit must actually see write sites, otherwise it proves nothing
    rec = _M.audit_record("tests")
    assert rec["total_write_sites"] > 0
    assert rec["files_with_writes"] > 0

# Ratchet: the number of write sites the audit cannot prove temp-directed may
# only go DOWN. Update this literal only together with a review of the sites.
UNRESOLVED_RATCHET = 0


def test_unresolved_write_sites_do_not_grow():
    rec = _M.audit_record("tests")
    assert rec["unresolved_count"] <= UNRESOLVED_RATCHET, (
        "unresolved write sites grew: %d > %d" % (rec["unresolved_count"], UNRESOLVED_RATCHET))


def test_every_reviewed_site_has_a_reason():
    reasons = _M.REVIEWED_SAFE
    assert reasons, "REVIEWED_SAFE must not be empty"
    for key, reason in reasons.items():
        assert isinstance(key[0], str) and isinstance(key[1], int)
        assert reason and len(reason) > 10, key
