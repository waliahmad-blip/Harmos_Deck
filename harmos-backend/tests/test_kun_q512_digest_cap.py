"""Pin the digest-construction cap (S45).

Width-only bounds say 341.33 quantum bits; the SHA-512 construction says 170.67.
For 512-bit quantum the hash must change, not just its width.
"""
import importlib.util
import json
import pathlib

_CAP = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "k6_q512_digest_cap.py"
_SPEC = importlib.util.spec_from_file_location("dcap_t", str(_CAP))
_M = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_M)


def test_width_only_and_construction_qualified_differ():
    r = _M.digest_cap_record()
    assert abs(r["width_only_quantum_bits"] - 341.3333) < 0.001
    assert abs(r["construction_qualified_quantum_bits"] - 170.6667) < 0.001
    assert r["construction_qualified_quantum_bits"] < r["width_only_quantum_bits"]


def test_chaining_sha512_does_not_help():
    r = _M.digest_cap_record()
    c = r["chained_sha512_1536_still"]
    assert c["output_bits"] == 1536
    assert c["classical_collision_bits"] == 256
    assert abs(c["quantum_bits"] - 170.6667) < 0.001


def test_required_hash_for_512_quantum():
    r = _M.digest_cap_record()
    req = r["required_for_target"]
    assert req["output_bits"] == 1536
    assert req["classical_collision_bits"] == 768
    assert abs(r["gap_bits"] - 341.3333) < 0.001


def test_record_on_disk_matches_code():
    p = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "k6_q512_digest_cap_record.json"
    disk = json.loads(p.read_text())
    assert disk == _M.digest_cap_record()
