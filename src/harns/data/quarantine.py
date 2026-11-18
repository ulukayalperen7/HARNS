"""Explicit null-OHLC row exclusions; source bytes are never repaired or replaced."""

import json
from dataclasses import dataclass, replace
from datetime import date

from harns.data.normalization import NormalizationError, normalize
from harns.data.providers import Capture
from harns.domain.prices import PriceBar


@dataclass(frozen=True)
class RowExclusion:
    source_row_index: int
    session_date: date
    missing_fields: tuple[str, ...]
    reason: str = "missing_ohlc"


@dataclass(frozen=True)
class QuarantinedPrices:
    bars: tuple[PriceBar, ...]
    exclusions: tuple[RowExclusion, ...]
    source_row_count: int


def quarantine_rows(capture: Capture) -> QuarantinedPrices:
    rows = json.loads(capture.payload)
    if not isinstance(rows, list):
        raise ValueError("capture must contain a row list")
    bars, exclusions = [], []
    previous: date | None = None
    for index, row in enumerate(rows):
        single = replace(capture, payload=json.dumps([row], allow_nan=False).encode())
        try:
            bar = normalize(single)[0]
            day = bar.session_date
            bars.append(bar)
        except NormalizationError as error:
            if error.code != "missing OHLC" or error.session_date is None:
                raise
            day = error.session_date
            exclusions.append(
                RowExclusion(
                    index,
                    day,
                    tuple(key for key in ("Open", "High", "Low", "Close") if row.get(key) is None),
                )
            )
        if previous is not None and day <= previous:
            raise ValueError("source session labels must be unique and ordered")
        previous = day
    return QuarantinedPrices(tuple(bars), tuple(exclusions), len(rows))
