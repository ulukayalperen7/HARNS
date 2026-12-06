import os
import subprocess
import sys
from pathlib import Path
from typing import BinaryIO, cast

import pytest
from run_with_utf8_log import run


@pytest.mark.parametrize("status", [0, 7])
def test_exact_cli_captures_unicode_with_cp1254_and_redirected_streams(tmp_path, status):
    wrapper = Path(__file__).with_name("run_with_utf8_log.py")
    log = tmp_path / "child.log"
    command = r"import sys; print('\u2713 Initialized'); print('T\xfcrk\xe7e', file=sys.stderr);"
    with (tmp_path / "console.log").open("wb") as redirected:
        result = subprocess.run(
            [
                sys.executable,
                str(wrapper),
                str(log),
                sys.executable,
                "-c",
                command + f"sys.exit({status})",
            ],
            stdout=redirected,
            stderr=subprocess.STDOUT,
            env=os.environ | {"PYTHONUTF8": "0", "PYTHONIOENCODING": "cp1254:strict"},
            timeout=10,
            check=False,
        )
    assert result.returncode == status
    assert log.read_text(encoding="utf-8").splitlines() == ["✓ Initialized", "Türkçe"]
    assert (tmp_path / "console.log").read_bytes() == b""


def test_broken_log_does_not_interrupt_child(tmp_path):
    class BrokenLog:
        def write(self, chunk):
            raise OSError("log sink disconnected")

    marker = tmp_path / "finished"
    command = (
        "import pathlib,sys; print('x'*2000000); pathlib.Path(sys.argv[1]).touch(); sys.exit(8)"
    )
    result = run([sys.executable, "-c", command, str(marker)], cast(BinaryIO, BrokenLog()))
    assert result == 8 and marker.is_file()
