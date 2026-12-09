"""Read retained Yahoo historical downloads without mixing close variants."""

import csv
import io
import re
from datetime import date
from decimal import Decimal, InvalidOperation

from harns.domain.calendar import MarketCalendar
from harns.domain.prices import BASIS, PriceBar, PriceRequest

_HEADER = ("Date", "Open", "High", "Low", "Close", "Adj Close", "Volume")
_MAX_BYTES = 2 * 1024 * 1024
_MAX_ROWS = 3700
_NUMBER = re.compile(r"[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]{1,2})?")


def _decimal(value: str, *, zero: bool = False) -> Decimal:
    if len(value) > 64 or _NUMBER.fullmatch(value) is None:
        raise ValueError("invalid historical CSV numeric text")
    try:
        result = Decimal(value)
    except InvalidOperation as error:
        raise ValueError("invalid historical CSV numeric text") from error
    exponent = result.as_tuple().exponent
    if (
        not isinstance(exponent, int)
        or result.adjusted() > 18
        or exponent < -40
        or (not zero and not result)
    ):
        raise ValueError("invalid historical CSV numeric value")
    return result


def read_historical_yahoo_csv(
    payload: bytes,
    request: PriceRequest,
    calendar: MarketCalendar,
) -> tuple[PriceBar, ...]:
    """Accept local equity OHLCV with an operator-reviewed Yahoo column basis."""
    if not payload or len(payload) > _MAX_BYTES:
        raise ValueError("historical CSV size outside bounds")
    if request.basis != BASIS or request.interval != "1d":
        raise ValueError("historical CSV requires a split-adjusted daily equity request")
    if calendar.venue != "XIST" or calendar.timezone != "Europe/Istanbul":
        raise ValueError("historical CSV requires the XIST calendar")
    expected = frozenset(calendar.sessions(request.start, request.end))
    reader = csv.reader(io.StringIO(payload.decode("utf-8-sig"), newline=""), strict=True)
    if tuple(next(reader, ())) != _HEADER:
        raise ValueError("unexpected historical CSV header")
    result: list[PriceBar] = []
    previous: date | None = None
    for row in reader:
        if len(row) != len(_HEADER) or len(result) >= _MAX_ROWS:
            raise ValueError("historical CSV row width or count outside bounds")
        day = date.fromisoformat(row[0])
        if row[0] != day.isoformat():
            raise ValueError("historical CSV requires ISO session dates")
        if day not in expected or (previous is not None and day <= previous):
            raise ValueError("historical CSV has invalid, duplicate or unsorted sessions")
        opening, high, low, close = (_decimal(value) for value in row[1:5])
        _decimal(row[5])
        volume = _decimal(row[6], zero=True)
        if (
            volume != volume.to_integral_value()
            or not low <= min(opening, close) <= max(opening, close) <= high
        ):
            raise ValueError("historical CSV has inconsistent OHLC or invalid share quantity")
        result.append(
            PriceBar(
                request.instrument_id,
                day,
                None,
                calendar.timezone,
                opening,
                high,
                low,
                close,
                volume,
                "TRY",
                "shares",
                request.basis,
            )
        )
        previous = day
    if not result:
        raise ValueError("historical CSV has no bars")
    return tuple(result)
