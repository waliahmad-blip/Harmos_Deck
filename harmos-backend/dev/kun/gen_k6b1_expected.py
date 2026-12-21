"""Regenerate dev/kun/k6b1_expected.json from the live K6-B1 prover.

Phase 1 contract: the per-query tail is last_level + terminal_values
(no qfinal). Run from harmos-backend/:
    PYTHONPATH=src .venv/bin/python dev/kun/gen_k6b1_expected.py
"""
from __future__ import annotations
import hashlib
import json
import pathlib
import sys

BACKEND = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND / "src"))
from harmos.lib.kun import batched as kb  # noqa: E402

ARTIFACT = BACKEND / "dev" / "kun" / "k6b1_expected.json"
CASES = {
    "f2": {"n0": 64, "final_size": 8, "q": 5, "fold_factor": 2, "salt": 0},
    "f4": {"n0": 64, "final_size": 4, "q": 5, "fold_factor": 4, "salt": 0},
}


def _traces(t=4, n0=64, salt=0):
    return [[(i * 37 + tr * 11 + salt * 101) % kb.P for i in range(n0)]
            for tr in range(t)]


def _u32(b, off):
    return int.from_bytes(b[off:off + 4], "big"), off + 4


def _chain_section_end(pr):
    wire = kb.serialize(pr)
    off = 0
    for _ in range(5):
        _, off = _u32(wire, off)
    off += 128 + 16
    nq, off = _u32(wire, off)
    for _ in range(nq):
        ncr, off = _u32(wire, off)
        off += 128 * ncr
        nll, off = _u32(wire, off)
        off += 4 * nll
        ntv, off = _u32(wire, off)
        off += 4 * ntv
    return off


def build_case(params):
    pr = kb.batched_prove(traces=_traces(n0=params["n0"], salt=params["salt"]),
                          n0=params["n0"], final_size=params["final_size"],
                          q=params["q"], fold_factor=params["fold_factor"])
    ok, why = kb.batched_verify(pr)
    assert ok, why
    wire = kb.serialize(pr)
    queries = []
    for qp in pr.queries:
        rho_q = kb._challenge(b"kun/batch/rho", pr.root0,
                              qp.idx0.to_bytes(4, "big"))
        queries.append({
            "idx0": qp.idx0,
            "rho_q": int(rho_q[0]),
            "chain_roots": [x.hex() for x in qp.chain_roots],
            "levels": [{"values": list(lq.values),
                        "path": [[side, "0x" + sib.hex()] for side, sib in lq.path]}
                       for lq in qp.levels],
            "last_level": list(qp.last_level),
            "terminal_values": list(qp.terminal_values),
        })
    return {
        "params": params,
        "root0": pr.root0.hex(),
        "rho": pr.rho,
        "round_roots": [x.hex() for x in pr.round_roots],
        "final_values": list(pr.final_values),
        "serialize_len": len(wire),
        "serialize_sha512": hashlib.sha512(wire).hexdigest(),
        "chain_section_end_offset": _chain_section_end(pr),
        "queries": queries,
    }


def main():
    old = json.loads(ARTIFACT.read_text())
    out = {
        "schema": old["schema"],
        "field_modulus": old["field_modulus"],
        "cases": {name: build_case(dict(p)) for name, p in CASES.items()},
        "link4": old.get("link4", {}),
    }
    ARTIFACT.write_text(json.dumps(out, indent=1) + "\n")
    print("WROTE", ARTIFACT, "bytes", len(ARTIFACT.read_text()))


if __name__ == "__main__":
    main()
