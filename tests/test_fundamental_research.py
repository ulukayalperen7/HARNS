"""Source-bound Strategy C admits entries without altering B execution or evidence."""

import json
from dataclasses import asdict, replace
from datetime import UTC, datetime, time
from decimal import ROUND_UP, Decimal, DefaultContext, Inexact, localcontext
from hashlib import sha256
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest

from harns.application.fundamental_research import (
    FundamentalBacktestConfig,
    IssuerReleaseBinding,
    run_fundamental_backtest,
)
from harns.application.issuer_transcription import import_issuer_transcription
from harns.application.research import CompletedRun, replay_run
from harns.application.sector_verification import load_sector_backtest
from harns.application.snapshots import canonical_json
from harns.data.bist_calendar import bist_calendar
from harns.storage.artifacts import LocalArtifacts
from tests.test_fundamental_filter import config as fundamental_config
from tests.test_fundamental_filter import measures
from tests.test_research import MemoryResearch
from tests.test_sector_research import evaluate as sector_evaluate
from tests.test_sector_research import fixture as sector_fixture


def fixture(
    tmp_path: Path, *, descriptive: bool = True, no_entries: bool = False
) -> tuple[LocalArtifacts, MemoryResearch, CompletedRun, FundamentalBacktestConfig]:
    artifacts, repository, source, _, sector = sector_fixture(tmp_path, descriptive=descriptive)
    if no_entries:
        sector = replace(sector, entry=replace(sector.entry, minimum_lag=Decimal(100)))
    baseline, _ = sector_evaluate(artifacts, repository, source, sector, descriptive=descriptive)
    raw = b"Authored issuer evidence"
    digest = sha256(raw).hexdigest()
    data = tuple(
        replace(item, source_ref=digest, definition_ref=digest + "#page=1") for item in measures()
    )
    imported = import_issuer_transcription(
        canonical_json(
            {
                "schema_version": "1",
                "sources": [{"url": "https://example.org/issuer.pdf", "digest": digest}],
                "measures": [asdict(item) for item in data],
            }
        ),
        (raw,),
        artifacts,
    )
    ref = artifacts.put(canonical_json(imported.to_dict()))
    config = FundamentalBacktestConfig(
        fundamental_config(),
        (IssuerReleaseBinding("annual", ref, datetime(2026, 1, 2, tzinfo=UTC)),),
        time(18, 10),
        time(12, 40),
    )
    return artifacts, repository, baseline, config


def evaluate(
    artifacts: LocalArtifacts,
    repository: MemoryResearch,
    source: CompletedRun,
    config: FundamentalBacktestConfig,
    *,
    descriptive: bool = True,
    attempt: UUID | None = None,
) -> tuple[CompletedRun, dict[str, Any]]:
    run = run_fundamental_backtest(
        attempt or uuid4(),
        source.run_id,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=descriptive,
    )
    return run, json.loads(artifacts.read(run.report))


def test_all_pass_preserves_source_fills_and_bytes(tmp_path: Path) -> None:
    artifacts, repository, source, config = fixture(tmp_path)
    original = artifacts.read(source.report)
    baseline = json.loads(original)
    _, report = evaluate(artifacts, repository, source, config)
    assert report["analytical_state"] == "INVESTIGATE"
    assert artifacts.read(source.report) == original
    for name, period in report["periods"].items():
        assert period["strategy"]["fills"] == baseline["periods"][name]["strategy"]["fills"]
        assert Decimal(period["fundamental_minus_sector_return"]) == 0
        assert period["entry_counts"]["pass"] == period["entry_counts"]["sector"]


def test_all_fail_is_a_valid_flat_evaluation(tmp_path: Path) -> None:
    artifacts, repository, source, config = fixture(tmp_path)
    config = replace(config, entry=replace(config.entry, minimum_margin_change=Decimal(".06")))
    _, report = evaluate(artifacts, repository, source, config)
    assert report["analytical_state"] == "INVESTIGATE"
    assert all(p["strategy"]["fills"] == [] for p in report["periods"].values())
    assert report["periods"]["full"]["entry_counts"]["fail"] == 2


@pytest.mark.parametrize("reason", ["missing", "unknown_time", "future", "clock"])
def test_unavailable_evidence_blocks_metrics(tmp_path: Path, reason: str) -> None:
    artifacts, repository, source, config = fixture(tmp_path)
    if reason == "missing":
        config = replace(config, releases=())
    elif reason == "unknown_time":
        config = replace(config, releases=(replace(config.releases[0], assumed_available_at=None),))
    elif reason == "future":
        config = replace(
            config,
            releases=(
                replace(config.releases[0], assumed_available_at=datetime(2027, 1, 1, tzinfo=UTC)),
            ),
        )
    else:
        config = replace(config, assumed_full_close_time=None, assumed_half_close_time=None)
    _, report = evaluate(artifacts, repository, source, config)
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert all(p["strategy"] is None for p in report["periods"].values())


def test_partial_unknown_does_not_publish_selectively_available_backtest(tmp_path: Path) -> None:
    artifacts, repository, source, config = fixture(tmp_path)
    config = replace(
        config,
        releases=(
            replace(config.releases[0], assumed_available_at=datetime(2026, 1, 12, tzinfo=UTC)),
        ),
    )
    _, report = evaluate(artifacts, repository, source, config)
    full = report["periods"]["full"]
    assert full["entry_counts"] == {"sector": 2, "pass": 1, "fail": 0, "unknown": 1}
    assert full["strategy"] is None
    assert report["periods"]["out_of_sample"]["strategy"]["status"] == "complete"


@pytest.mark.parametrize("has_evidence", [True, False])
def test_zero_source_entries_still_require_ready_fundamentals(
    tmp_path: Path, has_evidence: bool
) -> None:
    artifacts, repository, source, config = fixture(tmp_path, no_entries=True)
    if not has_evidence:
        config = replace(config, releases=())
    _, report = evaluate(artifacts, repository, source, config)
    assert (report["analytical_state"] == "INVESTIGATE") == has_evidence
    for period in report["periods"].values():
        assert period["entry_decisions"] == []
        assert (period["strategy"] is not None) == has_evidence


def test_strict_source_blocks_all_numeric_measurements(tmp_path: Path) -> None:
    artifacts, repository, source, config = fixture(tmp_path, descriptive=False)
    _, report = evaluate(artifacts, repository, source, config, descriptive=False)
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert all(p["strategy"] is None for p in report["periods"].values())


def test_issuer_binding_mismatch_is_rejected(tmp_path: Path) -> None:
    artifacts, repository, source, config = fixture(tmp_path)
    with pytest.raises(ValueError, match="issuer"):
        evaluate(
            artifacts,
            repository,
            source,
            replace(config, entry=replace(config.entry, issuer_ref="other")),
        )


def test_sector_source_forgery_and_mode_mismatch_are_rejected(tmp_path: Path) -> None:
    artifacts, repository, source, config = fixture(tmp_path)
    with pytest.raises(ValueError, match="mode"):
        load_sector_backtest(source.run_id, artifacts, repository, calendar=bist_calendar())
    report = json.loads(artifacts.read(source.report))
    report["periods"]["full"]["strategy"]["total_return"] = "123"
    repository.runs[source.run_id] = replace(source, report=artifacts.put(canonical_json(report)))
    before = dict(repository.runs)
    with pytest.raises(ValueError):
        evaluate(artifacts, repository, source, config)
    assert repository.runs == before


def test_retry_replay_and_source_verification_publish_only_c(tmp_path: Path) -> None:
    artifacts, repository, source, config = fixture(tmp_path)
    before = set(repository.runs)
    attempt = uuid4()
    run, report = evaluate(artifacts, repository, source, config, attempt=attempt)
    assert set(repository.runs) - before == {run.run_id}
    assert evaluate(artifacts, repository, source, config, attempt=attempt)[0] == run
    assert replay_run(run.run_id, artifacts, repository) == report
    with pytest.raises(ValueError):
        evaluate(
            artifacts,
            repository,
            source,
            replace(config, entry=replace(config.entry, max_age_days=181)),
            attempt=attempt,
        )


def test_source_period_block_is_propagated(tmp_path: Path) -> None:
    artifacts, repository, source, config = fixture(tmp_path, descriptive=False)
    _, report = evaluate(artifacts, repository, source, config, descriptive=False)
    assert all(
        "point_in_time_eligibility_unverified" in p["blocked_reasons"]
        for p in report["periods"].values()
    )


def test_release_after_entry_close_is_not_used_until_next_decision(tmp_path: Path) -> None:
    artifacts, repository, source, config = fixture(tmp_path)
    release = replace(
        config.releases[0], assumed_available_at=datetime.fromisoformat("2026-01-07T18:10:01+03:00")
    )
    _, report = evaluate(artifacts, repository, source, replace(config, releases=(release,)))
    decisions = report["periods"]["full"]["entry_decisions"]
    assert [item["status"] for item in decisions] == ["unknown", "pass"]
    assert report["periods"]["full"]["strategy"] is None


def test_matching_retry_ignores_hostile_default_decimal_context(tmp_path: Path) -> None:
    artifacts, repository, source, config = fixture(tmp_path)
    attempt = uuid4()
    expected, _ = evaluate(artifacts, repository, source, config, attempt=attempt)
    saved = DefaultContext.copy()
    try:
        DefaultContext.prec, DefaultContext.rounding, DefaultContext.Emax = 2, ROUND_UP, 1
        with localcontext() as context:
            context.prec, context.rounding, context.Emax = 2, ROUND_UP, 1
            context.traps[Inexact] = True
            assert evaluate(artifacts, repository, source, config, attempt=attempt)[0] == expected
    finally:
        DefaultContext.prec, DefaultContext.rounding, DefaultContext.Emax = (
            saved.prec,
            saved.rounding,
            saved.Emax,
        )
        DefaultContext.traps = saved.traps


@pytest.mark.parametrize(
    "case", ["one_clock", "aware_clock", "clock_order", "duplicate", "oversized", "currency"]
)
def test_invalid_clock_binding_or_currency_is_rejected(tmp_path: Path, case: str) -> None:
    artifacts, repository, source, config = fixture(tmp_path)
    with pytest.raises(ValueError):
        if case == "one_clock":
            replace(config, assumed_full_close_time=None)
        elif case == "aware_clock":
            replace(config, assumed_full_close_time=time(18, 10, tzinfo=UTC))
        elif case == "clock_order":
            replace(config, assumed_half_close_time=time(20))
        elif case == "duplicate":
            replace(config, releases=config.releases * 2)
        elif case == "oversized":
            replace(config.releases[0], manifest=replace(config.releases[0].manifest, size=65537))
        else:
            evaluate(
                artifacts,
                repository,
                source,
                replace(config, entry=replace(config.entry, currency="USD")),
            )


def test_nested_source_calendar_and_snapshot_metadata_are_verified(tmp_path: Path) -> None:
    artifacts, repository, source, _ = fixture(tmp_path)
    with pytest.raises(ValueError):
        load_sector_backtest(
            source.run_id,
            artifacts,
            repository,
            calendar=replace(bist_calendar(), calendar_id="OTHER"),
            descriptive=True,
        )
    repository.runs[source.run_id] = replace(
        source, snapshot_ids=tuple(reversed(source.snapshot_ids))
    )
    with pytest.raises(ValueError):
        load_sector_backtest(
            source.run_id, artifacts, repository, calendar=bist_calendar(), descriptive=True
        )
