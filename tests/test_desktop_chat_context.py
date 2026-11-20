"""Selected evidence resolves exact local identities and pinned artifact integrity."""

from dataclasses import replace
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from harns.application.chat_context import ChatSelection, render_context_message
from harns.interfaces.desktop_api import DesktopAPI
from harns.storage.sqlite_research import SQLiteResearchStore
from tests.test_desktop_api import weekday_payload


@pytest.mark.parametrize("field", ["capture", "prices"])
@pytest.mark.parametrize("damage", ["missing", "modified"])
def test_corrupt_selected_snapshot_is_explicitly_unverified(
    tmp_path: Path, field: str, damage: str
) -> None:
    payload = weekday_payload(tmp_path)
    identity = payload["request"]["snapshot_id"]
    store = SQLiteResearchStore(tmp_path / "harns.sqlite")
    saved = store.get_snapshot(UUID(identity))
    ref = getattr(saved, field)
    path = tmp_path / "artifacts" / ref.key
    if damage == "missing":
        path.unlink()
    else:
        raw = path.read_bytes()
        path.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
    resolved = DesktopAPI(tmp_path)._resolve_chat_context(ChatSelection((identity,), ()))
    entry = resolved.records["snapshots"][0]  # type: ignore[index]
    assert entry["status"] == "unverified"
    assert "record" not in entry
    assert resolved.verified_run_ids == ()


def test_rejected_snapshot_is_discussable_beyond_the_catalog_preview(tmp_path: Path) -> None:
    payload = weekday_payload(tmp_path)
    store = SQLiteResearchStore(tmp_path / "harns.sqlite")
    original = store.get_snapshot(UUID(payload["request"]["snapshot_id"]))
    rejected = replace(original, snapshot_id=uuid4(), attempt_id=uuid4(), prices=None, row_count=0)
    store.publish(rejected)
    for _ in range(11):
        store.publish(replace(original, snapshot_id=uuid4(), attempt_id=uuid4()))
    api = DesktopAPI(tmp_path)
    identity = str(rejected.snapshot_id)
    assert identity not in str(api._chat_tool("get_workspace", {}))
    resolved = api._resolve_chat_context(ChatSelection((identity,), ()))
    entry = resolved.records["snapshots"][0]  # type: ignore[index]
    assert entry["status"] == "resolved"
    assert entry["record"]["rejected"] is True
    assert entry["study_eligibility"] == "rejected_snapshot_diagnostics_only"
    assert entry["record"]["start"] == "2026-01-02"
    assert entry["record"]["end_exclusive"] == "2026-01-24"


def test_exact_saved_run_preserves_cutoff_and_missing_ids_remain_explicit(tmp_path: Path) -> None:
    payload = weekday_payload(tmp_path)
    api = DesktopAPI(tmp_path)
    saved = api.start_weekday(payload)
    assert saved["ok"]
    identity = saved["data"]["view"]["run"]["run_id"]
    missing = str(uuid4())
    resolved = api._resolve_chat_context(ChatSelection((missing,), (identity, missing)))
    assert resolved.verified_run_ids == (identity,)
    snapshots = resolved.records["snapshots"]
    runs = resolved.records["runs"]
    assert snapshots[0]["status"] == "missing"  # type: ignore[index]
    assert runs[1]["status"] == "missing"  # type: ignore[index]
    record = runs[0]["record"]  # type: ignore[index]
    assert record["run"]["run_id"] == identity
    assert record["request"]["parameters"]["as_of"] == payload["request"]["parameters"]["as_of"]


def test_large_measurements_require_inspection_instead_of_overflowing_selected_context(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    identity = str(uuid4())
    summaries = [{"family": f"event_{i}", "details": "x" * 2000} for i in range(20)]
    api = DesktopAPI(tmp_path)
    monkeypatch.setattr(
        api,
        "inspect_run",
        lambda _: {
            "ok": True,
            "data": {
                "view": {
                    "run": {"run_id": identity, "state": "HUMAN_REVIEW_PENDING"},
                    "result": {"measurements": {"summaries": summaries}},
                }
            },
        },
    )
    resolved = api._resolve_chat_context(ChatSelection((), (identity,)))
    assert len(render_context_message(resolved).encode()) <= 16384
    record = resolved.records["runs"][0]["record"]  # type: ignore[index]
    assert record["summary_count"] == 20
    assert record["summary_preview_limit"] == 0
    assert record["summary_preview"] == []
    inspected = api._chat_tool("inspect_run", {"run_id": identity})
    assert inspected["summary_preview"] == summaries[:12]  # type: ignore[index]
