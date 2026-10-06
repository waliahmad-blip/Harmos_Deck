# -*- coding: utf-8 -*-
"""Assembler script for Harmos Synod Tri-Agent Deliberation Chamber Service."""
import os
import re

build_dir = r"C:\Harmos AI\harmos-backend\synod_build"
target_file = r"C:\Harmos AI\harmos-backend\src\harmos\services\synod_service.py"

modules = [
    "mod_01_synod_types.py",
    "mod_02_harmos_agent.py",
    "mod_03_noorix_agent.py",
    "mod_04_aegis_agent.py",
    "mod_05_dialectic_engine.py",
    "mod_06_invariants_verifier.py",
    "mod_07_synod_orchestrator.py",
]

assembled_lines = [
    "# -*- coding: utf-8 -*-",
    '"""',
    "Harmos Tri-Agent Synod Deliberation Chamber — MLTA Layer 3",
    "USPTO Patent Application #63/915,788",
    "Chapter 5: Synod Deliberation Chamber, 8 Constitutional Invariants, Quorum Protocols,",
    "Dialectic Debate Engine, Post-Quantum ML-DSA-87 Attestation, and Merkle Flight Recorder.",
    "",
    "Tri-Agent Architecture:",
    "  1. Harmos (The Engineer)       - Deterministic execution, state safety, technical boundaries",
    "  2. Noorix (The Intelligence)   - Adversarial intelligence, strategic exposure, behavioral semantics",
    "  3. Aegis (The Watcher)         - Constitutional invariants, unconditional veto authority",
    "",
    "Consensus & Quorum Guarantees:",
    "  - 2-of-3 Quorum requirement for standard operational actions",
    "  - Aegis Unconditional Veto authority overrides any 2-of-3 quorum",
    "  - Unanimous 3-of-3 consent mandated for sovereign transactions (> $100,000)",
    "  - Contested or boundary transactions routed to Human-in-the-Loop (HITL) Escrow Hold",
    '"""',
    "from __future__ import annotations",
    "",
    "import ast",
    "import base64",
    "import datetime",
    "import enum",
    "import hashlib",
    "import json",
    "import logging",
    "import math",
    "import os",
    "import re",
    "import time",
    "import unicodedata",
    "import uuid",
    "from dataclasses import asdict, dataclass, field",
    "from typing import Any, Callable, Dict, List, Optional, Set, Tuple, Union",
    "",
    "from sqlalchemy import select",
    "from sqlalchemy.ext.asyncio import AsyncSession",
    "",
    "from harmos.config import settings",
    "from harmos.lib.merkle import MerkleTree, PQCSigner",
    "from harmos.models.sovereign import SynodTranscriptModel",
    "",
    'logger = logging.getLogger("harmos.services.synod")',
    "",
    "# " + "=" * 78,
]

for mod_name in modules:
    mod_path = os.path.join(build_dir, mod_name)
    with open(mod_path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    # Find the first class definition in the module
    first_class_idx = 0
    for idx, line in enumerate(lines):
        if line.startswith("class "):
            first_class_idx = idx
            break

    body_lines = [l.rstrip("\r\n") for l in lines[first_class_idx:]]

    assembled_lines.append(f"# " + "=" * 78)
    assembled_lines.append(f"# Subsystem Section: {mod_name}")
    assembled_lines.append(f"# " + "=" * 78)
    assembled_lines.extend(body_lines)
    assembled_lines.append("")

final_code = "\n".join(assembled_lines)
with open(target_file, "w", encoding="utf-8") as f:
    f.write(final_code)

print(f"Successfully assembled {len(assembled_lines)} lines to {target_file}")
