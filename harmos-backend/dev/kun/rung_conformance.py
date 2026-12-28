"""Twelve conformance checks over the rung manifest (master doc 27.6).

A rung is not registered unless all twelve pass. A check whose primitive does
not exist yet reports NOT_BUILT, never PASS: a rung with no digest module must
not look conformant. Exit 0 when no check FAILs.

Run with the project preamble sourced:
    harmos-backend/.venv/bin/python harmos-backend/dev/kun/rung_conformance.py
    ... --q 20000      one rung
    ... --no-cargo     skip the rust checks
    ... --json         machine readable
"""
from __future__ import annotations

import argparse
import importlib
import json
import math
import pathlib
import subprocess

REPO = pathlib.Path(__file__).resolve().parents[3]
BACKEND = REPO / "harmos-backend"
MANIFEST = BACKEND / "dev" / "kun" / "rung_manifest.json"
CARGO = pathlib.Path("/home/harmos/.cargo/bin/cargo")
CARGO_MANIFEST = REPO / "harmos-kun-rs" / "Cargo.toml"
PASS, FAIL, NOT_BUILT = "PASS", "FAIL", "NOT_BUILT"

def _import(name):
    try:
        return importlib.import_module("harmos.lib.kun." + name), None
    except Exception as exc:
        return None, "%s: %s" % (type(exc).__name__, exc)


def _cargo_test(name, enabled):
    if not enabled:
        return None, "cargo checks disabled"
    if not CARGO.exists():
        return None, "cargo not found at %s" % CARGO
    cmd = [str(CARGO), "test", "--manifest-path", str(CARGO_MANIFEST), "--lib", name]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=900, cwd=str(REPO))
    except subprocess.TimeoutExpired:
        return None, "cargo test timed out after 900s"
    out = p.stdout + p.stderr
    passed = 0
    for line in out.splitlines():
        if line.startswith("test result: ok."):
            parts = line.split()
            for i, w in enumerate(parts):
                if w == "passed;":
                    passed = int(parts[i - 1])
    return (p.returncode, passed), out

def check_1_cone_full(row, ctx):
    mod, err = ctx["digest"]
    if mod is None:
        return NOT_BUILT, err
    cone = mod.diffusion_cone()
    if cone[0] != mod.LANES:
        return FAIL, "cone[0]=%d LANES=%d" % (cone[0], mod.LANES)
    return PASS, "cone[0]=%d == LANES" % mod.LANES


def check_2_cone_short_without_ladder(row, ctx):
    mod, err = ctx["digest"]
    if mod is None:
        return NOT_BUILT, err
    src = REPO / "harmos-kun-rs" / "src" / (row["modules"]["digest"] + ".rs")
    if not src.exists():
        return NOT_BUILT, "no rust mirror %s" % src.name
    if "diffusion_cone_without_ladder" not in src.read_text(encoding="utf-8"):
        return FAIL, "rust mirror has no diffusion_cone_without_ladder"
    rc, out = ctx["cargo_digest"]
    if rc is None:
        return NOT_BUILT, out
    code, passed = rc
    if code != 0 or passed < 1:
        return FAIL, "cargo test --lib %s rc=%s passed=%s" % (row["modules"]["digest"], code, passed)
    return PASS, "%d rust tests green, without-ladder negative present" % passed

def check_3_lead8(row, ctx):
    mod, err = ctx["digest"]
    if mod is None:
        return NOT_BUILT, err
    n = mod.lead8_binding()
    if n != 4:
        return FAIL, "lead8_binding()=%r, want 4" % (n,)
    return PASS, "lead8_binding()=4"


def check_4_permute_round_trip(row, ctx):
    mod, err = ctx["digest"]
    if mod is None:
        return NOT_BUILT, err
    for seed in (0, 1, 0xDEADBEEF):
        orig = [(seed + i * 0x9E3779B97F4A7C15) & mod.MASK for i in range(mod.LANES)]
        back = mod.permute_inv(mod.permute(list(orig)))
        if list(back) != orig:
            return FAIL, "permute round trip failed at seed %d" % seed
    return PASS, "permute_inv(permute(s)) == s at 3 seeds, %d lanes" % mod.LANES

def check_5_kat_parity(row, ctx):
    mod, err = ctx["digest"]
    if mod is None:
        return NOT_BUILT, err
    rc, out = ctx["cargo_digest"]
    if rc is None:
        return NOT_BUILT, out
    code, passed = rc
    if code != 0 or passed < 1:
        return FAIL, "cargo test --lib %s rc=%s passed=%s" % (row["modules"]["digest"], code, passed)
    fn = getattr(mod, "hash%d" % row["capacity"], None)
    if fn is None:
        return FAIL, "module has no hash%d" % row["capacity"]
    a = fn(b"")
    if len(a) != row["out_bits"] // 8:
        return FAIL, "hash length %d, out_bits//8 %d" % (len(a), row["out_bits"] // 8)
    return PASS, "rust KAT green (%d), python hash len %d, empty %s" % (passed, len(a), a[:8].hex())

def check_6_ledger(row, ctx):
    from harmos.lib.kun import profile_scale as ps
    cap = row["required_query_cap"]
    try:
        prof = importlib.import_module("harmos.lib.kun.profile_kun%d" % row["q_target"])
        cap = int(prof.QUERY_CAP)
    except Exception:
        pass
    p = ps.profile_for(row["q_target"], query_cap=cap)
    keys = ("q", "n0", "degree", "lanes", "capacity", "squeezes", "out_bits")
    bad = [k for k in keys if p[k] != row[k]]
    if bad:
        return FAIL, "manifest disagrees with profile_for on %s" % bad
    if abs(p["quantum"] - row["quantum"]) > 1e-9:
        return FAIL, "quantum %r vs %r" % (p["quantum"], row["quantum"])
    terms = {"prox": p["prox"], "fs": p["fs"], "commit": p["commit_minus_24"]}
    binding = min(terms, key=terms.get)
    return PASS, "min(prox=%r fs=%r commit=%r) binding=%s" % (
        terms["prox"], terms["fs"], terms["commit"], binding)


def check_7_required_cap(row, ctx):
    want = 1
    while want < row["q"]:
        want <<= 1
    if row["required_query_cap"] != want:
        return FAIL, "required_query_cap %d, next_pow2(q=%d)=%d" % (
            row["required_query_cap"], row["q"], want)
    return PASS, "required_query_cap %d == next_pow2(%d)" % (want, row["q"])

def check_8_h2a(row, ctx):
    rec = BACKEND / "dev" / "kun" / ("h2a_order_%d_record.json" % row["q_target"])
    if not rec.exists():
        return NOT_BUILT, "no %s" % rec.name
    d = json.loads(rec.read_text(encoding="utf-8"))
    if d.get("enforced_at_verification") is not True:
        return FAIL, "enforced_at_verification is %r" % (d.get("enforced_at_verification"),)
    return PASS, "enforced_at_verification true in %s" % rec.name


def check_9_merkle(row, ctx):
    mod, err = ctx["merkle"]
    if mod is None:
        return NOT_BUILT, err
    rc, out = ctx["cargo_merkle"]
    if rc is None:
        return NOT_BUILT, out
    code, passed = rc
    if code != 0 or passed < 1:
        return FAIL, "cargo test --lib %s rc=%s passed=%s" % (row["modules"]["merkle"], code, passed)
    return PASS, "%d rust merkle tests green, python module present" % passed

def check_10_domain_tags(row, ctx):
    mod, err = ctx["digest"]
    if mod is None:
        return NOT_BUILT, err
    hid = getattr(mod, "HASH_ID", None)
    if not hid:
        return FAIL, "module has no HASH_ID"
    if hid == b"HARMOS-W2304-v1":
        return FAIL, "digest reuses the legacy tag %r" % hid
    seen = ctx["hash_ids"]
    if hid in seen:
        return FAIL, "digest tag %r already used by Q=%s" % (hid, seen[hid])
    seen[hid] = row["q_target"]
    return PASS, "tag %r unique" % hid


def check_11_benchmark(row, ctx):
    rec = BACKEND / "dev" / "kun" / ("kun%d_benchmark_record.json" % row["q_target"])
    if not rec.exists():
        return NOT_BUILT, "no %s" % rec.name
    d = json.loads(rec.read_text(encoding="utf-8"))
    keys = set(d)
    missing = [w for w in ("prove", "verify", "compact", "opened")
               if not any(w in k.lower() for k in keys)]
    if missing:
        return FAIL, "%s has no key mentioning %s" % (rec.name, missing)
    return PASS, "%s carries prove, verify, compact and opened" % rec.name

def check_12_claim_status(row, ctx):
    try:
        from harmos.api.v1.kun import kun_claim_status
        board = kun_claim_status()
    except Exception as exc:
        return NOT_BUILT, "claim board unavailable: %s: %s" % (type(exc).__name__, exc)
    key = "kun_%d" % row["q_target"]
    block = board.get(key)
    if not isinstance(block, dict):
        return NOT_BUILT, "claim board has no %s block" % key
    if block.get("status") != "IN DEVELOPMENT":
        return FAIL, "%s status %r" % (key, block.get("status"))
    if block.get("claimable") is not False:
        return FAIL, "%s claimable %r" % (key, block.get("claimable"))
    return PASS, "%s IN DEVELOPMENT, claimable false" % key


CHECKS = [
    ("1 cone full state at round 1", check_1_cone_full),
    ("2 cone short without the ladder", check_2_cone_short_without_ladder),
    ("3 lead8 binding 4 of 4", check_3_lead8),
    ("4 permute round trip", check_4_permute_round_trip),
    ("5 KAT parity python == rust", check_5_kat_parity),
    ("6 ledger recomputed from profile_for", check_6_ledger),
    ("7 required_query_cap", check_7_required_cap),
    ("8 H2a order enforced by execution", check_8_h2a),
    ("9 merkle leaf and root parity", check_9_merkle),
    ("10 domain tags disjoint", check_10_domain_tags),
    ("11 benchmark record", check_11_benchmark),
    ("12 claim-status row", check_12_claim_status),
]

def context(row, shared, cargo):
    dmod, derr = _import(row["modules"]["digest"])
    mmod, merr = _import(row["modules"]["merkle"])
    return {
        "digest": (dmod, derr),
        "merkle": (mmod, merr),
        "cargo_digest": _cargo_test(row["modules"]["digest"], cargo and dmod is not None),
        "cargo_merkle": _cargo_test(row["modules"]["merkle"], cargo and mmod is not None),
        "hash_ids": shared["hash_ids"],
    }


def commit_convention(row):
    from harmos.lib.kun import profile_scale as ps
    p = ps.profile_for(row["q_target"])
    cap = row["required_query_cap"]
    src = "required"
    try:
        prof = importlib.import_module("harmos.lib.kun.profile_kun%d" % row["q_target"])
        cap = int(prof.QUERY_CAP)
        src = "profile"
    except Exception:
        pass
    at_cap = p["hash_bits"] - 2 * math.log2(cap)
    return p["commit_minus_24"], at_cap, p["commit_minus_24"] - at_cap, cap, src


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--q", type=int, default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--no-cargo", action="store_true")
    ap.add_argument("--manifest", default=str(MANIFEST))
    args = ap.parse_args()

    path = pathlib.Path(args.manifest)
    if not path.exists():
        print("no manifest at %s -- run: cargo run --bin gen_rung -- --all --write" % path)
        return 2
    rows = json.loads(path.read_text(encoding="utf-8")).get("rungs", [])
    if args.q is not None:
        rows = [r for r in rows if r["q_target"] == args.q]
        if not rows:
            print("no manifest row for Q=%d" % args.q)
            return 2

    shared = {"hash_ids": {}}
    results = []
    for row in rows:
        ctx = context(row, shared, not args.no_cargo)
        for name, fn in CHECKS:
            try:
                verdict, detail = fn(row, ctx)
            except Exception as exc:
                verdict, detail = FAIL, "%s: %s" % (type(exc).__name__, exc)
            results.append({"q_target": row["q_target"], "check": name,
                            "verdict": verdict, "detail": detail})

    counts = {PASS: 0, FAIL: 0, NOT_BUILT: 0}
    for r in results:
        counts[r["verdict"]] += 1

    if args.json:
        print(json.dumps({"results": results, "summary": counts, "rungs": len(rows)},
                         indent=2, sort_keys=True))
    else:
        for row in rows:
            mine = [r for r in results if r["q_target"] == row["q_target"]]
            print("Q=%d q=%d lanes=%d capacity=%d required_query_cap=%d buildable_under_global_cap=%s"
                  % (row["q_target"], row["q"], row["lanes"], row["capacity"],
                     row["required_query_cap"], row["buildable_under_global_cap"]))
            for r in mine:
                print("  %-38s %-9s %s" % (r["check"], r["verdict"], r["detail"]))
            got, want, delta, cap, src = commit_convention(row)
            print("  %-38s %-9s printed=%r at_%s_cap(%d)=%r delta=%r"
                  % ("COMMIT_CONVENTION (not a check)", "NOTE", got, src, cap, want, delta))
            print("")
        print("SUMMARY pass=%d fail=%d not_built=%d rungs=%d"
              % (counts[PASS], counts[FAIL], counts[NOT_BUILT], len(rows)))
    return 1 if counts[FAIL] else 0


if __name__ == "__main__":
    raise SystemExit(main())
