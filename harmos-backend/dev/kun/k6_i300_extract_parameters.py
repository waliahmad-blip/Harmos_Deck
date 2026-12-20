"""K6 / I300 — protocol parameter extractor with provenance.

Research tooling. Not connected to the deployed verifier. Establishes
no end-to-end security by itself.

Runs BEFORE the registry module (k6_i300_parameters.py) is authored:
scans the KUN source tree for candidate parameter values, records every
finding with file:line provenance, and emits a JSON blob the registry
loads. Honesty rules:

  * a value is EXTRACTED only when a confident pattern matches;
  * every extracted value carries file, line, and the matching snippet;
  * ambiguous or missing values stay OPEN — never guessed;
  * the advisor's warning is honored: a code-rate hit is recorded as a
    RATE CANDIDATE, never as a per-query soundness ratio.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List, Optional

BACKEND_ROOT = Path(__file__).resolve().parents[2]  # dev/kun/file.py -> kun -> dev -> backend root
KUN_SRC = BACKEND_ROOT / "src" / "harmos" / "lib" / "kun"
DOC_SOURCES = (
    BACKEND_ROOT / "docs" / "DECISIONS" / "KUN-SOUNDNESS-LEDGER.md",
    BACKEND_ROOT / "docs" / "DECISIONS" / "KUN-SOUNDNESS-LEDGER.md",
)
OUTPUT_JSON = Path(__file__).resolve().parent / "k6_i300_parameters.json"


@dataclass(frozen=True)
class Finding:
    key: str                 # which parameter this bears on
    confidence: str          # "confident" or "candidate"
    value: Optional[str]     # stringified value; None for pure context
    file: str
    line: int
    snippet: str


# Confident patterns: a named identifier carrying the parameter.
CONFIDENT_PATTERNS: List[tuple] = [
    (r'(?i)domain_size\s*=\s*(\d+)', "evaluation_domain_size"),
    (r'(?i)DOMAIN_SIZE\s*=\s*(\d+)', "evaluation_domain_size"),
    (r'(?i)num_queries\s*=\s*(\d+)', "query_count"),
    (r'(?i)n_queries\s*=\s*(\d+)', "query_count"),
    (r'(?i)query_count\s*=\s*(\d+)', "query_count"),
    (r'(?i)blowup\s*=\s*(\d+)', "rate_blowup"),
    (r'(?i)rate\s*=\s*(\d+)', "rate_blowup"),
    (r'(?i)degree_bound\s*=\s*(\d+)', "degree_bound"),
    (r'(?i)max_degree\s*=\s*(\d+)', "degree_bound"),
    (r'(?i)trace_length\s*=\s*(\d+)', "trace_length"),
    (r'(?i)log_domain\s*=\s*(\d+)', "log2_evaluation_domain_size"),
    # doc-derived patterns: the soundness docs state these in plain text
    (r'(?i)blowup\s*(\d+)', "rate_blowup"),
    (r'\|\s*(\d+)\s*\|\s*\$?2\^', "query_count"),
]

# Candidate patterns: suggestive literals that need human confirmation.
CANDIDATE_PATTERNS: List[tuple] = [
    (r'\b2\s*\*\*\s*(\d+)\b', "power_of_two_literal"),
    (r'\b1\s*<<\s*(\d+)\b', "shift_literal"),
    (r'\b(33|38|51)\b', "advisor_query_count_literal"),
]


def _scan_file(path: Path) -> List[Finding]:
    findings: List[Finding] = []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return findings
    lines = text.splitlines()
    for lineno, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        for pat, key in CONFIDENT_PATTERNS:
            m = re.search(pat, line)
            if m:
                findings.append(Finding(
                    key=key, confidence="confident", value=m.group(1),
                    file=str(path.relative_to(BACKEND_ROOT)),
                    line=lineno, snippet=stripped[:160]))
        for pat, key in CANDIDATE_PATTERNS:
            m = re.search(pat, line)
            if m:
                findings.append(Finding(
                    key=key, confidence="candidate", value=m.group(1),
                    file=str(path.relative_to(BACKEND_ROOT)),
                    line=lineno, snippet=stripped[:160]))
    return findings


def scan_kun_source() -> List[Finding]:
    """Scan every Python file under the KUN source directory."""
    findings: List[Finding] = []
    if not KUN_SRC.is_dir():
        return findings
    for doc in DOC_SOURCES:
        if doc.exists():
            findings.extend(_scan_file(doc))
    for path in sorted(KUN_SRC.rglob("*.py")):
        findings.extend(_scan_file(path))
    return findings


def consolidate(findings: List[Finding]) -> Dict[str, dict]:
    """Collapse findings into per-parameter summaries.

    A parameter is EXTRACTED when exactly one confident value exists
    across the tree (unambiguous). Multiple distinct confident values
    leave the parameter CONTESTED with all values listed. Only
    candidate hits leave it OPEN.
    """
    by_key: Dict[str, List[Finding]] = {}
    for f in findings:
        by_key.setdefault(f.key, []).append(f)

    result: Dict[str, dict] = {}
    for key in sorted(by_key):
        rows = by_key[key]
        confident = [f for f in rows if f.confidence == "confident"]
        distinct_confident = sorted({f.value for f in confident})
        if len(distinct_confident) == 1:
            status = "extracted"
            value = distinct_confident[0]
        elif len(distinct_confident) > 1:
            status = "contested"
            value = None
        else:
            status = "open"
            value = None
        result[key] = {
            "status": status,
            "value": value,
            "distinct_confident_values": distinct_confident,
            "confident_findings": [asdict(f) for f in confident],
            "candidate_findings": [
                asdict(f) for f in rows if f.confidence == "candidate"][:20],
        }
    return result


def main() -> None:
    findings = scan_kun_source()
    consolidated = consolidate(findings)
    payload = {
        "generator": "k6_i300_extract_parameters.py",
        "total_findings": len(findings),
        "parameters": consolidated,
    }
    OUTPUT_JSON.write_text(
        json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    print(f"wrote {OUTPUT_JSON} with {len(consolidated)} parameter keys "
          f"from {len(findings)} findings")
    for key, info in sorted(consolidated.items()):
        print(f"  {key}: {info['status']}"
              + (f" = {info['value']}" if info["value"] else ""))


if __name__ == "__main__":
    main()
