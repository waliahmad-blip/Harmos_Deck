"""Pytest bootstrap for the HARMOS backend suite.

WHY THIS FILE EXISTS (D69, D32 section 5)
    From a bare shell, pytest raises collection errors before it runs a single
    test. There are TWO causes and this file fixes both:

      1. MissingKeyError: HARMOS_PQC_PRIVATE_KEY  -- the signer seed.
      2. MissingConfigurationError from harmos.api.v1.verify -- four
         HARMOS_VERIFY_* slots read at import with no defaults (D32 section 5).

    Several test modules import harmos.main at module scope, so a missing slot
    fails COLLECTION, not one test. A partial fix moves the error; it does not
    remove it.

WHAT IT DOES
    Any variable already set by the caller is left untouched. Only unset
    variables receive a fixture value, so a developer with pqc.env sourced keeps
    their real environment exactly.

WHY A FIXTURE SEED AND NOT THE REAL SEED (D69 section 5)
    Pointing tests at the production signing seed puts the key in the test
    process, in tracebacks, and in the pytest cache. Every assertion the suites
    make is about length and tamper behaviour; a fixture key satisfies all of
    them.

SCOPE
    Backend root, not tests/. Run pytest from the backend directory.

CONSTRAINTS
    Never reads .env or pqc.env. Never logs the seed.
"""

from __future__ import annotations

import hashlib
import os

KEY_ENV_VAR = "HARMOS_PQC_PRIVATE_KEY"

# 32 bytes as 64 lowercase hex characters, which is what
# PQCSigner(seed_hex=...) expects (src/harmos/lib/merkle.py).
_FIXTURE_SEED_HEX = hashlib.sha256(b"harmos/test-fixture/pqc-seed/v1").hexdigest()

# The four slots verify.py reads at import with no defaults (D32 section 5).
# Test-sized values: a generous limit so a rate test is not accidentally
# tripped, a short TTL, and a small cache.
_FIXTURE_VERIFY_ENV: dict[str, str] = {
    "HARMOS_VERIFY_RATE_LIMIT_CONSERVATION": "1000/minute",
    "HARMOS_VERIFY_MAX_STATEMENT_BYTES": "1048576",
    "HARMOS_VERIFY_CACHE_TTL_SECONDS": "60",
    "HARMOS_VERIFY_CACHE_MAX_ENTRIES": "64",
}


def _install_fixture_env() -> dict[str, str]:
    """Set only what is missing. Returns the source of each value."""
    sources: dict[str, str] = {}

    if os.environ.get(KEY_ENV_VAR, "").strip():
        sources[KEY_ENV_VAR] = "environment"
    else:
        os.environ[KEY_ENV_VAR] = _FIXTURE_SEED_HEX
        sources[KEY_ENV_VAR] = "fixture"

    for name, value in _FIXTURE_VERIFY_ENV.items():
        if os.environ.get(name, "").strip():
            sources[name] = "environment"
        else:
            os.environ[name] = value
            sources[name] = "fixture"

    return sources


_ENV_SOURCES = _install_fixture_env()


def pytest_report_header(config):
    """Name the SOURCE of each variable. Never the seed itself."""
    fixture_count = sum(1 for v in _ENV_SOURCES.values() if v == "fixture")
    total = len(_ENV_SOURCES)
    return (
        f"harmos: {total} env vars resolved "
        f"({fixture_count} fixture, {total - fixture_count} environment); "
        f"{KEY_ENV_VAR} is {len(_FIXTURE_SEED_HEX)} hex chars"
    )


def pytest_configure(config):
    """Validate the fixture before collection, so a failure names its cause.

    Pure checks only: construct a signer and confirm all slots are present. No
    application import here, because importing harmos.main would run whatever
    boot does -- which is the thing we are trying to observe, not trigger.

    The broad except is deliberate and does not hide a failure: it converts ANY
    failure into one exit naming the source. That satisfies section 32 H5, which
    forbids handlers that pass or continue -- this one exits.
    """
    missing = [n for n in _FIXTURE_VERIFY_ENV if not os.environ.get(n, "").strip()]
    if missing:
        import pytest

        pytest.exit(
            f"conftest: {len(missing)} verify slots still unset: {missing}. "
            f"Add them to _FIXTURE_VERIFY_ENV here.",
            returncode=1,
        )

    try:
        from harmos.lib.merkle import PQCSigner

        PQCSigner(seed_hex=os.environ[KEY_ENV_VAR])
    except Exception as exc:
        import pytest

        pytest.exit(
            f"conftest: PQCSigner rejected the seed from "
            f"{_ENV_SOURCES.get(KEY_ENV_VAR)}: {type(exc).__name__}: {exc}. "
            f"Expected 64 lowercase hex characters. Fix the fixture here, "
            f"not the tests.",
            returncode=1,
        )
