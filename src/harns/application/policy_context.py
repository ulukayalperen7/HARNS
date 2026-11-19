"""Effective policy states under explicit unverified availability assumptions."""

from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, time
from decimal import localcontext
from typing import Any
from zoneinfo import ZoneInfo

from harns.application.policy import PolicySource, load_policy
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    read_json,
    require_fields,
    require_string,
    retain_verified,
)
from harns.domain.reference import calendar_date, instant

MAX_INDEX_BYTES = 8 * 1024 * 1024
_ZONES = {PolicySource.CBRT: "Europe/Istanbul", PolicySource.FED: "America/New_York"}


@dataclass(frozen=True)
class PolicyContextConfig:
    start: date
    as_of: datetime
    assumed_effective_time: time | None = None

    def __post_init__(self) -> None:
        calendar_date(self.start)
        instant(self.as_of)
        object.__setattr__(self, "as_of", self.as_of.astimezone(UTC))
        if self.start > self.as_of.astimezone(ZoneInfo("Europe/Istanbul")).date():
            raise ValueError("policy start must not follow cutoff")
        if self.assumed_effective_time is not None and (
            type(self.assumed_effective_time) is not time
            or self.assumed_effective_time.tzinfo is not None
        ):
            raise ValueError("assumed effective clock must be naive")


@dataclass(frozen=True)
class PolicyContextPublication:
    report: ArtifactRef
    selected_count: int
    excluded_count: int


def _assumed_at(day: date, clock: time, zone: ZoneInfo) -> datetime:
    wall = datetime.combine(day, clock)
    first = wall.replace(tzinfo=zone, fold=0)
    if (
        first.utcoffset() != wall.replace(tzinfo=zone, fold=1).utcoffset()
        or first.astimezone(UTC).astimezone(zone).replace(tzinfo=None) != wall
    ):
        raise ValueError("ambiguous or nonexistent assumed effective clock")
    return first.astimezone(UTC)


def build_policy_context(
    index: bytes,
    config: PolicyContextConfig,
    artifacts: ArtifactStore,
    *,
    descriptive: bool = False,
) -> PolicyContextPublication:
    if descriptive != (config.assumed_effective_time is not None):
        raise ValueError("descriptive policy context requires explicit effective clock")
    if not index or len(index) > MAX_INDEX_BYTES:
        raise ValueError("policy index size limit")
    document = require_fields(read_json(index), {"schema_version", "manifests"})
    manifests = document["manifests"]
    if document["schema_version"] != "1" or not isinstance(manifests, list) or not manifests:
        raise ValueError("unsupported policy index")
    entries = [load_policy(canonical_json(item), artifacts) for item in manifests]
    if len({item.source for item, _ in entries}) != len(entries):
        raise ValueError("select one explicit policy vintage per series")
    series: dict[str, object] = {}
    excluded: list[dict[str, object]] = []
    selected_count = 0
    for imported, history in sorted(entries, key=lambda item: item[0].source.value):
        source: dict[str, object] = {
            "source": imported.source.value,
            "capture": asdict(imported.capture),
            "source_report": asdict(imported.report),
            "source_url": imported.source_url,
            "retrieved_at": imported.retrieved_at,
        }
        admitted: list[dict[str, object]] = []
        seed: dict[str, object] | None = None
        for rate in history.rates:
            if not descriptive:
                excluded.append(
                    source
                    | {
                        "effective_date": rate.effective_date.isoformat(),
                        "reason": "historical_policy_eligibility_unverified",
                    }
                )
                continue
            assert config.assumed_effective_time is not None
            assumed = _assumed_at(
                rate.effective_date,
                config.assumed_effective_time,
                ZoneInfo(_ZONES[imported.source]),
            )
            record: dict[str, object] = asdict(rate) | {
                "effective_date": rate.effective_date.isoformat(),
                "assumed_effective_at": assumed.isoformat(),
            }
            if assumed > config.as_of:
                excluded.append(
                    source
                    | {
                        "effective_date": rate.effective_date.isoformat(),
                        "reason": "assumed_effective_after_cutoff",
                    }
                )
            elif rate.effective_date < config.start:
                if seed is not None:
                    excluded.append(
                        source
                        | {
                            "effective_date": seed["effective_date"],
                            "reason": "superseded_pre_window_state",
                        }
                    )
                seed = record
            else:
                admitted.append(record)
        if seed is not None or admitted:
            series[history.series.value] = source | {
                "source_timezone": _ZONES[imported.source],
                "seed": seed,
                "changes": admitted,
                "active": admitted[-1] if admitted else seed,
                "seed_missing": seed is None,
                "point_in_time_eligible": False,
            }
            selected_count += len(admitted) + (seed is not None)
    source_index = retain_verified(index, artifacts)
    report = {
        "schema_version": "1",
        "workflow": "retained_effective_policy_context",
        "workflow_version": "1",
        "mode": "descriptive_assumed_latest_vintage" if descriptive else "strict",
        "parameters": {
            "start": config.start.isoformat(),
            "as_of": config.as_of.isoformat(),
            "assumed_effective_time": config.assumed_effective_time.isoformat()
            if config.assumed_effective_time is not None
            else None,
        },
        "source_index": asdict(source_index),
        "series": series,
        "excluded_sources": excluded,
        "point_in_time_eligible": False,
        "analytical_state": "INVESTIGATE" if series else "ANALYSIS_UNSAFE",
        "warnings": [
            "captured_policy_vintage_not_verified_historical_availability",
            "effective_clock_is_assumed_not_announcement_or_known_at",
            "effective_state_persistence_not_missing_observation_interpolation",
            "unchanged_meetings_and_announcement_surprises_not_observed",
            "policy_levels_do_not_establish_causal_stock_effects",
        ],
    }
    with localcontext() as context:
        context.capitals = 1
        payload = canonical_json(report)
    ref = retain_verified(payload, artifacts)
    return PolicyContextPublication(ref, selected_count, len(excluded))


def load_policy_context(ref: ArtifactRef, artifacts: ArtifactStore) -> dict[str, Any]:
    ref = artifact_ref(asdict(ref))
    if ref.size > 16 * 1024 * 1024:
        raise ValueError("policy context report size limit")
    report = read_json(artifacts.read(ref))
    if (
        not isinstance(report, dict)
        or report.get("schema_version") != "1"
        or report.get("workflow_version") != "1"
    ):
        raise ValueError("unsupported policy context report")
    fields = require_fields(report.get("parameters"), {"start", "as_of", "assumed_effective_time"})
    clock = fields["assumed_effective_time"]
    config = PolicyContextConfig(
        date.fromisoformat(require_string(fields["start"])),
        datetime.fromisoformat(require_string(fields["as_of"])),
        time.fromisoformat(require_string(clock)) if clock is not None else None,
    )
    mode = require_string(report.get("mode"))
    if mode not in {"strict", "descriptive_assumed_latest_vintage"}:
        raise ValueError("unsupported policy context mode")
    index_ref = artifact_ref(report.get("source_index"))
    if index_ref.size > MAX_INDEX_BYTES:
        raise ValueError("policy index size limit")
    index = artifacts.read(index_ref)
    reproduced = build_policy_context(
        index,
        config,
        RetainedArtifacts(artifacts),
        descriptive=mode == "descriptive_assumed_latest_vintage",
    )
    if reproduced.report != ref:
        raise ValueError("policy report differs from reproduced retained sources")
    return report
