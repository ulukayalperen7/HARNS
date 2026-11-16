"""Small executable example using invented listings and an invented index only."""

from datetime import UTC, date, datetime

from harns.domain.instruments import AssetClass, InstrumentRegistry, InstrumentSpec, SymbolAlias
from harns.domain.reference import DateRange, ProtectedUniverse, Provenance
from harns.domain.universes import MembershipChange, UniverseCatalog, UniverseKind


def run_reference_demo() -> dict[str, str | int | bool]:
    registry = InstrumentRegistry()
    start, change_date = date(2020, 1, 1), date(2020, 2, 1)
    initial = Provenance(
        "synthetic:demo", datetime(2020, 1, 1, tzinfo=UTC), datetime(2020, 1, 1, tzinfo=UTC)
    )
    update = Provenance(
        "synthetic:demo-update", datetime(2020, 2, 1, tzinfo=UTC), datetime(2020, 2, 1, tzinfo=UTC)
    )
    first = registry.register(
        InstrumentSpec("XDEMO", AssetClass.EQUITY, "TST"),
        key="demo:first",
        provenance=initial,
        aliases=(SymbolAlias("DEMO-A", DateRange(start)),),
    )
    second = registry.register(
        InstrumentSpec("XDEMO", AssetClass.EQUITY, "TST"),
        key="demo:second",
        provenance=initial,
        aliases=(SymbolAlias("DEMO-B", DateRange(start)),),
    )
    duplicate = registry.register(
        first.spec, key="demo:first", provenance=initial, aliases=first.aliases
    )
    catalog = UniverseCatalog(registry)
    system = catalog.create("Synthetic Demo Index", UniverseKind.SYSTEM, key="demo:index")
    old = catalog.synchronize(
        system.universe_id,
        MembershipChange(
            "initial", start, frozenset({first.instrument_id, second.instrument_id}), initial
        ),
        expected_head=None,
    )
    frozen = catalog.freeze(system.universe_id, start, known_by=initial.known_at)
    new = MembershipChange("update", change_date, frozenset({second.instrument_id}), update)
    catalog.synchronize(system.universe_id, new, expected_head=old.revision_id)
    protected = False
    try:
        catalog.set_custom_members(
            system.universe_id, new, expected_head=catalog.head(system.universe_id)
        )
    except ProtectedUniverse:
        protected = True
    return {
        "fixture": "synthetic; not actual index membership",
        "identity_reused": duplicate.instrument_id == first.instrument_id,
        "historical_members": len(catalog.membership_at(system.universe_id, start).change.members),
        "current_members": len(
            catalog.membership_at(system.universe_id, change_date).change.members
        ),
        "frozen_members": len(catalog.get_snapshot(frozen.snapshot_id).membership.change.members),
        "system_edit_blocked": protected,
    }
