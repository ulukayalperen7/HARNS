"""Log output is parseable, scoped, and safe for multiline records."""

import json
import logging
from collections.abc import Iterator
from datetime import datetime, timedelta

import pytest

from harns.config import LogLevel
from harns.logging import configure_logging


@pytest.fixture(autouse=True)
def restore_harns_logger() -> Iterator[None]:
    logger = logging.getLogger("harns")
    handlers = logger.handlers[:]
    level, propagate = logger.level, logger.propagate
    logger.handlers.clear()
    yield
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()
    logger.handlers[:] = handlers
    logger.setLevel(level)
    logger.propagate = propagate


def test_json_log_contains_utc_timestamp_and_escapes_newlines(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(LogLevel.INFO)
    logging.getLogger("harns.test").info("Event %s\nnext line", "İstanbul")
    captured = capsys.readouterr()
    assert captured.out == ""
    assert len(captured.err.splitlines()) == 1
    payload = json.loads(captured.err)
    timestamp = datetime.fromisoformat(payload.pop("timestamp"))
    assert timestamp.utcoffset() == timedelta(0)
    assert payload == {
        "level": "INFO",
        "logger": "harns.test",
        "message": "Event İstanbul\nnext line",
    }


def test_reconfiguration_changes_level_without_duplicate_logs(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(LogLevel.INFO)
    configure_logging(LogLevel.ERROR)
    logger = logging.getLogger("harns.test")
    logger.warning("filtered")
    logger.error("visible")
    output = capsys.readouterr().err
    assert len(output.splitlines()) == 1
    assert json.loads(output)["message"] == "visible"


def test_root_logging_is_not_reconfigured() -> None:
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    configure_logging(LogLevel.DEBUG)
    assert root.handlers == handlers
    assert root.level == level
    assert logging.getLogger("harns").propagate is False


def test_exception_details_and_arbitrary_extras_are_not_serialized(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(LogLevel.INFO)
    try:
        raise ValueError("private exception value")
    except ValueError:
        logging.getLogger("harns.test").exception(
            "operation_failed", extra={"token": "private extra value"}
        )
    output = capsys.readouterr().err
    assert "private" not in output
    assert json.loads(output)["exception_type"] == "ValueError"
