"""Dated listing updates from authorized exports and discovery from OpenFIGI."""

import csv
import io
import json
import re
from dataclasses import dataclass, replace
from datetime import date
from hashlib import sha256
from http.client import HTTPException
from uuid import uuid5

from harns.data.listings import _NAMESPACE, ListingError, MarketListing
from harns.data.providers import read_provider_response
from harns.domain.instruments import AssetClass, InstrumentSpec, SymbolAlias, validate_isin
from harns.domain.reference import DateRange

OPENFIGI_SOURCE = "https://api.openfigi.com/v3/search"
MAX_REGISTRY_BYTES = 512 * 1024
_TICKER = re.compile(r"[A-Z0-9]{2,12}")
_FIGI = re.compile(r"[B-DF-HJ-NP-TV-Z]{2}G[B-DF-HJ-NP-TV-Z0-9]{8}[0-9]")
_COLUMNS = ("ISIN", "FIGI", "Ticker", "Name", "Status", "EffectiveDate", "PreviousTicker")


@dataclass(frozen=True)
class ListingUpdate:
    symbol: str
    name: str
    status: str
    effective: date | None
    isin: str | None
    figi: str | None
    previous_ticker: str | None = None

    def __post_init__(self) -> None:
        if (
            not _TICKER.fullmatch(self.symbol)
            or not 1 <= len(self.name) <= 160
            or not self.name.isprintable()
            or (self.figi is not None and not _FIGI.fullmatch(self.figi))
            or (self.isin is None and self.figi is None)
            or (self.previous_ticker is not None and not _TICKER.fullmatch(self.previous_ticker))
        ):
            raise ListingError("A listing update needs a valid ticker, name and ISIN or FIGI.")
        if self.isin is not None:
            validate_isin(self.isin)

    def apply(self, existing: MarketListing | None) -> MarketListing:
        # OpenFIGI provides identifiers and display names, with no authoritative listing dates.
        if existing is not None and self.status == "unverified":
            return existing
        assert self.effective is not None or self.status == "unverified"
        identity_key = self.isin or self.figi
        assert identity_key is not None
        spec = InstrumentSpec(
            "XIST",
            AssetClass.EQUITY,
            "TRY",
            isin=self.isin or (existing.spec.isin if existing else None),
        )
        aliases = list(existing.aliases) if existing else []
        observed = existing.observed_tickers if existing else ()
        if existing and existing.listing_status == "unverified" and existing.symbol != self.symbol:
            observed = (*observed, existing.symbol)
        if self.effective is not None and (
            existing is None
            or existing.symbol != self.symbol
            or existing.listing_status != self.status
        ):
            for index, alias in enumerate(aliases):
                if alias.effective.end is None:
                    if alias.effective.start >= self.effective:
                        raise ListingError(
                            "A listing change must follow the previous effective date."
                        )
                    aliases[index] = replace(
                        alias, effective=DateRange(alias.effective.start, self.effective)
                    )
            if self.status == "listed":
                aliases.extend(
                    (
                        SymbolAlias(self.symbol, DateRange(self.effective, None)),
                        SymbolAlias(f"{self.symbol}.IS", DateRange(self.effective, None), "yahoo"),
                    )
                )
        return MarketListing(
            existing.identity if existing else uuid5(_NAMESPACE, f"XIST:equity:{identity_key}"),
            self.symbol,
            self.name,
            existing.sector_label if existing else "",
            spec,
            "Europe/Istanbul",
            tuple(aliases),
            self.status,
            self.figi or (existing.figi if existing else None),
            observed,
        )


def read_listing_updates(raw: bytes, source_date: date) -> tuple[ListingUpdate, ...]:
    if not 1 <= len(raw) <= MAX_REGISTRY_BYTES:
        raise ListingError("Choose a listing CSV up to 512 KiB.")
    try:
        rows = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        if tuple(next(rows, ())) != _COLUMNS:
            raise ListingError("The listing CSV header does not match the documented format.")
        result = []
        for isin, figi, ticker, name, status, effective_date, previous in rows:
            effective = date.fromisoformat(effective_date)
            if status not in {"listed", "delisted"} or effective > source_date:
                raise ListingError("Use explicit listing statuses and dates covered by the source.")
            result.append(
                ListingUpdate(
                    ticker, name, status, effective, isin or None, figi or None, previous or None
                )
            )
    except ListingError:
        raise
    except (ValueError, csv.Error):
        raise ListingError(
            "Check the listing CSV encoding, dates, identifiers and columns."
        ) from None
    if not result:
        raise ListingError("The update contains no listing records.")
    return tuple(result)


def openfigi_discovery(query: str) -> tuple[str, tuple[ListingUpdate, ...], bool]:
    """Read one bounded results page. More specific searches can narrow larger result sets."""
    try:
        status, body = read_provider_response(
            "api.openfigi.com",
            "/v3/search",
            timeout=8,
            limit=MAX_REGISTRY_BYTES,
            body=json.dumps(
                {"query": query, "micCode": "XIST", "securityType2": "Common Stock"}
            ).encode(),
        )
        if status == 429:
            raise ListingError("Instrument search is rate-limited. Try again in a minute.")
        if status == 404:
            return sha256(b"no matches").hexdigest(), (), False
        if status != 200:
            raise ValueError("OpenFIGI search failed.")
        return _read_discoveries(body)
    except ListingError:
        raise
    except (OSError, HTTPException, ValueError, KeyError, TypeError):
        raise ListingError(
            "Online instrument search is unavailable. Saved listings are still available."
        ) from None


def _read_discoveries(raw: bytes) -> tuple[str, tuple[ListingUpdate, ...], bool]:
    response = json.loads(raw)
    if not isinstance(response, dict) or not isinstance(response.get("data"), list):
        raise ValueError("Expected OpenFIGI search data.")
    result = []
    for row in response["data"]:
        if not isinstance(row, dict):
            raise ValueError("Invalid OpenFIGI row.")
        if (
            row.get("exchCode") != "TI"
            or row.get("securityType2") != "Common Stock"
            or row.get("marketSector") != "Equity"
            or not isinstance(row.get("ticker"), str)
            or not _TICKER.fullmatch(row["ticker"])
        ):
            continue
        if not isinstance(row.get("name"), str) or not isinstance(row.get("figi"), str):
            raise ValueError("Invalid OpenFIGI identity.")
        result.append(
            ListingUpdate(row["ticker"], row["name"], "unverified", None, None, row["figi"])
        )
    return sha256(raw).hexdigest(), tuple(result), bool(response.get("next"))
