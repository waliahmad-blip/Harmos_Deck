# -*- coding: utf-8 -*-
"""Decoupling the dead man's switch from application configuration (four controls).

The watchdog and the pulse sender run as separate users that must not read the
app's secrets. Importing them must not load harmos.config. The pulse constant
must live in a light module with its exact value. Package-level names must
still resolve, lazily.
"""
from __future__ import annotations

import os
import subprocess
import sys

PULSE_CONTEXT = b"harmos/sentinel/pulse/v1"


def test_1_watchdog_and_sender_import_without_app_configuration(tmp_path):
    env = {k: v for k, v in os.environ.items()
           if k not in {"SECRET_KEY", "DATABASE_URL", "DATABASE_URL_SYNC"}
           and not k.startswith("HARMOS_")}
    code = (
        "import sys\n"
        "import harmos.services.dms_watchdog_main\n"
        "import harmos.services.dms_pulse_sender\n"
        "assert 'harmos.config' not in sys.modules, 'app configuration was loaded'\n"
        "print('CLEAN')\n"
    )
    result = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, env=env,
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr[-800:]
    assert "CLEAN" in result.stdout


def test_2_the_pulse_context_lives_in_a_light_module_with_its_exact_value():
    from harmos.lib.sig_contexts import SIG_CONTEXT_PULSE
    from harmos.services.sentinel_service import SIG_CONTEXT_PULSE as FROM_SENTINEL
    assert SIG_CONTEXT_PULSE == PULSE_CONTEXT
    assert FROM_SENTINEL == PULSE_CONTEXT


def test_3_package_level_names_still_resolve_lazily():
    from harmos.services import sentinel_pipeline
    from harmos.lib import PQCSigner
    assert sentinel_pipeline is not None
    assert PQCSigner is not None


def test_4_star_import_still_exports_the_lazy_names():
    namespace: dict = {}
    exec("from harmos.services import *", namespace)
    for name in ("sentinel_pipeline", "HarmosSentinelPipeline", "fee_engine", "FeeEngine"):
        assert name in namespace, f"star import lost {name}"
    lib_namespace: dict = {}
    exec("from harmos.lib import *", lib_namespace)
    for name in ("PQCSigner", "MerkleTree", "ExecutionReceipt"):
        assert name in lib_namespace, f"star import lost {name}"
