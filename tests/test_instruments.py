"""Independent expectations for synthetic listing identities and dated aliases."""

from dataclasses import FrozenInstanceError, replace
from datetime import date, datetime
from uuid import uuid4

import pytest

from harns.domain.instruments import InstrumentRegistry, InstrumentSpec, Issuer, SymbolAlias
from harns.domain.reference import Conflict, DateRange, NotFound, ValidationError
from tests.reference_fixtures import CHANGE, FIRST_ISIN, SECOND_ISIN, START, alias, spec, stamp


def test_duplicate_registration_is_idempotent_even_after_later_receipt() -> None:
    registry = InstrumentRegistry()
    first = registry.register(spec(), key="manual:one", provenance=stamp(), aliases=(alias(),))
    duplicate = registry.register(
        spec(), key="manual:one", provenance=stamp(ingested_day=4), aliases=(alias(), alias())
    )
    assert duplicate == first
    assert registry.history(first.instrument_id) == (first,)


def test_different_entry_methods_link_by_isin_and_venue() -> None:
    registry = InstrumentRegistry()
    first = registry.register(spec(), key="manual:one", provenance=stamp(), aliases=(alias(),))
    imported = registry.register(
        spec(),
        key="import:row-1",
        provenance=stamp(2),
        aliases=(alias("ALPHA.P", provider="synthetic-provider"),),
    )
    assert imported.instrument_id == first.instrument_id
    assert len(imported.aliases) == 2
    assert registry.resolve("ALPHA.P", on=START, provider="synthetic-provider") == imported
    with pytest.raises(NotFound):
        registry.resolve("ALPHA.P", on=START, provider="other-provider")


def test_same_security_on_another_venue_is_a_distinct_listing() -> None:
    registry = InstrumentRegistry()
    first = registry.register(spec(), key="a", provenance=stamp(), aliases=(alias(),))
    second = registry.register(
        spec(venue="XOTHER"), key="b", provenance=stamp(), aliases=(alias(),)
    )
    assert first.instrument_id != second.instrument_id
    assert registry.resolve("ALPHA", on=START, venue="XOTHER").instrument_id == second.instrument_id


def test_ticker_alone_conflicts_until_explicit_identity_resolution() -> None:
    registry = InstrumentRegistry()
    first = registry.register(spec(None), key="manual", provenance=stamp(), aliases=(alias(),))
    with pytest.raises(Conflict, match="resolve"):
        registry.register(spec(None), key="import", provenance=stamp(), aliases=(alias(),))
    resolved = registry.register(
        spec(),
        key="import",
        provenance=stamp(2),
        aliases=(alias(),),
        instrument_id=first.instrument_id,
    )
    assert resolved.instrument_id == first.instrument_id
    assert resolved.spec.isin == FIRST_ISIN
    assert first.spec.isin is None


def test_disagreeing_identity_signals_do_not_merge() -> None:
    registry = InstrumentRegistry()
    first = registry.register(spec(), key="a", provenance=stamp(), aliases=(alias(),))
    second = registry.register(
        spec(SECOND_ISIN), key="b", provenance=stamp(), aliases=(alias("BETA"),)
    )
    with pytest.raises(Conflict):
        registry.register(
            spec(SECOND_ISIN), key="c", provenance=stamp(), instrument_id=first.instrument_id
        )
    assert registry.history(first.instrument_id) == (first,)
    assert registry.history(second.instrument_id) == (second,)


def test_conflicting_request_key_is_not_silently_reused() -> None:
    registry = InstrumentRegistry()
    registry.register(spec(), key="source:record", provenance=stamp())
    with pytest.raises(Conflict, match="Request key"):
        registry.register(spec(SECOND_ISIN), key="source:record", provenance=stamp())


def test_conflicting_currency_or_issuer_requires_resolution() -> None:
    registry = InstrumentRegistry()
    registry.register(spec(), key="a", provenance=stamp())
    with pytest.raises(Conflict):
        registry.register(replace(spec(), quote_asset="OTHER"), key="b", provenance=stamp())
    with pytest.raises(NotFound):
        registry.register(replace(spec(), issuer_id=uuid4()), key="c", provenance=stamp())


def test_issuer_identity_is_separate_and_names_do_not_merge_issuers() -> None:
    registry = InstrumentRegistry()
    issuer = registry.register_issuer(Issuer(uuid4(), "Synthetic Company", "synthetic:issuer"))
    other = registry.register_issuer(Issuer(uuid4(), issuer.legal_name, "synthetic:other"))
    assert issuer.issuer_id != other.issuer_id
    first = registry.register(
        replace(spec(), issuer_id=issuer.issuer_id), key="a", provenance=stamp()
    )
    second = registry.register(
        replace(spec(SECOND_ISIN), issuer_id=issuer.issuer_id), key="b", provenance=stamp()
    )
    assert first.instrument_id != second.instrument_id
    assert registry.get_issuer(first.spec.issuer_id) == issuer  # type: ignore[arg-type]
    assert registry.register_issuer(issuer) == issuer
    with pytest.raises(Conflict):
        registry.register_issuer(replace(issuer, legal_name="Different Company"))


def test_ticker_rename_preserves_identity_and_original_record() -> None:
    registry = InstrumentRegistry()
    original = registry.register(spec(), key="a", provenance=stamp(), aliases=(alias(),))
    renamed = registry.replace_aliases(
        original.instrument_id,
        (alias(end=CHANGE), SymbolAlias("RENAMED", DateRange(CHANGE))),
        expected_revision=1,
        key="rename",
        provenance=stamp(10),
    )
    assert renamed.instrument_id == original.instrument_id
    assert registry.resolve("ALPHA", on=date(2020, 1, 31), venue="XTEST") == renamed
    assert registry.resolve("RENAMED", on=CHANGE, venue="XTEST") == renamed
    with pytest.raises(NotFound):
        registry.resolve("ALPHA", on=CHANGE, venue="XTEST")
    assert (
        registry.resolve("ALPHA", on=CHANGE, venue="XTEST", known_by=stamp(5).known_at) == original
    )
    assert original.aliases == (alias(),)
    assert registry.history(original.instrument_id) == (original, renamed)


def test_symbol_reuse_requires_nonoverlapping_intervals() -> None:
    registry = InstrumentRegistry()
    first = registry.register(spec(), key="old", provenance=stamp(), aliases=(alias(end=CHANGE),))
    second = registry.register(
        spec(SECOND_ISIN),
        key="new",
        provenance=stamp(),
        aliases=(SymbolAlias("ALPHA", DateRange(CHANGE)),),
    )
    assert registry.resolve("ALPHA", on=START, venue="XTEST").instrument_id == first.instrument_id
    assert registry.resolve("ALPHA", on=CHANGE, venue="XTEST").instrument_id == second.instrument_id
    with pytest.raises(Conflict):
        registry.register(spec(None), key="overlap", provenance=stamp(), aliases=(alias(),))


def test_provider_alias_is_unique_even_across_venues() -> None:
    registry = InstrumentRegistry()
    registry.register(spec(), key="a", provenance=stamp(), aliases=(alias(provider="feed"),))
    with pytest.raises(Conflict):
        registry.register(
            spec(venue="XOTHER"), key="b", provenance=stamp(), aliases=(alias(provider="feed"),)
        )


def test_overlapping_tickers_and_stale_replacements_fail_atomically() -> None:
    registry = InstrumentRegistry()
    first = registry.register(spec(), key="a", provenance=stamp(), aliases=(alias(),))
    with pytest.raises(Conflict):
        registry.replace_aliases(
            first.instrument_id,
            (alias(), alias("OTHER")),
            expected_revision=1,
            key="bad",
            provenance=stamp(2),
        )
    with pytest.raises(Conflict):
        registry.replace_aliases(
            first.instrument_id, (), expected_revision=2, key="stale", provenance=stamp(2)
        )
    assert registry.history(first.instrument_id) == (first,)


def test_visibility_distinguishes_public_knowledge_from_possession() -> None:
    registry = InstrumentRegistry()
    first = registry.register(
        spec(), key="a", provenance=stamp(1, ingested_day=10), aliases=(alias(),)
    )
    assert registry.get(first.instrument_id, known_by=stamp(5).known_at) == first
    with pytest.raises(NotFound):
        registry.get(first.instrument_id, known_by=stamp(5).known_at, ingested_by=stamp(5).known_at)


def test_mapping_replacement_cannot_backdate_knowledge() -> None:
    registry = InstrumentRegistry()
    first = registry.register(spec(), key="a", provenance=stamp(10), aliases=(alias(),))
    with pytest.raises(Conflict):
        registry.replace_aliases(
            first.instrument_id, (), expected_revision=1, key="bad", provenance=stamp(9)
        )


@pytest.mark.parametrize("value", ["", "US123", "zz0000000016", "ZZ0000000017", "ZZ00000000!6"])
def test_malformed_isin_is_rejected(value: str) -> None:
    with pytest.raises(ValidationError):
        spec(value)


@pytest.mark.parametrize("value", ["", " XTEST", "xTest", "TEST VENUE", "XTEST\n"])
def test_invalid_venue_is_rejected(value: str) -> None:
    with pytest.raises(ValidationError):
        spec(venue=value)


@pytest.mark.parametrize("end", [START, date(2019, 12, 31)])
def test_invalid_effective_ranges_are_rejected(end: date) -> None:
    with pytest.raises(ValidationError):
        DateRange(START, end)


def test_datetime_cannot_silently_be_used_as_effective_date() -> None:
    with pytest.raises(ValidationError):
        DateRange(datetime(2020, 1, 1))


def test_naive_availability_and_mutable_records_are_rejected() -> None:
    with pytest.raises(ValidationError):
        replace(stamp(), known_at=datetime(2020, 1, 1))
    with pytest.raises(FrozenInstanceError):
        spec().venue = "CHANGED"  # type: ignore[misc]


def test_missing_ids_and_unscoped_ticker_are_explicit_errors() -> None:
    registry = InstrumentRegistry()
    with pytest.raises(NotFound):
        registry.get(uuid4())
    with pytest.raises(ValidationError):
        registry.resolve("ALPHA", on=START)


def test_unknown_asset_type_is_not_silently_accepted() -> None:
    with pytest.raises(ValidationError):
        InstrumentSpec("XTEST", "unrecognized", "TST")  # type: ignore[arg-type]


def test_conflicting_historical_alias_evidence_is_explicit() -> None:
    registry = InstrumentRegistry()
    first = registry.register(spec(), key="old", provenance=stamp(), aliases=(alias(),))
    registry.replace_aliases(
        first.instrument_id,
        (alias(end=CHANGE),),
        expected_revision=1,
        key="late-confirmed-end",
        provenance=stamp(20),
    )
    second = registry.register(
        spec(SECOND_ISIN),
        key="reuse",
        provenance=stamp(10),
        aliases=(SymbolAlias("ALPHA", DateRange(CHANGE)),),
    )
    with pytest.raises(Conflict, match="ambiguous"):
        registry.resolve("ALPHA", on=CHANGE, venue="XTEST", known_by=stamp(15).known_at)
    assert (
        registry.resolve("ALPHA", on=CHANGE, venue="XTEST", known_by=stamp(20).known_at) == second
    )


def test_alias_replacement_retry_does_not_append_history() -> None:
    registry = InstrumentRegistry()
    first = registry.register(spec(), key="first", provenance=stamp(), aliases=(alias(),))
    renamed = registry.replace_aliases(
        first.instrument_id, (alias("NEW"),), expected_revision=1, key="rename", provenance=stamp(2)
    )
    retry = registry.replace_aliases(
        first.instrument_id,
        (alias("NEW"),),
        expected_revision=1,
        key="rename",
        provenance=stamp(2, ingested_day=3),
    )
    assert retry == renamed
    assert registry.history(first.instrument_id) == (first, renamed)


def test_symbol_lookup_validates_cutoffs_even_without_records() -> None:
    registry = InstrumentRegistry()
    with pytest.raises(ValidationError):
        registry.resolve("ALPHA", on=START, venue="XTEST", known_by=datetime(2020, 1, 1))
    with pytest.raises(ValidationError):
        registry.resolve("ALPHA", on=START, venue="XTEST", ingested_by=stamp().ingested_at)


def test_registration_cannot_create_an_unidentifiable_listing() -> None:
    with pytest.raises(ValidationError):
        InstrumentRegistry().register(spec(None), key="anonymous", provenance=stamp())
