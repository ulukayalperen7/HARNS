"""Published daily euro reference rates from the ECB's public SDMX API."""

import csv
import io
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from http.client import HTTPException
from time import monotonic
from urllib.parse import urlencode

from harns.data.historical_price_csv import _decimal
from harns.data.providers import read_provider_response

ECB_HOST = "data-api.ecb.europa.eu"
ECB_SOURCE = "European Central Bank"
ECB_CATALOG_URL = f"https://{ECB_HOST}/service/data/EXR/D..EUR.SP00.A"
ECB_TIMEZONE = "Europe/Berlin"
FX_DATASET = "ecb_reference_rates"
_CURRENCY = re.compile(r"[A-Z]{3}")
_MAX_BYTES = 1024 * 1024
_FIELDS = {
    "KEY",
    "FREQ",
    "CURRENCY",
    "CURRENCY_DENOM",
    "EXR_TYPE",
    "EXR_SUFFIX",
    "TIME_PERIOD",
    "OBS_VALUE",
    "OBS_STATUS",
    "OBS_CONF",
    "UNIT",
    "UNIT_MULT",
    "TITLE",
}


class EcbDataError(ValueError):
    """A user-facing ECB request or data-quality failure."""


@dataclass(frozen=True)
class ReferenceListing:
    currency: str
    title: str
    latest: date


def series_key(currency: str) -> str:
    if _CURRENCY.fullmatch(currency) is None or currency == "EUR":
        raise EcbDataError("Select a currency from the ECB directory.")
    return f"D.{currency}.EUR.SP00.A"


def series_url(currency: str) -> str:
    return f"https://{ECB_HOST}/service/data/EXR/{series_key(currency)}"


def _rows(raw: bytes) -> list[dict[str, str]]:
    if not raw:
        return []
    if len(raw) > _MAX_BYTES:
        raise EcbDataError("The ECB response exceeded the size limit.")
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        names = reader.fieldnames or []
        if len(set(names)) != len(names) or not _FIELDS.issubset(names):
            raise ValueError
        rows = list(reader)
        if any(None in row or any(value is None for value in row.values()) for row in rows):
            raise ValueError
    except (ValueError, csv.Error):
        raise EcbDataError("The ECB returned an invalid CSV schema.") from None
    return rows


def _observation(row: dict[str, str], currency: str) -> tuple[date, Decimal] | None:
    identity = (
        "KEY",
        "FREQ",
        "CURRENCY",
        "CURRENCY_DENOM",
        "EXR_TYPE",
        "EXR_SUFFIX",
        "UNIT",
        "UNIT_MULT",
    )
    expected = ("EXR." + series_key(currency), "D", currency, "EUR", "SP00", "A", currency, "0")
    if tuple(row[key] for key in identity) != expected or row["OBS_CONF"] != "F":
        raise EcbDataError("The ECB response has incompatible series, units or access status.")
    if row["OBS_STATUS"] == "M" and not row["OBS_VALUE"]:
        return None
    if row["OBS_STATUS"] != "A":
        raise EcbDataError("The ECB returned an observation with an unsupported quality flag.")
    try:
        day = date.fromisoformat(row["TIME_PERIOD"])
        if day.isoformat() != row["TIME_PERIOD"]:
            raise ValueError
        return day, _decimal(row["OBS_VALUE"])
    except ValueError:
        raise EcbDataError("The ECB returned an invalid observation date or rate.") from None


def read_ecb_catalog(raw: bytes, cutoff: date) -> tuple[ReferenceListing, ...]:
    listings: dict[str, ReferenceListing] = {}
    for row in _rows(raw):
        if row["OBS_CONF"] != "F":
            # Some historical series omit the public-use flag. Only admit explicit free rows.
            continue
        currency = row["CURRENCY"]
        observation = _observation(row, currency)
        if observation is None:
            continue
        day, _ = observation
        title = row["TITLE"].strip()
        if (
            day > cutoff
            or currency in listings
            or not 1 <= len(title) <= 200
            or not title.isprintable()
        ):
            raise EcbDataError("The ECB directory contained invalid or duplicate listings.")
        listings[currency] = ReferenceListing(currency, title, day)
    if not listings:
        raise EcbDataError(
            "No reference-rate listings were returned. Saved listings remain available."
        )
    return tuple(sorted(listings.values(), key=lambda listing: listing.currency))


def read_ecb_rates(
    raw: bytes, currency: str, start: date, end: date
) -> tuple[tuple[date, Decimal], ...]:
    result: dict[date, Decimal] = {}
    for row in _rows(raw):
        observation = _observation(row, currency)
        if observation is None:
            continue
        day, value = observation
        if not start <= day <= end or day in result:
            raise EcbDataError("The ECB returned a duplicate or out-of-range observation.")
        result[day] = value
    return tuple(sorted(result.items()))


class EcbReferenceRates:
    """Scalar reference-rate provider. Its responses contain neither OHLC nor volume."""

    def __init__(self) -> None:
        self._cooldown = 0.0

    def discover(self) -> bytes:
        return self._read("D..EUR.SP00.A", {"lastNObservations": "1"})

    def fetch(self, currency: str, start: date, end: date) -> bytes:
        return self._read(
            series_key(currency),
            {"startPeriod": start.isoformat(), "endPeriod": end.isoformat()},
            allow_empty=True,
        )

    def _read(self, key: str, parameters: dict[str, str], *, allow_empty: bool = False) -> bytes:
        if monotonic() < self._cooldown:
            raise EcbDataError("The ECB data service is rate-limited. Try again later.")
        path = f"/service/data/EXR/{key}?" + urlencode(parameters | {"format": "csvdata"})
        try:
            status, raw = read_provider_response(
                ECB_HOST,
                path,
                timeout=12,
                limit=_MAX_BYTES,
                accept="text/csv",
            )
        except (OSError, ValueError, HTTPException):
            raise EcbDataError(
                "The ECB data service is unavailable. Open saved rates or retry later."
            ) from None
        if status == 429:
            self._cooldown = monotonic() + 60
            raise EcbDataError("The ECB data service is rate-limited. Try again later.")
        if status == 200 or (status == 404 and allow_empty):
            return raw
        raise EcbDataError("The ECB data service is unavailable. Open saved rates or retry later.")
