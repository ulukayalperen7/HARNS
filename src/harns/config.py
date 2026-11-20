"""Explicit runtime configuration; importing this module reads no environment."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from platformdirs import user_data_path


class ConfigurationError(ValueError):
    """Invalid runtime settings, with a message safe to show to the user."""


class LogLevel(StrEnum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


@dataclass(frozen=True, slots=True)
class Settings:
    log_level: LogLevel = LogLevel.INFO


def default_workspace() -> Path:
    """Locate the device-local HARNS workspace without creating it."""
    return user_data_path("HARNS", appauthor=False)


def load_settings(environ: Mapping[str, str] | None = None) -> Settings:
    """Read settings at startup, or from an explicit mapping in tests."""
    source = os.environ if environ is None else environ
    value = source.get("HARNS_LOG_LEVEL", LogLevel.INFO).strip().upper()
    try:
        level = LogLevel(value)
    except ValueError:
        # Never echo arbitrary environment values: they may contain credentials.
        raise ConfigurationError(
            "HARNS_LOG_LEVEL must be DEBUG, INFO, WARNING, ERROR, or CRITICAL."
        ) from None
    return Settings(log_level=level)
