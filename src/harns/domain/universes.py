"""Versioned full-membership updates, controlled system lists and frozen research selections."""

from dataclasses import dataclass, replace
from datetime import date, datetime
from enum import StrEnum
from typing import Protocol
from uuid import UUID, uuid4

from harns.domain.instruments import Instrument
from harns.domain.reference import (
    Conflict,
    NotFound,
    ProtectedUniverse,
    Provenance,
    ValidationError,
    calendar_date,
    identifier,
    instant,
    text,
    visibility_cutoffs,
)


class InstrumentLookup(Protocol):
    """The actual instrument-read dependency of membership validation and freezing."""

    def get(
        self,
        instrument_id: UUID,
        *,
        known_by: datetime | None = None,
        ingested_by: datetime | None = None,
    ) -> Instrument: ...


class UniverseKind(StrEnum):
    SYSTEM = "system"
    CUSTOM = "custom"


@dataclass(frozen=True, slots=True)
class Universe:
    universe_id: UUID
    name: str
    kind: UniverseKind
    metadata: tuple[tuple[str, str], ...]
    archived: bool = False


@dataclass(frozen=True, slots=True)
class MembershipChange:
    """Complete membership from an effective date; corrections explicitly supersede a revision."""

    key: str
    effective_from: date
    members: frozenset[UUID]
    provenance: Provenance
    supersedes: UUID | None = None
    reason: str | None = None

    def __post_init__(self) -> None:
        text(self.key, "membership request key")
        calendar_date(self.effective_from)
        if not isinstance(self.members, frozenset):
            raise ValidationError("members must be a frozenset of instrument IDs.")
        for member in self.members:
            identifier(member)
        if not isinstance(self.provenance, Provenance):
            raise ValidationError("Membership updates require provenance.")
        if self.supersedes is not None:
            identifier(self.supersedes)
            if self.reason is None:
                raise ValidationError("Historical corrections require a reason.")
        if self.reason is not None:
            text(self.reason, "reason")

    @property
    def fact_key(self) -> tuple[object, ...]:
        return (
            self.effective_from,
            self.members,
            self.provenance.fact_key,
            self.supersedes,
            self.reason,
        )


@dataclass(frozen=True, slots=True)
class MembershipRevision:
    revision_id: UUID
    universe_id: UUID
    sequence: int
    previous_revision: UUID | None
    change: MembershipChange


@dataclass(frozen=True, slots=True)
class FrozenUniverse:
    """An immutable selection, including the precise instrument records used to resolve it."""

    snapshot_id: UUID
    universe: Universe
    membership: MembershipRevision
    effective_on: date
    known_by: datetime
    ingested_by: datetime | None
    instruments: tuple[Instrument, ...]


class UniverseCatalog:
    """Single-process storage; archive replaces deletion so references and history survive."""

    def __init__(self, instruments: InstrumentLookup) -> None:
        self._instruments = instruments
        self._universes: dict[UUID, Universe] = {}
        self._creations: dict[str, Universe] = {}
        self._history: dict[UUID, list[MembershipRevision]] = {}
        self._updates: dict[tuple[UUID, str], tuple[MembershipChange, MembershipRevision]] = {}
        self._snapshots: dict[UUID, FrozenUniverse] = {}

    def create(
        self,
        name: str,
        kind: UniverseKind,
        *,
        key: str,
        metadata: tuple[tuple[str, str], ...] = (),
    ) -> Universe:
        text(name, "universe name")
        text(key, "creation key")
        if not isinstance(kind, UniverseKind):
            raise ValidationError("kind must be a UniverseKind.")
        if not isinstance(metadata, tuple) or any(
            not isinstance(pair, tuple) or len(pair) != 2 for pair in metadata
        ):
            raise ValidationError("metadata must be immutable key/value pairs.")
        for field, value in metadata:
            text(field, "metadata key")
            text(value, "metadata value")
        if len({field for field, _ in metadata}) != len(metadata):
            raise ValidationError("Metadata keys must be unique.")
        metadata = tuple(sorted(metadata))
        previous = self._creations.get(key)
        if previous is not None:
            if (previous.name, previous.kind, previous.metadata) != (name, kind, metadata):
                raise Conflict("Creation key already identifies a different universe definition.")
            return self.get(previous.universe_id)
        universe = Universe(uuid4(), name, kind, metadata)
        self._universes[universe.universe_id] = universe
        self._creations[key] = universe
        self._history[universe.universe_id] = []
        return universe

    def get(self, universe_id: UUID) -> Universe:
        identifier(universe_id)
        try:
            return self._universes[universe_id]
        except KeyError:
            raise NotFound("Unknown universe.") from None

    def list_universes(self, *, include_archived: bool = False) -> tuple[Universe, ...]:
        return tuple(
            sorted(
                (u for u in self._universes.values() if include_archived or not u.archived),
                key=lambda u: (u.name, str(u.universe_id)),
            )
        )

    def _editable(self, universe_id: UUID, kind: UniverseKind) -> Universe:
        universe = self.get(universe_id)
        if universe.kind is not kind or universe.archived:
            raise ProtectedUniverse(
                "Operation is unavailable for this universe kind or archive state."
            )
        return universe

    def rename_custom(self, universe_id: UUID, name: str) -> Universe:
        universe = self._editable(universe_id, UniverseKind.CUSTOM)
        text(name, "universe name")
        result = replace(universe, name=name)
        self._universes[universe_id] = result
        return result

    def archive_custom(self, universe_id: UUID) -> Universe:
        universe = self.get(universe_id)
        if universe.kind is not UniverseKind.CUSTOM:
            raise ProtectedUniverse(
                "System universes cannot be archived by ordinary list operations."
            )
        result = replace(universe, archived=True)
        self._universes[universe_id] = result
        return result

    def history(self, universe_id: UUID) -> tuple[MembershipRevision, ...]:
        self.get(universe_id)
        return tuple(self._history[universe_id])

    def head(self, universe_id: UUID) -> UUID | None:
        history = self.history(universe_id)
        return history[-1].revision_id if history else None

    def set_custom_members(
        self,
        universe_id: UUID,
        change: MembershipChange,
        *,
        expected_head: UUID | None,
    ) -> MembershipRevision:
        """Add/remove instruments by replacing the full dated membership set."""
        self._editable(universe_id, UniverseKind.CUSTOM)
        return self._apply(universe_id, change, expected_head)

    def synchronize(
        self,
        universe_id: UUID,
        change: MembershipChange,
        *,
        expected_head: UUID | None,
    ) -> MembershipRevision:
        """Trusted integration boundary, not a live fetch or an authorization mechanism."""
        self._editable(universe_id, UniverseKind.SYSTEM)
        return self._apply(universe_id, change, expected_head)

    def _apply(
        self,
        universe_id: UUID,
        change: MembershipChange,
        expected_head: UUID | None,
    ) -> MembershipRevision:
        request_key = universe_id, change.key
        receipt = self._updates.get(request_key)
        if receipt is not None:
            if receipt[0].fact_key != change.fact_key:
                raise Conflict("Membership request key already has a different payload.")
            return receipt[1]
        history = self._history[universe_id]
        if self.head(universe_id) != expected_head:
            raise Conflict("Universe history changed; refresh before submitting this update.")
        for member in change.members:
            self._instruments.get(member)
        if history and change.provenance.ingested_at < history[-1].change.provenance.ingested_at:
            raise Conflict("A new receipt cannot precede the latest ingestion time.")
        same_date = [r for r in history if r.change.effective_from == change.effective_from]
        existing = same_date[-1] if same_date else None
        if change.supersedes is not None:
            if existing is None or existing.revision_id != change.supersedes:
                raise Conflict(
                    "Correction must supersede the latest revision at the same effective date."
                )
            change.provenance.follows(existing.change.provenance)
        elif existing is not None:
            if existing.change.members != change.members:
                raise Conflict(
                    "Changing an existing effective-date boundary requires a correction."
                )
            self._updates[request_key] = change, existing
            return existing
        revision = MembershipRevision(uuid4(), universe_id, len(history) + 1, expected_head, change)
        history.append(revision)
        self._updates[request_key] = change, revision
        return revision

    def membership_at(
        self,
        universe_id: UUID,
        on: date,
        *,
        known_by: datetime | None = None,
        ingested_by: datetime | None = None,
    ) -> MembershipRevision:
        """Latest visible revision at the most recent effective boundary on or before on."""
        calendar_date(on)
        visibility_cutoffs(known_by, ingested_by)
        boundaries: dict[date, MembershipRevision] = {}
        for revision in self.history(universe_id):
            change = revision.change
            if change.effective_from <= on and change.provenance.visible(known_by, ingested_by):
                boundaries[change.effective_from] = revision
        if not boundaries:
            raise NotFound("No evidenced membership at the requested date and visibility cutoffs.")
        return boundaries[max(boundaries)]

    def freeze(
        self,
        universe_id: UUID,
        on: date,
        *,
        known_by: datetime,
        ingested_by: datetime | None = None,
    ) -> FrozenUniverse:
        instant(known_by)
        membership = self.membership_at(universe_id, on, known_by=known_by, ingested_by=ingested_by)
        records = tuple(
            self._instruments.get(member, known_by=known_by, ingested_by=ingested_by)
            for member in sorted(membership.change.members, key=str)
        )
        snapshot = FrozenUniverse(
            uuid4(), self.get(universe_id), membership, on, known_by, ingested_by, records
        )
        self._snapshots[snapshot.snapshot_id] = snapshot
        return snapshot

    def get_snapshot(self, snapshot_id: UUID) -> FrozenUniverse:
        identifier(snapshot_id)
        try:
            return self._snapshots[snapshot_id]
        except KeyError:
            raise NotFound("Unknown frozen universe.") from None
