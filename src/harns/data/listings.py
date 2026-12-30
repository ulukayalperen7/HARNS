"""Market listing identities and the offline BIST bootstrap directory."""

import json
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from importlib.resources import files
from uuid import UUID, uuid5
from zoneinfo import ZoneInfo

from harns.domain.instruments import AssetClass, InstrumentSpec, SymbolAlias
from harns.domain.reference import DateRange

_NAMESPACE = UUID("71913440-7b60-4e4f-aa88-056b1b36616c")


class ListingError(ValueError):
    """A selectable listing or effective ticker was not resolved."""


@dataclass(frozen=True)
class MarketListing:
    identity: UUID
    symbol: str
    name: str
    sector_label: str
    spec: InstrumentSpec
    timezone: str
    aliases: tuple[SymbolAlias, ...]
    listing_status: str = "listed"
    figi: str | None = None
    observed_tickers: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        ZoneInfo(self.timezone)
        if self.listing_status not in {"listed", "delisted", "unverified"}:
            raise ValueError("Unsupported listing status.")

    def provider_symbol(self, provider: str | None, start: date, end: date) -> str:
        if self.listing_status == "delisted":
            raise ListingError("This listing is delisted. Its saved prices remain available.")
        if self.listing_status == "unverified":
            raise ListingError("Import an authorized listing record before acquiring prices.")
        matches = [
            alias.symbol
            for alias in self.aliases
            if alias.provider == provider
            and alias.effective.contains(start)
            and (alias.effective.end is None or end <= alias.effective.end)
        ]
        if len(matches) != 1:
            raise ListingError(
                "The source has no single verified ticker for this interval. "
                "Choose dates within one ticker assignment."
            )
        return matches[0]

    @property
    def stored_symbols(self) -> tuple[str, ...]:
        # Snapshot symbols are retained verbatim, including earlier listings.
        return tuple(dict.fromkeys(alias.symbol for alias in reversed(self.aliases)))

    @property
    def lookup_symbols(self) -> tuple[str, ...]:
        return (self.symbol, *self.stored_symbols, *self.observed_tickers)

    def public(self) -> dict[str, object]:
        return {
            "symbol": self.symbol,
            "name": self.name,
            "sector_label": self.sector_label,
            "instrument_id": str(self.identity),
            "venue": self.spec.venue,
            "asset_class": self.spec.asset_class.value,
            "currency": self.spec.quote_asset,
            "timezone": self.timezone,
            "listing_status": self.listing_status,
            "ticker_effective_on": next(
                (
                    a.effective.start.isoformat()
                    for a in self.aliases
                    if a.provider is None and a.symbol == self.symbol and a.effective.end is None
                ),
                None,
            ),
            "aliases": list(
                dict.fromkeys(
                    (
                        *(
                            a.symbol
                            for a in self.aliases
                            if a.provider is None and a.symbol != self.symbol
                        ),
                        *self.observed_tickers,
                    )
                )
            ),
        }


@dataclass(frozen=True)
class MarketDirectory:
    version: str
    reviewed_on: date
    sources: tuple[str, ...]
    listings: tuple[MarketListing, ...]

    def resolve(self, query: str) -> MarketListing:
        query = query.strip().upper()
        matches = [
            item
            for item in self.listings
            if query == str(item.identity).upper() or query in item.lookup_symbols
        ]
        if len(matches) != 1:
            if matches:
                raise ListingError("This ticker is ambiguous. Select a specific instrument.")
            raise ListingError("No instrument matches. Search online or import a listing update.")
        return matches[0]


@lru_cache(maxsize=1)
def bist_directory() -> MarketDirectory:
    raw = json.loads(files("harns.data").joinpath("bist_listings.json").read_text(encoding="utf-8"))
    listings = []
    for symbol, name, sector in raw["equities"]:
        previous = raw["renames"].get(symbol)
        assignments = [(symbol, DateRange(date.min, None))]
        if previous is not None:
            former, effective = previous
            start = date.fromisoformat(effective)
            assignments = [(former, DateRange(date.min, start)), (symbol, DateRange(start, None))]
        aliases = tuple(
            alias
            for code, effective in assignments
            for alias in (
                SymbolAlias(code, effective),
                SymbolAlias(f"{code}.IS", effective, "yahoo"),
            )
        )
        listings.append(
            MarketListing(
                uuid5(_NAMESPACE, f"XIST:equity:{assignments[0][0]}"),
                symbol,
                name,
                sector,
                InstrumentSpec("XIST", AssetClass.EQUITY, "TRY"),
                "Europe/Istanbul",
                aliases,
            )
        )
    for symbol, name, sector, retired in raw["delisted"]:
        coverage = DateRange(date.min, date.fromisoformat(retired))
        listings.append(
            MarketListing(
                uuid5(_NAMESPACE, f"XIST:equity:{symbol}"),
                symbol,
                name,
                sector,
                InstrumentSpec("XIST", AssetClass.EQUITY, "TRY"),
                "Europe/Istanbul",
                (SymbolAlias(symbol, coverage), SymbolAlias(f"{symbol}.IS", coverage, "yahoo")),
                "delisted",
            )
        )
    if len({listing.symbol for listing in listings}) != len(listings):
        raise ValueError("Duplicate BIST directory symbol.")
    return MarketDirectory(
        raw["version"],
        date.fromisoformat(raw["reviewed_on"]),
        tuple(raw["sources"]),
        tuple(listings),
    )
