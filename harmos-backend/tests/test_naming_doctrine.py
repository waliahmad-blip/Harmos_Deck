"""PL1 — naming doctrine: only Noorix model names on public surfaces.

Founder rule (2026-12-03): no third-party model name may leak to the
frontend, the SDKs, or backend API/schema definitions. Internal developer
comments (config.py, service internals) are out of scope — they face
engineers, not users. A forbidden string in a scanned surface fails here,
which fails CI, which fails the ship.
"""
from __future__ import annotations

from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
FORBIDDEN = ("bge-m3", "bge-reranker", "llama-server", "llama.cpp", "ollama")
SCAN_ROOTS = [
    BACKEND.parent / "harmos-frontend-v2" / "src",
    BACKEND / "sdk" / "python",
    BACKEND / "sdk" / "js",
    BACKEND / "src" / "harmos" / "api",
    BACKEND / "src" / "harmos" / "schemas",
]
ALLOWLIST = {
    # (surface substring, reason) — documented exceptions only
}


def _scannable(p: Path) -> bool:
    suffixes = {".py", ".ts", ".js", ".svelte", ".md", ".json"}
    skip_parts = {"node_modules", "__pycache__", "dist", "build", ".venv"}
    return p.suffix in suffixes and not (set(p.parts) & skip_parts)


def test_public_surfaces_disclose_only_noorix_names():
    violations: list[str] = []
    for root in SCAN_ROOTS:
        if not root.exists():
            continue
        for p in root.rglob("*"):
            if not p.is_file() or not _scannable(p):
                continue
            try:
                text = p.read_text(errors="replace").lower()
            except OSError:
                continue
            for name in FORBIDDEN:
                if name in text:
                    key = str(p)
                    if any(allow in key for allow, _r in ALLOWLIST):
                        continue
                    violations.append(f"{name} in {p.relative_to(BACKEND)}")
    assert not violations, "naming doctrine violations:\n" + "\n".join(violations)


def test_backend_agent_default_is_noorix():
    agent = BACKEND / "src" / "harmos" / "api" / "v1" / "agent.py"
    text = agent.read_text()
    assert '"noorix-embed:latest"' in text, "agent.py default must be noorix-embed"
    assert '"bge-m3:latest"' not in text, "stale bge-m3 default still present"


def test_noorix_is_the_disclosed_brand():
    agent = BACKEND / "src" / "harmos" / "api" / "v1" / "agent.py"
    assert "noorix" in agent.read_text().lower()
