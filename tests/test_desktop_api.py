"""The native bridge exercises stored research without network or server databases."""

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import psycopg
import pytest

from harns.application.acquisition import acquire
from harns.application.lifecycle import HarnessPolicy, HarnessRun
from harns.application.weekday_requests import WeekdayRequest
from harns.data.providers import ProviderError
from harns.interfaces import desktop_api
from harns.interfaces.desktop_api import DesktopAPI
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_research import SQLiteResearchStore
from tests.test_acquisition import Simulator, setup
from tests.test_weekday_research import inputs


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
            "runs": [],
            "runtime": {"local": True, "model_connected": False},
        },
    }
    assert (tmp_path / "new-workspace" / "harns.sqlite").is_file()
    assert (tmp_path / "new-workspace" / "artifacts").is_dir()
    assert {name for name in dir(api) if not name.startswith("_")} == {
        "get_workspace",
        "start_weekday",
        "inspect_weekday",
        "capture_prices",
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
    assert "<!doctype html>" in first["data"]["report_html"].lower()
    before = sorted((tmp_path / "artifacts").iterdir())
    assert api.start_weekday(payload) == first
    assert DesktopAPI(tmp_path).inspect_weekday(run_id) == first
    assert sorted((tmp_path / "artifacts").iterdir()) == before
    workspace = api.get_workspace()["data"]
    assert len(workspace["snapshots"]) == len(workspace["runs"]) == 1
    assert workspace["runs"][0]["run_id"] == run_id
    assert workspace["runs"][0]["state"] == "HUMAN_REVIEW_PENDING"
    assert api.inspect_weekday(str(uuid4()))["error"]["code"] == "not_found"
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
    assert DesktopAPI(tmp_path).inspect_weekday(value)["error"]["code"] == "invalid_request"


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
