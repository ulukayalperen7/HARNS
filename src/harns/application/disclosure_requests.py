"""Bounded disclosure reaction requests over retained prices and source evidence."""

import json
import re
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, time
from hashlib import sha256
from typing import Any, Self
from uuid import UUID
from zoneinfo import ZoneInfoNotFoundError

from harns.analytics.disclosure import DisclosureReactionConfig
from harns.application.disclosure_issuer import IssuerEvidenceBinding
from harns.application.disclosure_research import (
    DisclosureResearchInput,
    ReactionAssumptions,
    prepare_disclosure_research,
)
from harns.application.lifecycle import MAX_ARTIFACT_BYTES
from harns.application.research import ResearchRepository
from harns.application.snapshots import ArtifactRef, ArtifactStore, SnapshotManifest, canonical_json
from harns.application.study_errors import StudyModeMismatchError
from harns.application.verification import (
    artifact_ref,
    read_json,
    require_fields,
    require_string,
    retain_verified,
)
from harns.domain.calendar import MarketCalendar
from harns.domain.reference import identifier, instant, text

MAX_SNAPSHOTS = 8
MAX_DISCLOSURES = 64
MAX_MANIFEST_BYTES = 65536


def _instant(value: object) -> datetime:
    value = require_string(value)
    if (
        re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
            r"(?:\.[0-9]{1,6})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])",
            value,
        )
        is None
    ):
        raise ValueError("disclosure timestamps require ISO date, time and UTC offset")
    return datetime.fromisoformat(value)


def _utc(value: datetime) -> datetime:
    instant(value)
    try:
        return value.astimezone(UTC)
    except OverflowError as error:
        raise ValueError("disclosure timestamp outside supported UTC range") from error


def _clock(value: object) -> time:
    value = require_string(value)
    if re.fullmatch(r"[0-9]{2}:[0-9]{2}(?::[0-9]{2})?", value) is None:
        raise ValueError("disclosure close clocks require HH:MM or HH:MM:SS")
    return time.fromisoformat(value)


def _assumptions(value: object) -> ReactionAssumptions | None:
    if value is None:
        return None
    fields = require_fields(value, {"publication_timezone", "full_close", "half_close"})
    timezone = require_string(fields["publication_timezone"])
    if not 1 <= len(timezone) <= 128:
        raise ValueError("bounded disclosure publication timezone required")
    try:
        return ReactionAssumptions(
            timezone, _clock(fields["full_close"]), _clock(fields["half_close"])
        )
    except ZoneInfoNotFoundError as error:
        raise ValueError("unknown disclosure publication timezone") from error


def _bounded_ref(ref: ArtifactRef, limit: int = MAX_ARTIFACT_BYTES) -> ArtifactRef:
    ref = artifact_ref(asdict(ref))
    if ref.size > limit:
        raise ValueError("disclosure source artifact size limit")
    return ref


class BoundedDisclosureArtifacts:
    def __init__(self, artifacts: ArtifactStore) -> None:
        self.artifacts = artifacts

    def put(self, payload: bytes) -> ArtifactRef:
        if len(payload) > MAX_ARTIFACT_BYTES:
            raise ValueError("disclosure artifact size limit")
        return retain_verified(payload, self.artifacts)

    def read(self, ref: ArtifactRef) -> bytes:
        bounded = _bounded_ref(ref)
        payload = self.artifacts.read(bounded)
        if len(payload) != bounded.size or sha256(payload).hexdigest() != bounded.digest:
            raise ValueError("disclosure artifact integrity mismatch")
        return payload


@dataclass(frozen=True)
class DisclosureIssuerRequest:
    disclosure_id: int
    issuer_ref: str
    assumed_available_at: datetime
    manifest: ArtifactRef

    def __post_init__(self) -> None:
        if type(self.disclosure_id) is not int or not 1 <= self.disclosure_id < 2**63:
            raise ValueError("issuer evidence requires a positive disclosure ID")
        text(self.issuer_ref, "issuer_ref")
        if len(self.issuer_ref) > 256:
            raise ValueError("issuer reference size limit")
        object.__setattr__(self, "assumed_available_at", _utc(self.assumed_available_at))
        _bounded_ref(self.manifest, MAX_MANIFEST_BYTES)

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "assumed_available_at": self.assumed_available_at.isoformat()}

    @classmethod
    def from_dict(cls, value: object) -> Self:
        fields = require_fields(
            value, {"disclosure_id", "issuer_ref", "assumed_available_at", "manifest"}
        )
        identity = fields["disclosure_id"]
        if type(identity) is not int:
            raise ValueError("issuer evidence disclosure ID requires an integer")
        return cls(
            identity,
            require_string(fields["issuer_ref"]),
            _instant(fields["assumed_available_at"]),
            artifact_ref(fields["manifest"]),
        )


@dataclass(frozen=True)
class DisclosureReactionRequest:
    snapshot_ids: tuple[UUID, ...]
    disclosure_refs: tuple[ArtifactRef, ...]
    issuer_evidence: tuple[DisclosureIssuerRequest, ...]
    as_of: datetime
    assumptions: ReactionAssumptions | None
    compare_issuer_periods: bool
    descriptive: bool

    def __post_init__(self) -> None:
        if (
            not isinstance(self.snapshot_ids, tuple)
            or not 4 <= len(self.snapshot_ids) <= MAX_SNAPSHOTS
        ):
            raise ValueError("disclosure reaction requires stock, index and two to six peers")
        for identity in self.snapshot_ids:
            identifier(identity)
        if len(set(self.snapshot_ids)) != len(self.snapshot_ids):
            raise ValueError("disclosure reaction requires distinct snapshot IDs")
        if (
            not isinstance(self.disclosure_refs, tuple)
            or not 1 <= len(self.disclosure_refs) <= MAX_DISCLOSURES
        ):
            raise ValueError("disclosure reaction requires one to 64 filing references")
        for ref in self.disclosure_refs:
            _bounded_ref(ref)
        if len(set(self.disclosure_refs)) != len(self.disclosure_refs):
            raise ValueError("disclosure reaction requires distinct filing references")
        if (
            not isinstance(self.issuer_evidence, tuple)
            or len(self.issuer_evidence) > len(self.disclosure_refs)
            or not all(isinstance(item, DisclosureIssuerRequest) for item in self.issuer_evidence)
            or len({item.disclosure_id for item in self.issuer_evidence})
            != len(self.issuer_evidence)
        ):
            raise ValueError("at most one issuer attachment per selected disclosure required")
        object.__setattr__(self, "as_of", _utc(self.as_of))
        if type(self.compare_issuer_periods) is not bool or type(self.descriptive) is not bool:
            raise ValueError("explicit disclosure research mode and comparison flag required")
        if self.compare_issuer_periods and not self.issuer_evidence:
            raise ValueError("issuer period changes require issuer evidence bindings")
        if self.assumptions is not None and not isinstance(self.assumptions, ReactionAssumptions):
            raise ValueError("typed disclosure clock assumptions required")
        if self.descriptive != (self.assumptions is not None):
            raise StudyModeMismatchError(
                "Descriptive disclosure studies require clock assumptions. "
                "Set the timezone and both close times or switch to strict mode."
                if self.descriptive
                else "Strict disclosure studies cannot use assumed clocks. "
                "Clear the assumptions or allow descriptive analysis."
            )
        if self.assumptions is not None and (
            len(self.assumptions.publication_timezone) > 128
            or self.assumptions.full_close.microsecond
            or self.assumptions.half_close.microsecond
        ):
            raise ValueError("bounded publication timezone and whole-second close clocks required")

    def to_dict(self) -> dict[str, Any]:
        return {
            "snapshot_ids": list(map(str, self.snapshot_ids)),
            "disclosure_refs": [asdict(ref) for ref in self.disclosure_refs],
            "issuer_evidence": [item.to_dict() for item in self.issuer_evidence],
            "parameters": {
                "as_of": self.as_of.isoformat(),
                "assumptions": self.assumptions.to_dict() if self.assumptions else None,
                "compare_issuer_periods": self.compare_issuer_periods,
            },
            "descriptive": self.descriptive,
        }

    def report_parameters(self, config: DisclosureReactionConfig) -> dict[str, Any]:
        result: dict[str, Any] = json.loads(canonical_json(asdict(config)))
        return result

    @classmethod
    def from_dict(cls, value: object) -> Self:
        fields = require_fields(
            value,
            {"snapshot_ids", "disclosure_refs", "issuer_evidence", "parameters", "descriptive"},
        )
        ids, refs, issuer = (
            fields["snapshot_ids"],
            fields["disclosure_refs"],
            fields["issuer_evidence"],
        )
        if (
            not isinstance(ids, list)
            or not 4 <= len(ids) <= MAX_SNAPSHOTS
            or not isinstance(refs, list)
            or not 1 <= len(refs) <= MAX_DISCLOSURES
            or not isinstance(issuer, list)
            or len(issuer) > len(refs)
        ):
            raise ValueError("disclosure request requires bounded source lists")
        params = require_fields(
            fields["parameters"], {"as_of", "assumptions", "compare_issuer_periods"}
        )
        descriptive, compare = fields["descriptive"], params["compare_issuer_periods"]
        if type(descriptive) is not bool or type(compare) is not bool:
            raise ValueError("explicit disclosure research mode and comparison flag required")
        return cls(
            tuple(UUID(require_string(item)) for item in ids),
            tuple(artifact_ref(item) for item in refs),
            tuple(DisclosureIssuerRequest.from_dict(item) for item in issuer),
            _instant(params["as_of"]),
            _assumptions(params["assumptions"]),
            compare,
            descriptive,
        )


@dataclass(frozen=True)
class DisclosureReactionInput:
    snapshots: tuple[SnapshotManifest, ...]
    config: DisclosureReactionConfig
    issuer_bindings: tuple[IssuerEvidenceBinding, ...]
    prepared: DisclosureResearchInput

    @property
    def calendar_ref(self) -> ArtifactRef:
        return self.prepared.prices[0].calendar_ref


def prepare_disclosure_reaction(
    request: DisclosureReactionRequest,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    *,
    calendar: MarketCalendar,
) -> DisclosureReactionInput:
    bounded = BoundedDisclosureArtifacts(artifacts)
    snapshots = tuple(research.get_snapshot(identity) for identity in request.snapshot_ids)
    for index, (identity, snapshot) in enumerate(zip(request.snapshot_ids, snapshots, strict=True)):
        if snapshot.snapshot_id != identity:
            raise ValueError("disclosure reaction snapshot identity mismatch")
        if len(snapshot.details_json.encode()) > MAX_MANIFEST_BYTES:
            raise ValueError("disclosure snapshot metadata size limit")
        details = read_json(snapshot.details_json.encode())
        expected = "index-points" if index == 1 else "quote-per-share"
        if not isinstance(details, dict) or details.get("price_unit") != expected:
            raise ValueError(
                "disclosure reaction price roles require ordered stock, index and peers"
            )
        bounded.read(snapshot.capture)
    stock, benchmark, *peers = (snapshot.symbol for snapshot in snapshots)
    config = DisclosureReactionConfig(stock, benchmark, tuple(peers), request.as_of)
    issuer = tuple(
        IssuerEvidenceBinding(
            item.disclosure_id,
            item.issuer_ref,
            item.assumed_available_at,
            bounded.read(item.manifest),
        )
        for item in request.issuer_evidence
    )
    prepared = prepare_disclosure_research(
        request.snapshot_ids,
        request.disclosure_refs,
        config,
        bounded,
        research,
        calendar=calendar,
        assumptions=request.assumptions,
        descriptive=request.descriptive,
        issuer_evidence=issuer,
    )
    if tuple(item.snapshot for item in prepared.prices) != snapshots:
        raise ValueError("disclosure reaction snapshots changed during preparation")
    return DisclosureReactionInput(snapshots, config, issuer, prepared)
