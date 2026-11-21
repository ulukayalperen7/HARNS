"""Bounded stored-view assembly; hashes and role checks do not certify financial truth."""

import html
import json
from dataclasses import asdict
from datetime import date, datetime, timedelta
from hashlib import sha256
from importlib.resources import files
from pathlib import Path
from typing import Any, Protocol
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from harns.application.course_cohort import load_course_cohort
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.run_verification import ReproducedResearch
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    read_json,
    require_fields,
    require_string,
    retain_verified,
)
from harns.domain.reference import identifier, instant

MAX_INDEX_BYTES = 65536
MAX_SOURCE_BYTES = 16 * 1024 * 1024
MAX_VIEW_BYTES = 2 * 1024 * 1024
MAX_EXPORT_BYTES = 80 * 1024 * 1024
ROLES = {
    1: ("sector_catchup_price_event_study", {"3", "4", "5", "6"}),
    2: ("weekday_pattern_event_study", {"1", "2"}),
    3: ("technical_event_catalog_study", {"1", "2"}),
    4: ("disclosure_price_reaction_event_study", {"1", "2", "3", "4"}),
}


def _cell(value: object) -> str:
    text = html.escape(str(value) if value is not None else "unavailable")
    for mark in ("\\", "|", "`", "[", "]", "(", ")"):
        text = text.replace(mark, "\\" + mark)
    return text.replace("\r", " ").replace("\n", " ")


def _table(rows: object, columns: tuple[str, ...]) -> list[str]:
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError("report table requires object rows")
    return [
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join("---" for _ in columns) + " |",
        *("| " + " | ".join(_cell(row.get(key)) for key in columns) + " |" for row in rows),
        "",
    ]


def _catchup_tables(measurements: dict[str, Any], version: object) -> list[str]:
    lines: list[str] = []
    rate_columns = (
        (
            "unclosed_gaps",
            "positive_relative_return_rate",
            "gap_closure_rate",
            "unclosed_gap_rate",
        )
        if version in {"4", "5", "6"}
        else ("hit_rate",)
    )
    reference_column = "reference_return" if version in {"5", "6"} else "peer_return"
    lines += _table(
        measurements.get("ranking"), ("symbol", "stock_return", reference_column, "gap")
    )
    lines += _table(
        measurements.get("summaries"),
        (
            "symbol",
            "horizon",
            "completed",
            "incomplete",
            "positive",
            "nonpositive",
            "closed_gaps",
            *rate_columns,
            "mean_relative_return",
            "median_relative_return",
        ),
    )
    return lines


def _view(
    label: str, report: dict[str, Any], role: int | None, *, rendering_version: str = "2"
) -> bytes:
    lines = [
        f"# {label}",
        "",
        "Stored-view presentation; not financial recomputation or source certification.",
        "",
        "Assessment: " + _cell(report.get("assessment")),
        "",
        "Mode: " + _cell(report.get("mode")),
        "",
        "Parameters:",
        "",
        "```json",
        json.dumps(report.get("parameters"), indent=2, sort_keys=True),
        "```",
        "",
    ]
    if role == 1 and report.get("workflow_version") in {"5", "6"}:
        lines += [f"Reference definition: {_cell(report.get('reference_definition'))}", ""]
    measurements = report.get("measurements")
    if role is None:
        rows = []
        periods = require_fields(report.get("periods"), {"full", "research", "out_of_sample"})
        for period, data in sorted(periods.items()):
            if not isinstance(data, dict):
                raise ValueError("performance period object required")
            for kind in ("strategy", "buy_and_hold"):
                result = data.get(kind)
                rows.append(
                    {"period": period, "kind": kind, **(result if isinstance(result, dict) else {})}
                )
        lines += _table(
            rows,
            (
                "period",
                "kind",
                "total_return",
                "max_drawdown",
                "session_volatility",
                "session_sharpe",
                "sharpe_reason",
                "closed_trades",
                "closed_trade_profit_factor",
            ),
        )
    elif measurements is None:
        lines += ["No measurements available in the source report.", ""]
    elif not isinstance(measurements, dict):
        raise ValueError("scenario measurements must be an object or null")
    elif role == 1:
        if report.get("workflow_version") == "6":
            parts = measurements.get("periods")
            if not isinstance(parts, list) or len(parts) != 2:
                raise ValueError("two catch-up period objects required")
            for part in parts:
                if not isinstance(part, dict) or not isinstance(part.get("result"), dict):
                    raise ValueError("catch-up period result object required")
                lines += [
                    f"## {_cell(part.get('period'))}",
                    "",
                    f"Dates: {_cell(part.get('start'))} to {_cell(part.get('as_of'))}.",
                    "",
                ]
                lines += _catchup_tables(part["result"], "6")
                lines += _table(
                    part.get("uncertainty"),
                    (
                        "symbol",
                        "horizon",
                        "completed",
                        "positive_relative_interval",
                        "gap_closure_interval",
                    ),
                )
            lines += ["Nominal intervals do not certify independent trials or stable effects.", ""]
        else:
            lines += _catchup_tables(measurements, report.get("workflow_version"))
    elif role == 2:
        pattern_columns = (
            ("positive_endpoint_rate", "full_pattern_failures", "full_pattern_match_rate")
            if report.get("workflow_version") == "2"
            else ()
        )
        lines += _table(
            measurements.get("summaries"),
            (
                "period",
                "eligible_weeks",
                "selected",
                "completed",
                "incomplete",
                "full_pattern_matches",
                *pattern_columns,
                "mean_return",
                "median_return",
                "mean_cost_sensitivity_return",
                "unconditional_completed",
                "unconditional_mean_return",
            ),
        )
    elif role == 3:
        diagnostics = (
            ("unknown_conditions", "small_sample", "endpoint_interval")
            if rendering_version == "2"
            else ()
        )
        lines += _table(
            measurements.get("summaries"),
            (
                "family",
                "cohort",
                "period",
                "horizon",
                "completed",
                "incomplete",
                "endpoint_positive",
                "within_window_positive",
                *diagnostics,
                "mean_return",
                "nonoverlap_completed",
                "nonoverlap_mean_return",
            ),
        )
        if rendering_version == "2":
            lines += [
                "Intervals are nominal references; selected or overlapping events are not "
                "certified independent trials.",
                "",
            ]
    else:
        events = measurements.get("events")
        if not isinstance(events, list):
            raise ValueError("disclosure event rows required")
        rows = []
        for event in events:
            if not isinstance(event, dict) or not isinstance(event.get("outcomes"), list):
                raise ValueError("disclosure outcome rows required")
            for outcome in event["outcomes"]:
                if not isinstance(outcome, dict):
                    raise ValueError("disclosure outcome object required")
                rows.append(
                    {
                        **outcome,
                        "disclosure_id": event.get("disclosure_id"),
                        "availability_used_at": event.get("availability_used_at"),
                        "anchor_session": event.get("anchor_session"),
                    }
                )
        lines += _table(
            rows,
            (
                "disclosure_id",
                "availability_used_at",
                "anchor_session",
                "horizon",
                "end_session",
                "stock_return",
                "benchmark_difference",
                "sector_difference",
                "reason",
            ),
        )
        lines += [
            "Price reactions do not establish comparable EBITDA/leverage changes or causality.",
            "",
        ]
        if report.get("workflow_version") == "4":
            lines += _table(
                report.get("horizon_summaries"),
                (
                    "horizon",
                    "event_count",
                    "completed",
                    "incomplete",
                    "exclusions",
                    "positive_stock_returns",
                    "positive_benchmark_differences",
                    "positive_sector_differences",
                    "mean_stock_return",
                    "median_stock_return",
                    "mean_benchmark_difference",
                    "median_benchmark_difference",
                    "mean_sector_difference",
                    "median_sector_difference",
                ),
            )
    if rendering_version == "2":
        lines += [
            "Chronological OOS labels do not certify an untouched holdout; outcomes inspected "
            "during research cannot establish fresh held-out validation.",
            "",
        ]
    lines += [
        "Selected presentation columns only. Full original JSON accompanies this view.",
        "",
        "## Source blocks and limitations",
        "",
    ]
    for key in ("blocked_reasons", "warnings", "source_warnings"):
        values = report.get(key, [])
        if not isinstance(values, list) or any(not isinstance(v, str) for v in values):
            raise ValueError("source limitations require string arrays")
        lines.extend("- " + _cell(value) for value in values)
    payload = ("\n".join(lines) + "\n").encode()
    if len(payload) > MAX_VIEW_BYTES:
        raise ValueError("report view size limit")
    return payload


def _read(ref: ArtifactRef, store: ArtifactStore, limit: int) -> bytes:
    artifact_ref(asdict(ref))
    if ref.size > limit:
        raise ValueError("report artifact size limit")
    payload = store.read(ref)
    if len(payload) != ref.size or sha256(payload).hexdigest() != ref.digest:
        raise ValueError("report artifact integrity mismatch")
    return payload


class PackageRepository(ResearchRepository, Protocol):
    def find_run_attempt(self, attempt_id: UUID) -> CompletedRun | None: ...


def _pinned_dictionary(report: dict[str, Any], artifacts: ArtifactStore) -> bytes:
    dictionary = _read(artifact_ref(report.get("dictionary")), artifacts, MAX_VIEW_BYTES)
    fields = require_fields(read_json(dictionary), {"schema_version", "scope", "fields"})
    if (
        fields["schema_version"] != "1"
        or not isinstance(fields["scope"], str)
        or not isinstance(fields["fields"], list)
        or not fields["fields"]
        or any(
            not isinstance(row, dict)
            or set(row) != {"field", "unit", "meaning"}
            or not all(isinstance(value, str) and value for value in row.values())
            for row in fields["fields"]
        )
    ):
        raise ValueError("invalid report dictionary")
    return dictionary


def build_report_package(
    attempt_id: UUID, index: bytes, artifacts: ArtifactStore, repository: PackageRepository
) -> CompletedRun:
    saved = repository.find_run_attempt(attempt_id)
    dictionary = None
    if saved is not None:
        report = read_json(_read(saved.report, artifacts, MAX_VIEW_BYTES))
        if isinstance(report, dict) and report.get("workflow") == "stored_research_report_package":
            dictionary = _pinned_dictionary(report, artifacts)
    return _build_report_package(
        attempt_id,
        index,
        artifacts,
        repository,
        rendering_version="2",
        retained_dictionary=dictionary,
    )


def _build_report_package(
    attempt_id: UUID,
    index: bytes,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    rendering_version: str,
    retained_dictionary: bytes | None = None,
) -> CompletedRun:
    if rendering_version not in {"1", "2"}:
        raise ValueError("unsupported package rendering version")
    identifier(attempt_id)
    if not index or len(index) > MAX_INDEX_BYTES:
        raise ValueError("report package index size limit")
    fields = require_fields(
        read_json(index), {"schema_version", "cohort_ref", "scenario_runs", "performance_runs"}
    )
    roles, performance = fields["scenario_runs"], fields["performance_runs"]
    if (
        fields["schema_version"] != "1"
        or not isinstance(roles, list)
        or len(roles) > 4
        or not isinstance(performance, list)
        or len(performance) > 4
    ):
        raise ValueError("bounded scenario/performance bindings required")
    bindings: list[tuple[str, int | None, UUID]] = []
    seen_roles: set[int] = set()
    for raw in roles:
        row = require_fields(raw, {"scenario", "run_id"})
        role = row["scenario"]
        if type(role) is not int or role not in ROLES or role in seen_roles:
            raise ValueError("unique supported scenario roles required")
        seen_roles.add(role)
        bindings.append((f"scenario_{role}", role, UUID(require_string(row["run_id"]))))
    metrics = sorted(UUID(require_string(value)) for value in performance)
    bindings.extend((f"performance_{i}", None, identity) for i, identity in enumerate(metrics, 1))
    if len({identity for _, _, identity in bindings}) != len(bindings):
        raise ValueError("duplicate package source run")
    records = [
        (name, role, identity, repository.get_run(identity))
        for name, role, identity in sorted(bindings)
    ]
    for _, _, identity, source in records:
        if source.run_id != identity:
            raise ValueError("package source run identity mismatch")
        artifact_ref(asdict(source.report))
        if source.report.size > MAX_SOURCE_BYTES:
            raise ValueError("source report size limit")
    if sum(source.report.size for _, _, _, source in records) > MAX_EXPORT_BYTES:
        raise ValueError("aggregate package source size limit")
    cohort_ref = artifact_ref(fields["cohort_ref"])
    cohort = load_course_cohort(cohort_ref, RetainedArtifacts(artifacts))
    members = set(cohort.symbols)
    views: dict[str, dict[str, object]] = {}
    all_inputs: set[str] = set()
    all_targets: set[str] = set()
    snapshot_ids: set[UUID] = set()
    view_bytes = 0
    for name, role, _, source in records:
        report = read_json(_read(source.report, artifacts, MAX_SOURCE_BYTES))
        if not isinstance(report, dict):
            raise ValueError("source report object required")
        workflow, versions = (
            ROLES[role] if role is not None else ("reproduced_strategy_performance", {"1"})
        )
        version = report.get("workflow_version")
        if (
            report.get("workflow") != workflow
            or not isinstance(version, str)
            or version not in versions
        ):
            raise ValueError("unsupported source role/workflow/version")
        if report.get("snapshot_ids") != list(map(str, source.snapshot_ids)):
            raise ValueError("source snapshot references mismatch")
        symbols = []
        for identity in source.snapshot_ids:
            snapshot = repository.get_snapshot(identity)
            if snapshot.snapshot_id != identity:
                raise ValueError("snapshot identity mismatch")
            symbols.append(snapshot.symbol)
            snapshot_ids.add(identity)
        params = report.get("parameters")
        if not isinstance(params, dict):
            raise ValueError("source parameters object required")
        targets = (
            symbols
            if role == 1
            else [report.get("symbol")]
            if role in {2, 3}
            else [params.get("symbol")]
            if role == 4
            else []
        )
        if any(not isinstance(value, str) for value in targets):
            raise ValueError("declared target symbol required")
        normalized_inputs = {symbol.removesuffix(".IS") for symbol in symbols}
        normalized_targets = {str(symbol).removesuffix(".IS") for symbol in targets}
        if not normalized_targets <= normalized_inputs:
            raise ValueError("declared targets must occur among source inputs")
        all_inputs.update(normalized_inputs)
        all_targets.update(normalized_targets)
        cutoff = params.get("as_of")
        start = params.get("start")
        split = params.get("split") if role in {2, 3} or (role == 1 and version == "6") else None
        if role is None:
            periods = require_fields(report.get("periods"), {"full", "research", "out_of_sample"})
            period = periods["full"]
            if not isinstance(period, dict):
                raise ValueError("performance full period object required")
            cutoff = period.get("as_of")
            start = period.get("start")
            if rendering_version == "2":
                out = periods["out_of_sample"]
                if not isinstance(out, dict):
                    raise ValueError("performance out-of-sample period object required")
                split = out.get("start")
        if rendering_version == "2" and split is not None:
            if not isinstance(split, str):
                raise ValueError("declared split must be a calendar date")
            try:
                parsed_split = date.fromisoformat(split)
            except ValueError as error:
                raise ValueError("declared split must be a calendar date") from error
            if parsed_split.isoformat() != split:
                raise ValueError("declared split must be a canonical calendar date")
        if not isinstance(cutoff, str):
            raise ValueError("source cutoff required")
        if role == 4:
            value = datetime.fromisoformat(cutoff)
            instant(value)
            try:
                end = value.astimezone(ZoneInfo("Europe/Istanbul")).date()
            except OverflowError as error:
                raise ValueError("source cutoff exceeds supported date range") from error
        else:
            end = date.fromisoformat(cutoff)
        if not cohort.start <= end <= cohort.as_of:
            raise ValueError("source cutoff outside cohort study dates")
        if start is not None:
            first = date.fromisoformat(require_string(start))
            if not cohort.start <= first <= end:
                raise ValueError("source start outside cohort study dates")
        if rendering_version == "2" and role == 1 and version == "6":
            if split is None:
                raise ValueError("partitioned catch-up split required")
            measurements = report.get("measurements")
            if measurements is not None:
                if not isinstance(measurements, dict):
                    raise ValueError("catch-up split measurements object required")
                split_periods = measurements.get("periods")
                if not isinstance(split_periods, list) or len(split_periods) != 2:
                    raise ValueError("two catch-up split periods required")
                expected_periods = (
                    (
                        "in_sample",
                        start,
                        (date.fromisoformat(split) - timedelta(days=1)).isoformat(),
                    ),
                    ("out_of_sample", split, cutoff),
                )
                for part, expected_period in zip(split_periods, expected_periods, strict=True):
                    if (
                        not isinstance(part, dict)
                        or tuple(part.get(key) for key in ("period", "start", "as_of"))
                        != expected_period
                    ):
                        raise ValueError("catch-up periods differ from declared split")
        markdown = retain_verified(
            _view(name, report, role, rendering_version=rendering_version), artifacts
        )
        view_bytes += markdown.size
        views[name] = {
            "source_run": source.to_dict(),
            "markdown": asdict(markdown),
            "json_filename": name + ".json",
            "markdown_filename": name + ".md",
            "declared_targets": sorted(normalized_targets),
            "input_symbols": sorted(normalized_inputs),
            "source_cutoff": cutoff,
            "source_start": start,
            "window_alignment": "same_declared_dates_not_coverage_certification"
            if start == cohort.start.isoformat() and end == cohort.as_of
            else "partial_or_unspecified_source_window",
            "assessment": report.get("assessment"),
            "mode": report.get("mode"),
        }
        if rendering_version == "2":
            views[name]["source_split"] = split
    missing = sorted(set(ROLES) - seen_roles)
    coverage = {
        "target_cohort_symbols": sorted(all_targets & members),
        "input_cohort_symbols": sorted(all_inputs & members),
        "missing_target_cohort_symbols": sorted(members - all_targets),
        "missing_input_cohort_symbols": sorted(members - all_inputs),
        "unmatched_target_symbols": sorted(all_targets - members),
        "unmatched_input_symbols": sorted(all_inputs - members),
        "policy": "declared_alias_matches_not_verified_historical_identities",
    }
    readme = [
        "# Research report package",
        "",
        (
            "Stored-view export; not financial recomputation, source certification "
            "or course completion."
        ),
        "",
        "See manifest.json, index.json, cohort.json and data_dictionary.json for inputs and units.",
        f"Requested study dates: {cohort.start} to {cohort.as_of} (Europe/Istanbul).",
        "",
        f"Missing scenarios: {missing}",
        "",
        f"Declared scenario target symbols: {len(all_targets & members)}/30",
        "",
        f"Declared cohort inputs (including peers): {len(all_inputs & members)}/30",
        "",
    ]
    for name in sorted(views):
        readme.append(f"- [{name}]({name}.md), [original JSON]({name}.json)")
    split_sources = {
        name: view["source_split"] for name, view in views.items() if view.get("source_split")
    }
    split_policy = (
        "no_declared_splits"
        if not split_sources
        else "single_declared_split"
        if len(split_sources) == 1
        else "matching_declared_splits"
        if len(set(split_sources.values())) == 1
        else "different_declared_splits"
    )
    readme += [
        "",
        *_table(
            [
                {
                    "source": name,
                    "start": data["source_start"],
                    "cutoff": data["source_cutoff"],
                    "source_split": data.get("source_split"),
                    "window_alignment": data["window_alignment"],
                }
                for name, data in sorted(views.items())
            ],
            ("source", "start", "cutoff", "source_split", "window_alignment")
            if rendering_version == "2"
            else ("source", "start", "cutoff", "window_alignment"),
        ),
    ]
    if rendering_version == "2":
        readme += [
            f"Declared split alignment: {split_policy}.",
            "",
            "Only sources declaring a split participate; absent splits are not inferred. "
            "Matching splits do not certify equal coverage or an untouched holdout. "
            "Chronological OOS outcomes inspected during research are used research data, "
            "not fresh held-out validation.",
            "",
        ]
    readme += [
        "",
        (
            "Four views do not establish complete source coverage, comparable fundamentals "
            "or validated statistical hypotheses."
        ),
    ]
    readme_ref = retain_verified(("\n".join(readme) + "\n").encode(), artifacts)
    dictionary = retained_dictionary
    if dictionary is None:
        dictionary = files("harns.data").joinpath("report_dictionary.json").read_bytes()
    dictionary_ref = retain_verified(dictionary, artifacts)
    index_ref = retain_verified(index, artifacts)
    document = {
        "workflow": "stored_research_report_package",
        "workflow_version": rendering_version,
        "schema_version": "1",
        "index": asdict(index_ref),
        "cohort_timezone": "Europe/Istanbul",
        "cohort": asdict(cohort_ref),
        "dictionary": asdict(dictionary_ref),
        "readme": asdict(readme_ref),
        "views": views,
        "coverage": coverage,
        "missing_scenarios": missing,
        "all_required_scenarios_present": not missing,
        "course_complete": False,
        "point_in_time_eligible": False,
        "verification_scope": "stored_report_bytes_and_role_metadata_not_financial_recomputation",
        "warnings": [
            "source_blocks_and_assumptions_preserved",
            "input_datasets_not_exported",
            "target_alias_coverage_not_complete_scenario_validation",
        ],
    }
    if rendering_version == "2":
        document["split_alignment"] = {"policy": split_policy, "sources": split_sources}
    payload = canonical_json(document)
    if len(payload) > MAX_VIEW_BYTES:
        raise ValueError("report package manifest size limit")
    export_size = (
        len(payload)
        + index_ref.size
        + cohort_ref.size
        + dictionary_ref.size
        + readme_ref.size
        + view_bytes
        + sum(source.report.size for _, _, _, source in records)
    )
    if export_size > MAX_EXPORT_BYTES:
        raise ValueError("aggregate report package size limit")
    ref = retain_verified(payload, artifacts)
    return repository.save_run(CompletedRun(uuid4(), attempt_id, tuple(sorted(snapshot_ids)), ref))


def export_report_package(
    run_id: UUID, artifacts: ArtifactStore, repository: ResearchRepository, directory: Path
) -> None:
    source = repository.get_run(run_id)
    if source.run_id != run_id:
        raise ValueError("package run identity mismatch")
    payload = _read(source.report, artifacts, MAX_VIEW_BYTES)
    report = read_json(payload)
    if (
        not isinstance(report, dict)
        or report.get("workflow") != "stored_research_report_package"
        or not isinstance(report.get("workflow_version"), str)
        or report.get("workflow_version") not in {"1", "2"}
    ):
        raise ValueError("unsupported stored report package")
    index = _read(artifact_ref(report.get("index")), artifacts, MAX_INDEX_BYTES)
    dictionary = _pinned_dictionary(report, artifacts)
    guard = ReproducedResearch(repository, source)
    _build_report_package(
        source.attempt_id,
        index,
        RetainedArtifacts(artifacts),
        guard,
        rendering_version=report["workflow_version"],
        retained_dictionary=dictionary,
    )
    if not guard.verified:
        raise ValueError("report package view reproduction failed")
    refs = {
        "index.json": artifact_ref(report["index"]),
        "cohort.json": artifact_ref(report["cohort"]),
        "data_dictionary.json": artifact_ref(report["dictionary"]),
        "README.md": artifact_ref(report["readme"]),
    }
    for data in report["views"].values():
        refs[data["json_filename"]] = artifact_ref(data["source_run"]["report"])
        refs[data["markdown_filename"]] = artifact_ref(data["markdown"])
    if len(payload) + sum(ref.size for ref in refs.values()) > MAX_EXPORT_BYTES:
        raise ValueError("aggregate report export size limit")
    exported = {name: _read(ref, artifacts, MAX_SOURCE_BYTES) for name, ref in refs.items()}
    exported["manifest.json"] = payload
    if directory.is_symlink():
        raise ValueError("report export directory cannot be a symlink")
    for name, data in exported.items():
        path = directory / name
        if path.is_symlink() or (
            path.exists()
            and (
                not path.is_file() or path.stat().st_size != len(data) or path.read_bytes() != data
            )
        ):
            raise ValueError("report export conflicts with existing files")
    directory.mkdir(parents=True, exist_ok=True)
    for name, data in exported.items():
        path = directory / name
        if not path.exists():
            with path.open("xb") as stream:
                stream.write(data)
