"""Capture a CLI's UTF-8 output without forwarding it to the Windows console."""

import argparse
import os
import subprocess
from pathlib import Path
from typing import BinaryIO


def run(command: list[str], log: BinaryIO) -> int:
    env = os.environ | {"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
    recording = True
    with subprocess.Popen(
        command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env
    ) as child:
        assert child.stdout is not None
        for chunk in iter(lambda: child.stdout.read1(65536), b""):
            if recording:
                try:
                    if log.write(chunk) != len(chunk):
                        raise OSError("Incomplete log write")
                    log.flush()
                except (OSError, ValueError):
                    # Keep draining Modal's pipe after a file error, so inference can finish.
                    recording = False
        status = child.wait()
    return status


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if not args.command:
        parser.error("Specify a command to run")
    with args.log.open("xb", buffering=0) as log:
        return run(args.command, log)


if __name__ == "__main__":
    raise SystemExit(main())
