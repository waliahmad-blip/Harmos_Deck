#!/usr/bin/env python3
"""Build the HARMOS agent doc index.

Walks a docs directory (.md / .txt), chunks the text, embeds each chunk
with the LOCAL Ollama embedding model, and writes a JSON index that the
gateway loads read-only (HARMOS_AGENT_INDEX).

Usage:
    python3 scripts/agent_ingest.py /path/to/docs

Requires: Ollama running with the embed model pulled:
    ollama pull nomic-embed-text
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request

OLLAMA = os.getenv("HARMOS_AGENT_OLLAMA", "http://127.0.0.1:11434")
EMBED = os.getenv("HARMOS_AGENT_EMBED", "nomic-embed-text")
OUT = os.getenv("HARMOS_AGENT_INDEX", "/var/lib/harmos/agent-index.json")

CHUNK = 700
OVERLAP = 120


def chunks(text: str, source: str):
    text = " ".join(text.split())
    i = 0
    while i < len(text):
        yield {"source": source, "text": text[i:i + CHUNK]}
        i += CHUNK - OVERLAP


def embed(text: str):
    req = urllib.request.Request(
        f"{OLLAMA}/api/embeddings",
        data=json.dumps({"model": EMBED, "prompt": text}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())["embedding"]


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit("usage: agent_ingest.py <docs-dir>")
    root = sys.argv[1]
    out = []
    for dirpath, _dirs, files in os.walk(root):
        for name in sorted(files):
            if not name.lower().endswith((".md", ".txt")):
                continue
            path = os.path.join(dirpath, name)
            with open(path, "r", encoding="utf-8", errors="ignore") as fh:
                body = fh.read()
            for c in chunks(body, os.path.relpath(path, root)):
                c["embedding"] = embed(c["text"])
                out.append(c)
                print(f"  embedded {c['source']} [{len(out)}]")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(out, fh)
    os.replace(tmp, OUT)  # atomic swap — the gateway never reads a half file
    print(f"done: {len(out)} chunks -> {OUT}")
    print("restart the gateway (or wait for its next reload) to pick it up")


if __name__ == "__main__":
    main()
