"""Configuration defaults, isolation, and safe failure behavior."""

from dataclasses import FrozenInstanceError

import pytest

from harns.config import ConfigurationError, LogLevel, Settings, load_settings


def test_defaults_do_not_require_credentials() -> None:
    assert load_settings({}) == Settings(log_level=LogLevel.INFO)


@pytest.mark.parametrize("level", list(LogLevel))
def test_supported_levels_are_normalized(level: LogLevel) -> None:
    settings = load_settings({"HARNS_LOG_LEVEL": f"  {level.value.lower()}  "})
    assert settings.log_level is level


@pytest.mark.parametrize("value", ["", " ", "TRACE", "20", "private-value\nforged-log"])
def test_invalid_values_fail_without_echoing_input(value: str) -> None:
    with pytest.raises(ConfigurationError) as caught:
        load_settings({"HARNS_LOG_LEVEL": value})
    assert str(caught.value) == (
        "HARNS_LOG_LEVEL must be DEBUG, INFO, WARNING, ERROR, or CRITICAL."
    )


def test_environment_is_read_at_call_time(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HARNS_LOG_LEVEL", "WARNING")
    assert load_settings().log_level is LogLevel.WARNING
    monkeypatch.setenv("HARNS_LOG_LEVEL", "ERROR")
    assert load_settings().log_level is LogLevel.ERROR


def test_explicit_empty_mapping_does_not_read_process_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("HARNS_LOG_LEVEL", "invalid")
    assert load_settings({}).log_level is LogLevel.INFO


def test_unrelated_environment_variables_are_ignored() -> None:
    assert load_settings({"UNRELATED_SECRET": "private"}) == Settings()


def test_settings_are_immutable() -> None:
    settings = load_settings({})
    with pytest.raises(FrozenInstanceError):
        settings.log_level = LogLevel.DEBUG  # type: ignore[misc]
