"""Synthetic provider simulator: no network or real financial claims."""

import json
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from harns.application.acquisition import acquire
from harns.data.normalization import normalize
from harns.data.providers import Capabilities, Capture, ProviderError
from harns.data.validation import validate
from harns.domain.instruments import AssetClass, InstrumentRegistry, InstrumentSpec, SymbolAlias
from harns.domain.prices import PriceRequest
from harns.domain.reference import DateRange, Provenance

NOW = datetime(2026, 11, 17, tzinfo=UTC)


class Simulator:
    capabilities = Capabilities(frozenset({"XIST"}), frozenset({AssetClass.EQUITY}))

    def __init__(self, name: str = "sim", failure: bool = False) -> None:
        self.name = name
        self.failure = failure
        self.calls = 0

    def fetch(self, symbol: str, request: PriceRequest, timeout: float) -> Capture:
        self.calls += 1
        if self.failure:
            raise ProviderError("timeout", retryable=True)
        rows = [
            {
                "label": "2026-11-02T00:00:00+03:00",
                "Open": 10,
                "High": 12,
                "Low": 9,
                "Close": 11,
                "Volume": 100,
                "Dividends": 0,
                "Stock Splits": 0,
            }
        ]
        return Capture(
            self.name,
            "synthetic",
            "1",
            "fixture",
            symbol,
            request,
            NOW,
            "TRY",
            "Europe/Istanbul",
            json.dumps(rows).encode(),
            (),
        )


def setup() -> tuple[InstrumentRegistry, PriceRequest]:
    registry = InstrumentRegistry()
    instrument = registry.register(
        InstrumentSpec("XIST", AssetClass.EQUITY, "TRY"),
        key="fixture",
        provenance=Provenance("synthetic", NOW, NOW),
        aliases=tuple(
            SymbolAlias("SYN.IS", DateRange(date(2020, 1, 1)), name) for name in ("sim", "backup")
        ),
    )
    return registry, PriceRequest(instrument.instrument_id, date(2026, 11, 1), date(2026, 11, 4))


def test_success_provenance_and_idempotent_normalization() -> None:
    registry, request = setup()
    result = acquire(registry, request, (Simulator(),))
    assert result.capture is not None
    assert result.bars == normalize(result.capture) == normalize(result.capture)
    assert len(result.capture.digest) == 64
    assert result.capture.request.end == date(2026, 11, 4)
    assert result.bars[0].close == Decimal(11)
    assert result.bars[0].known_at is None
    assert not result.bars[0].visible(NOW, adjustment_verified=True)
    assert result.attempts[-1].outcome == "selected"


def test_retry_and_fallback_preserve_reasons() -> None:
    registry, request = setup()
    first = Simulator(failure=True)
    result = acquire(registry, request, (first, Simulator("backup")), backoff=0)
    assert first.calls == 2
    assert [a.outcome for a in result.attempts] == ["timeout", "timeout", "selected"]
    assert result.capture is not None and result.capture.provider == "backup"


def test_incompatible_fallback_and_alias_rejection() -> None:
    registry, request = setup()
    provider = Simulator()
    provider.capabilities = replace(provider.capabilities, basis="total-return")
    result = acquire(registry, request, (provider, Simulator("unknown")))
    assert not result.bars
    assert provider.calls == 0
    assert [a.outcome for a in result.attempts] == [
        "incompatible_capability",
        "missing_or_ambiguous_range_alias",
    ]


@pytest.mark.parametrize(
    "field,value,code",
    [
        ("high", Decimal(5), "inconsistent_ohlc"),
        ("close", Decimal("NaN"), "invalid_price"),
        ("volume", Decimal(-1), "invalid_volume"),
        ("currency", "USD", "incompatible_semantics"),
    ],
)
def test_quality_errors(field: str, value: object, code: str) -> None:
    _, request = setup()
    capture = Simulator().fetch("SYN.IS", request, 10)
    bar = normalize(capture)[0]
    altered = replace(bar, **{field: value})  # type: ignore[arg-type]
    assert code in {d.code for d in validate((altered,), request, "TRY", NOW)}


def test_duplicates_gaps_and_partial_coverage() -> None:
    _, request = setup()
    bar = normalize(Simulator().fetch("SYN.IS", request, 10))[0]
    issues = validate(
        (bar, bar), request, "TRY", NOW, frozenset({date(2026, 11, 2), date(2026, 11, 3)})
    )
    assert {"duplicate", "missing_session"} <= {d.code for d in issues}


def test_timezone_missing_fields_and_future_visibility() -> None:
    _, request = setup()
    capture = Simulator().fetch("SYN.IS", request, 10)
    with pytest.raises(ValueError, match="timezone-aware"):
        normalize(replace(capture, payload=capture.payload.replace(b"+03:00", b"")))
    with pytest.raises(ValueError, match="missing OHLC"):
        normalize(replace(capture, payload=capture.payload.replace(b'"Open": 10', b'"Open": null')))
    bar = replace(normalize(capture)[0], timestamp=NOW, known_at=NOW)
    assert bar.visible(NOW, adjustment_verified=True)
    assert not bar.visible(datetime(2026, 11, 16, tzinfo=UTC), adjustment_verified=True)
    assert not bar.visible(NOW)


def test_exclusive_range_and_bounded_policy() -> None:
    registry, request = setup()
    with pytest.raises(ValueError):
        replace(request, end=request.start)
    with pytest.raises(ValueError):
        acquire(registry, request, (), retries=10)


def test_invalid_provider_data_falls_back_and_retains_capture() -> None:
    registry, request = setup()

    class Invalid(Simulator):
        def fetch(self, symbol: str, request: PriceRequest, timeout: float) -> Capture:
            capture = super().fetch(symbol, request, timeout)
            return replace(capture, payload=capture.payload.replace(b'"High": 12', b'"High": 1'))

    result = acquire(registry, request, (Invalid(), Simulator("backup")))
    assert result.attempts[0].outcome.startswith("quality_rejected")
    assert result.attempts[0].capture is not None
    assert result.capture is not None and result.capture.provider == "backup"


def test_basis_incompatibility_is_never_called() -> None:
    registry, request = setup()
    provider = Simulator()
    provider.capabilities = replace(provider.capabilities, basis="total-return")
    result = acquire(registry, request, (provider,))
    assert provider.calls == 0
    assert result.capture is None
    assert result.attempts[0].outcome == "incompatible_capability"


def test_alias_must_span_entire_request_and_missing_is_explicit() -> None:
    registry, request = setup()
    result = acquire(registry, replace(request, start=date(2019, 1, 1)), (Simulator(),))
    assert result.attempts[0].outcome == "missing_or_ambiguous_range_alias"


def test_order_and_incomplete_bar_rejection() -> None:
    _, request = setup()
    bar = normalize(Simulator().fetch("SYN.IS", request, 10))[0]
    later = replace(bar, session_date=date(2026, 11, 3))
    assert "unordered" in {d.code for d in validate((later, bar), request, "TRY", NOW)}
    future = replace(bar, session_date=NOW.date())
    assert "possibly_incomplete" in {d.code for d in validate((future,), request, "TRY", NOW)}


def test_explicit_calendar_records_missing_session_and_venue() -> None:
    import json

    from harns.data.bist_calendar import bist_calendar

    registry, request = setup()
    result = acquire(registry, request, (Simulator(),), calendar=bist_calendar())
    assert result.capture is not None
    assert result.venue == "XIST"
    assert result.calendar_json is not None
    assert json.loads(result.calendar_json)["digest"] == bist_calendar().digest
    missing = [item for item in result.diagnostics if item.code == "missing_session"]
    assert [item.session_date for item in missing] == [date(2026, 11, 3)]
    assert "session_schedule_unverified" not in {item.code for item in result.diagnostics}
    assert {"exceptional_closures_unverified", "session_close_time_unverified"} <= {
        item.code for item in result.diagnostics
    }


def test_calendar_venue_or_coverage_mismatch_stops_before_network() -> None:
    from harns.data.bist_calendar import bist_calendar
    from harns.domain.calendar import CalendarCoverageError

    registry, request = setup()
    provider = Simulator()
    with pytest.raises(ValueError, match="venue"):
        acquire(registry, request, (provider,), calendar=replace(bist_calendar(), venue="XOTHER"))
    with pytest.raises(CalendarCoverageError):
        acquire(
            registry,
            replace(request, start=date(2023, 12, 1)),
            (provider,),
            calendar=bist_calendar(),
        )
    assert provider.calls == 0


def test_unexpected_weekend_bar_is_rejected_by_declared_calendar() -> None:
    from harns.data.bist_calendar import bist_calendar

    registry, request = setup()

    class Weekend(Simulator):
        def fetch(self, symbol: str, request: PriceRequest, timeout: float) -> Capture:
            capture = super().fetch(symbol, request, timeout)
            return replace(capture, payload=capture.payload.replace(b"2026-11-02", b"2026-11-01"))

    result = acquire(registry, request, (Weekend(),), calendar=bist_calendar())
    assert result.capture is None
    assert "unexpected_session" in {item.code for item in result.attempts[0].diagnostics}
