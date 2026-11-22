# -*- coding: utf-8 -*-
"""Signature contexts that must be importable without application configuration.

The dead man's switch watchdog and pulse sender import these. They must not
load harmos.config, which requires SECRET_KEY and reads .env.
"""
from __future__ import annotations

from typing import Final

SIG_CONTEXT_PULSE: Final[bytes] = b"harmos/sentinel/pulse/v1"

SIG_CONTEXT_REARM: Final[bytes] = b"harmos/sentinel/dms-rearm/v1"
