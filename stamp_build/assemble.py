# -*- coding: utf-8 -*-
"""Assembler script for Harmos Stamp Service."""
import os

build_dir = r"C:\Harmos AI\harmos-backend\stamp_build"
target_file = r"C:\Harmos AI\harmos-backend\src\harmos\services\stamp_service.py"

modules = [
    "mod_01_specs_and_dtos.py",
    "mod_02_puf_silicon_engine.py",
    "mod_03_digital_twin_registry.py",
    "mod_04_zero_custody_multisig_escrow.py",
    "mod_05_mirror_statement_honesty.py",
    "mod_06_fx_oracle_cross_border.py",
    "mod_07_stamp_orchestrator.py",
]

assembled_lines = [
    "# -*- coding: utf-8 -*-",
    '"""',
    "Harmos Stamp: Universal Global Trust & Zero-Custody Verification Protocol",
    "USPTO Patent Application #63/915,788 | Chapter 4: Universal Global Trust Stamp",
    "MLTA Layers 1-4: Complete Enterprise Verification Pipeline",
    '"""',
    "from __future__ import annotations",
    "import enum",
    "import time",
    "import math",
    "import json",
    "import secrets",
    "import hashlib",
    "from typing import Dict, Any, List, Optional, Set, Tuple, Union",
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
    in_relative_import = False

    for line in lines:
        stripped = line.strip()

        # Handle start of relative import
        if stripped.startswith("from .mod_") or stripped.startswith("import .mod_"):
            if "(" in stripped and ")" not in stripped:
                in_relative_import = True
            continue

        if in_relative_import:
            if ")" in stripped:
                in_relative_import = False
            continue

        if stripped.startswith("from __future__") or stripped.startswith("# -*- coding:"):
            continue

        if stripped.startswith("import ") or stripped.startswith("from "):
            if any(
                stripped.startswith(prefix)
                for prefix in [
                    "import enum",
                    "import time",
                    "import math",
                    "import json",
                    "import secrets",
                    "import hashlib",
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

print(f"Successfully wrote {len(assembled_lines)} lines to {target_file}")
