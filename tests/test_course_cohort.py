"""The course configuration must not masquerade as historical index evidence."""

import json
from collections import Counter
from dataclasses import FrozenInstanceError
from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from harns.domain.course_cohort import CourseCohort, course_cohort

START = date(2020, 1, 1)
AS_OF = date(2020, 12, 31)
FREEZE = datetime(2026, 11, 19, 12, tzinfo=UTC)
SOURCE_PAIRS = (
    ("ASELS", "Technology / Defense"),
    ("TUPRS", "Petroleum / Refining"),
    ("BIMAS", "Retail Trade"),
    ("THYAO", "Transportation / Airlines"),
    ("AKBNK", "Banking"),
    ("KCHOL", "Holding / Investment"),
    ("EREGL", "Basic Metals / Steel"),
    ("TCELL", "Telecommunications"),
    ("CCOLA", "Food & Beverage"),
    ("MGROS", "Retail Trade"),
    ("SASA", "Chemicals / Plastics"),
    ("TRALT", "Mining"),
    ("FROTO", "Automotive"),
    ("ENKAI", "Construction"),
    ("PGSUS", "Transportation / Airlines"),
    ("MPARK", "Healthcare"),
    ("EKGYO", "Real Estate Investment Trust"),
    ("GUBRF", "Chemicals / Fertilizer"),
    ("TURSG", "Insurance"),
    ("ENJSA", "Electric Utilities"),
    ("TTKOM", "Telecommunications"),
    ("OYAKC", "Cement"),
    ("AKSEN", "Electric Utilities"),
    ("ISMEN", "Brokerage / Capital Markets"),
    ("ARCLK", "Durables / Machinery"),
    ("ECILC", "Healthcare / Pharmaceuticals"),
    ("MAVI", "Retail / Apparel"),
    ("PETKM", "Petrochemicals"),
    ("TOASO", "Automotive"),
    ("KRDMD", "Basic Metals / Steel"),
)


def test_exact_source_pairs_and_order_are_frozen() -> None:
    cohort = course_cohort(START, AS_OF, FREEZE)
    assert isinstance(cohort, CourseCohort)
    assert tuple((member.symbol, member.sector_label) for member in cohort.members) == SOURCE_PAIRS
    assert cohort.symbols == tuple(symbol for symbol, _ in SOURCE_PAIRS)
    assert Counter(Counter(label for _, label in SOURCE_PAIRS).values()) == {1: 18, 2: 6}
    for symbol, label in SOURCE_PAIRS:
        assert cohort.sector_label(symbol) == label


@pytest.mark.parametrize(
    ("symbol", "expected"),
    [
        ("EREGL", ("KRDMD",)),
        ("KRDMD", ("EREGL",)),
        ("BIMAS", ("MGROS",)),
        ("MGROS", ("BIMAS",)),
        ("THYAO", ("PGSUS",)),
        ("PGSUS", ("THYAO",)),
        ("TCELL", ("TTKOM",)),
        ("TTKOM", ("TCELL",)),
        ("FROTO", ("TOASO",)),
        ("TOASO", ("FROTO",)),
        ("ENJSA", ("AKSEN",)),
        ("AKSEN", ("ENJSA",)),
    ],
)
def test_peers_exclude_target_and_preserve_exact_sector_groups(
    symbol: str, expected: tuple[str, ...]
) -> None:
    assert course_cohort(START, AS_OF, FREEZE).peer_codes(symbol) == expected


def test_all_singletons_have_no_peers() -> None:
    cohort = course_cohort(START, AS_OF, FREEZE)
    singletons = (
        "ASELS",
        "TUPRS",
        "AKBNK",
        "KCHOL",
        "CCOLA",
        "SASA",
        "TRALT",
        "ENKAI",
        "MPARK",
        "EKGYO",
        "GUBRF",
        "TURSG",
        "OYAKC",
        "ISMEN",
        "ARCLK",
        "ECILC",
        "MAVI",
        "PETKM",
    )
    assert all(cohort.peer_codes(symbol) == () for symbol in singletons)


@pytest.mark.parametrize("symbol", ["eregl", "EREGL.IS", "UNKNOWN", " EREGL", ""])
def test_unknown_or_noncanonical_symbols_fail_without_guessing(symbol: str) -> None:
    cohort = course_cohort(START, AS_OF, FREEZE)
    with pytest.raises(ValueError):
        cohort.peer_codes(symbol)
    with pytest.raises(ValueError):
        cohort.sector_label(symbol)


def test_retrospective_freeze_does_not_claim_historical_eligibility() -> None:
    cohort = course_cohort(START, AS_OF, FREEZE)
    assert cohort.frozen_at == FREEZE
    assert cohort.start == START
    assert cohort.as_of == AS_OF
    assert cohort.source_reference == "Engineering Economics Project_2026_CSE-481.pdf §5"
    assert cohort.selection_semantics == "study_cohort_not_historical_BIST100_or_BIST30"
    assert cohort.historical_membership_verified is False
    assert cohort.historical_classification_verified is False
    assert cohort.historical_aliases_verified is False
    assert cohort.point_in_time_eligible is False
    document = cohort.to_dict()
    assert json.loads(json.dumps(document)) == document
    assert document["start"] == "2020-01-01"
    assert document["as_of"] == "2020-12-31"
    assert document["frozen_at"] == "2026-11-19T12:00:00+00:00"
    for key in (
        "source_reference",
        "selection_semantics",
        "historical_membership_verified",
        "historical_classification_verified",
        "historical_aliases_verified",
        "point_in_time_eligible",
    ):
        assert document[key] == getattr(cohort, key)
    assert "known_at" not in document
    assert "instrument_id" not in json.dumps(document)
    assert document["members"] == [
        {"symbol": symbol, "sector_label": label} for symbol, label in SOURCE_PAIRS
    ]


def test_freeze_is_immutable_and_export_is_detached() -> None:
    cohort = course_cohort(START, AS_OF, FREEZE)
    with pytest.raises(FrozenInstanceError):
        cohort.start = date(2021, 1, 1)  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        cohort.members[0].sector_label = "Banking"  # type: ignore[misc]
    assert isinstance(cohort.members, tuple)
    document = cohort.to_dict()
    document["members"] = []
    assert len(cohort.members) == 30


def test_digest_is_stable_for_equivalent_utc_instants_and_pins_study_inputs() -> None:
    cohort = course_cohort(START, AS_OF, FREEZE)
    equivalent = FREEZE.astimezone(timezone(timedelta(hours=3)))
    assert course_cohort(START, AS_OF, equivalent).frozen_at.tzinfo is UTC
    assert course_cohort(START, AS_OF, equivalent).digest == cohort.digest
    assert len(cohort.digest) == 64
    assert int(cohort.digest, 16) >= 0
    assert course_cohort(START, AS_OF, FREEZE + timedelta(seconds=1)).digest != cohort.digest
    assert course_cohort(START, AS_OF - timedelta(days=1), FREEZE).digest != cohort.digest
    assert course_cohort(START + timedelta(days=1), AS_OF, FREEZE).digest != cohort.digest


@pytest.mark.parametrize(
    ("start", "as_of", "frozen_at"),
    [
        (AS_OF, START, FREEZE),
        ("2020-01-01", AS_OF, FREEZE),
        (START, "2020-12-31", FREEZE),
        (FREEZE, AS_OF, FREEZE),
        (START, FREEZE, FREEZE),
        (START, AS_OF, datetime(2026, 11, 19)),
        (START, AS_OF, "2026-11-19T12:00:00Z"),
        (START, AS_OF, None),
    ],
)
def test_invalid_dates_and_freeze_instant_are_rejected(
    start: object, as_of: object, frozen_at: object
) -> None:
    with pytest.raises(ValueError):
        course_cohort(start, as_of, frozen_at)  # type: ignore[arg-type]


def test_single_day_study_is_valid() -> None:
    assert course_cohort(AS_OF, AS_OF, FREEZE).start == AS_OF
