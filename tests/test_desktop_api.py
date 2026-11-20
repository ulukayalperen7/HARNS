"""The native bridge exercises stored research without network or server databases."""

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest

from harns.application import local_chat
from harns.application.acquisition import acquire
from harns.application.lifecycle import HarnessPolicy, HarnessRun
from harns.application.technical_requests import TechnicalRequest
from harns.application.weekday_requests import WeekdayRequest
from harns.data.providers import ProviderError
from harns.interfaces import desktop_api
from harns.interfaces.desktop_api import DesktopAPI
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_research import SQLiteResearchStore
from tests import test_local_chat, test_local_chat_streaming
from tests.test_acquisition import Simulator, setup
from tests.test_local_chat import response
from tests.test_local_chat_streaming import chunk
from tests.test_technical_requests import config as technical_config
from tests.test_weekday_research import inputs

# Reuse the real loopback chat fixtures without redefining them here.
server = test_local_chat.server
stream_server = test_local_chat_streaming.stream_server


@pytest.fixture(autouse=True)
def forbid_postgres(monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("desktop must never connect to PostgreSQL")

    monkeypatch.setattr(psycopg, "connect", forbidden)
    monkeypatch.setenv("HARNS_DATABASE_URL", "postgresql://must-not-connect/private")
    monkeypatch.setattr(desktop_api, "acquire_selected_price", forbidden)


def test_empty_workspace_and_private_services(tmp_path: Path) -> None:
    api = DesktopAPI(tmp_path / "new-workspace")
    assert api.get_workspace() == {
        "ok": True,
        "data": {
            "snapshots": [],
            "studies": [],
            "runs": [],
            "runtime": {"local": True, "model_connected": False},
        },
    }
    assert (tmp_path / "new-workspace" / "harns.sqlite").is_file()
    assert (tmp_path / "new-workspace" / "artifacts").is_dir()
    assert {name for name in dir(api) if not name.startswith("_")} == {
        "get_workspace",
        "start_weekday",
        "start_technical",
        "get_chat_status",
        "get_client_config",
        "chat",
        "start_chat_stream",
        "read_chat_stream",
        "cancel_chat_stream",
        "start_local_model",
        "capture_prices",
        "inspect_run",
        "review_scenario",
        "quarantine_prices",
    }
    assert all(name.startswith("_") for name in vars(api))


def weekday_payload(tmp_path: Path) -> dict[str, Any]:
    _, memory, snapshot, config = inputs(tmp_path / "artifacts")
    repository = SQLiteResearchStore(tmp_path / "harns.sqlite")
    repository.migrate()
    for record in memory.records.values():
        repository.publish(record)
    return {
        "attempt_id": str(uuid4()),
        "request": WeekdayRequest(snapshot.snapshot_id, config, True).to_dict(),
    }


def test_real_start_retry_inspection_and_catalog(tmp_path: Path) -> None:
    payload = weekday_payload(tmp_path)
    api = DesktopAPI(tmp_path)
    first = api.start_weekday(payload)
    assert first["ok"], first
    view = first["data"]["view"]
    run_id = view["run"]["run_id"]
    assert view["result"]["measurements"]["summaries"][0]["mean_return"] == "0.0625"
    assert first["data"]["events"][-1]["after"]["state"] == "HUMAN_REVIEW_PENDING"
    assert api.inspect_run(run_id) == first
    assert "<!doctype html>" in first["data"]["report_html"].lower()
    before = sorted((tmp_path / "artifacts").iterdir())
    assert api.start_weekday(payload) == first
    assert DesktopAPI(tmp_path).inspect_run(run_id) == first
    assert sorted((tmp_path / "artifacts").iterdir()) == before
    workspace = api.get_workspace()["data"]
    assert len(workspace["snapshots"]) == len(workspace["runs"]) == 1
    assert workspace["runs"][0]["run_id"] == run_id
    assert workspace["runs"][0]["state"] == "HUMAN_REVIEW_PENDING"
    assert api.inspect_run(str(uuid4()))["error"]["code"] == "not_found"
    payload["request"]["descriptive"] = False
    assert api.start_weekday(payload)["error"]["code"] == "conflict"


def test_strict_request_returns_application_quality_block(tmp_path: Path) -> None:
    payload = weekday_payload(tmp_path)
    payload["request"]["descriptive"] = False
    response = DesktopAPI(tmp_path).start_weekday(payload)
    assert response["ok"]
    assert response["data"]["view"]["result"]["measurements"] is None
    assert response["data"]["view"]["run"]["assessment"] == "BLOCKED_BY_DATA_QUALITY"


@pytest.mark.parametrize(
    "value",
    [
        None,
        [],
        {},
        "{}",
        {"unknown": True},
        {"attempt_id": str(uuid4()), "request": {}, "role": "human"},
    ],
)
def test_invalid_start_payloads(tmp_path: Path, value: object) -> None:
    assert DesktopAPI(tmp_path).start_weekday(value)["error"]["code"] == "invalid_request"


@pytest.mark.parametrize(
    "field,value",
    [
        ("descriptive", 1),
        ("descriptive", "false"),
        ("descriptive", None),
        ("snapshot_id", "00000000-0000-0000-0000-000000000000"),
        ("snapshot_id", "not-a-uuid"),
        ("extra", True),
    ],
)
def test_invalid_weekday_request_fields(tmp_path: Path, field: str, value: object) -> None:
    payload = weekday_payload(tmp_path)
    payload["request"][field] = value
    assert DesktopAPI(tmp_path).start_weekday(payload)["error"]["code"] == "invalid_request"


@pytest.mark.parametrize("cost", ["NaN", "Infinity", "-Infinity", 1, float("nan"), None])
def test_nonfinite_or_nonstring_costs(tmp_path: Path, cost: object) -> None:
    payload = weekday_payload(tmp_path)
    payload["request"]["parameters"]["per_side_cost_bps"] = cost
    assert DesktopAPI(tmp_path).start_weekday(payload)["error"]["code"] == "invalid_request"


@pytest.mark.parametrize(
    "value", [None, 1, {}, "bad", "0" * 65537, "00000000-0000-0000-0000-000000000000"]
)
def test_invalid_inspection_identifier(tmp_path: Path, value: object) -> None:
    assert DesktopAPI(tmp_path).inspect_run(value)["error"]["code"] == "invalid_request"


def capture_payload() -> dict[str, str]:
    return {
        "attempt_id": str(uuid4()),
        "symbol": "SYN.IS",
        "start": "2026-11-01",
        "end": "2026-11-04",
    }


def patch_capture(monkeypatch: pytest.MonkeyPatch, *, rejected: bool = False) -> list[int]:
    calls = []
    registry, request = setup()

    class Prices(Simulator):
        def fetch(self, *args: Any, **kwargs: Any) -> Any:
            capture = super().fetch(*args, **kwargs)
            return replace(capture, payload=capture.payload.replace(b'"Open": 10', b'"Open": null'))

    def acquisition(symbol: str, start: Any, end: Any, *, calendar: Any) -> Any:
        assert (symbol, start, end) == ("SYN.IS", request.start, request.end)
        calls.append(1)
        result = acquire(
            registry, request, (Prices() if rejected else Simulator(),), calendar=calendar
        )
        return request.instrument_id, result

    monkeypatch.setattr(desktop_api, "acquire_selected_price", acquisition)
    return calls


@pytest.mark.parametrize("rejected", [False, True])
def test_capture_publication_retry_conflict(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, rejected: bool
) -> None:
    calls = patch_capture(monkeypatch, rejected=rejected)
    api, payload = DesktopAPI(tmp_path), capture_payload()
    response = api.capture_prices(payload)
    assert response["ok"], response
    snapshot = response["data"]["snapshot"]
    assert snapshot["rejected"] is rejected
    assert snapshot["row_count"] == (0 if rejected else 1)
    assert DesktopAPI(tmp_path).capture_prices(payload) == response
    assert len(calls) == 1
    assert api.get_workspace()["data"]["snapshots"] == [snapshot]
    for field, value in (("symbol", "OTHER.IS"), ("start", "2026-11-02"), ("end", "2026-11-05")):
        changed = payload | {field: value}
        assert api.capture_prices(changed)["error"]["code"] == "conflict"
    assert len(calls) == 1


@pytest.mark.parametrize(
    "field,value",
    [
        ("symbol", "syn.IS"),
        ("symbol", "^XU100"),
        ("symbol", "../../secret"),
        ("symbol", "A.IS"),
        ("symbol", "LONGERTHANTWELVE.IS"),
        ("start", "2026-1101"),
        ("start", "2026-11-04"),
        ("start", "2023-01-01"),
        ("end", "2026-11-01"),
        ("end", "2099-01-01"),
        ("attempt_id", "00000000-0000-0000-0000-000000000000"),
        ("attempt_id", "bad"),
        ("unknown", "value"),
        ("symbol", None),
    ],
)
def test_invalid_capture_payload(tmp_path: Path, field: str, value: object) -> None:
    payload: dict[str, object] = dict(capture_payload())
    payload[field] = value
    assert DesktopAPI(tmp_path).capture_prices(payload)["error"]["code"] == "invalid_request"


def test_payload_bounds_and_non_json(tmp_path: Path) -> None:
    api = DesktopAPI(tmp_path)
    for value in ({"padding": "x" * 65536}, {"bad": object()}, {1: "bad"}, {"bad": ()}):
        assert api.start_weekday(value)["error"]["code"] == "invalid_request"
        assert api.capture_prices(value)["error"]["code"] == "invalid_request"


def test_provider_and_internal_failures_are_sanitized(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = DesktopAPI(tmp_path)
    for error in (
        ProviderError("SQL SELECT password /private/path", retryable=True),
        OSError("SQL SELECT password /private/path"),
    ):

        def failed(*args: Any, failure: Exception = error, **kwargs: Any) -> Any:
            raise failure

        monkeypatch.setattr(desktop_api, "acquire_selected_price", failed)
        response = api.capture_prices(capture_payload())
        assert not response["ok"]
        assert response["error"]["code"] == (
            "provider_error" if isinstance(error, ProviderError) else "workspace_error"
        )
        assert "SELECT" not in json.dumps(response) and "/private" not in json.dumps(response)
    registry, request = setup()
    failure = acquire(registry, request, (Simulator(failure=True),), backoff=0)
    monkeypatch.setattr(desktop_api, "acquire_selected_price", lambda *a, **k: (None, failure))
    assert api.capture_prices(capture_payload())["error"]["code"] == "provider_error"
    assert api.get_workspace()["data"]["snapshots"] == []


def test_catalog_is_bounded_newest_first_and_filters_other_workflows(tmp_path: Path) -> None:
    _, _, source, _ = inputs(tmp_path / "artifacts")
    api = DesktopAPI(tmp_path)
    research = SQLiteResearchStore(tmp_path / "harns.sqlite")
    lifecycle = SQLiteLifecycleStore(tmp_path / "harns.sqlite")
    created = datetime(2026, 11, 1, tzinfo=UTC)
    expected_snapshots: list[str] = []
    expected_runs: list[str] = []
    for number in range(102):
        at = created + timedelta(seconds=number)
        details = json.loads(source.details_json) | {"fetched_at": at.isoformat()}
        snapshot = replace(
            source, snapshot_id=uuid4(), attempt_id=uuid4(), details_json=json.dumps(details)
        )
        research.publish(snapshot)
        run = HarnessRun(
            uuid4(),
            uuid4(),
            source.capture,
            HarnessPolicy("weekday_analysis", "1", True, False),
            at,
        )
        lifecycle.create(run)
        expected_snapshots.insert(0, str(snapshot.snapshot_id))
        expected_runs.insert(0, str(run.run_id))
    other = replace(
        source,
        snapshot_id=uuid4(),
        attempt_id=uuid4(),
        details_json=json.dumps(json.loads(source.details_json) | {"dataset_type": "other"}),
    )
    research.publish(other)
    lifecycle.create(
        HarnessRun(
            uuid4(),
            uuid4(),
            source.capture,
            HarnessPolicy("other", "1", True, False),
            created + timedelta(days=1),
        )
    )
    workspace = api.get_workspace()["data"]
    assert [item["snapshot_id"] for item in workspace["snapshots"]] == expected_snapshots[:100]
    assert [item["run_id"] for item in workspace["runs"]] == expected_runs[:100]


@pytest.mark.parametrize(
    "kind", ["catch-up", "weekday", "technical-events", "disclosure-reaction", "fx-stock"]
)
@pytest.mark.parametrize("descriptive", [False, True])
def test_saved_scenario_reviews_and_verified_history(
    tmp_path: Path, kind: str, descriptive: bool
) -> None:
    from tests.test_scenario_sources import source as make_source

    _, memory, source, cutoff = make_source(tmp_path / "artifacts", kind, descriptive)
    api = DesktopAPI(tmp_path)
    repository = SQLiteResearchStore(tmp_path / "harns.sqlite")
    for snapshot in memory.records.values():
        repository.publish(snapshot)
    for record in memory.runs.values():
        repository.save_run(record)
    studies = api.get_workspace()["data"]["studies"]
    assert len(studies) == 1
    assert studies[0]["run_id"] == str(source.run_id)
    assert studies[0]["kind"] == kind
    assert studies[0]["as_of"] == cutoff.isoformat()
    payload = {
        "attempt_id": str(uuid4()),
        "source_run_id": str(source.run_id),
        "kind": kind,
        "as_of": cutoff.isoformat(),
        "descriptive": descriptive,
    }
    response = api.review_scenario(payload)
    assert response["ok"], response
    data = response["data"]
    assert data["view"]["request"] == {k: v for k, v in payload.items() if k != "attempt_id"}
    assert data["view"]["result"]["workflow"]
    assert data["events"][-1]["after"]["state"] == "HUMAN_REVIEW_PENDING"
    run_id = data["view"]["run"]["run_id"]
    assert "<!doctype html>" in data["report_html"].lower()
    files = sorted((tmp_path / "artifacts").iterdir())
    assert api.review_scenario(payload) == response
    assert DesktopAPI(tmp_path).inspect_run(run_id) == response
    assert sorted((tmp_path / "artifacts").iterdir()) == files
    assert repository.get_run(source.run_id) == source
    assert api.get_workspace()["data"]["runs"][0]["kind"] == kind
    wrong = payload | {"descriptive": not descriptive}
    assert not api.review_scenario(wrong)["ok"]


@pytest.mark.parametrize(
    "value", [None, {}, [], {"kind": "shell"}, {"padding": "x" * 65536}, {"bad": object()}]
)
def test_review_and_quarantine_reject_unbounded_or_malformed_payloads(
    tmp_path: Path, value: object
) -> None:
    api = DesktopAPI(tmp_path)
    assert api.review_scenario(value)["error"]["code"] == "invalid_request"
    assert api.quarantine_prices(value)["error"]["code"] == "invalid_request"


def test_explicit_quarantine_preserves_parent_and_idempotency(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    patch_capture(monkeypatch, rejected=True)
    api = DesktopAPI(tmp_path)
    parent = api.capture_prices(capture_payload())["data"]["snapshot"]
    assert parent["quarantine_available"] and parent["rejected"]
    assert any(d["code"] == "missing_ohlc" for d in parent["diagnostics"])
    assert len(api.get_workspace()["data"]["snapshots"]) == 1
    payload = {"attempt_id": str(uuid4()), "snapshot_id": parent["snapshot_id"]}
    response = api.quarantine_prices(payload)
    # The all-missing fixture cannot be promoted into an invented usable series.
    assert not response["ok"]
    assert api.get_workspace()["data"]["snapshots"] == [parent]

    from tests.test_quarantine import parent_snapshot

    _, memory, rejected = parent_snapshot(tmp_path / "artifacts")
    repository = SQLiteResearchStore(tmp_path / "harns.sqlite")
    for snapshot in memory.records.values():
        repository.publish(snapshot)
    payload = {"attempt_id": str(uuid4()), "snapshot_id": str(rejected.snapshot_id)}
    response = api.quarantine_prices(payload)
    assert response["ok"], response
    child = response["data"]["snapshot"]
    assert child["parent_snapshot_id"] == str(rejected.snapshot_id)
    assert not child["rejected"] and not child["quarantine_available"]
    assert any(item["code"] == "missing_ohlc_quarantined" for item in child["diagnostics"])
    assert DesktopAPI(tmp_path).quarantine_prices(payload) == response
    assert repository.get_snapshot(rejected.snapshot_id) == rejected
    assert not api.quarantine_prices(payload | {"snapshot_id": child["snapshot_id"]})["ok"]


def test_report_escapes_source_text_and_unsupported_runs_are_not_dispatched(tmp_path: Path) -> None:
    from harns.interfaces.desktop_reports import render_scenario_report

    html = render_scenario_report(
        {
            "request": {"kind": "<script>x</script>", "source_run_id": "source", "as_of": "date"},
            "run": {"run_id": "id", "state": "FAILED", "assessment": None},
            "verification_scope": "diagnostics",
            "result": None,
            "transcript": {"error": "<script>private</script>"},
        }
    )
    assert "<script>" not in html and "&lt;script&gt;" in html
    api = DesktopAPI(tmp_path)
    lifecycle = SQLiteLifecycleStore(tmp_path / "harns.sqlite")
    _, _, source, _ = inputs(tmp_path / "artifacts")
    run = HarnessRun(
        uuid4(),
        uuid4(),
        source.capture,
        HarnessPolicy("shell", "1", True, False),
        datetime.now(UTC),
    )
    lifecycle.create(run)
    assert api.inspect_run(str(run.run_id))["error"]["code"] == "invalid_request"
    assert api.inspect_run(str(uuid4()))["error"]["code"] == "not_found"


@pytest.mark.parametrize(
    "field,value",
    [
        ("descriptive", "false"),
        ("descriptive", 1),
        ("kind", "shell"),
        ("source_run_id", "00000000-0000-0000-0000-000000000000"),
        ("attempt_id", "bad"),
        ("as_of", "not-a-date"),
        ("role", "human"),
    ],
)
def test_invalid_review_fields_do_not_create_a_run(
    tmp_path: Path, field: str, value: object
) -> None:
    api = DesktopAPI(tmp_path)
    payload = {
        "attempt_id": str(uuid4()),
        "source_run_id": str(uuid4()),
        "kind": "weekday",
        "as_of": "2026-09-10",
        "descriptive": True,
    }
    assert api.review_scenario(payload | {field: value})["error"]["code"] == "invalid_request"
    assert api.get_workspace()["data"]["runs"] == []


def test_failed_reproduction_does_not_present_unverified_source_measurements(
    tmp_path: Path,
) -> None:
    from harns.application.snapshots import canonical_json
    from tests.test_scenario_sources import source as make_source

    store, memory, source, cutoff = make_source(tmp_path / "artifacts", "weekday", True)
    api = DesktopAPI(tmp_path)
    repository = SQLiteResearchStore(tmp_path / "harns.sqlite")
    for snapshot in memory.records.values():
        repository.publish(snapshot)
    report = json.loads(store.read(source.report))
    report["warnings"].append("UNVERIFIED_SOURCE_TEXT")
    forged = replace(source, report=store.put(canonical_json(report)))
    repository.save_run(forged)
    payload = {
        "attempt_id": str(uuid4()),
        "source_run_id": str(source.run_id),
        "kind": "weekday",
        "as_of": cutoff.isoformat(),
        "descriptive": True,
    }
    response = api.review_scenario(payload)
    assert response["ok"], response
    assert response["data"]["view"]["run"]["state"] == "FAILED"
    assert response["data"]["view"]["result"] is None
    assert "UNVERIFIED_SOURCE_TEXT" not in json.dumps(response)
    assert response["data"]["events"][-1]["command"]["target"] == "FAILED"
    assert api.inspect_run(response["data"]["view"]["run"]["run_id"]) == response


def test_study_catalog_bounds_and_unsupported_contracts(tmp_path: Path) -> None:
    from harns.application.snapshots import canonical_json
    from tests.test_scenario_sources import source as make_source

    store, memory, source, _ = make_source(tmp_path / "artifacts", "weekday", True)
    api = DesktopAPI(tmp_path)
    repository = SQLiteResearchStore(tmp_path / "harns.sqlite")
    for snapshot in memory.records.values():
        repository.publish(snapshot)
    report = json.loads(store.read(source.report))
    report["workflow_version"] = "unsupported"
    repository.save_run(replace(source, report=store.put(canonical_json(report))))
    assert api.get_workspace()["data"]["studies"] == []
    expected: list[str] = []
    for _ in range(102):
        record = replace(source, run_id=uuid4(), attempt_id=uuid4())
        repository.save_run(record)
        expected.insert(0, str(record.run_id))
    assert [item["run_id"] for item in api.get_workspace()["data"]["studies"]] == expected[:100]


def test_scenario_report_bounds_preview_and_retains_full_source_values() -> None:
    from harns.interfaces.desktop_reports import render_scenario_report

    view = {
        "request": {"kind": "weekday", "source_run_id": "source", "as_of": "2026-09-10"},
        "run": {"run_id": "run", "state": "HUMAN_REVIEW_PENDING", "assessment": "INCONCLUSIVE"},
        "verification_scope": "retained reproduction",
        "transcript": None,
        "result": {
            "parameters": {"start": "2024-01-01"},
            "measurements": {
                "events": [{"event": number, "value": "<script>"} for number in range(1000)]
            },
        },
    }
    html = render_scenario_report(view)
    assert "<dl>" in html and "<table>" in html and "<details>" in html
    assert html.count("<tr>") <= 41
    assert "999" in html and "Table preview is bounded" in html
    assert "<script>" not in html and "&lt;script&gt;" in html
    view["result"] = {"oversized": "x" * (16 * 1024 * 1024 + 1)}
    with pytest.raises(ValueError, match="size limit"):
        render_scenario_report(view)


@pytest.mark.parametrize("descriptive", [False, True])
def test_technical_origination_catalog_and_read_only_inspection(
    tmp_path: Path, descriptive: bool
) -> None:
    weekday = weekday_payload(tmp_path)
    request = TechnicalRequest(
        UUID(weekday["request"]["snapshot_id"]), technical_config(), descriptive
    )
    payload: dict[str, Any] = {"attempt_id": str(uuid4()), "request": request.to_dict()}
    api = DesktopAPI(tmp_path)
    result = api.start_technical(payload)
    assert result["ok"], result
    view = result["data"]["view"]
    assert view["run"]["policy"]["name"] == "technical_analysis"
    assert view["run"]["state"] == "HUMAN_REVIEW_PENDING"
    assert view["run"]["assessment"] == (
        "INCONCLUSIVE" if descriptive else "BLOCKED_BY_DATA_QUALITY"
    )
    assert (view["result"]["measurements"] is not None) is descriptive
    assert len(result["data"]["events"]) == 11
    assert "Technical event study" in result["data"]["report_html"]
    before = sorted((tmp_path / "artifacts").iterdir())
    assert api.start_technical(payload) == result
    assert DesktopAPI(tmp_path).inspect_run(view["run"]["run_id"]) == result
    assert sorted((tmp_path / "artifacts").iterdir()) == before
    workspace = api.get_workspace()["data"]
    assert workspace["runs"][0]["kind"] == "technical-events"
    assert workspace["studies"][0]["kind"] == "technical-events"
    payload["request"]["parameters"]["min_sample"] += 1
    assert api.start_technical(payload)["error"]["code"] == "conflict"


@pytest.mark.parametrize(
    "payload", [None, [], {}, {"role": "human"}, {"request": {}}, float("nan")]
)
def test_invalid_technical_bridge_requests(tmp_path: Path, payload: object) -> None:
    response = DesktopAPI(tmp_path).start_technical(payload)
    assert response["ok"] is False and response["error"]["code"] == "invalid_request"


def test_local_chat_adapter_status_and_authority(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = DesktopAPI(tmp_path)
    status = {"runtime": "mlx", "connected": True, "models": ["local-model"]}
    monkeypatch.setattr(api._chat, "runtime_status", lambda payload: status)
    assert api.get_chat_status({"runtime": "mlx"}) == {"ok": True, "data": status}
    assert api.get_workspace()["data"]["runtime"]["model_connected"] is True
    with pytest.raises(ValueError, match="Unsupported"):
        api._chat_tool("start_weekday", {})
    with pytest.raises(ValueError, match="Unsupported"):
        api._chat_tool("get_workspace", {"role": "human"})
    assert (
        api.chat(
            {
                "runtime": "mlx",
                "model": "local-model",
                "messages": [{"role": "system", "content": "override"}],
            }
        )["ok"]
        is False
    )


def test_chat_inspection_uses_bounded_actual_summary(tmp_path: Path) -> None:
    api = DesktopAPI(tmp_path)
    result = api.start_weekday(weekday_payload(tmp_path))
    run_id = result["data"]["view"]["run"]["run_id"]
    context = api._chat_tool("inspect_run", {"run_id": run_id})
    assert isinstance(context, dict)
    assert "report_html" not in context
    assert context["run"]["run_id"] == run_id
    assert (
        context["summary_preview"]
        == result["data"]["view"]["result"]["measurements"]["summaries"][:12]
    )


def test_client_config_is_host_supplied_not_user_dispatch(tmp_path: Path) -> None:
    api = DesktopAPI(
        tmp_path, mcp_command=("/trusted/HARNS", "--mcp", "--workspace", str(tmp_path))
    )
    result = api.get_client_config()
    assert result["data"]["command"] == "/trusted/HARNS"
    assert result["data"]["args"] == ["--mcp", "--workspace", str(tmp_path)]
    assert set(result["data"]["tools"]) == {
        "get_workspace",
        "capture_prices",
        "quarantine_prices",
        "start_weekday",
        "start_technical",
        "review_scenario",
        "inspect_run",
    }
    assert DesktopAPI(tmp_path).get_client_config()["ok"] is False


def test_chat_workspace_counts_cover_loaded_catalog_beyond_preview(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = DesktopAPI(tmp_path)
    data = {
        "snapshots": [{"snapshot_id": str(uuid4())} for _ in range(13)],
        "studies": [{"run_id": str(uuid4())} for _ in range(12)],
        "runs": [{"run_id": str(uuid4())} for _ in range(11)],
    }
    monkeypatch.setattr(api, "get_workspace", lambda: {"ok": True, "data": data})
    context = api._chat_tool("get_workspace", {})
    assert isinstance(context, dict)
    assert context["loaded_counts"] == {
        "price_snapshots": 13,
        "stored_calculations": 12,
        "harness_runs": 11,
    }
    assert len(context["snapshots"]) == len(context["studies"]) == len(context["runs"]) == 10


def test_native_chat_stream_drains_completed_result_without_research_writes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from threading import Event
    from time import monotonic

    api = DesktopAPI(tmp_path)
    before = api.get_workspace()
    identity = str(uuid4())

    def generate(payload: object, **kwargs: Any) -> dict[str, object]:
        kwargs["emit"]({"type": "delta", "text": "hello"})
        return {"message": "hello", "unverified": True}

    monkeypatch.setattr(api._chat, "chat", generate)
    assert api.start_chat_stream({"stream_id": identity, "request": {}}) == {
        "ok": True,
        "data": {"stream_id": identity},
    }
    events = []
    deadline = monotonic() + 2
    while monotonic() < deadline:
        result = api.read_chat_stream({"stream_id": identity})
        assert result["ok"]
        events.extend(result["data"]["events"])
        if not result["data"]["active"]:
            break
        Event().wait(0.005)
    assert events[-1] == {"type": "done", "result": {"message": "hello", "unverified": True}}
    assert api.read_chat_stream({"stream_id": str(uuid4())})["ok"] is False
    assert api.cancel_chat_stream({"stream_id": identity, "role": "human"})["ok"] is False
    assert api.get_workspace() == before
    api._chat_sessions.close()


@pytest.mark.parametrize(
    "payload",
    [
        None,
        {},
        {"stream_id": "not-an-id"},
        {"stream_id": str(uuid4()), "request": {}, "role": "system"},
    ],
)
def test_native_stream_rejects_invalid_start(tmp_path: Path, payload: object) -> None:
    assert DesktopAPI(tmp_path).start_chat_stream(payload)["ok"] is False


def chat_request(snapshot_ids: list[str], run_ids: list[str]) -> dict[str, Any]:
    return {
        "runtime": "mlx",
        "model": "local-model",
        "messages": [{"role": "user", "content": "What are this run's limitations?"}],
        "context": {"snapshot_ids": snapshot_ids, "run_ids": run_ids},
    }


def context_records(body: dict[str, Any]) -> dict[str, Any]:
    records: dict[str, Any] = json.loads(body["messages"][1]["content"].split("\n", 1)[1])
    return records


def test_chat_context_resolves_actual_records_with_pinned_interval_and_cutoff(
    tmp_path: Path, server: tuple[list[object], list[object]]
) -> None:
    payload = weekday_payload(tmp_path)
    api = DesktopAPI(tmp_path)
    started = api.start_weekday(payload)
    assert started["ok"], started
    view = started["data"]["view"]
    run_id = view["run"]["run_id"]
    snapshot_id = payload["request"]["snapshot_id"]
    server[0].extend(
        [{"data": [{"id": "local-model"}]}, response("Discussed its limitations")]
    )
    answer = api.chat(chat_request([snapshot_id], [run_id]))
    assert answer["ok"], answer
    data = answer["data"]
    assert data["message"] == "Discussed its limitations"
    assert data["context"] == {"snapshot_ids": [snapshot_id], "run_ids": [run_id]}
    assert data["cited_run_ids"] == [run_id]
    assert data["tool_calls"] == []
    body: Any = server[1][1]
    assert [message["role"] for message in body["messages"]] == ["system", "user", "user"]
    assert body["messages"][0] == {"role": "system", "content": local_chat._SYSTEM}
    records = context_records(body)
    snapshot_entry = records["snapshots"][0]
    assert snapshot_entry["snapshot_id"] == snapshot_id
    assert snapshot_entry["status"] == "resolved"
    assert snapshot_entry["record"] == api.get_workspace()["data"]["snapshots"][0]
    assert snapshot_entry["record"]["start"] == "2026-01-02"
    assert snapshot_entry["record"]["end_exclusive"] == "2026-01-24"
    assert snapshot_entry["record"]["row_count"] > 0
    run_entry = records["runs"][0]
    assert run_entry["run_id"] == run_id
    assert run_entry["status"] == "resolved"
    assert run_entry["record"]["run"]["run_id"] == run_id
    assert run_entry["record"]["request"] == view["request"]
    assert run_entry["record"]["request"]["parameters"]["as_of"] == "2026-01-23"
    summaries = view["result"]["measurements"]["summaries"]
    assert run_entry["record"]["summary_count"] == len(summaries)


def test_chat_context_resolves_records_beyond_the_workspace_preview(
    tmp_path: Path, server: tuple[list[object], list[object]]
) -> None:
    _, memory, source, _ = inputs(tmp_path / "artifacts")
    api = DesktopAPI(tmp_path)
    repository = SQLiteResearchStore(tmp_path / "harns.sqlite")
    repository.migrate()
    now = datetime.now(UTC)
    oldest = str(source.snapshot_id)
    for record in memory.records.values():
        repository.publish(record)
    for number in range(11):
        details = json.loads(source.details_json) | {
            "fetched_at": (now + timedelta(seconds=number + 1)).isoformat()
        }
        repository.publish(
            replace(
                source,
                snapshot_id=uuid4(),
                attempt_id=uuid4(),
                details_json=json.dumps(details),
            )
        )
    started = api.start_weekday(weekday_payload(tmp_path))
    assert started["ok"], started
    run_id = started["data"]["view"]["run"]["run_id"]
    lifecycle = SQLiteLifecycleStore(tmp_path / "harns.sqlite")
    run_now = datetime.now(UTC)
    for number in range(11):
        lifecycle.create(
            HarnessRun(
                uuid4(),
                uuid4(),
                source.capture,
                HarnessPolicy("weekday_analysis", "1", True, False),
                run_now + timedelta(seconds=number + 1),
            )
        )
    preview: Any = api._chat_tool("get_workspace", {})
    assert oldest not in [item["snapshot_id"] for item in preview["snapshots"]]
    assert run_id not in [item["run_id"] for item in preview["runs"]]
    server[0].extend([{"data": [{"id": "local-model"}]}, response("Discussed")])
    answer = api.chat(chat_request([oldest], [run_id]))
    assert answer["ok"], answer
    records = context_records(server[1][1])  # type: ignore[arg-type]
    assert records["snapshots"][0]["status"] == "resolved"
    assert records["snapshots"][0]["record"]["symbol"] == source.symbol
    assert records["runs"][0]["status"] == "resolved"
    assert records["runs"][0]["record"]["run"]["run_id"] == run_id
    assert answer["data"]["cited_run_ids"] == [run_id]


def test_chat_context_reports_missing_and_corrupt_selections_explicitly(
    tmp_path: Path, server: tuple[list[object], list[object]]
) -> None:
    _, memory, source, _ = inputs(tmp_path / "artifacts")
    api = DesktopAPI(tmp_path)
    repository = SQLiteResearchStore(tmp_path / "harns.sqlite")
    repository.migrate()
    corrupt = replace(
        source, snapshot_id=uuid4(), attempt_id=uuid4(), details_json="{broken json"
    )
    repository.publish(corrupt)
    lifecycle = SQLiteLifecycleStore(tmp_path / "harns.sqlite")
    unsupported = HarnessRun(
        uuid4(),
        uuid4(),
        source.capture,
        HarnessPolicy("shell", "1", True, False),
        datetime.now(UTC),
    )
    lifecycle.create(unsupported)
    missing_snapshot, missing_run = str(uuid4()), str(uuid4())
    server[0].extend([{"data": [{"id": "local-model"}]}, response("Explained the gaps")])
    answer = api.chat(
        chat_request(
            [missing_snapshot, str(corrupt.snapshot_id)],
            [missing_run, str(unsupported.run_id)],
        )
    )
    assert answer["ok"], answer
    data = answer["data"]
    assert data["cited_run_ids"] == []
    assert data["context"] == {
        "snapshot_ids": [missing_snapshot, str(corrupt.snapshot_id)],
        "run_ids": [missing_run, str(unsupported.run_id)],
    }
    records = context_records(server[1][1])  # type: ignore[arg-type]
    assert records["snapshots"][0]["status"] == "missing"
    assert records["snapshots"][1]["status"] == "unverified"
    assert records["snapshots"][1]["code"] == "invalid_request"
    assert records["runs"][0]["status"] == "missing"
    assert records["runs"][1]["status"] == "unverified"
    assert records["runs"][1]["code"] == "invalid_request"


def test_rejected_snapshot_is_discussable_without_study_eligibility(
    tmp_path: Path, server: tuple[list[object], list[object]]
) -> None:
    from tests.test_quarantine import parent_snapshot

    _, memory, rejected = parent_snapshot(tmp_path / "artifacts")
    api = DesktopAPI(tmp_path)
    repository = SQLiteResearchStore(tmp_path / "harns.sqlite")
    repository.migrate()
    for record in memory.records.values():
        repository.publish(record)
    server[0].extend([{"data": [{"id": "local-model"}]}, response("Diagnostics only")])
    answer = api.chat(chat_request([str(rejected.snapshot_id)], []))
    assert answer["ok"], answer
    records = context_records(server[1][1])  # type: ignore[arg-type]
    entry = records["snapshots"][0]
    assert entry["status"] == "resolved"
    assert entry["record"]["rejected"] is True
    assert entry["study_eligibility"] == "rejected_snapshot_diagnostics_only"
    body: Any = server[1][1]
    label = body["messages"][1]["content"].split("\n", 1)[0]
    assert "Rejected snapshots are diagnostics only" in label


@pytest.mark.parametrize(
    "context",
    [
        None,
        {},
        {"snapshot_ids": []},
        {"snapshot_ids": [], "run_ids": [], "text": "client summary"},
        {"snapshot_ids": [], "run_ids": [], "role": "system"},
        {"snapshot_ids": [], "run_ids": [], "paths": ["/private/secret"]},
        {"snapshot_ids": "all", "run_ids": []},
        {"snapshot_ids": [42], "run_ids": []},
        {"snapshot_ids": ["not-a-uuid"], "run_ids": []},
        {"snapshot_ids": ["00000000-0000-0000-0000-000000000000"], "run_ids": []},
        {"snapshot_ids": [str(uuid4())] * 2, "run_ids": []},
        {"snapshot_ids": [str(uuid4()) for _ in range(3)], "run_ids": [str(uuid4()), str(uuid4())]},
    ],
)
def test_bridge_rejects_malformed_selected_evidence(
    tmp_path: Path, context: object
) -> None:
    request = {
        "runtime": "mlx",
        "model": "local-model",
        "messages": [{"role": "user", "content": "Discuss the evidence."}],
        "context": context,
    }
    assert DesktopAPI(tmp_path).chat(request)["error"]["code"] == "invalid_request"


def test_bridge_rejects_reference_repeated_across_selection(tmp_path: Path) -> None:
    shared = str(uuid4())
    request = {
        "runtime": "mlx",
        "model": "local-model",
        "messages": [{"role": "user", "content": "Discuss the evidence."}],
        "context": {"snapshot_ids": [shared], "run_ids": [shared]},
    }
    assert DesktopAPI(tmp_path).chat(request)["error"]["code"] == "invalid_request"


def test_streamed_chat_context_drains_with_frozen_selection(
    tmp_path: Path, stream_server: dict[str, Any]
) -> None:
    from threading import Event
    from time import monotonic

    payload = weekday_payload(tmp_path)
    api = DesktopAPI(tmp_path)
    started = api.start_weekday(payload)
    assert started["ok"], started
    run_id = started["data"]["view"]["run"]["run_id"]
    snapshot_id = payload["request"]["snapshot_id"]
    stream_server["streams"] = [[chunk({"content": "Streamed"}, "stop"), b"data: [DONE]\n\n"]]
    identity = str(uuid4())
    assert api.start_chat_stream(
        {"stream_id": identity, "request": chat_request([snapshot_id], [run_id])}
    ) == {"ok": True, "data": {"stream_id": identity}}
    events: list[dict[str, Any]] = []
    deadline = monotonic() + 5
    try:
        while monotonic() < deadline:
            result = api.read_chat_stream({"stream_id": identity})
            assert result["ok"]
            events.extend(result["data"]["events"])
            if not result["data"]["active"]:
                break
            Event().wait(0.005)
    finally:
        api._chat_sessions.close()
    assert events[-1]["type"] == "done"
    result = events[-1]["result"]
    assert result["context"] == {"snapshot_ids": [snapshot_id], "run_ids": [run_id]}
    assert result["cited_run_ids"] == [run_id]
    body = stream_server["bodies"][0]
    assert [message["role"] for message in body["messages"]] == ["system", "user", "user"]
    records = context_records(body)
    assert records["snapshots"][0]["status"] == "resolved"
    assert records["runs"][0]["record"]["run"]["run_id"] == run_id
