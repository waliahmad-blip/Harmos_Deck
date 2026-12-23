"""Regenerate the frozen KUN records from LIVE code (KUN-FL S2c-pre-b).

VERIFY (default): recompute, compare KEY-BY-KEY against what the live function
produces, print MATCH / DIFF + the differing keys, exit non-zero on a DIFF in a
key that the live function owns. --write rewrites those keys in place.
"""
import copy
import importlib.util
import json
import pathlib
import sys

BACKEND = pathlib.Path("/data/Omen/AI_Projects/Harmos AI/harmos-backend")
sys.path.insert(0, str(BACKEND / "src"))
DEV = BACKEND / "dev" / "kun"
WRITE = "--write" in sys.argv


def _cmp_hex(name, live_hex, path):
    disk = path.read_text().strip()
    same = (live_hex == disk)
    print("%-34s %s" % (name, "MATCH" if same else "DIFF"))
    if not same and WRITE:
        path.write_text(live_hex + "\n")
        print("%-34s WROTE" % name)
    return same


def _cmp_obj(name, live, path):
    disk = json.loads(path.read_text())
    if not isinstance(live, dict):
        same = (live == disk)
        print("%-34s %s" % (name, "MATCH" if same else "DIFF"))
        return same
    diffs = [k for k in live if disk.get(k) != live[k]]
    same = not diffs
    print("%-34s %s  live_keys=%d disk_keys=%d%s"
          % (name, "MATCH" if same else "DIFF", len(live), len(disk),
             ("  differing=" + ",".join(diffs[:6])) if diffs else ""))
    if diffs and WRITE:
        for k in diffs:
            disk[k] = live[k]
        path.write_text(json.dumps(disk, indent=2, sort_keys=True) + "\n")
        print("%-34s WROTE keys: %s" % (name, ",".join(diffs)))
    return same


def gen_wire_kat():
    from harmos.lib.kun import batched_v4 as V
    P = V.P
    traces = [[(t + 1) * (i * i % 97) % P for i in range(64)] for t in range(2)]
    pr = V.batched_prove_v4_legacy(traces, n0=64, final_size=8, q=2, fold_factor=2)
    return V.serialize_v4_legacy(pr).hex()


def gen_batched_v4_record():
    from harmos.lib.kun import batched_v4 as V
    P = V.P
    T, N0, FS, Q, F = 2, 64, 8, 2, 2
    traces = [[(t + 1) * (i * i % 97) % P for i in range(N0)] for t in range(T)]
    pr = V.batched_prove_v4_legacy(traces, n0=N0, final_size=FS, q=Q, fold_factor=F)
    ok, why = V.batched_verify_v4_legacy(pr)
    bad = copy.deepcopy(pr)
    bad.queries[0].terminal_values[0] = (bad.queries[0].terminal_values[0] + 1) % P
    tok, twhy = V.batched_verify_v4_legacy(bad)
    bad2 = copy.deepcopy(pr)
    bad2.queries[0].last_level[0] = (bad2.queries[0].last_level[0] + 1) % P
    l2ok, l2why = V.batched_verify_v4_legacy(bad2)
    r = 0
    x = N0
    while x > FS:
        x //= F
        r += 1
    return {
        "instance": {"T": T, "n0": N0, "final_size": FS, "q": Q,
                     "fold_factor": F, "rounds": r},
        "honest_verify": {"ok": ok, "why": why},
        "root0_len": len(pr.root0),
        "rho_projection": pr.rho,
        "tamper": {"terminal_flip": {"ok": tok, "why": twhy},
                   "last_level_flip": {"ok": l2ok, "why": l2why}},
    }


def gen_link3():
    from harmos.lib.kun.relation_link3 import link3_record
    return link3_record()


def gen_ladder():
    spec = importlib.util.spec_from_file_location("lad", str(DEV / "k6_q512_ladder.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.ladder_record()


def main():
    ok = True
    ok &= _cmp_hex("batched_v4_wire_kat.hex", gen_wire_kat(), DEV / "batched_v4_wire_kat.hex")
    ok &= _cmp_obj("batched_v4_record.json", gen_batched_v4_record(), DEV / "batched_v4_record.json")
    ok &= _cmp_obj("relation_link3_record.json", gen_link3(), DEV / "relation_link3_record.json")
    ok &= _cmp_obj("k6_q512_ladder_record.json", gen_ladder(), DEV / "k6_q512_ladder_record.json")
    print("NOT-DERIVED (hand-verify at the flip): challenge_sites_ext34_record.json, "
          "v4_resource_budget_record.json")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
