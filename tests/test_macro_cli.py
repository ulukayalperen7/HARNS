"""Offline macro capture import and source-safe operational failures."""

import json
from pathlib import Path

import pytest

from harns.interfaces.cli import main
from tests.test_cbrt import bulletin


def test_import_command_preserves_fx_units_without_database(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("HARNS_DATABASE_URL", "unused-private-connection")
    source = tmp_path / "private-fx.xml"
    source.write_bytes(bulletin())
    args = [
        "import-cbrt-fx",
        "--input",
        str(source),
        "--date",
        "2026-09-10",
        "--retrieved-at",
        "2026-11-19T12:00:00+03:00",
        "--artifacts",
        str(tmp_path / "objects"),
    ]
    assert main(args) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["report"]["dataset"]["quotes"][0]["forex_buying"] == "2.1000"
    assert output["report"]["rate_unit"] == "TRY_per_source_unit"
    assert output["report"]["known_at"] is None
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out) == output
    source.unlink()
    assert main(args) == 2
    failed = capsys.readouterr().out
    assert json.loads(failed)["error"] == "macro_import_failed"
    assert "private-fx" not in failed and "unused-private" not in failed


@pytest.mark.parametrize("case", ["large", "wrong_date", "naive", "charset"])
def test_macro_import_rejects_oversize_or_invalid_metadata(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    case: str,
) -> None:
    source = tmp_path / "private-source.xml"
    source.write_bytes(bulletin())
    if case == "charset":
        source.write_bytes(bulletin().replace(b'encoding="UTF-8"', b'encoding="unknown-charset"'))
    if case == "large":
        with source.open("wb") as stream:
            stream.truncate(2 * 1024 * 1024 + 1)
    args = [
        "import-cbrt-fx",
        "--input",
        str(source),
        "--date",
        "2026-09-11" if case == "wrong_date" else "2026-09-10",
        "--retrieved-at",
        "2026-11-19T12:00:00" if case == "naive" else "2026-11-19T12:00:00Z",
        "--artifacts",
        str(tmp_path / "objects"),
    ]
    assert main(args) == 2
    assert "private-source" not in capsys.readouterr().out
