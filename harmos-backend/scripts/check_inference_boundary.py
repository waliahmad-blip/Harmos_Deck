"""Fail if any code reaches an external inference host or bypasses the gateway."""
import re
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
FORBIDDEN = (
    "api.openai.com",
    "api.anthropic.com",
    "generativelanguage.googleapis.com",
    "api.mistral.ai",
    "openai.com/v1",
    "11434",
)


# Exactly two exemptions, both deliberate and both reviewed by hand:
#   proxy_service.py — customer legs. A customer's chosen provider is proxied
#                      on their behalf; the sealed receipt records who served it.
#   synod_service.py — the egress DETECTOR. It names the hosts it forbids, so
#                      banning the strings would flag the guard itself.
ALLOWLIST = {
    "harmos/services/proxy_service.py",
    "harmos/services/synod_service.py",
}

hits = []
files = sorted(SRC.rglob("*.py"))
for path in files:
    if path.relative_to(SRC).as_posix() in ALLOWLIST:
        continue
    text = path.read_text(encoding="utf-8", errors="replace")
    for token in FORBIDDEN:
        if token in text:
            line = text[: text.index(token)].count("\n") + 1
            hits.append(str(path.relative_to(SRC.parent)) + ":" + str(line) + ": " + token)

if hits:
    print("FORBIDDEN INFERENCE ROUTE - local weights only:")
    for hit in hits:
        print("  " + hit)
    sys.exit(1)

print("inference boundary clean (" + str(len(files)) + " files scanned)")
