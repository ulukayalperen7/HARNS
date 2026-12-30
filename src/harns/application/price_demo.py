"""Disposable registry composition for an explicitly selected real provider alias."""

from datetime import UTC, date, datetime
from uuid import UUID

from harns.application.acquisition import Acquisition, acquire
from harns.data.listings import ListingError, MarketDirectory, bist_directory
from harns.data.yahoo import YahooPrices
from harns.domain.calendar import MarketCalendar
from harns.domain.instruments import AssetClass, InstrumentRegistry, InstrumentSpec, SymbolAlias
from harns.domain.prices import PriceRequest
from harns.domain.reference import DateRange, Provenance


def acquire_selected_price(
    symbol: str,
    start: date,
    end: date,
    index: bool = False,
    *,
    calendar: MarketCalendar | None = None,
    directory: MarketDirectory | None = None,
) -> tuple[UUID, Acquisition]:
    now = datetime.now(UTC)
    registry = InstrumentRegistry()
    directory = directory or bist_directory()
    try:
        listing = None if index else directory.resolve(symbol)
    except ListingError:
        listing = None
    if listing is not None:
        if listing.provider_symbol("yahoo", start, end) != symbol:
            raise ListingError("Use the source ticker effective for these dates.")
        instrument = registry.register(
            listing.spec,
            key="market-directory",
            provenance=Provenance(directory.version, now, now),
            aliases=listing.aliases,
            new_instrument_id=listing.identity,
        )
    else:
        instrument = registry.register(
            InstrumentSpec("XIST", AssetClass.INDEX if index else AssetClass.EQUITY, "TRY"),
            key="cli-selection",
            provenance=Provenance("cli:user-selection", now, now),
            aliases=(SymbolAlias(symbol, DateRange(start, end), "yahoo"),),
        )
    result = acquire(
        registry,
        PriceRequest(instrument.instrument_id, start, end),
        (YahooPrices(),),
        calendar=calendar,
    )
    return instrument.instrument_id, result


def run_price_demo(symbol: str, start: date, end: date, index: bool = False) -> dict[str, object]:
    instrument_id, result = acquire_selected_price(symbol, start, end, index)
    return {
        "symbol": symbol,
        "instrument_id": str(instrument_id),
        "venue": "XIST",
        "provider": result.capture.provider if result.capture else None,
        "bars": len(result.bars),
        "coverage": [str(result.bars[0].session_date), str(result.bars[-1].session_date)]
        if result.bars
        else [],
        "fetched_at": result.capture.fetched_at.isoformat() if result.capture else None,
        "latest_observation": str(result.bars[-1].session_date) if result.bars else None,
        "basis": result.bars[0].basis if result.bars else None,
        "warnings": [item.code for item in result.diagnostics],
        "attempts": [
            {
                "provider": a.provider,
                "outcome": a.outcome,
                "diagnostics": [
                    {
                        "code": d.code,
                        "severity": d.severity,
                        "session_date": d.session_date.isoformat() if d.session_date else None,
                    }
                    for d in a.diagnostics
                ],
            }
            for a in result.attempts
        ],
        "point_in_time_eligible": False,
    }
