"""JSON logging for the HARNS namespace, configured only at application startup."""

import json
import logging
from datetime import UTC, datetime

from harns.config import LogLevel


class JsonFormatter(logging.Formatter):
    """Emit one JSON line, without copying arbitrary extras or exception text."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info is not None and record.exc_info[0] is not None:
            payload["exception_type"] = record.exc_info[0].__name__
        return json.dumps(payload, ensure_ascii=True)


def configure_logging(level: LogLevel) -> None:
    """Own HARNS handlers; repeated startup replaces them without duplicate output."""
    logger = logging.getLogger("harns")
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    logger.setLevel(level.value)
    logger.propagate = False
