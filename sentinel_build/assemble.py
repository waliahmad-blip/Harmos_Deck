# -*- coding: utf-8 -*-
"""Assembler script for Harmos Sentinel Service."""
import os
import re

build_dir = r"C:\Harmos AI\harmos-backend\sentinel_build"
target_file = r"C:\Harmos AI\harmos-backend\src\harmos\services\sentinel_service.py"

modules = [
    "mod_01_specs_and_dtos.py",
    "mod_02_memory_watchdog.py",
    "mod_03_circuit_breaker_fsm.py",
    "mod_04_heartbeat_dms.py",
    "mod_05_byzantine_quarantine.py",
    "mod_06_slashing_engine.py",
    "mod_07_containment_orchestrator.py",
    "mod_08_sentinel_orchestrator.py",
]

assembled_lines = [
    "# -*- coding: utf-8 -*-",
    '"""',
    "Harmos Sentinel: Continuous Threat Defense & Adaptive Isolation Engine",
    "USPTO Patent Application #63/915,788 | MLTA Layer 2 (Anomaly Defense & Memory Integrity)",
    "Chapter 8: Sentinel Continuous Anomaly Defense, Enclave Watchdog, 5-State DEFCON FSM,",
    "ML-DSA-87 Slashing Engine, and Autonomous Byzantine Circuit Breaker",
    '"""',
    "from __future__ import annotations",
    "import os",
    "import sys",
    "import enum",
    "import time",
    "import math",
    "import json",
    "import secrets",
    "import hashlib",
    "import hmac",
    "import ctypes",
    "from ctypes import wintypes",
    "from typing import Dict, Any, List, Optional, Set, Tuple, Union, Callable",
    "from dataclasses import dataclass, field, asdict",
    "",
    "# " + "=" * 78,
]

for mod_name in modules:
    mod_path = os.path.join(build_dir, mod_name)
    with open(mod_path, "r", encoding="utf-8") as f:
        content = f.read()

    lines = content.splitlines()
    body_lines = []
    in_docstring = False
    docstring_count = 0
    in_header_try = False

    for line_idx, line in enumerate(lines):
        stripped = line.strip()

        if line_idx < 60 and stripped == "try:" and ("mod_" in content):
            in_header_try = True
            continue

        if in_header_try:
            if line_idx >= 60 or stripped.startswith("class ") or stripped.startswith("# Win32") or stripped.startswith("SEVERITY_") or stripped.startswith("REPUTATION_") or stripped.startswith("TIER_"):
                in_header_try = False
            else:
                continue

        if stripped.startswith("from __future__") or stripped.startswith("# -*- coding:"):
            continue

        if stripped.startswith("import ") or stripped.startswith("from "):
            if any(
                stripped.startswith(prefix)
                for prefix in [
                    "import os",
                    "import sys",
                    "import enum",
                    "import time",
                    "import math",
                    "import json",
                    "import secrets",
                    "import hashlib",
                    "import hmac",
                    "import ctypes",
                    "from ctypes import wintypes",
                    "from typing",
                    "from dataclasses",
                ]
            ):
                continue

        if '"""' in line or "'''" in line:
            docstring_count += 1
            if docstring_count <= 2:
                in_docstring = (docstring_count % 2 == 1)
                continue
        if in_docstring:
            continue

        body_lines.append(line)

    assembled_lines.append(f"# Section: {mod_name}")
    assembled_lines.append("# " + "-" * 76)
    assembled_lines.extend(body_lines)
    assembled_lines.append("")

final_code = "\n".join(assembled_lines)
with open(target_file, "w", encoding="utf-8") as f:
    f.write(final_code)

print(f"Successfully assembled {len(assembled_lines)} lines to {target_file}")

