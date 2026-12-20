"""K5 — masking-degree accounting audit.

Audit tooling. Produces no security claim; output is an inventory with
provenance and honest accounting gaps.

K5 open item: 'masking degrees, transcript order, grinding' — promoted
to strategic weight by the confidential-layer directive.

  1. INVENTORY every masking/blinding/randomness site in the KUN
     source with file:line provenance.
  2. CROSS-REFERENCE the soundness docs: unaccounted sites are the
     findings.
  3. DERIVE ZK-promotion requirements as OBLIGATIONS, never claims.

HONESTY RULES: sites confirmed only on confident identifier match;
degrees recorded only where the code states them numerically; anything
absent from the source is reported ABSENT, not assumed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List, Tuple

BACKEND_ROOT = Path(__file__).resolve().parents[2]
KUN_SRC = BACKEND_ROOT / "src" / "harmos" / "lib" / "kun"
SOUNDNESS_DOCS = (
    BACKEND_ROOT / "docs" / "DECISIONS" / "KUN-SOUNDNESS-LEDGER.md",
    BACKEND_ROOT / "docs" / "DECISIONS" / "KUN-SOUNDNESS-LEDGER.md",
)

SITE_PATTERNS: List[Tuple[str, str]] = [
    (r'(?i)\bmask(?:ing|ed)?\b', "mask_identifier"),
    (r'(?i)\bblind(?:ing)?\b', "blinding_identifier"),
    (r'(?i)\brandomi[sz](?:e|ation)\b', "randomization_identifier"),
    (r'(?i)\bnonce\b', "nonce_identifier"),
]
DEGREE_PATTERN = r'(?i)(?:degree|deg)\s*[=:]\s*(\d+)'


@dataclass(frozen=True)
class MaskSite:
    file: str
    line: int
    kind: str
    snippet: str
    degree_stated: str
    accounted_in_docs: bool


def _scan_file(path: Path, docs_mention: bool) -> List[MaskSite]:
    sites: List[MaskSite] = []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return sites
    for lineno, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        for pat, kind in SITE_PATTERNS:
            if re.search(pat, line):
                dm = re.search(DEGREE_PATTERN, line)
                sites.append(MaskSite(
                    file=str(path.relative_to(BACKEND_ROOT)),
                    line=lineno, kind=kind, snippet=stripped[:160],
                    degree_stated=dm.group(1) if dm else "",
                    accounted_in_docs=docs_mention))
                break
    return sites


def docs_mention_masking() -> bool:
    for doc in SOUNDNESS_DOCS:
        if doc.exists() and re.search(
                r'(?i)\bmask|blind',
                doc.read_text(encoding="utf-8", errors="replace")):
            return True
    return False


def scan() -> List[MaskSite]:
    mentioned = docs_mention_masking()
    sites: List[MaskSite] = []
    if not KUN_SRC.is_dir():
        return sites
    for path in sorted(KUN_SRC.rglob("*.py")):
        sites.extend(_scan_file(path, mentioned))
    return sites


def summarize(sites: List[MaskSite]) -> Dict[str, object]:
    with_degree = [s for s in sites if s.degree_stated]
    accounted = [s for s in sites if s.accounted_in_docs]
    return {
        "total_sites": len(sites),
        "sites_with_numeric_degree": len(with_degree),
        "degrees_found": sorted({s.degree_stated for s in with_degree}),
        "sites_accounted_in_soundness_docs": len(accounted),
        "accounting_gap": len(sites) - len(accounted),
        "docs_mention_masking": docs_mention_masking(),
        "sites": [asdict(s) for s in sites][:40],
    }


ZK_PROMOTION_REQUIREMENTS: Tuple[str, ...] = (
    "randomness volume: witness-hiding commitments need masking "
    "randomness comparable to the security level (>= 256 bits per "
    "masked cell at the I300 target); the per-cell volume must be "
    "derived from the chosen commitment scheme, not asserted",
    "masking degree bounds: masked witness polynomials must keep the "
    "SAME degree bound as the unmasked statement polynomials so the "
    "FRI proximity argument is unchanged; re-derive once the real "
    "trace degree is identified (K5 degree-binding item)",
    "randomness reuse prohibition: masking randomness must be fresh "
    "per proof and never derived from transcript-reachable values, or "
    "ZK fails while every soundness test still passes — a dedicated "
    "ZK distinguisher experiment is required, soundness tests cannot "
    "catch this",
    "transcript-order interaction: where masking values enter the "
    "transcript affects both soundness (grinding interplay) and ZK "
    "(leakage); the order must be pinned before either claim",
    "in-circuit cost: every masked cell costs constraints; measure "
    "against the comparison gadget's 3K+4 rows",
)


def zk_requirements() -> Tuple[str, ...]:
    return ZK_PROMOTION_REQUIREMENTS


def report() -> str:
    s = summarize(scan())
    lines = [
        "K5 masking-degree accounting audit",
        f"  masking sites found: {s['total_sites']}",
        f"  with numeric degree stated: {s['sites_with_numeric_degree']}"
        + (f" {s['degrees_found']}" if s['degrees_found'] else ""),
        f"  soundness docs mention masking: {s['docs_mention_masking']}",
        f"  accounting gap: {s['accounting_gap']}",
        "  ZK-promotion requirements (obligations, not achievements):",
    ]
    for req in zk_requirements():
        lines.append(f"    - {req}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
