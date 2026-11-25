"""Stored disclosure-window measurements with explicit descriptive clock assumptions."""

import json
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from harns.analytics.disclosure import (
    DisclosureEvent,
    DisclosureReactionConfig,
    SessionClose,
    analyze_disclosure_reactions,
    summarize_disclosure_reactions,
)
from harns.application.disclosure_issuer import IssuerEvidenceBinding, assemble_issuer_evidence
from harns.application.price_research import PriceResearchInput, load_price_research
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.data.kap import PARSER_VERSION, DisclosureEvidence, parse_kap_financial
from harns.domain.calendar import CalendarCoverageError, MarketCalendar


@dataclass(frozen=True)
class ReactionAssumptions:
    publication_timezone: str
    full_close: time
    half_close: time

    def __post_init__(self) -> None:
        ZoneInfo(self.publication_timezone)
        if (
            any(
                type(value) is not time or value.tzinfo is not None
                for value in (self.full_close, self.half_close)
            )
            or self.half_close >= self.full_close
        ):
            raise ValueError("close assumptions require naive clocks with half-day before full-day")

    def to_dict(self) -> dict[str, str]:
        return {
            "publication_timezone": self.publication_timezone,
            "full_close": self.full_close.isoformat(),
            "half_close": self.half_close.isoformat(),
        }


def _wall_time(local: datetime, zone: ZoneInfo) -> datetime:
    first = local.replace(tzinfo=zone, fold=0)
    second = local.replace(tzinfo=zone, fold=1)
    if (
        first.utcoffset() != second.utcoffset()
        or first.astimezone(UTC).astimezone(zone).replace(tzinfo=None) != local
    ):
        raise ValueError("ambiguous or nonexistent assumed wall time")
    return first


def read_disclosure_evidence(
    ref: ArtifactRef, artifacts: ArtifactStore
) -> tuple[DisclosureEvidence, ArtifactRef]:
    evidence = json.loads(artifacts.read(ref))
    if (
        not isinstance(evidence, dict)
        or evidence.get("schema_version") != "1"
        or evidence.get("parser_version") != PARSER_VERSION
        or evidence.get("source_kind") != "kap_public_html_local_file"
    ):
        raise ValueError("unsupported disclosure evidence")
    try:
        capture = ArtifactRef(**evidence["capture"])
        source = parse_kap_financial(
            artifacts.read(capture), evidence["disclosure"]["disclosure_id"]
        )
    except (KeyError, TypeError) as error:
        raise ValueError("invalid disclosure evidence structure") from error
    if json.loads(canonical_json(asdict(source))) != evidence["disclosure"]:
        raise ValueError("disclosure evidence differs from pinned source capture")
    return source, capture


def require_disclosure_ticker(source: DisclosureEvidence, symbol: str) -> None:
    labels = {label.casefold() for label in source.issuer_labels}
    if symbol.casefold().removesuffix(".is") not in labels:
        raise ValueError("KAP issuer filing does not identify the enrolled target ticker")


@dataclass(frozen=True)
class DisclosureResearchInput:
    prices: tuple[PriceResearchInput, ...]
    price_cutoff: date
    closes: tuple[SessionClose, ...]
    events: tuple[DisclosureEvent, ...]
    disclosures: list[dict[str, object]]
    attached: list[dict[str, object]]
    blocked: tuple[str, ...]


def prepare_disclosure_research(
    snapshot_ids: tuple[UUID, ...],
    evidence_refs: tuple[ArtifactRef, ...],
    config: DisclosureReactionConfig,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    assumptions: ReactionAssumptions | None = None,
    descriptive: bool = False,
    issuer_evidence: tuple[IssuerEvidenceBinding, ...] = (),
    compare_issuer_periods: bool = False,
) -> DisclosureResearchInput:
    if compare_issuer_periods and not issuer_evidence:
        raise ValueError("issuer period changes require issuer evidence bindings")
    if descriptive != (assumptions is not None):
        raise ValueError("descriptive mode and explicit clock assumptions must be paired")
    if not evidence_refs:
        raise ValueError("at least one disclosure evidence reference required")
    sources = tuple((ref, *read_disclosure_evidence(ref, artifacts)) for ref in evidence_refs)
    if len({source.disclosure_id for _, source, _ in sources}) != len(sources):
        raise ValueError("duplicate disclosure evidence")
    if len({source.issuer_path for _, source, _ in sources}) != 1:
        raise ValueError("disclosures must refer to one issuer")
    assumed_disclosures = {
        source.disclosure_id: (
            _wall_time(
                datetime.fromisoformat(source.reported_local_time),
                ZoneInfo(assumptions.publication_timezone),
            )
            if assumptions is not None
            else None
        )
        for _, source, _ in sources
    }
    attached = assemble_issuer_evidence(
        issuer_evidence,
        assumed_disclosures,
        config.as_of,
        artifacts,
        descriptive=descriptive,
        compare_periods=compare_issuer_periods,
    )
    snapshots = tuple(repository.get_snapshot(identity) for identity in snapshot_ids)
    selected = (config.symbol, config.benchmark, *config.peers)
    if (
        len(snapshots) != len(selected)
        or {item.symbol for item in snapshots} != set(selected)
        or len({item.instrument_id for item in snapshots}) != len(snapshots)
    ):
        raise ValueError("select exactly the distinct configured stock, index and peer instruments")
    by_symbol = {item.symbol: item for item in snapshots}
    snapshots = tuple(by_symbol[symbol] for symbol in selected)
    zone = ZoneInfo(calendar.timezone)
    assert calendar.coverage.end is not None
    if not (
        datetime.combine(calendar.coverage.start, time.min, zone)
        <= config.as_of
        < datetime.combine(calendar.coverage.end, time.min, zone)
    ):
        raise CalendarCoverageError("cutoff outside calendar coverage")
    source_dates = tuple(
        datetime.fromisoformat(source.reported_local_time).date() for _, source, _ in sources
    )
    if any(not calendar.coverage.contains(day) for day in source_dates):
        raise CalendarCoverageError("disclosure date outside calendar coverage")
    local_day = config.as_of.astimezone(zone).date()
    dates = calendar.sessions(calendar.coverage.start, local_day + timedelta(days=1))
    closes: tuple[SessionClose, ...] = ()
    if assumptions is not None:
        closes = tuple(
            SessionClose(
                day,
                _wall_time(
                    datetime.combine(
                        day,
                        assumptions.half_close
                        if calendar.is_half_day(day)
                        else assumptions.full_close,
                    ),
                    zone,
                ),
            )
            for day in dates
        )
        completed = tuple(item for item in closes if item.closed_at <= config.as_of)
        if not completed:
            raise ValueError("no completed assumed session within calendar coverage")
        price_cutoff = completed[-1].session_date
    else:
        prior = tuple(day for day in dates if day < local_day)
        if not prior:
            raise CalendarCoverageError("no prior session within calendar coverage")
        price_cutoff = prior[-1]
    start = min(price_cutoff, *source_dates)
    inputs = tuple(
        load_price_research(
            item.snapshot_id,
            start,
            price_cutoff,
            artifacts,
            repository,
            calendar=calendar,
            descriptive=descriptive,
        )
        for item in snapshots
    )
    blocked = [reason for item in inputs for reason in item.blocked]
    if not descriptive:
        blocked.extend(
            (
                "disclosure_publication_and_revision_unverified",
                "session_close_times_unverified",
                "issuer_and_peer_bindings_unverified",
            )
        )
        if issuer_evidence:
            blocked.append("issuer_evidence_publication_and_definition_unverified")
    metadata = [json.loads(item.snapshot.details_json) for item in inputs]
    if len({(item["currency"], item["basis"]) for item in metadata}) != 1:
        blocked.append("incompatible_cross_series_semantics")
    if any(
        item.get("price_unit")
        != ("index-points" if snapshot.symbol == config.benchmark else "quote-per-share")
        for snapshot, item in zip(snapshots, metadata, strict=True)
    ):
        blocked.append("incompatible_stock_index_price_roles")
    events = []
    disclosures: list[dict[str, object]] = []
    for ref, source, capture in sources:
        assumed = assumed_disclosures[source.disclosure_id]
        events.append(
            DisclosureEvent(
                source.disclosure_id, ref.digest, None, None, assumed_available_at=assumed
            )
        )
        disclosures.append(
            {
                "disclosure_id": source.disclosure_id,
                "evidence": asdict(ref),
                "capture": asdict(capture),
                "source_url": source.source_url,
                "issuer_path": source.issuer_path,
                "reported_local_time": source.reported_local_time,
                "published_at": None,
                "known_at": None,
                "point_in_time_eligible": False,
                "revision_status": source.revision_status,
            }
        )
    return DisclosureResearchInput(
        inputs,
        price_cutoff,
        closes,
        tuple(events),
        disclosures,
        attached,
        tuple(dict.fromkeys(blocked)),
    )


def run_disclosure_reaction(
    attempt_id: UUID,
    snapshot_ids: tuple[UUID, ...],
    evidence_refs: tuple[ArtifactRef, ...],
    config: DisclosureReactionConfig,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    assumptions: ReactionAssumptions | None = None,
    descriptive: bool = False,
    issuer_evidence: tuple[IssuerEvidenceBinding, ...] = (),
    compare_issuer_periods: bool = False,
    include_summary: bool = False,
) -> CompletedRun:
    prepared = prepare_disclosure_research(
        snapshot_ids,
        evidence_refs,
        config,
        artifacts,
        repository,
        calendar=calendar,
        assumptions=assumptions,
        descriptive=descriptive,
        issuer_evidence=issuer_evidence,
        compare_issuer_periods=compare_issuer_periods,
    )
    return publish_prepared_disclosure_reaction(
        attempt_id,
        prepared,
        config,
        artifacts,
        repository,
        calendar=calendar,
        assumptions=assumptions,
        descriptive=descriptive,
        compare_issuer_periods=compare_issuer_periods,
        include_summary=include_summary,
    )


def publish_prepared_disclosure_reaction(
    attempt_id: UUID,
    prepared: DisclosureResearchInput,
    config: DisclosureReactionConfig,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    assumptions: ReactionAssumptions | None,
    descriptive: bool,
    compare_issuer_periods: bool,
    include_summary: bool,
) -> CompletedRun:
    inputs, blocked = prepared.prices, prepared.blocked
    snapshot_ids = tuple(item.snapshot.snapshot_id for item in inputs)
    stages = [
        "QUESTION_VALIDATED",
        "DISCLOSURES_LOADED",
        "SNAPSHOTS_LOADED",
        "DATA_QUALITY_CHECKED",
    ]
    if prepared.attached:
        stages.insert(2, "ISSUER_EVIDENCE_CHECKED")
    if compare_issuer_periods:
        stages.insert(3, "ISSUER_PERIOD_CHANGES_CHECKED")
    measurements = None
    horizon_summaries = None
    warnings = [warning for item in inputs for warning in item.warnings] + [
        "local_disclosure_source_authenticity_and_revisions_unverified",
        "explicit_issuer_to_stock_binding_unverified",
        "fixed_peer_membership_and_classification_unverified",
        "no_fundamental_change_or_causal_earnings_assessment",
    ]
    if prepared.attached:
        warnings.append("issuer_evidence_bindings_availability_and_definitions_unverified")
        warnings.append("issuer_evidence_does_not_establish_fundamental_change_or_causality")
    if not blocked:
        result = analyze_disclosure_reactions(
            {
                item.snapshot.symbol: {bar.session_date: bar.close for bar in item.bars}
                for item in inputs
            },
            prepared.closes,
            prepared.events,
            config,
            descriptive=descriptive,
        )
        measurements = asdict(result)
        if include_summary:
            horizon_summaries = [
                asdict(item) for item in summarize_disclosure_reactions(result, config.horizons)
            ]
        warnings.extend(result.warnings)
        warnings.append("displayed_time_and_session_closes_are_explicit_assumptions")
        stages.extend(("ANALYSIS_EXECUTED", "HISTORICAL_EVALUATION_EXECUTED"))
    stages.extend(("EVIDENCE_ASSEMBLED", "RISK_REVIEWED", "CLOSED"))
    if include_summary:
        warnings.append("horizon_summary_not_fundamental_improvement_grouping_or_causal_inference")
    report = {
        "workflow": "disclosure_price_reaction_event_study",
        "workflow_version": "1",
        "calculation_version": "2",
        "decimal_precision": 28,
        "mode": "descriptive_assumed_time_latest_vintage" if descriptive else "strict",
        "parameters": asdict(config),
        "snapshot_ids": list(map(str, snapshot_ids)),
        "disclosures": prepared.disclosures,
        "assumptions": assumptions.to_dict() if assumptions is not None else None,
        "assumed_market_timezone": calendar.timezone if assumptions is not None else None,
        "price_validation_through": prepared.price_cutoff,
        "calendar": {
            "calendar_id": calendar.calendar_id,
            "digest": calendar.digest,
            "artifact": asdict(inputs[0].calendar_ref),
        },
        "calendar_coverage": [
            {"snapshot_id": str(item.snapshot.snapshot_id), **item.coverage} for item in inputs
        ],
        "source_quality": [
            {"snapshot_id": str(item.snapshot.snapshot_id), **item.source_quality}
            for item in inputs
        ],
        "quality_diagnostics": [
            {
                "snapshot_id": str(item.snapshot.snapshot_id),
                "diagnostics": [asdict(d) for d in item.diagnostics],
            }
            for item in inputs
        ],
        "return_unit": "fraction",
        "peer_definition": "fixed_explicit_peers_excluding_target",
        "outcome": "horizon_close_return_and_benchmark_peer_median_differences",
        "session_policy": "scheduled_calendar_with_explicit_assumed_close_clocks",
        "assessment": "BLOCKED_BY_DATA_QUALITY" if blocked else "INCONCLUSIVE",
        "analytical_state": "ANALYSIS_UNSAFE" if blocked else "INVESTIGATE",
        "blocked_reasons": blocked,
        "stages": stages,
        "measurements": measurements,
        "warnings": list(dict.fromkeys(warnings)),
        "skipped_stages": {
            "AI_EXPLANATION": "deterministic_slice",
            "HUMAN_REVIEW": "not_implemented",
        },
    }
    if prepared.attached:
        report["workflow_version"] = "2"
        report["issuer_evidence"] = prepared.attached
    if compare_issuer_periods:
        report["workflow_version"] = "3"
        report["issuer_period_changes_requested"] = True
    if include_summary:
        report["workflow_version"] = "4"
        report["calculation_version"] = "3"
        report["horizon_summaries_requested"] = True
        report["horizon_summaries"] = horizon_summaries
    report_ref = artifacts.put(canonical_json(report))
    artifacts.read(report_ref)
    return repository.save_run(CompletedRun(uuid4(), attempt_id, snapshot_ids, report_ref))
