"""KUN integrity harness — cross-site consistency, touch fan-in, ownership.

WHY THIS EXISTS
    The K6-B1 `alphas_fs` defect was not a logic error. It was two
    independent implementations of the same named quantity ("the fold
    alphas") deriving it from different inputs, with no shared function
    and no test comparing them. One side read `qp.chain_roots`, the other
    read `s.outer_roots`. Every honest certificate was rejected.

    This harness makes that shape DETECTABLE and the blast radius COMPUTABLE:

      PART A  module -> test fan-in graph (AST). Answers "if I touch X, which
              tests must I run?" mechanically, not by judgement.
      PART B  FS challenge-site registry. For every `kun/...` domain tag,
              enumerates every derivation site in Python and Rust, classifies
              each by ROLE (prover / verifier / test), normalises the argument
              shape, and reports cross-role divergence. With --registry it
              becomes a hard gate against a declared canonical form.
      PART C  prover/verifier pair discovery, SCOPED to src/harmos/lib/kun/.
      PART D  dirty-file ownership against a claim file.
      PART E  optional execution of the fan-in tests (--run).

    NOT under tests/ on purpose: pytest must never collect it, so it can
    never turn a green gate red.

USAGE
    python dev/kun/integrity_harness.py
    python dev/kun/integrity_harness.py --touch src/harmos/lib/kun/batched.py
    python dev/kun/integrity_harness.py --touch src/harmos/lib/kun/batched.py --run
    python dev/kun/integrity_harness.py --claims docs/collab/claims/mine.json
    python dev/kun/integrity_harness.py --registry dev/kun/challenge_registry.json

LIMITATIONS (stated, not hidden)
    * PART A cannot see tests that load modules via importlib /
      spec_from_file_location with a computed name. Those appear as
      "orphan tests". Fan-in is therefore a FLOOR, not a ceiling.
    * PART B compares NORMALISED TEXT, not semantics. `roots[-1]` at round k
      and `roots[k]` are semantically equal but textually different, so the
      detector has false positives. A hard gate requires --registry with a
      declared canonical form per tag per role; that is mechanism M1.
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
SRC = BACKEND / "src"
KUN_SRC = SRC / "harmos" / "lib" / "kun"
TESTS = BACKEND / "tests"
RS = BACKEND.parent / "harmos-kun-rs"
RS_SRC = RS / "src"
OUT = Path("/tmp/kun_integrity")

REPORT = []
FINDINGS = {"divergent_cross_role": [], "registry_violations": [],
            "verifiers_without_honest_test": [], "orphan_tests": [],
            "ungated_modules": []}


def emit(*a):
    line = " ".join(str(x) for x in a)
    print(line)
    REPORT.append(line)


def sect(t):
    emit("")
    emit("=" * 78)
    emit("== " + t)
    emit("=" * 78)


def rd(p):
    try:
        return Path(p).read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""


def rel(p):
    p = Path(p)
    try:
        return p.relative_to(BACKEND).as_posix()
    except Exception:
        return str(p)


def parse_file(path):
    txt = rd(path)
    if not txt:
        return None, ""
    try:
        return ast.parse(txt), txt
    except Exception:
        return None, txt


# ══════════════════════════════════════════════════════════════════════
# PART A — module -> test fan-in graph
# ══════════════════════════════════════════════════════════════════════
def module_name_for(path):
    path = Path(path)
    try:
        sub = path.relative_to(SRC)
    except Exception:
        return None
    parts = list(sub.with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    if not parts:
        return None
    return ".".join(parts)


def build_module_index():
    idx = {}
    if not SRC.exists():
        return idx
    for p in sorted(SRC.rglob("*.py")):
        m = module_name_for(p)
        if m:
            idx[m] = p
    return idx


def extract_imports(tree, own_module):
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                out.add(a.name)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                pkg = own_module.split(".") if own_module else []
                if pkg and pkg[-1] != "__init__":
                    pkg = pkg[:-1]
                up = node.level - 1
                if up <= len(pkg):
                    base = ".".join(pkg[:len(pkg) - up] + ([base] if base else []))
                else:
                    base = base or ""
            if base:
                out.add(base)
            for a in node.names:
                if a.name != "*":
                    out.add((base + "." + a.name) if base else a.name)
    return out


DYNAMIC_RE = re.compile(r"""["']([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+)["']""")


def resolve_edges(imports, module_index):
    edges = set()
    for name in imports:
        if name in module_index:
            edges.add(name)
            continue
        parts = name.split(".")
        for cut in range(len(parts), 0, -1):
            cand = ".".join(parts[:cut])
            if cand in module_index:
                edges.add(cand)
                break
    return edges


def build_graph():
    module_index = build_module_index()
    fwd, rev, test_imports = {}, {}, {}
    test_files = sorted(TESTS.glob("*.py")) if TESTS.exists() else []
    for p in test_files:
        tree, txt = parse_file(p)
        imps = set()
        if tree is not None:
            imps = extract_imports(tree, None)
        for m in DYNAMIC_RE.finditer(txt):
            imps.add(m.group(1))
        edges = resolve_edges(imps, module_index)
        test_imports[p] = edges
        for e in edges:
            rev.setdefault(e, set()).add(p)
    for m, p in module_index.items():
        tree, txt = parse_file(p)
        imps = set()
        if tree is not None:
            imps = extract_imports(tree, m)
        for mm in DYNAMIC_RE.finditer(txt):
            imps.add(mm.group(1))
        fwd[m] = resolve_edges(imps, module_index)
    for m, deps in fwd.items():
        for d in deps:
            rev.setdefault(d, set()).add(m)
    return module_index, fwd, rev, test_imports


def fanin_tests(target_module, fwd, test_imports):
    seen = {target_module}
    stack = [target_module]
    while stack:
        cur = stack.pop()
        for dep in fwd.get(cur, ()):
            if dep not in seen:
                seen.add(dep)
                stack.append(dep)
    hits = [p for p, edges in test_imports.items() if edges & seen]
    return sorted(hits), seen


# ══════════════════════════════════════════════════════════════════════
# PART B — FS challenge-site registry, role-aware
# ══════════════════════════════════════════════════════════════════════
TAG_PLAIN_RE = re.compile(r"((?:kun|zk|conf)/[A-Za-z0-9_/\-]+)")
DERIVATION_FUNCS = {"_challenge", "challenge", "_h", "h", "derive_challenge",
                    "derive_challenge_stream", "_derive", "derive"}

VERIFIER_RE = re.compile(r"^(?:_)?(?:verify|check|validate)(?:_|$)")
PROVER_RE = re.compile(r"^(?:_)?(?:prove|generate|build|make|witness|alphas_of)")
TEST_RE = re.compile(r"^(?:fixture|test|sample|helper)")


def classify_role(enclosing, filename):
    low = enclosing.lower()
    if TEST_RE.match(low) or "test" in filename.lower():
        return "test"
    if VERIFIER_RE.match(low):
        return "verifier"
    if PROVER_RE.match(low):
        return "prover"
    return "other"


def normalise_shape(sig, tag):
    """Collapse a call's argument text to a comparable shape.

    Receiver prefixes are stripped (`s.outer_roots[k]`, `qp.chain_roots[k]`,
    `chain_roots_q[-1]` all become `<ROOT>[...]`) because the RECEIVER NAME is
    exactly what diverged in alphas_fs while the STRUCTURE did not. The index
    expression is kept, and `-1` is mapped to `k` because at round k the
    prover's `roots[-1]` IS `roots[k]`.
    """
    s = sig.replace('b"%s"' % tag, "<TAG>")
    s = re.sub(r"\b[A-Za-z_][A-Za-z0-9_]*\.(chain_roots_q|chain_roots|roots|outer_roots|round_roots)\b",
               "<ROOT>", s)
    s = re.sub(r"\b(chain_roots_q|chain_roots|roots|outer_roots|round_roots)\b",
               "<ROOT>", s)
    s = re.sub(r"\$$\s*-1\s*\$$", "[k]", s)
    s = re.sub(r"\bto_be_bytes\$$\$$", "<BE>", s)
    s = re.sub(r"\bto_bytes\$$[^)]*\$$", "<BE>", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def enclosing_function(node, tree):
    for fn in ast.walk(tree):
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for child in ast.walk(fn):
                if child is node:
                    return fn.name
    return "<module>"


def python_challenge_sites():
    sites = []
    if not SRC.exists():
        return sites
    for p in sorted(SRC.rglob("*.py")):
        tree, txt = parse_file(p)
        if tree is None:
            continue
        src_lines = txt.splitlines()
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fname = None
            if isinstance(node.func, ast.Name):
                fname = node.func.id
            elif isinstance(node.func, ast.Attribute):
                fname = node.func.attr
            if fname not in DERIVATION_FUNCS:
                continue
            tag = None
            for a in list(node.args) + [k.value for k in node.keywords]:
                if isinstance(a, ast.Constant) and isinstance(a.value, bytes):
                    m = TAG_PLAIN_RE.match(a.value.decode("latin-1"))
                    if m:
                        tag = m.group(1)
                        break
            if tag is None:
                continue
            try:
                seg = ast.get_source_segment("\n".join(src_lines), node) or ast.unparse(node)
            except Exception:
                seg = "<unparseable>"
            enc = enclosing_function(node, tree)
            sites.append({
                "lang": "py", "file": rel(p), "line": getattr(node, "lineno", -1),
                "tag": tag, "func": fname, "enclosing": enc,
                "role": classify_role(enc, p.name),
                "sig": " ".join(seg.split())[:300],
                "shape": normalise_shape(" ".join(seg.split()), tag),
            })
    return sites


RUST_FN_RE = re.compile(r"^\s*(?:pub\s+)?fn\s+([A-Za-z0-9_]+)")


def rust_challenge_sites():
    sites = []
    if not RS_SRC.exists():
        return sites
    for p in sorted(RS_SRC.rglob("*.rs")):
        txt = rd(p)
        if not txt:
            continue
        lines = txt.splitlines()
        cur_fn = "<module>"
        for i, line in enumerate(lines, 1):
            m = RUST_FN_RE.match(line)
            if m:
                cur_fn = m.group(1)
            tm = TAG_PLAIN_RE.search(line)
            if not tm:
                continue
            window = " ".join(x.strip() for x in lines[max(0, i - 2):i + 6])
            w = " ".join(window.split())[:300]
            sites.append({
                "lang": "rs", "file": str(p).replace(str(RS), "RS"), "line": i,
                "tag": tm.group(1), "func": cur_fn, "enclosing": cur_fn,
                "role": classify_role(cur_fn, p.name),
                "sig": w, "shape": normalise_shape(w, tm.group(1)),
            })
    return sites


def group_by_tag(sites):
    g = {}
    for s in sites:
        g.setdefault(s["tag"], []).append(s)
    return g


# ══════════════════════════════════════════════════════════════════════
# PART C — prover/verifier pairs, SCOPED to kun
# ══════════════════════════════════════════════════════════════════════
def discover_kun_pairs():
    funcs = {}
    if not KUN_SRC.exists():
        return funcs
    for p in sorted(KUN_SRC.rglob("*.py")):
        tree, _ = parse_file(p)
        if tree is None:
            continue
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                funcs.setdefault(node.name, []).append((rel(p), node.lineno))
            if isinstance(node, ast.ClassDef):
                for sub in node.body:
                    if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        funcs.setdefault(sub.name, []).append(
                            (rel(p) + "::" + node.name, sub.lineno))
    return funcs


def honest_tests_for(stem, test_files):
    markers = ("honest", "roundtrip", "round_trip", "verifies", "accepts",
               "from_real_proof", "valid", "base_case")
    hits = []
    for p in test_files:
        tree, _ = parse_file(p)
        if tree is None:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            nm = node.name
            if not nm.startswith("test"):
                continue
            low = nm.lower()
            if stem.lower() in low and any(k in low for k in markers):
                hits.append("%s::%s" % (p.name, nm))
    return sorted(set(hits))


# ══════════════════════════════════════════════════════════════════════
# PART D — ownership
# ══════════════════════════════════════════════════════════════════════
def git_status():
    try:
        r = subprocess.run(["git", "status", "--short"], cwd=str(BACKEND),
                           capture_output=True, text=True, timeout=120)
        return r.returncode, r.stdout, r.stderr
    except Exception as e:
        return -1, "", "EXC %r" % (e,)


# ══════════════════════════════════════════════════════════════════════
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--touch", action="append", default=[])
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--claims", default="")
    ap.add_argument("--registry", default="")
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    emit("utc:", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    emit("backend:", BACKEND)
    emit("rust:", RS, "exists:", RS.exists())

    # ───────────── A ─────────────
    sect("PART A - module -> test fan-in graph")
    module_index, fwd, rev, test_imports = build_graph()
    emit("source modules indexed: %d" % len(module_index))
    emit("test files parsed: %d" % len(test_imports))
    orphans = sorted(p.name for p, e in test_imports.items() if not e)
    FINDINGS["orphan_tests"] = orphans
    emit("tests importing NO indexed module (%d) - fan-in is a FLOOR:"
         % len(orphans))
    for o in orphans:
        emit("   %s" % o)

    touch_results = {}
    for t in args.touch:
        tp = Path(t)
        if not tp.is_absolute():
            tp = BACKEND / t
        m = module_name_for(tp)
        if m is None:
            emit("TOUCH %s -> cannot map to a module" % t)
            continue
        tests, closure = fanin_tests(m, fwd, test_imports)
        touch_results[m] = [rel(p) for p in tests]
        emit("")
        emit("--- TOUCH %s (module %s) ---" % (t, m))
        emit("    transitive source closure: %d modules" % len(closure))
        emit("    fan-in tests: %d" % len(tests))
        for p in tests:
            emit("       %s" % rel(p))
        if not tests:
            FINDINGS["ungated_modules"].append(m)
            emit("    *** ZERO FAN-IN TESTS: any change here is UNGATED ***")

    # ───────────── B ─────────────
    sect("PART B - FS challenge-site registry (role-aware)")
    py = python_challenge_sites()
    rs = rust_challenge_sites()
    emit("python sites: %d   rust sites: %d" % (len(py), len(rs)))
    grouped = group_by_tag(py + rs)
    emit("distinct domain tags: %d" % len(grouped))

    registry = None
    if args.registry:
        rp = Path(args.registry)
        if not rp.is_absolute():
            rp = BACKEND / args.registry
        if rp.exists():
            try:
                registry = json.loads(rd(rp))
                emit("registry loaded: %s (%d tags)" % (rel(rp), len(registry.get("tags", {}))))
            except Exception as e:
                emit("registry parse FAILED: %r" % (e,))
        else:
            emit("registry not found: %s" % rel(rp))

    for tag in sorted(grouped):
        sites = grouped[tag]
        emit("")
        emit("--- tag %s ---" % tag)
        by_role = {}
        for s in sites:
            by_role.setdefault(s["role"], []).append(s)
        for role in sorted(by_role):
            shapes = sorted({s["shape"] for s in by_role[role]})
            emit("    role %-9s sites=%-3d distinct_shapes=%d"
                 % (role, len(by_role[role]), len(shapes)))
            for s in by_role[role]:
                emit("      [%s] %s:%d in %s()  shape=%s"
                     % (s["lang"], s["file"], s["line"], s["enclosing"], s["shape"]))
        prov = {s["shape"] for s in by_role.get("prover", [])}
        veri = {s["shape"] for s in by_role.get("verifier", [])}
        if prov and veri and not (prov & veri):
            FINDINGS["divergent_cross_role"].append(tag)
            emit("    *** CROSS-ROLE DIVERGENCE: no prover shape matches any")
            emit("        verifier shape. This is the alphas_fs defect class. ***")
            emit("        prover shapes  : %s" % sorted(prov))
            emit("        verifier shapes: %s" % sorted(veri))
        if registry is not None:
            decl = registry.get("tags", {}).get(tag)
            if decl is None:
                emit("    registry: NO DECLARATION for this tag")
            else:
                for role in ("prover", "verifier"):
                    want = decl.get(role)
                    if want is None:
                        continue
                    got = {s["shape"] for s in by_role.get(role, [])}
                    bad = sorted(g for g in got if g != want)
                    if bad:
                        FINDINGS["registry_violations"].append(
                            {"tag": tag, "role": role, "want": want, "got": bad})
                        emit("    *** REGISTRY VIOLATION role=%s ***" % role)
                        emit("        declared: %s" % want)
                        emit("        found   : %s" % bad)
                    else:
                        emit("    registry role=%s OK" % role)

    emit("")
    emit("CROSS-ROLE DIVERGENT TAGS (%d): %s"
         % (len(FINDINGS["divergent_cross_role"]), FINDINGS["divergent_cross_role"]))
    emit("REGISTRY VIOLATIONS (%d)" % len(FINDINGS["registry_violations"]))
    for v in FINDINGS["registry_violations"]:
        emit("   %s" % json.dumps(v, sort_keys=True))

    # ───────────── C ─────────────
    sect("PART C - prover/verifier pairs (SCOPED to src/harmos/lib/kun)")
    funcs = discover_kun_pairs()
    test_files = sorted(TESTS.glob("*.py")) if TESTS.exists() else []
    rows = []
    for name, locs in sorted(funcs.items()):
        m = VERIFIER_RE.match(name)
        if not m:
            continue
        stem = re.sub(r"^(?:_)?(?:verify|check|validate)_?", "", name)
        partners = [c for c in ("prove_" + stem, "generate_" + stem,
                                "build_" + stem, "make_" + stem,
                                "_prove_" + stem) if c in funcs]
        honest = honest_tests_for(stem, test_files) if stem else []
        rows.append((name, locs, partners, honest))
        flag = ""
        if not partners:
            flag += "  [NO PROVER]"
        if not honest:
            flag += "  [NO HONEST-PATH TEST]"
            FINDINGS["verifiers_without_honest_test"].append(name)
        emit("  %-40s prover=%-26s honest=%d%s"
             % (name, ",".join(partners) or "-", len(honest), flag))
        for h in honest:
            emit("        %s" % h)
    emit("")
    emit("kun verifiers found: %d" % len(rows))
    emit("kun verifiers with NO honest-path test (%d): %s"
         % (len(FINDINGS["verifiers_without_honest_test"]),
            FINDINGS["verifiers_without_honest_test"]))

    # ───────────── D ─────────────
    sect("PART D - dirty-file ownership")
    rc, so, se = git_status()
    emit("git status rc=%d" % rc)
    rows_d = []
    for line in (so or "").splitlines():
        if line.strip():
            rows_d.append((line[:2].strip(), line[3:].strip()))
            emit("  %-3s %s" % (line[:2].strip(), line[3:].strip()))
    if not rows_d:
        emit("working tree clean")
    claimed = set()
    if args.claims:
        cp = Path(args.claims)
        if not cp.is_absolute():
            cp = BACKEND / args.claims
        if cp.exists():
            try:
                claimed = set(json.loads(rd(cp)).get("paths", []))
                emit("claim file %s lists %d paths" % (rel(cp), len(claimed)))
            except Exception as e:
                emit("claim file parse FAILED: %r" % (e,))
        else:
            emit("claim file not found: %s" % rel(cp))
    if claimed:
        unowned = [p for c, p in rows_d if p not in claimed]
        emit("dirty paths NOT in the claim file (%d):" % len(unowned))
        for p in unowned:
            emit("   %s" % p)
        if unowned:
            emit("   -> another session may own these. Do not write them.")

    # ───────────── E ─────────────
    if args.run:
        sect("PART E - executing fan-in tests")
        to_run = sorted({t for ts in touch_results.values() for t in ts})
        if not to_run:
            emit("nothing to run")
        else:
            emit("running %d test files" % len(to_run))
            cmd = [sys.executable, "-m", "pytest"] + to_run + ["-q", "--no-header"]
            emit("cmd: %s" % " ".join(cmd))
            try:
                r = subprocess.run(cmd, cwd=str(BACKEND), capture_output=True,
                                   text=True, timeout=7200)
                emit("rc=%d" % r.returncode)
                emit("\n".join((r.stdout or "").splitlines()[-80:]))
                if r.stderr:
                    emit("--- stderr tail ---")
                    emit("\n".join(r.stderr.splitlines()[-30:]))
            except Exception as e:
                emit("RUN FAILED: %r" % (e,))

    payload = {
        "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "modules_indexed": len(module_index),
        "tests_parsed": len(test_imports),
        "findings": FINDINGS,
        "fanin": touch_results,
        "tags": {t: len(v) for t, v in sorted(grouped.items())},
    }
    (OUT / "integrity.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (OUT / "integrity.txt").write_text("\n".join(REPORT) + "\n", encoding="utf-8")
    emit("")
    emit("wrote %s" % (OUT / "integrity.json"))
    emit("wrote %s" % (OUT / "integrity.txt"))
    emit("HARNESS_COMPLETE_MARKER_9d4f")


if __name__ == "__main__":
    main()
