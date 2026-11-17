"""Minimal application composition and command-line smoke check."""

import argparse
import json
import logging
from collections.abc import Sequence
from datetime import date
from importlib.metadata import version

from harns.application.reference_demo import run_reference_demo
from harns.config import ConfigurationError, LogLevel, load_settings
from harns.logging import configure_logging


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="harns", description="HARNS research platform")
    parser.add_argument("--version", action="version", version=f"%(prog)s {version('harns')}")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "smoke", help="Validate local application startup without external services"
    )
    commands.add_parser(
        "reference-demo", help="Exercise instrument and universe rules with synthetic data"
    )
    prices = commands.add_parser("prices", help="Acquire and validate daily Yahoo history")
    prices.add_argument("symbol")
    prices.add_argument("--start", type=date.fromisoformat, required=True)
    prices.add_argument("--end", type=date.fromisoformat, required=True)
    prices.add_argument("--index", action="store_true")
    arguments = parser.parse_args(argv)

    try:
        settings = load_settings()
    except ConfigurationError as error:
        configure_logging(LogLevel.ERROR)
        logging.getLogger(__name__).error("configuration_error: %s", error)
        return 2

    configure_logging(settings.log_level)
    if arguments.command == "prices":
        from harns.application.price_demo import run_price_demo

        try:
            result = run_price_demo(
                arguments.symbol, arguments.start, arguments.end, arguments.index
            )
        except ValueError as error:
            parser.error(str(error))
        print(json.dumps(result))
        return 0 if result["bars"] else 1
    if arguments.command == "reference-demo":
        print(json.dumps(run_reference_demo()))
        logging.getLogger(__name__).info("reference_demo_completed")
        return 0
    logging.getLogger(__name__).info("smoke_check_passed")
    print(json.dumps({"status": "ok", "version": version("harns")}))
    return 0
