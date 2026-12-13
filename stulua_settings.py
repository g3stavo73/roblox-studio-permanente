"""Stulua personalization: timezone and language.

Settings live in ``~/.config/stulua/settings.json``. Environment variables
``STULUA_TIMEZONE`` and ``STULUA_LANGUAGE`` override the file for one process,
which is useful for containers and CI. The defaults are the host timezone
(``system``) and English.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

SCHEMA = "stulua.settings/v1"
DEFAULT_TIMEZONE = "system"
DEFAULT_LANGUAGE = "en"

LANGUAGES: dict[str, str] = {
    "en": "English",
    "pt-BR": "Português (Brasil)",
    "pt-PT": "Português (Portugal)",
    "es": "Español",
    "fr": "Français",
    "de": "Deutsch",
    "it": "Italiano",
    "ja": "日本語",
    "ko": "한국어",
    "zh-CN": "简体中文",
    "zh-TW": "繁體中文",
    "ru": "Русский",
}

_LOCALES: dict[str, str] = {
    "en": "en_US.UTF-8",
    "pt-BR": "pt_BR.UTF-8",
    "pt-PT": "pt_PT.UTF-8",
    "es": "es_ES.UTF-8",
    "fr": "fr_FR.UTF-8",
    "de": "de_DE.UTF-8",
    "it": "it_IT.UTF-8",
    "ja": "ja_JP.UTF-8",
    "ko": "ko_KR.UTF-8",
    "zh-CN": "zh_CN.UTF-8",
    "zh-TW": "zh_TW.UTF-8",
    "ru": "ru_RU.UTF-8",
}

_LANGUAGE_RE = re.compile(r"^[a-z]{2}(?:[-_][A-Za-z]{2})?$", re.IGNORECASE)
_TIMEZONES: set[str] | None = None


def config_dir() -> Path:
    return Path(os.environ.get("STULUA_CONFIG_DIR", Path.home() / ".config" / "stulua"))


def settings_path() -> Path:
    return config_dir() / "settings.json"


def _timezones() -> set[str]:
    global _TIMEZONES
    if _TIMEZONES is None:
        _TIMEZONES = set(available_timezones())
    return _TIMEZONES


def normalize_language(value: str) -> str:
    """Return the canonical language tag or raise ``ValueError``."""
    raw = value.strip().replace("_", "-")
    if not _LANGUAGE_RE.fullmatch(raw):
        raise ValueError(f"invalid language: {value!r}")
    for code in LANGUAGES:
        if code.lower() == raw.lower():
            return code
    raise ValueError(
        f"unsupported language: {value!r}; choose one of "
        f"{', '.join(LANGUAGES)}"
    )


def validate_timezone(value: str) -> str:
    tz = value.strip()
    if tz == DEFAULT_TIMEZONE:
        return tz
    try:
        ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(
            f"invalid timezone: {value!r}; use an IANA name such as "
            "America/Sao_Paulo or 'system'"
        ) from exc
    return tz


@dataclass(frozen=True)
class Settings:
    timezone: str = DEFAULT_TIMEZONE
    language: str = DEFAULT_LANGUAGE

    def validated(self) -> Settings:
        return replace(
            self,
            timezone=validate_timezone(self.timezone),
            language=normalize_language(self.language),
        )


def load(path: Path | None = None, use_env: bool = True) -> Settings:
    """Read settings from disk, then apply environment overrides."""
    target = path or settings_path()
    data: dict = {}
    try:
        raw = json.loads(target.read_text())
        if isinstance(raw, dict):
            data = raw
    except (OSError, json.JSONDecodeError):
        data = {}
    settings = Settings(
        timezone=str(data.get("timezone", DEFAULT_TIMEZONE)),
        language=str(data.get("language", DEFAULT_LANGUAGE)),
    ).validated()
    if use_env:
        env_tz = os.environ.get("STULUA_TIMEZONE")
        env_lang = os.environ.get("STULUA_LANGUAGE")
        if env_tz:
            settings = replace(settings, timezone=validate_timezone(env_tz))
        if env_lang:
            settings = replace(settings, language=normalize_language(env_lang))
    return settings


def save(settings: Settings, path: Path | None = None) -> Path:
    target = path or settings_path()
    settings = settings.validated()
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=target.name + ".",
                                    suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as tmp:
            tmp.write(json.dumps({"schema": SCHEMA, **asdict(settings)},
                                 indent=2) + "\n")
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp_name, target)
    except Exception:
        Path(tmp_name).unlink(missing_ok=True)
        raise
    return target


def ensure(path: Path | None = None) -> Settings:
    """Create the settings file with defaults when it does not exist."""
    target = path or settings_path()
    if target.exists():
        return load(target, use_env=False)
    settings = Settings()
    save(settings, target)
    return settings


def system_timezone_name() -> str:
    env_tz = os.environ.get("TZ")
    if env_tz:
        return env_tz
    try:
        name = Path("/etc/timezone").read_text().strip()
    except OSError:
        name = ""
    return name or "system"


def effective_timezone(settings: Settings) -> ZoneInfo | None:
    if settings.timezone == DEFAULT_TIMEZONE:
        return None
    return ZoneInfo(settings.timezone)


def local_time(settings: Settings) -> datetime:
    tz = effective_timezone(settings)
    return datetime.now(tz) if tz is not None else datetime.now().astimezone()


def locale_for(language: str) -> str:
    return _LOCALES.get(normalize_language(language), "en_US.UTF-8")


def apply_env(env: dict[str, str], settings: Settings) -> dict[str, str]:
    """Apply timezone and locale to a child-process environment."""
    settings = settings.validated()
    if settings.timezone != DEFAULT_TIMEZONE:
        env["TZ"] = settings.timezone
    locale = locale_for(settings.language)
    env["LANG"] = locale
    env["LC_ALL"] = locale
    base = settings.language.split("-")[0]
    env["LANGUAGE"] = f"{settings.language.replace('-', '_')}:{base}"
    return env


def describe(settings: Settings) -> dict:
    settings = settings.validated()
    now = local_time(settings)
    name = settings.timezone
    if name == DEFAULT_TIMEZONE:
        name = system_timezone_name()
    return {
        "timezone": name,
        "timezone_setting": settings.timezone,
        "language": settings.language,
        "language_name": LANGUAGES[settings.language],
        "locale": locale_for(settings.language),
        "local_time": now.isoformat(timespec="seconds"),
        "utc_offset": now.strftime("%z"),
    }


def list_languages() -> list[dict[str, str]]:
    return [{"code": code, "name": name} for code, name in LANGUAGES.items()]


def list_timezones() -> list[str]:
    return sorted(_timezones())
