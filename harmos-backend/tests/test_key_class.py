"""Key class gate: DEV keys cannot root a chain in production (decision A10)."""

import pytest

from harmos.lib.key_class import (
    DEV,
    PROD,
    DevKeyInProductionError,
    assert_root_allowed,
    declared_key_class,
)


def test_dev_key_allowed_outside_production():
    assert_root_allowed(DEV, env="development")
    assert_root_allowed(DEV, env="staging")


def test_dev_key_refused_in_production():
    with pytest.raises(DevKeyInProductionError):
        assert_root_allowed(DEV, env="production")


def test_prod_key_allowed_in_production():
    assert_root_allowed(PROD, env="production")


def test_unknown_key_class_refused():
    with pytest.raises(ValueError):
        assert_root_allowed("LAB", env="development")


def test_declared_class_defaults_to_dev(monkeypatch):
    monkeypatch.delenv("HARMOS_KEY_CLASS", raising=False)
    assert declared_key_class() == DEV


def test_declared_class_rejects_garbage(monkeypatch):
    monkeypatch.setenv("HARMOS_KEY_CLASS", "maybe")
    with pytest.raises(ValueError):
        declared_key_class()
