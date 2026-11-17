"""Quality checks never fill gaps or infer an official trading schedule."""

from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

from harns.domain.prices import PriceBar, PriceRequest
from harns.domain.reference import instant

VERSION = "2"


@dataclass(frozen=True)
class Diagnostic:
    code: str
    severity: str
    session_date: date | None = None


def validate(
    bars: tuple[PriceBar, ...],
    request: PriceRequest,
    currency: str,
    fetched_at: datetime,
    expected_sessions: frozenset[date] | None = None,
) -> tuple[Diagnostic, ...]:
    instant(fetched_at)
    issues = []
    if not bars:
        issues.append(Diagnostic("empty", "error"))
    dates = [bar.session_date for bar in bars]
    if dates != sorted(dates):
        issues.append(Diagnostic("unordered", "error"))
    seen = set()
    for bar in bars:

        def flag(code: str, severity: str = "error", session: date = bar.session_date) -> None:
            issues.append(Diagnostic(code, severity, session))

        if bar.session_date in seen:
            flag("duplicate")
        seen.add(bar.session_date)
        if bar.instrument_id != request.instrument_id:
            flag("instrument_mismatch")
        if not request.start <= bar.session_date < request.end:
            flag("outside_request")
        values = (bar.open, bar.high, bar.low, bar.close)
        if not all(value.is_finite() and value > 0 for value in values):
            flag("invalid_price")
        elif not bar.low <= min(bar.open, bar.close) <= max(bar.open, bar.close) <= bar.high:
            flag("inconsistent_ohlc")
        if bar.volume is None:
            flag("missing_volume", "warning")
        elif not bar.volume.is_finite() or bar.volume < 0:
            flag("invalid_volume")
        if bar.currency != currency or bar.basis != request.basis:
            flag("incompatible_semantics")
        if bar.volume_unit not in {"shares", "provider-index-activity"}:
            flag("unknown_volume_unit")
        if bar.price_unit not in {"quote-per-share", "index-points"}:
            flag("unknown_price_unit")
        for action in (bar.dividend, bar.split):
            if action is not None and (not action.is_finite() or action < 0):
                flag("invalid_corporate_action")
        if bar.session_date >= fetched_at.astimezone(ZoneInfo(bar.timezone)).date():
            flag("possibly_incomplete")
    if expected_sessions is None:
        issues.append(Diagnostic("session_schedule_unverified", "warning"))
        issues.append(Diagnostic("coverage_completeness_unknown", "warning"))
    else:
        for missing in sorted(expected_sessions - seen):
            issues.append(Diagnostic("missing_session", "warning", missing))
        for extra in sorted(seen - expected_sessions):
            issues.append(Diagnostic("unexpected_session", "error", extra))
    issues.extend(
        (
            Diagnostic("publication_time_unknown", "warning"),
            Diagnostic("adjustment_history_unverified", "warning"),
        )
    )
    return tuple(issues)
