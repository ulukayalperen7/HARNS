"""Bounded local context ingestion with explicit unverified source declarations."""

import json
from pathlib import Path

import pytest

from harns.interfaces.cli import main


@pytest.mark.parametrize(
    "kind,payload",
    [
        ("news", b"Authored financial source claim; no verified figures supplied."),
        ("speech", b"WEBVTT\n\n00:00:01.000 --> 00:00:03.000\nAuthored financial commentary.\n"),
    ],
)
def test_context_cli_retains_literal_source_without_instructor_approval(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    kind: str,
    payload: bytes,
) -> None:
    source = tmp_path / "source.txt"
    source.write_bytes(payload)
    args = [
        "import-context",
        "--input",
        str(source),
        "--kind",
        kind,
        "--source-url",
        "https://example.invalid/source",
        "--title",
        "Authored source",
        "--published-at",
        "2026-09-10T12:00:00+03:00",
        "--retrieved-at",
        "2026-11-19T12:00:00Z",
        "--artifacts",
        str(tmp_path / "objects"),
    ]
    assert main(args) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["approval_status"] == "unverified"
    assert output["point_in_time_eligible"] is False and output["item_count"] == 1
    assert str(source) not in json.dumps(output)
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out) == output
    source.unlink()
    assert main(args) == 2
    failed = capsys.readouterr().out
    assert json.loads(failed)["error"] == "context_import_failed"
    assert str(source) not in failed


def test_context_cli_rejects_future_publication_without_traceback(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = tmp_path / "private-source.txt"
    source.write_bytes(b"Authored claim")
    assert (
        main(
            [
                "import-context",
                "--input",
                str(source),
                "--kind",
                "news",
                "--source-url",
                "https://example.invalid/source",
                "--title",
                "Authored",
                "--published-at",
                "2026-11-20T12:00:00Z",
                "--retrieved-at",
                "2026-11-19T12:00:00Z",
                "--artifacts",
                str(tmp_path / "objects"),
            ]
        )
        == 2
    )
    assert "private-source" not in capsys.readouterr().out


def test_malformed_duration_is_an_argument_error_without_traceback(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = tmp_path / "source.vtt"
    path.write_bytes(b"WEBVTT\n\n00:01.000 --> 00:02.000\nAuthored")
    with pytest.raises(SystemExit) as error:
        main(
            [
                "import-context",
                "--input",
                str(path),
                "--kind",
                "speech",
                "--source-url",
                "https://example.org/speech",
                "--title",
                "Authored",
                "--media-duration-seconds",
                "private-malformed-value",
                "--artifacts",
                str(tmp_path),
            ]
        )
    assert error.value.code == 2
    output = capsys.readouterr()
    assert "Traceback" not in output.err and "private-malformed-value" not in output.err


def test_many_unclosed_markup_openers_are_processed_with_bounded_work(tmp_path: Path) -> None:
    import subprocess
    import sys

    path = tmp_path / "source.txt"
    path.write_bytes(b"<a" * 200000)
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-m",
            "harns",
            "import-context",
            "--input",
            str(path),
            "--kind",
            "news",
            "--source-url",
            "https://example.org/news",
            "--title",
            "Authored",
            "--artifacts",
            str(tmp_path / "objects"),
        ],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    assert result.returncode == 0, result.stderr
