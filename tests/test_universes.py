"""Synthetic membership timelines: expected sets are specified independently of selection logic."""

from dataclasses import FrozenInstanceError, replace
from datetime import date, datetime
from uuid import UUID, uuid4

import pytest

from harns.domain.instruments import InstrumentRegistry, SymbolAlias
from harns.domain.reference import Conflict, DateRange, NotFound, ProtectedUniverse, ValidationError
from harns.domain.universes import MembershipChange, UniverseCatalog, UniverseKind
from tests.reference_fixtures import CHANGE, START, alias, populated_registry, spec, stamp


@pytest.fixture
def registry() -> InstrumentRegistry:
    return populated_registry()


@pytest.fixture
def catalog(registry: InstrumentRegistry) -> UniverseCatalog:
    return UniverseCatalog(registry)


@pytest.fixture
def members(registry: InstrumentRegistry) -> tuple[UUID, UUID]:
    return (
        registry.resolve("ALPHA", on=START, venue="XTEST").instrument_id,
        registry.resolve("BETA", on=START, venue="XTEST").instrument_id,
    )


def test_custom_creation_rename_and_archive_preserve_identity(catalog: UniverseCatalog) -> None:
    original = catalog.create("Research List", UniverseKind.CUSTOM, key="create")
    renamed = catalog.rename_custom(original.universe_id, "Renamed List")
    assert renamed.universe_id == original.universe_id
    assert original.name == "Research List"
    assert catalog.create("Research List", UniverseKind.CUSTOM, key="create") == renamed
    archived = catalog.archive_custom(original.universe_id)
    assert catalog.archive_custom(original.universe_id) == archived
    assert catalog.list_universes() == ()
    assert catalog.list_universes(include_archived=True) == (archived,)
    with pytest.raises(ProtectedUniverse):
        catalog.rename_custom(original.universe_id, "Forbidden")


def test_creation_key_conflict_and_distinct_lists(catalog: UniverseCatalog) -> None:
    first = catalog.create("Research", UniverseKind.CUSTOM, key="a")
    second = catalog.create("Research", UniverseKind.CUSTOM, key="b")
    assert first.universe_id != second.universe_id
    with pytest.raises(Conflict):
        catalog.create("Different", UniverseKind.CUSTOM, key="a")


def test_system_operations_require_synchronization_boundary(
    catalog: UniverseCatalog,
    members: tuple[UUID, UUID],
) -> None:
    system = catalog.create("Synthetic Index", UniverseKind.SYSTEM, key="index")
    change = MembershipChange("one", START, frozenset(members), stamp())
    with pytest.raises(ProtectedUniverse):
        catalog.set_custom_members(system.universe_id, change, expected_head=None)
    with pytest.raises(ProtectedUniverse):
        catalog.rename_custom(system.universe_id, "Edited")
    with pytest.raises(ProtectedUniverse):
        catalog.archive_custom(system.universe_id)
    with pytest.raises(FrozenInstanceError):
        system.kind = UniverseKind.CUSTOM  # type: ignore[misc]
    synchronized = catalog.synchronize(system.universe_id, change, expected_head=None)
    assert synchronized.change.members == frozenset({members[0], members[1]})


def test_custom_lists_cannot_use_system_sync(catalog: UniverseCatalog) -> None:
    custom = catalog.create("Research", UniverseKind.CUSTOM, key="a")
    with pytest.raises(ProtectedUniverse):
        catalog.synchronize(
            custom.universe_id,
            MembershipChange("one", START, frozenset(), stamp()),
            expected_head=None,
        )


def test_custom_members_can_be_added_removed_and_shared(
    catalog: UniverseCatalog,
    members: tuple[UUID, UUID],
) -> None:
    first = catalog.create("Watchlist", UniverseKind.CUSTOM, key="a")
    second = catalog.create("Research", UniverseKind.CUSTOM, key="b")
    original = catalog.set_custom_members(
        first.universe_id,
        MembershipChange("one", START, frozenset([members[0], members[0]]), stamp()),
        expected_head=None,
    )
    added = catalog.set_custom_members(
        first.universe_id,
        MembershipChange("two", date(2020, 1, 2), frozenset(members), stamp(2)),
        expected_head=original.revision_id,
    )
    removed = catalog.set_custom_members(
        first.universe_id,
        MembershipChange("three", date(2020, 1, 3), frozenset({members[1]}), stamp(3)),
        expected_head=added.revision_id,
    )
    shared = catalog.set_custom_members(
        second.universe_id,
        MembershipChange("one", START, frozenset({members[1]}), stamp()),
        expected_head=None,
    )
    assert original.change.members == frozenset({members[0]})
    assert added.change.members == frozenset({members[0], members[1]})
    assert removed.change.members == shared.change.members == frozenset({members[1]})
    assert catalog.membership_at(first.universe_id, START) == original


def test_empty_membership_is_distinct_from_unknown_history(catalog: UniverseCatalog) -> None:
    universe = catalog.create("Empty Research", UniverseKind.CUSTOM, key="a")
    with pytest.raises(NotFound):
        catalog.membership_at(universe.universe_id, START)
    empty = catalog.set_custom_members(
        universe.universe_id,
        MembershipChange("empty", START, frozenset(), stamp()),
        expected_head=None,
    )
    assert catalog.membership_at(universe.universe_id, START).change.members == frozenset()
    assert catalog.freeze(universe.universe_id, START, known_by=stamp().known_at).instruments == ()
    assert empty.sequence == 1
    with pytest.raises(NotFound):
        catalog.membership_at(universe.universe_id, date(2019, 12, 31))


def test_future_announced_update_only_applies_at_its_effective_boundary(
    catalog: UniverseCatalog,
    members: tuple[UUID, UUID],
) -> None:
    universe = catalog.create("Synthetic Index", UniverseKind.SYSTEM, key="index")
    old = catalog.synchronize(
        universe.universe_id,
        MembershipChange("old", START, frozenset({members[0]}), stamp()),
        expected_head=None,
    )
    new = catalog.synchronize(
        universe.universe_id,
        MembershipChange("new", CHANGE, frozenset({members[1]}), stamp(10)),
        expected_head=old.revision_id,
    )
    assert catalog.membership_at(universe.universe_id, date(2020, 1, 31)) == old
    assert catalog.membership_at(universe.universe_id, CHANGE) == new
    assert catalog.membership_at(universe.universe_id, CHANGE, known_by=stamp(5).known_at) == old
    assert catalog.membership_at(universe.universe_id, CHANGE, known_by=stamp(10).known_at) == new


def test_historical_correction_preserves_original_vintage_and_later_boundary(
    catalog: UniverseCatalog,
    members: tuple[UUID, UUID],
) -> None:
    universe = catalog.create("Synthetic Index", UniverseKind.SYSTEM, key="index")
    old = catalog.synchronize(
        universe.universe_id,
        MembershipChange("old", START, frozenset({members[0]}), stamp()),
        expected_head=None,
    )
    later = catalog.synchronize(
        universe.universe_id,
        MembershipChange("later", CHANGE, frozenset({members[1]}), stamp(10)),
        expected_head=old.revision_id,
    )
    corrected = catalog.synchronize(
        universe.universe_id,
        MembershipChange(
            "correction",
            START,
            frozenset(members),
            stamp(20),
            supersedes=old.revision_id,
            reason="Synthetic missing-member correction",
        ),
        expected_head=later.revision_id,
    )
    assert catalog.membership_at(universe.universe_id, START).change.members == frozenset(members)
    assert catalog.membership_at(universe.universe_id, START, known_by=stamp(15).known_at) == old
    assert (
        catalog.membership_at(universe.universe_id, START, known_by=stamp(20).known_at) == corrected
    )
    assert catalog.membership_at(universe.universe_id, CHANGE) == later
    assert catalog.history(universe.universe_id) == (old, later, corrected)
    assert corrected.previous_revision == later.revision_id
    assert corrected.change.supersedes == old.revision_id


def test_late_received_historical_boundary_is_ordered_by_effective_date(
    catalog: UniverseCatalog,
    members: tuple[UUID, UUID],
) -> None:
    universe = catalog.create("Research", UniverseKind.CUSTOM, key="a")
    recent = catalog.set_custom_members(
        universe.universe_id,
        MembershipChange("recent", CHANGE, frozenset({members[1]}), stamp(10)),
        expected_head=None,
    )
    historical = catalog.set_custom_members(
        universe.universe_id,
        MembershipChange("historical", START, frozenset({members[0]}), stamp(1, ingested_day=20)),
        expected_head=recent.revision_id,
    )
    assert (
        catalog.membership_at(universe.universe_id, START, known_by=stamp(2).known_at) == historical
    )
    assert catalog.membership_at(universe.universe_id, CHANGE) == recent
    with pytest.raises(NotFound):
        catalog.membership_at(
            universe.universe_id, START, known_by=stamp(2).known_at, ingested_by=stamp(2).known_at
        )


def test_snapshots_survive_corrections_alias_changes_rename_and_archive(
    catalog: UniverseCatalog,
    registry: InstrumentRegistry,
    members: tuple[UUID, UUID],
) -> None:
    universe = catalog.create(
        "Fixed Research Cohort",
        UniverseKind.CUSTOM,
        key="cohort",
        metadata=(("context", "Synthetic cohort fixture"),),
    )
    original = catalog.set_custom_members(
        universe.universe_id,
        MembershipChange("original", START, frozenset(members), stamp()),
        expected_head=None,
    )
    snapshot = catalog.freeze(universe.universe_id, START, known_by=stamp(5).known_at)
    catalog.set_custom_members(
        universe.universe_id,
        MembershipChange(
            "correction",
            START,
            frozenset({members[1]}),
            stamp(10),
            supersedes=original.revision_id,
            reason="Synthetic correction",
        ),
        expected_head=original.revision_id,
    )
    registry.replace_aliases(
        members[0],
        (SymbolAlias("NEW", DateRange(START)),),
        expected_revision=1,
        key="mapping-correction",
        provenance=stamp(10),
    )
    catalog.rename_custom(universe.universe_id, "New Name")
    catalog.archive_custom(universe.universe_id)
    recovered = catalog.get_snapshot(snapshot.snapshot_id)
    assert recovered == snapshot
    assert recovered.universe.name == "Fixed Research Cohort"
    assert recovered.universe.archived is False
    assert recovered.membership.change.members == frozenset({members[0], members[1]})
    assert {r.instrument_id for r in recovered.instruments} == set(members)
    first = next(r for r in recovered.instruments if r.instrument_id == members[0])
    assert first.aliases == (alias(),)
    assert catalog.membership_at(universe.universe_id, START).change.members == frozenset(
        {members[1]}
    )
    with pytest.raises(FrozenInstanceError):
        snapshot.effective_on = CHANGE  # type: ignore[misc]
    with pytest.raises(ProtectedUniverse):
        catalog.set_custom_members(
            universe.universe_id, original.change, expected_head=catalog.head(universe.universe_id)
        )


def test_fixed_cohort_is_distinct_from_changing_system_index(
    catalog: UniverseCatalog,
    members: tuple[UUID, UUID],
) -> None:
    index = catalog.create("Synthetic Index", UniverseKind.SYSTEM, key="index")
    cohort = catalog.create(
        "Fixed Research Cohort",
        UniverseKind.CUSTOM,
        key="cohort",
        metadata=(("course_context", "CSE-481; synthetic test subset only"),),
    )
    fixed = catalog.set_custom_members(
        cohort.universe_id,
        MembershipChange("fixed", START, frozenset(members), stamp()),
        expected_head=None,
    )
    catalog.synchronize(
        index.universe_id,
        MembershipChange("index", START, frozenset({members[0]}), stamp()),
        expected_head=None,
    )
    assert index.universe_id != cohort.universe_id
    assert catalog.membership_at(cohort.universe_id, CHANGE) == fixed
    assert catalog.membership_at(index.universe_id, START).change.members == frozenset({members[0]})


def test_identical_updates_do_not_create_revisions_even_after_later_updates(
    catalog: UniverseCatalog,
    members: tuple[UUID, UUID],
) -> None:
    universe = catalog.create("Research", UniverseKind.CUSTOM, key="a")
    change = MembershipChange("first", START, frozenset(members), stamp())
    first = catalog.set_custom_members(universe.universe_id, change, expected_head=None)
    assert catalog.set_custom_members(universe.universe_id, change, expected_head=None) == first
    same = replace(change, key="different-receipt", provenance=stamp(2))
    assert (
        catalog.set_custom_members(universe.universe_id, same, expected_head=first.revision_id)
        == first
    )
    later = catalog.set_custom_members(
        universe.universe_id,
        MembershipChange("later", CHANGE, frozenset(), stamp(3)),
        expected_head=first.revision_id,
    )
    retry = replace(change, provenance=stamp(ingested_day=4))
    assert catalog.set_custom_members(universe.universe_id, retry, expected_head=None) == first
    assert catalog.history(universe.universe_id) == (first, later)


def test_unknown_members_and_stale_updates_leave_no_partial_state(
    catalog: UniverseCatalog,
    members: tuple[UUID, UUID],
) -> None:
    universe = catalog.create("Research", UniverseKind.CUSTOM, key="a")
    with pytest.raises(NotFound):
        catalog.set_custom_members(
            universe.universe_id,
            MembershipChange("bad", START, frozenset({members[0], uuid4()}), stamp()),
            expected_head=None,
        )
    assert catalog.history(universe.universe_id) == ()
    first = catalog.set_custom_members(
        universe.universe_id,
        MembershipChange("first", START, frozenset(members), stamp()),
        expected_head=None,
    )
    with pytest.raises(Conflict):
        catalog.set_custom_members(
            universe.universe_id,
            MembershipChange("stale", CHANGE, frozenset(), stamp(2)),
            expected_head=None,
        )
    assert catalog.history(universe.universe_id) == (first,)


def test_same_date_changes_require_explicit_correction_and_key_reuse_fails(
    catalog: UniverseCatalog,
    members: tuple[UUID, UUID],
) -> None:
    universe = catalog.create("Research", UniverseKind.CUSTOM, key="a")
    original = MembershipChange("first", START, frozenset(members), stamp())
    first = catalog.set_custom_members(universe.universe_id, original, expected_head=None)
    for candidate in (
        replace(original, members=frozenset()),
        replace(original, key="new-key", members=frozenset()),
    ):
        with pytest.raises(Conflict):
            catalog.set_custom_members(
                universe.universe_id, candidate, expected_head=first.revision_id
            )
    assert catalog.history(universe.universe_id) == (first,)


def test_corrections_require_current_target_and_cannot_change_effective_date(
    catalog: UniverseCatalog,
    members: tuple[UUID, UUID],
) -> None:
    universe = catalog.create("Research", UniverseKind.CUSTOM, key="a")
    first = catalog.set_custom_members(
        universe.universe_id,
        MembershipChange("first", START, frozenset(members), stamp()),
        expected_head=None,
    )
    for target, on in ((uuid4(), START), (first.revision_id, CHANGE)):
        with pytest.raises(Conflict):
            catalog.set_custom_members(
                universe.universe_id,
                MembershipChange("wrong-target", on, frozenset(), stamp(2), target, "Correction"),
                expected_head=first.revision_id,
            )
    correction = MembershipChange(
        "correct", START, frozenset(), stamp(2), first.revision_id, "Correction"
    )
    corrected = catalog.set_custom_members(
        universe.universe_id, correction, expected_head=first.revision_id
    )
    assert (
        catalog.set_custom_members(
            universe.universe_id, correction, expected_head=first.revision_id
        )
        == corrected
    )
    with pytest.raises(Conflict):
        catalog.set_custom_members(
            universe.universe_id,
            replace(correction, key="stale-target"),
            expected_head=corrected.revision_id,
        )


def test_correction_cannot_be_visible_before_original(catalog: UniverseCatalog) -> None:
    universe = catalog.create("Research", UniverseKind.CUSTOM, key="a")
    first = catalog.set_custom_members(
        universe.universe_id,
        MembershipChange("first", START, frozenset(), stamp(10)),
        expected_head=None,
    )
    with pytest.raises(Conflict):
        catalog.set_custom_members(
            universe.universe_id,
            MembershipChange(
                "bad",
                START,
                frozenset(),
                stamp(9, ingested_day=11),
                first.revision_id,
                "Backdated correction",
            ),
            expected_head=first.revision_id,
        )


def test_freeze_requires_instruments_visible_at_research_cutoff() -> None:
    registry = InstrumentRegistry()
    record = registry.register(spec(), key="late", provenance=stamp(10))
    catalog = UniverseCatalog(registry)
    universe = catalog.create("Research", UniverseKind.CUSTOM, key="a")
    catalog.set_custom_members(
        universe.universe_id,
        MembershipChange("first", START, frozenset({record.instrument_id}), stamp()),
        expected_head=None,
    )
    with pytest.raises(NotFound):
        catalog.freeze(universe.universe_id, START, known_by=stamp(5).known_at)


@pytest.mark.parametrize("name", ["", " ", " Research", "Research\nList"])
def test_invalid_names_are_rejected(catalog: UniverseCatalog, name: str) -> None:
    with pytest.raises(ValidationError):
        catalog.create(name, UniverseKind.CUSTOM, key="a")


def test_invalid_metadata_is_rejected(catalog: UniverseCatalog) -> None:
    with pytest.raises(ValidationError):
        catalog.create(
            "Research", UniverseKind.CUSTOM, key="a", metadata=(("key", "a"), ("key", "b"))
        )


def test_invalid_membership_inputs_are_rejected() -> None:
    with pytest.raises(ValidationError):
        MembershipChange("", START, frozenset(), stamp())
    with pytest.raises(ValidationError):
        MembershipChange("a", datetime(2020, 1, 1), frozenset(), stamp())
    with pytest.raises(ValidationError):
        MembershipChange("a", START, frozenset({UUID(int=0)}), stamp())
    with pytest.raises(ValidationError):
        MembershipChange("a", START, set(), stamp())  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        MembershipChange("a", START, frozenset(), stamp(), supersedes=uuid4())


def test_invalid_query_dates_are_rejected_even_without_history(catalog: UniverseCatalog) -> None:
    universe = catalog.create("Research", UniverseKind.CUSTOM, key="a")
    with pytest.raises(ValidationError):
        catalog.membership_at(universe.universe_id, datetime(2020, 1, 1))
    with pytest.raises(ValidationError):
        catalog.membership_at(universe.universe_id, START, known_by=datetime(2020, 1, 1))
    with pytest.raises(NotFound):
        catalog.get_snapshot(uuid4())


def test_freeze_cannot_omit_knowledge_cutoff_at_runtime(catalog: UniverseCatalog) -> None:
    universe = catalog.create("Research", UniverseKind.CUSTOM, key="a")
    catalog.set_custom_members(
        universe.universe_id,
        MembershipChange("empty", START, frozenset(), stamp()),
        expected_head=None,
    )
    with pytest.raises(ValidationError):
        catalog.freeze(universe.universe_id, START, known_by=None)  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        catalog.membership_at(universe.universe_id, START, ingested_by=stamp().ingested_at)


def test_receipts_cannot_backdate_ingestion(catalog: UniverseCatalog) -> None:
    universe = catalog.create("Research", UniverseKind.CUSTOM, key="a")
    first = catalog.set_custom_members(
        universe.universe_id,
        MembershipChange("first", START, frozenset(), stamp(10)),
        expected_head=None,
    )
    with pytest.raises(Conflict):
        catalog.set_custom_members(
            universe.universe_id,
            MembershipChange("backdated", CHANGE, frozenset(), stamp(9)),
            expected_head=first.revision_id,
        )
    assert catalog.history(universe.universe_id) == (first,)
