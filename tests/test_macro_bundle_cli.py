"""Local macro composition accepts only bounded artifact references."""

import json
from dataclasses import asdict
from pathlib import Path

import pytest

from harns.interfaces.cli import main
from tests.test_macro_bundle import fixture


@pytest.mark.parametrize("has_cpi", [True, False])
def test_macro_bundle_cli_emits_only_bounded_components(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], has_cpi: bool
) -> None:
    store, refs = fixture(tmp_path / "artifacts", has_cpi=has_cpi)
    args = ["macro-bundle", "--max-fx-age-days", "3", "--artifacts", str(store.root)]
    for name, ref in zip(("fx", "policy", "inflation"), refs, strict=True):
        path = tmp_path / (name + ".json")
        path.write_text(json.dumps(asdict(ref)))
        args += ["--" + name + "-ref", str(path)]
    assert main(args) == (0 if has_cpi else 1)
    output = json.loads(capsys.readouterr().out)
    assert output["publication"]["available_count"] == (5 if has_cpi else 4)
    assert "observations" not in output and "series" not in output
    assert len(output["components"]) == 5


def test_macro_bundle_cli_sanitizes_bad_reference(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "private.json"
    path.write_text('{"private":"source-secret"}')
    assert (
        main(
            [
                "macro-bundle",
                "--fx-ref",
                str(path),
                "--policy-ref",
                str(path),
                "--inflation-ref",
                str(path),
                "--max-fx-age-days",
                "3",
                "--artifacts",
                str(tmp_path / "objects"),
            ]
        )
        == 2
    )
    assert json.loads(capsys.readouterr().out) == {
        "error": "macro_bundle_failed",
        "category": "ValueError",
    }
