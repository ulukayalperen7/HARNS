"""Ingest user-authorized daily prices without external or implicit data access."""

import csv
import json
from collections.abc import Callable
from datetime import datetime

from harns.application.acquisition import Acquisition, Attempt, acquire
from harns.data.historical_price_csv import read_market_csv
from harns.data.listings import MarketListing
from harns.data.providers import Capture
from harns.data.twelve_data import PRICE_NORMALIZATION, TwelveDataPrices, normalize_twelve_data
from harns.data.validation import Diagnostic, validate
from harns.domain.calendar import MarketCalendar
from harns.domain.instruments import InstrumentRegistry, SymbolAlias
from harns.domain.prices import PriceRequest
from harns.domain.reference import DateRange, Provenance


class MarketDataError(ValueError):
    """A local, user-actionable acquisition error."""


def acquire_licensed_prices(
    listing: MarketListing,
    request: PriceRequest,
    calendar: MarketCalendar,
    *,
    key: Callable[[], str],
    now: datetime,
    registry_edition: str,
) -> Acquisition:
    provider = TwelveDataPrices(
        key, listing.spec, listing.timezone, request.basis, registry_edition
    )
    registry = InstrumentRegistry()
    ticker = listing.provider_symbol(None, request.start, request.end)
    registry.register(
        listing.spec,
        key="market-registry",
        provenance=Provenance(registry_edition, now, now),
        aliases=(
            SymbolAlias(f"{ticker}.IS", DateRange(request.start, request.end), provider.name),
        ),
        new_instrument_id=listing.identity,
    )
    return acquire(
        registry,
        request,
        (provider,),
        calendar=calendar,
        timeout=10,
        retries=0,
        normalizer=normalize_twelve_data,
        normalization_version=PRICE_NORMALIZATION,
    )


def import_daily_prices(
    raw: bytes,
    request: PriceRequest,
    calendar: MarketCalendar,
    *,
    symbol: str,
    currency: str,
    source: str,
    retrieved_at: datetime,
    listing_version: str,
) -> Acquisition:
    try:
        bars = read_market_csv(raw, request, calendar, currency)
    except (ValueError, csv.Error):
        raise MarketDataError(
            "The file needs unique, ordered trading dates and valid daily OHLC and share volume."
        ) from None
    diagnostics = validate(
        bars,
        request,
        currency,
        retrieved_at,
        frozenset(calendar.sessions(request.start, request.end)),
    )
    if any(issue.severity == "error" for issue in diagnostics):
        raise MarketDataError("The file failed daily price validation. No prices were saved.")
    diagnostics += (
        Diagnostic("user_declared_source_and_price_basis", "warning"),
        Diagnostic("exceptional_closures_unverified", "warning"),
    )
    capture = Capture(
        "local-csv",
        source,
        "1",
        "stdlib-csv",
        symbol,
        request,
        retrieved_at,
        currency,
        calendar.timezone,
        raw,
        (("listing_version", listing_version),),
    )
    return Acquisition(
        bars,
        capture,
        diagnostics,
        (Attempt(capture.provider, "selected", capture),),
        normalization_version="market-daily-csv:1",
        venue=calendar.venue,
        calendar_json=json.dumps({"document": calendar.to_dict(), "digest": calendar.digest}),
        quote_asset=currency,
    )
