# -*- coding: utf-8 -*-
"""The scheduled RSS ingest script: configuration contract.

The script is the only caller of fetch_and_seal outside the gateway. Its
configuration gate must refuse to run without the gateway's environment,
and its store installer must validate the genesis key before touching the
filesystem. Network and database are not exercised here.
"""
from __future__ import annotations

import importlib.util
import pathlib
import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "fetch_news.py"


def _load():
    spec = importlib.util.spec_from_file_location("fetch_news_script", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_script_exists_and_compiles() -> None:
    assert SCRIPT.is_file()
    compile(SCRIPT.read_text(), str(SCRIPT), "exec")


def test_require_env_refuses_missing_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    mod = _load()
    for key in mod.REQUIRED_ENV:
        monkeypatch.delenv(key, raising=False)
    with pytest.raises(SystemExit) as ei:
        mod.require_env()
    message = str(ei.value)
    for key in mod.REQUIRED_ENV:
        assert key in message, f"{key} not named in the refusal: {message}"


def test_require_env_accepts_complete_configuration(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    mod = _load()
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@h/db")
    monkeypatch.setenv("HARMOS_REVOCATION_LIST_PATH", str(tmp_path / "bundle.json"))
    monkeypatch.setenv("HARMOS_REVOCATION_GENESIS_PUBKEY", "a" * 5184)
    (tmp_path / "bundle.json").write_text("{}")
    env = mod.require_env()
    assert set(env) == set(mod.REQUIRED_ENV)


def test_require_env_refuses_short_genesis_key(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    mod = _load()
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@h/db")
    monkeypatch.setenv("HARMOS_REVOCATION_LIST_PATH", str(tmp_path / "bundle.json"))
    monkeypatch.setenv("HARMOS_REVOCATION_GENESIS_PUBKEY", "a" * 128)
    (tmp_path / "bundle.json").write_text("{}")
    with pytest.raises(SystemExit) as ei:
        mod.require_env()
    assert "5184" in str(ei.value)


def test_require_env_refuses_missing_bundle(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    mod = _load()
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@h/db")
    monkeypatch.setenv("HARMOS_REVOCATION_LIST_PATH", str(tmp_path / "absent.json"))
    monkeypatch.setenv("HARMOS_REVOCATION_GENESIS_PUBKEY", "a" * 5184)
    with pytest.raises(SystemExit) as ei:
        mod.require_env()
    assert "not found" in str(ei.value)
