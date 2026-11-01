#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Patch router.py for Drop 7 — mount the MCP door, in place, guarded.

WHY A PATCH AND NOT A FILE: the operator's router.py is ground truth and
carries registrations the work tree may not mirror (the Bazar mount is
the proof). Shipping a whole replacement file would risk unmounting
something live. This script makes TWO additive edits and nothing else:

  1. ``from harmos.api.v1.mcp import router as mcp_router``
     inserted directly after the agent_router import line.
  2. ``api_router.include_router(mcp_router, tags=["MCP"])``
     inserted directly after the agent_router include line.

Guards: backs up to router.py.bak_phase16 first; if mcp_router is
already present it prints SKIP and touches nothing; if either anchor
line is missing it refuses (nonzero exit) rather than improvising.

Run from anywhere:  python3 harmos-backend/scripts/patch_router_drop7.py

USPTO Patent #63/915,788
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROUTER = (Path(__file__).resolve().parents[1]
          / "src" / "harmos" / "api" / "v1" / "router.py")
BACKUP = ROUTER.with_suffix(".py.bak_phase16")

IMPORT_ANCHOR = ("from harmos.api.v1.agent import router as agent_router")
IMPORT_LINE = ("from harmos.api.v1.mcp import router as mcp_router")
INCLUDE_ANCHOR = ('api_router.include_router(agent_router, tags=["Agent"])')
INCLUDE_LINE = 'api_router.include_router(mcp_router, tags=["MCP"])'


def main() -> int:
    if not ROUTER.is_file():
        print(f"FAIL  router.py not found at {ROUTER}")
        return 1

    text = ROUTER.read_text(encoding="utf-8")
    if "mcp_router" in text:
        print("SKIP  mcp_router already registered — nothing to do")
        return 0
    if IMPORT_ANCHOR not in text:
        print("FAIL  import anchor not found — router.py has drifted;")
        print("      do NOT hand-edit around this, send the file back")
        return 1
    if INCLUDE_ANCHOR not in text:
        print("FAIL  include anchor not found — router.py has drifted;")
        print("      do NOT hand-edit around this, send the file back")
        return 1

    shutil.copy2(ROUTER, BACKUP)
    print(f"BACKUP  {BACKUP}")

    text = text.replace(IMPORT_ANCHOR,
                        IMPORT_ANCHOR + "\n" + IMPORT_LINE, 1)
    text = text.replace(INCLUDE_ANCHOR,
                        INCLUDE_ANCHOR + "\n" + INCLUDE_LINE, 1)
    ROUTER.write_text(text, encoding="utf-8")

    # Proof, not promises: re-read and print exactly what was added.
    final = ROUTER.read_text(encoding="utf-8")
    ok = final.count("mcp_router") == 2
    print("DONE  mcp_router lines:")
    for line in final.splitlines():
        if "mcp_router" in line:
            print("     ", line.strip())
    if not ok:
        print("FAIL  expected exactly 2 mcp_router lines — restore the "
              "backup and send output back")
        return 1
    print("OK  MCP door mounted (additive, everything else untouched)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
