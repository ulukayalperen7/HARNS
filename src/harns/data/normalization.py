"""Explicit normalization of the labeled, JSON library-capture format v1."""

import json
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from harns.data.providers import Capture
from harns.domain.prices import PriceBar

VERSION = "1"


def normalize(capture: Capture) -> tuple[PriceBar, ...]:
    rows = json.loads(capture.payload)
    if not isinstance(rows, list):
        raise ValueError("capture must contain a row list")
    result = []
    for row in rows:

        def number(key: str, row: dict[str, object] = row) -> Decimal | None:
            value = row.get(key)
            if value is None:
                return None
            if isinstance(value, bool):
                raise ValueError(f"invalid numeric field: {key}")
            try:
                return Decimal(str(value))
            except InvalidOperation as error:
                raise ValueError(f"invalid numeric field: {key}") from error

        prices = [number(key) for key in ("Open", "High", "Low", "Close")]
        if any(value is None for value in prices):
            raise ValueError("missing OHLC")
        opening, high, low, close = prices
        assert opening is not None and high is not None and low is not None and close is not None
        label = datetime.fromisoformat(row["label"])
        if label.utcoffset() is None or label.time().isoformat() != "00:00:00":
            raise ValueError("daily label must be timezone-aware local midnight")
        if label.astimezone(ZoneInfo(capture.timezone)).isoformat() != label.isoformat():
            raise ValueError("label disagrees with market timezone")
        result.append(
            PriceBar(
                capture.request.instrument_id,
                date.fromisoformat(str(label.date())),
                None,
                capture.timezone,
                opening,
                high,
                low,
                close,
                number("Volume"),
                capture.currency,
                capture.volume_unit,
                capture.request.basis,
                dividend=number("Dividends"),
                split=number("Stock Splits"),
                price_unit=capture.price_unit,
            )
        )
    return tuple(result)
