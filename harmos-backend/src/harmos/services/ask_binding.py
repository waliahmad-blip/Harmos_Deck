# -*- coding: utf-8 -*-
"""Ask receipt binding fields: plane, evidence label, and epoch."""
from __future__ import annotations

from typing import Any


def ask_binding_fields(*, epoch: int, label: str) -> dict[str, Any]:
    return {"plane": "ask", "evidence_label": label, "epoch": epoch}
