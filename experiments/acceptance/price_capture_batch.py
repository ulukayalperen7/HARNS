"""Print or execute a small, rate-limited list of descriptive Yahoo captures."""

import argparse
import json
import re
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

from harns.application.verification import read_json, require_fields, require_string
from harns.data.bist_calendar import bist_calendar
from harns.domain.course_cohort import declared_course_members


def plan(cohort, broader_file):
    if cohort == "course":
        if broader_file is not None:
            raise ValueError("select only the fixed course universe or a reviewed broader universe")
        return [(member.symbol + ".IS", False) for member in declared_course_members()]
    if broader_file is None:
        raise ValueError("the broader universe requires a reviewed alias and rights manifest")
    with broader_file.open("rb") as stream:
        payload = stream.read(131073)
    if len(payload) > 131072:
        raise ValueError("broader manifest exceeds 128 KiB")
    rows = read_json(payload)
    if not isinstance(rows, list) or not 100 <= len(rows) <= 200:
        raise ValueError("the broader list must contain 100 to 200 distinct eligible rows")
    symbols = []
    for value in rows:
        row = require_fields(value, {"symbol", "identity_ref", "permission_ref"})
        symbol = require_string(row["symbol"])
        if not re.fullmatch(r"[A-Z0-9]{2,10}\.IS", symbol) or not all(
            require_string(row[key]).strip() for key in ("identity_ref", "permission_ref")
        ):
            raise ValueError(
                "a canonical Yahoo BIST alias and both private references are required"
            )
        symbols.append((symbol, False))
    if len(set(symbols)) != len(symbols):
        raise ValueError("duplicate provider alias")
    return symbols


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", choices=("course", "broader"), required=True)
    parser.add_argument("--broader-file", type=Path)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--start", type=date.fromisoformat, required=True)
    parser.add_argument("--end", type=date.fromisoformat, required=True, help="exclusive")
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--include-xu100", action="store_true")
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    calendar = bist_calendar()
    if not calendar.coverage.start <= args.start < args.end <= calendar.coverage.end:
        parser.error("requested bounds exceed the independently sourced BIST calendar")
    if args.offset < 0 or not 1 <= args.limit <= 5:
        parser.error("use a nonnegative offset and a batch limit of 1 to 5")
    choices = plan(args.cohort, args.broader_file)
    if args.include_xu100:
        choices.append(("XU100.IS", True))
    if args.offset >= len(choices):
        parser.error("batch offset exceeds universe")
    database = args.workspace.resolve() / "harns.sqlite"
    command = [
        sys.executable,
        "-c",
        "from harns.interfaces.cli import main; raise SystemExit(main())",
        "--database",
        str(database),
    ]
    commands = [
        command
        + ["capture", symbol, "--start", args.start.isoformat(), "--end", args.end.isoformat()]
        + (["--index"] if index else [])
        for symbol, index in choices[args.offset : args.offset + args.limit]
    ]
    print(json.dumps({"universe_size": len(choices), "commands": commands}, indent=2), flush=True)
    if not args.execute:
        return
    if not database.is_file():
        parser.error("initialize the explicitly selected private workspace first")
    for i, item in enumerate(commands):
        if i:
            time.sleep(2)
        subprocess.run(item, check=True, timeout=60)


if __name__ == "__main__":
    main()
