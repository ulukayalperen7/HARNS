"""Weekday analysis CLI wires pinned requests through the lifecycle and one JSON view."""

import argparse
import json
import sys
import webbrowser
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any, cast
from uuid import UUID, uuid4

import pytest

from harns.analytics.weekday import WeekdayConfig
from harns.application.research import ResearchRepository
from harns.application.scenario_recipes import ScenarioLifecycleRepository
from harns.application.snapshots import ArtifactStore
from harns.interfaces.weekday_analysis import run_analysis

_FAKE_ARTIFACTS = cast("ArtifactStore", object())
_FAKE_RESEARCH = cast("ResearchRepository", object())
_FAKE_LIFECYCLE = cast("ScenarioLifecycleRepository", object())


@pytest.mark.parametrize("command", ["analyze-weekday", "inspect-weekday"])
def test_main_routes_registered_weekday_commands(
    monkeypatch: pytest.MonkeyPatch, command: str, tmp_path: Path
) -> None:
    import harns.interfaces.research as research_cli
    from harns.interfaces.cli import main

    seen = []

    def run(arguments: argparse.Namespace) -> int:
        seen.append(arguments.command)
        return 1

    monkeypatch.setattr(research_cli, "run_command", run)
    argv = [command, "--artifacts", str(tmp_path)]
    if command == "inspect-weekday":
        argv.extend(["--run-id", str(uuid4())])
    else:
        argv.extend(
            [
                "--snapshot",
                str(uuid4()),
                "--attempt-id",
                str(uuid4()),
                "--start",
                "2024-01-01",
                "--split",
                "2026-01-01",
                "--as-of",
                "2026-09-10",
                "--per-side-cost-bps",
                "12.5",
            ]
        )
    assert main(argv) == 1 and seen == [command]


def _install_fakes(
    monkeypatch: pytest.MonkeyPatch,
    *,
    state: str = "HUMAN_REVIEW_PENDING",
    assessment: str | None = "INCONCLUSIVE",
) -> tuple[list[tuple[Any, ...]], UUID, object]:
    calls: list[tuple[Any, ...]] = []
    run_id = uuid4()
    sentinel_calendar = object()

    class FakeRequest:
        def __init__(
            self, snapshot_id: UUID, config: WeekdayConfig, descriptive: bool = False
        ) -> None:
            self.snapshot_id = snapshot_id
            self.config = config
            self.descriptive = descriptive
            calls.append(("request", snapshot_id, config, descriptive))

    def fake_start(
        attempt_id: UUID,
        request: FakeRequest,
        artifacts: object,
        research: object,
        lifecycle: object,
        *,
        calendar: object,
    ) -> SimpleNamespace:
        calls.append(("start", attempt_id, request, artifacts, research, lifecycle, calendar))
        return SimpleNamespace(run_id=run_id, state=state, assessment=assessment)

    def fake_inspect(
        run_id_arg: UUID,
        artifacts: object,
        research: object,
        lifecycle: object,
        *,
        calendar: object,
    ) -> dict[str, Any]:
        calls.append(("inspect", run_id_arg, artifacts, research, lifecycle, calendar))
        return {
            "run": {"run_id": str(run_id_arg), "state": state, "assessment": assessment},
            "verification_scope": "lifecycle_integrity_not_financial_truth",
        }

    def fake_render(view: dict[str, Any]) -> str:
        calls.append(("render", view))
        return "<html>weekday-report</html>"

    requests_mod = ModuleType("harns.application.weekday_requests")
    requests_mod.WeekdayRequest = FakeRequest  # type: ignore[attr-defined]
    analysis_mod = ModuleType("harns.application.weekday_analysis")
    analysis_mod.start_weekday_analysis = fake_start  # type: ignore[attr-defined]
    analysis_mod.inspect_weekday_analysis = fake_inspect  # type: ignore[attr-defined]
    report_mod = ModuleType("harns.interfaces.weekday_report")
    report_mod.render_weekday_report = fake_render  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "harns.application.weekday_requests", requests_mod)
    monkeypatch.setitem(sys.modules, "harns.application.weekday_analysis", analysis_mod)
    monkeypatch.setitem(sys.modules, "harns.interfaces.weekday_report", report_mod)

    import harns.interfaces.weekday_analysis as composition

    monkeypatch.setattr(composition, "bist_calendar", lambda: sentinel_calendar)

    return calls, run_id, sentinel_calendar


def _analyze_args(**overrides: object) -> argparse.Namespace:
    base: dict[str, object] = dict(
        command="analyze-weekday",
        snapshot=uuid4(),
        start=date(2024, 1, 1),
        split=date(2024, 6, 1),
        as_of=date(2024, 12, 31),
        per_side_cost_bps=Decimal("5"),
        descriptive=False,
        attempt_id=None,
        output=None,
    )
    base.update(overrides)
    return argparse.Namespace(**base)


def test_analyze_weekday_starts_then_inspects_and_prints_one_view(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls, run_id, calendar = _install_fakes(monkeypatch)

    args = _analyze_args()
    assert (
        run_analysis(
            args, artifacts=_FAKE_ARTIFACTS, research=_FAKE_RESEARCH, lifecycle=_FAKE_LIFECYCLE
        )
        == 0
    )

    assert [call[0] for call in calls] == ["request", "start", "inspect"]
    request_call = calls[0]
    assert request_call[1] is not None
    start_call = calls[1]
    assert start_call[5] is _FAKE_LIFECYCLE
    assert start_call[6] is calendar
    assert calls[2][1] == run_id

    output = capsys.readouterr().out
    view = json.loads(output)
    assert view["run"]["state"] == "HUMAN_REVIEW_PENDING"
    assert view["run"]["assessment"] == "INCONCLUSIVE"


def test_weekday_config_is_built_from_arguments(monkeypatch: pytest.MonkeyPatch) -> None:
    calls, *_ = _install_fakes(monkeypatch)
    args = _analyze_args()

    run_analysis(
        args, artifacts=_FAKE_ARTIFACTS, research=_FAKE_RESEARCH, lifecycle=_FAKE_LIFECYCLE
    )

    config = calls[0][2]
    assert isinstance(config, WeekdayConfig)
    assert config.start == args.start
    assert config.split == args.split
    assert config.as_of == args.as_of
    assert config.per_side_cost_bps == args.per_side_cost_bps


def test_descriptive_and_attempt_id_are_forwarded(monkeypatch: pytest.MonkeyPatch) -> None:
    calls, *_ = _install_fakes(monkeypatch)
    attempt = uuid4()
    args = _analyze_args(descriptive=True, attempt_id=attempt)

    run_analysis(
        args, artifacts=_FAKE_ARTIFACTS, research=_FAKE_RESEARCH, lifecycle=_FAKE_LIFECYCLE
    )

    assert calls[0][3] is True
    assert calls[1][1] == attempt


def test_attempt_id_generated_when_omitted(monkeypatch: pytest.MonkeyPatch) -> None:
    calls, *_ = _install_fakes(monkeypatch)
    run_analysis(
        _analyze_args(),
        artifacts=_FAKE_ARTIFACTS,
        research=_FAKE_RESEARCH,
        lifecycle=_FAKE_LIFECYCLE,
    )
    assert isinstance(calls[1][1], UUID)


def test_output_path_is_not_part_of_request_identity(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls, *_ = _install_fakes(monkeypatch)
    run_analysis(
        _analyze_args(output=tmp_path / "report.html"),
        artifacts=_FAKE_ARTIFACTS,
        research=_FAKE_RESEARCH,
        lifecycle=_FAKE_LIFECYCLE,
    )
    request_call = calls[0]
    assert len(request_call) == 4
    assert request_call[1] is not None


@pytest.mark.parametrize(
    "state,assessment,code",
    [
        ("HUMAN_REVIEW_PENDING", "INCONCLUSIVE", 0),
        ("HUMAN_REVIEW_PENDING", "BLOCKED_BY_DATA_QUALITY", 1),
        ("CANCELLED", None, 1),
        ("FAILED", None, 2),
        ("ANALYSIS_EXECUTED", None, 2),
    ],
)
def test_analyze_outcome_codes(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    state: str,
    assessment: str | None,
    code: int,
) -> None:
    _install_fakes(monkeypatch, state=state, assessment=assessment)
    assert run_analysis(_analyze_args(), _FAKE_ARTIFACTS, _FAKE_RESEARCH, _FAKE_LIFECYCLE) == code
    capsys.readouterr()


def test_inspect_weekday_inspects_only_with_run_id(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls, _, calendar = _install_fakes(monkeypatch)
    target = uuid4()
    args = argparse.Namespace(command="inspect-weekday", run_id=target, output=None)

    assert run_analysis(args, _FAKE_ARTIFACTS, _FAKE_RESEARCH, _FAKE_LIFECYCLE) == 0

    assert [call[0] for call in calls] == ["inspect"]
    assert calls[0][1] == target
    assert calls[0][4] is _FAKE_LIFECYCLE
    assert calls[0][5] is calendar
    view = json.loads(capsys.readouterr().out)
    assert view["run"]["state"] == "HUMAN_REVIEW_PENDING"


@pytest.mark.parametrize(
    "state,assessment,code",
    [
        ("HUMAN_REVIEW_PENDING", "INCONCLUSIVE", 0),
        ("HUMAN_REVIEW_PENDING", "BLOCKED_BY_DATA_QUALITY", 1),
        ("CANCELLED", None, 1),
        ("FAILED", None, 2),
    ],
)
def test_inspect_outcome_uses_same_codes_from_view(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    state: str,
    assessment: str | None,
    code: int,
) -> None:
    _install_fakes(monkeypatch, state=state, assessment=assessment)
    args = argparse.Namespace(command="inspect-weekday", run_id=uuid4(), output=None)
    assert run_analysis(args, _FAKE_ARTIFACTS, _FAKE_RESEARCH, _FAKE_LIFECYCLE) == code
    capsys.readouterr()


def test_html_output_written_utf8_in_existing_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    calls, *_ = _install_fakes(monkeypatch)
    out = tmp_path / "report.html"

    assert (
        run_analysis(_analyze_args(output=out), _FAKE_ARTIFACTS, _FAKE_RESEARCH, _FAKE_LIFECYCLE)
        == 0
    )

    assert out.exists()
    assert out.read_text(encoding="utf-8") == "<html>weekday-report</html>"
    render_call = calls[-1]
    assert render_call[0] == "render"
    assert render_call[1]["run"]["state"] == "HUMAN_REVIEW_PENDING"
    json.loads(capsys.readouterr().out)


def test_html_refuses_overwrite_preserves_content_and_does_not_rerun_analysis(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    calls, *_ = _install_fakes(monkeypatch)
    out = tmp_path / "report.html"
    out.write_text("existing-content", encoding="utf-8")

    with pytest.raises(FileExistsError):
        run_analysis(_analyze_args(output=out), _FAKE_ARTIFACTS, _FAKE_RESEARCH, _FAKE_LIFECYCLE)

    assert out.read_text(encoding="utf-8") == "existing-content"
    assert sum(1 for call in calls if call[0] == "start") == 1
    assert capsys.readouterr().out == ""


def test_inspect_error_propagates_without_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    calls, *_ = _install_fakes(monkeypatch)
    failure = ValueError("weekday unavailable")
    analysis_mod = sys.modules["harns.application.weekday_analysis"]

    def failing_inspect(
        run_id_arg: UUID,
        artifacts: object,
        research: object,
        lifecycle: object,
        *,
        calendar: object,
    ) -> None:
        calls.append(("inspect", run_id_arg))
        raise failure

    monkeypatch.setattr(analysis_mod, "inspect_weekday_analysis", failing_inspect)
    args = argparse.Namespace(command="inspect-weekday", run_id=uuid4(), output=None)
    with pytest.raises(ValueError, match="weekday unavailable"):
        run_analysis(args, _FAKE_ARTIFACTS, _FAKE_RESEARCH, _FAKE_LIFECYCLE)
    assert [call[0] for call in calls] == ["inspect"]


def test_no_browser_is_opened(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    opened: list[tuple[Any, ...]] = []
    monkeypatch.setattr(webbrowser, "open", lambda *args, **kwargs: opened.append(args))
    _install_fakes(monkeypatch)
    run_analysis(
        _analyze_args(output=tmp_path / "report.html"),
        _FAKE_ARTIFACTS,
        _FAKE_RESEARCH,
        _FAKE_LIFECYCLE,
    )
    assert opened == []
