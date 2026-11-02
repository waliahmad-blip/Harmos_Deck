"""Fail if runtime code reaches into frozen research packages."""
import re
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
FORBIDDEN = ("crypto_core",)

PATTERNS = [
    re.compile(r"^\s*(?:from|import)\s+" + name + r"\b", re.M)
    for name in FORBIDDEN
]


hits = []
files = sorted(SRC.rglob("*.py"))
for path in files:
    text = path.read_text(encoding="utf-8", errors="replace")
    for pattern in PATTERNS:
        for match in pattern.finditer(text):
            line = text[:match.start()].count("\n") + 1
            hits.append(str(path.relative_to(SRC.parent)) + ":" + str(line) + ": " + match.group(0).strip())

if hits:
    print("FORBIDDEN IMPORT - runtime must not import frozen research:")
    for hit in hits:
        print("  " + hit)
    sys.exit(1)

print("import boundary clean (" + str(len(files)) + " files scanned)")
