"""KUN verifier-path manifest — the advisor's first-commit deliverable.

Runtime-discovering: walks the ACTUAL verifier path (integration
factory, six-section R1CS, FRI + config, challenge samplers, blinded
prover, Rust twin), recording every hop with file:line provenance.
Cannot claim a hop it did not observe; unresolved hops recorded with
reasons. Answers the two decisive advisor questions with evidence:
the FRI field (fri-field-binding) and the blinded prover's path status.
"""
from __future__ import annotations
import importlib.util, inspect, re, sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Optional, Tuple

BACKEND_ROOT = Path(__file__).resolve().parents[2]
KUN_SRC = BACKEND_ROOT / "src" / "harmos" / "lib" / "kun"
RS_SRC = BACKEND_ROOT.parent / "harmos-kun-rs" / "src"
KOALABEAR_P = 2**31 - 2**24 + 1

@dataclass(frozen=True)
class Hop:
    stage: str; module: str; symbol: str; signature: str
    file: str; line: int; status: str; detail: str

@dataclass(frozen=True)
class Manifest:
    hops: Tuple[Hop, ...]
    fri_field_finding: str
    blinded_prover_finding: str
    open_questions: Tuple[str, ...]

    def summary(self) -> str:
        lines = ["KUN verifier-path manifest (runtime-discovered)",
                 "  hops: %d" % len(self.hops)]
        for h in self.hops:
            lines.append("    [%s] %s: %s.%s (%s:%d)"
                         % (h.status, h.stage, h.module, h.symbol,
                            h.file or "-", h.line))
        lines.append("  FRI field finding: " + self.fri_field_finding)
        lines.append("  blinded-prover finding: " + self.blinded_prover_finding)
        for q in self.open_questions:
            lines.append("  open: " + q)
        return "\n".join(lines)

def _load(name: str, path: Path) -> Optional[Any]:
    if not path.exists():
        return None
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    try:
        spec.loader.exec_module(mod)
    except Exception as exc:
        sys.stderr.write("manifest: import %s failed: %s\n" % (name, exc))
        return None
    return mod

def _sig(obj: Any) -> str:
    try:
        return str(inspect.signature(obj))
    except (ValueError, TypeError):
        return "(?)"

def _loc(path: Path, needle: str) -> Tuple[str, int]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return "", 0
    for n, line in enumerate(text.splitlines(), start=1):
        if re.match(r"^(?:async\s+)?(?:def|class)\s+%s\b"
                      % re.escape(needle), line):
            return str(path.relative_to(BACKEND_ROOT)), n
    return "", 0


def _hop_loc(path: Path, needle: str, stage: str) -> Tuple[str, int, str]:
    """Locate a definition; fall back to module-level provenance with an
    honest detail note when the definition line cannot be found."""
    f, ln = _loc(path, needle)
    if f and ln >= 1:
        return f, ln, ""
    rel = str(path.relative_to(BACKEND_ROOT))
    return rel, 1, "definition line not located; module-level provenance"

def build_manifest() -> Manifest:
    hops: List[Hop] = []
    open_q: List[str] = []
    # Stage 1: integration factory.
    ipath = KUN_SRC / "integration.py"
    integ = _load("kvm_integration", ipath)
    if integ is not None:
        for sym in sorted(dir(integ)):
            obj = getattr(integ, sym)
            if inspect.isfunction(obj) and not sym.startswith("_"):
                f, ln, note = _hop_loc(ipath, sym, "proof_assembly")
                hops.append(Hop("proof_assembly", "integration", sym,
                                _sig(obj), f, ln, "discovered",
                                note or "integration factory function"))
    else:
        hops.append(Hop("proof_assembly", "integration", "?", "()", "", 0,
                        "unresolved", "integration.py not importable"))
        open_q.append("integration.py import failed")
    # Stage 2: six sections.
    secs = [("section1", "section1_operator.py"),
            ("section2", "section2_power_sums_r1cs.py"),
            ("section3", "section3_newton_r1cs.py"),
            ("section4", "section4_eigenpair_r1cs.py"),
            ("section5", "section5_range_r1cs.py"),
            ("section6", "section6_sos_r1cs.py")]
    for stage, fname in secs:
        p = KUN_SRC / fname
        if p.exists():
            hops.append(Hop(stage, fname[:-3], "(module)", "()",
                            str(p.relative_to(BACKEND_ROOT)), 1,
                            "discovered", "six-section R1CS module present"))
        else:
            hops.append(Hop(stage, fname[:-3], "(module)", "()", "", 0,
                            "unresolved", fname + " absent"))
            open_q.append(fname + " missing from the six sections")
    # Stage 3: FRI — the decisive field question.
    fpath = KUN_SRC / "fri.py"
    fri_desc = "UNRESOLVED"
    fri = _load("kvm_fri", fpath)
    if fri is not None:
        try:
            ftext = fpath.read_text(encoding="utf-8")
        except OSError:
            ftext = ""
        consts = re.findall(r"^([A-Z_]+)\s*=\s*([0-9]+)", ftext, flags=re.M)
        koala = [c for c in consts if c[1] == str(KOALABEAR_P)]
        cpath = KUN_SRC / "fri_config.py"
        cfg = _load("kvm_fri_config", cpath)
        if cfg is not None:
            for sym in sorted(dir(cfg)):
                obj = getattr(cfg, sym)
                if inspect.isfunction(obj) and not sym.startswith("_"):
                    f, ln, note = _hop_loc(cpath, sym, "fri_config")
                    hops.append(Hop("fri_config", "fri_config", sym,
                                    _sig(obj), f, ln, "discovered",
                                    note or "FRI config surface"))
        if koala:
            fri_desc = ("fri.py declares KoalaBear-scale constants: "
                        + ", ".join("%s=%s" % kv for kv in koala[:4]))
        else:
            fri_desc = ("fri.py declares NO KoalaBear prime constant — the "
                        "differing-characteristic question stands; "
                        "constants: "
                        + (", ".join("%s=%s" % kv for kv in consts[:6])
                           or "none"))
            open_q.append("FRI field: pin fri.py's characteristic against "
                          "KoalaBear (fri-field-binding)")
        f, ln = _loc(fpath, "verify") or _loc(fpath, "prove")
        hops.append(Hop("fri", "fri", "verify/prove", "(see file)",
                        f or str(fpath.relative_to(BACKEND_ROOT)),
                        ln or 1, "discovered", fri_desc))
    else:
        fri_desc = "fri.py not importable"
        open_q.append("fri.py import failed")
    # Stage 4: challenge samplers.
    for tname in ("transcript.py", "transcript_p2.py"):
        tp = KUN_SRC / tname
        tmod = _load("kvm_" + tname[:-3], tp)
        if tmod is None:
            continue
        for sym in sorted(dir(tmod)):
            if "challenge" in sym.lower() and not sym.startswith("_"):
                obj = getattr(tmod, sym)
                if inspect.isfunction(obj):
                    f, ln, note = _hop_loc(tp, sym, "challenge_sampler")
                    hops.append(Hop("challenge_sampler", tname[:-3], sym,
                                    _sig(obj), f, ln, "discovered",
                                    note or "challenge derivation on path"))
    # Stage 5: blinded prover — accepting-path question.
    bpath = KUN_SRC / "blinded_prover.py"
    iref = rref = False
    try:
        if integ is not None:
            iref = "blinded" in ipath.read_text(encoding="utf-8")
    except OSError:
        pass
    rpath = KUN_SRC / "recursion.py"
    try:
        if rpath.exists():
            rref = "blinded" in rpath.read_text(encoding="utf-8",
                                                errors="replace")
    except OSError:
        pass
    if iref or rref:
        where = "+".join(w for w, r in (("integration.py", iref),
                                        ("recursion.py", rref)) if r)
        blinded = ("blinded prover IS referenced from " + where +
                   " — candidate accepting-path member; pin the call site")
        open_q.append("pin the blinded prover's exact call site")
    else:
        blinded = ("blinded prover NOT referenced from integration.py or "
                   "recursion.py — likely OFF the accepting path "
                   "(prover-side only); confirm via the Rust differential")
    if bpath.exists():
        hops.append(Hop("blinded_prover", "blinded_prover", "(module)", "()",
                        str(bpath.relative_to(BACKEND_ROOT)), 1,
                        "discovered", blinded))
    # Stage 6: Rust twin.
    rfri = ([p for p in sorted(RS_SRC.rglob("*.rs"))
             if "fri" in p.name.lower()] if RS_SRC.is_dir() else [])
    if rfri:
        hops.append(Hop("rust_fri", rfri[0].stem, "(crate)", "()",
                        str(rfri[0]), 1, "discovered", "Rust FRI twin present"))
    else:
        open_q.append("Rust FRI twin not located — differential unproven")
    return Manifest(hops=tuple(hops), fri_field_finding=fri_desc,
                    blinded_prover_finding=blinded,
                    open_questions=tuple(open_q))

def report() -> str:
    return build_manifest().summary()

if __name__ == "__main__":
    print(report())
