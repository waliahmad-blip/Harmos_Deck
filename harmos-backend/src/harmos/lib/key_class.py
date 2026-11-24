"""Key class gate (decision A10).

Every root key carries a class: ``DEV`` for development keys, ``PROD`` for keys
created in the root ceremony. When the application environment (``settings.ENV``)
is ``production``, nothing rooted in a DEV key is accepted, and the process refuses
to start with a DEV key class.

``HARMOS_KEY_CLASS`` declares the class of the keys this process uses. It defaults
to ``DEV``, so a production deployment has to state ``PROD`` explicitly.
"""

from __future__ import annotations

import os

KEY_CLASS_ENV = "HARMOS_KEY_CLASS"
PRODUCTION_ENVIRONMENT = "production"
DEV = "DEV"
PROD = "PROD"
_VALID_CLASSES = frozenset({DEV, PROD})


class DevKeyInProductionError(RuntimeError):
    """A DEV-class key was offered where only PROD-class keys are allowed."""


def require_key_class(value: object, *, label: str = "key_class") -> str:
    """The single key-class validator. Refuse unknown classes; never coerce."""
    if not isinstance(value, str) or value not in _VALID_CLASSES:
        raise ValueError(f"{label} must be DEV or PROD")
    return value


def environment() -> str:
    from harmos.config import settings
    return str(settings.ENV).strip().lower()


def declared_key_class() -> str:
    value = os.environ.get(KEY_CLASS_ENV, DEV).strip().upper()
    return require_key_class(value, label=KEY_CLASS_ENV)


def assert_root_allowed(key_class: str, env: str | None = None) -> None:
    """Refuse a DEV-class root when the environment is production."""
    try:
        key_class = require_key_class(key_class)
    except ValueError as exc:
        raise ValueError("unknown key class") from exc
    current = env if env is not None else environment()
    if current == PRODUCTION_ENVIRONMENT and key_class != PROD:
        raise DevKeyInProductionError(
            "a DEV-class key cannot root a chain in the production environment"
        )


def enforce_at_startup() -> None:
    """Called once at process start. Fails before the first request is served."""
    assert_root_allowed(declared_key_class())
