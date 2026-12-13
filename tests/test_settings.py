"""Settings tests: timezone, language and child-process environment."""

import json

import pytest

import stulua_settings as settings


def test_defaults_are_system_timezone_and_english(monkeypatch):
    monkeypatch.delenv("STULUA_TIMEZONE", raising=False)
    monkeypatch.delenv("STULUA_LANGUAGE", raising=False)
    loaded = settings.load(use_env=False)
    assert loaded.timezone == "system"
    assert loaded.language == "en"


def test_save_and_load_roundtrip(tmp_path):
    path = tmp_path / "settings.json"
    saved = settings.Settings(timezone="America/Sao_Paulo", language="pt-BR")
    settings.save(saved, path)
    assert json.loads(path.read_text())["schema"] == settings.SCHEMA
    assert settings.load(path, use_env=False) == saved


def test_invalid_timezone_is_rejected(tmp_path):
    with pytest.raises(ValueError):
        settings.Settings(timezone="Mars/Olympus", language="en").validated()


def test_invalid_language_is_rejected():
    with pytest.raises(ValueError):
        settings.Settings(timezone="UTC", language="xx-YY").validated()


def test_language_aliases_are_normalised():
    assert settings.normalize_language("pt_br") == "pt-BR"
    assert settings.normalize_language("EN") == "en"


def test_environment_overrides_file(tmp_path, monkeypatch):
    path = tmp_path / "settings.json"
    settings.save(settings.Settings(timezone="UTC", language="en"), path)
    monkeypatch.setenv("STULUA_TIMEZONE", "Europe/Lisbon")
    monkeypatch.setenv("STULUA_LANGUAGE", "pt-PT")
    loaded = settings.load(path)
    assert loaded.timezone == "Europe/Lisbon"
    assert loaded.language == "pt-PT"


def test_apply_env_sets_timezone_and_locale():
    env = {}
    settings.apply_env(env, settings.Settings(
        timezone="America/Sao_Paulo", language="pt-BR"))
    assert env["TZ"] == "America/Sao_Paulo"
    assert env["LANG"] == "pt_BR.UTF-8"
    assert env["LC_ALL"] == "pt_BR.UTF-8"
    assert env["LANGUAGE"] == "pt_BR:pt"


def test_describe_reports_studio_time():
    data = settings.describe(settings.Settings(timezone="UTC", language="en"))
    assert data["timezone"] == "UTC"
    assert data["language"] == "en"
    assert data["local_time"].endswith("+00:00")
    assert data["utc_offset"] == "+0000"


def test_ensure_creates_default_file(tmp_path):
    path = tmp_path / "nested" / "settings.json"
    created = settings.ensure(path)
    assert created.language == "en"
    assert path.exists()
