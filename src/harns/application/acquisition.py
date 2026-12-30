"""Bounded retries and whole-response fallback; never splice providers or bases."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from time import sleep

from harns.data.normalization import VERSION as NORMALIZATION_VERSION
from harns.data.normalization import NormalizationError, normalize
from harns.data.providers import Capture, PriceProvider, ProviderError
from harns.data.validation import VERSION as VALIDATION_VERSION
from harns.data.validation import Diagnostic, validate
from harns.domain.calendar import MarketCalendar
from harns.domain.instruments import AssetClass, InstrumentRegistry
from harns.domain.prices import PriceBar, PriceRequest


@dataclass(frozen=True)
class Attempt:
    provider: str
    outcome: str
    capture: Capture | None = None
    diagnostics: tuple[Diagnostic, ...] = ()


@dataclass(frozen=True)
class Acquisition:
    bars: tuple[PriceBar, ...]
    capture: Capture | None
    diagnostics: tuple[Diagnostic, ...]
    attempts: tuple[Attempt, ...]
    normalization_version: str = NORMALIZATION_VERSION
    validation_version: str = VALIDATION_VERSION
    venue: str | None = None
    calendar_json: str | None = None
    quote_asset: str | None = None
    derivation_json: str | None = None


def acquire(
    registry: InstrumentRegistry,
    request: PriceRequest,
    providers: tuple[PriceProvider, ...],
    *,
    timeout: float = 10,
    retries: int = 1,
    backoff: float = 0.25,
    calendar: MarketCalendar | None = None,
    normalizer: Callable[[Capture], tuple[PriceBar, ...]] = normalize,
    normalization_version: str = NORMALIZATION_VERSION,
) -> Acquisition:
    if (
        type(retries) is not int
        or not 0 < timeout <= 120
        or not 0 <= retries <= 3
        or not 0 <= backoff <= 5
    ):
        raise ValueError("invalid bounded transport policy")
    instrument = registry.get(request.instrument_id)
    expected_sessions = None
    calendar_json = None
    if calendar is not None:
        if calendar.venue != instrument.spec.venue:
            raise ValueError("calendar venue does not match requested instrument")
        expected_sessions = frozenset(calendar.sessions(request.start, request.end))
        calendar_json = json.dumps(
            {"document": calendar.to_dict(), "digest": calendar.digest},
            sort_keys=True,
            separators=(",", ":"),
        )
    attempts = []
    for provider in providers:
        caps = provider.capabilities
        if (
            instrument.spec.venue not in caps.venues
            or instrument.spec.asset_class not in caps.assets
            or request.interval not in caps.intervals
            or request.basis != caps.basis
        ):
            attempts.append(Attempt(provider.name, "incompatible_capability"))
            continue
        aliases = [
            a
            for a in instrument.aliases
            if a.provider == provider.name
            and a.effective.start <= request.start
            and (a.effective.end is None or a.effective.end >= request.end)
        ]
        if len(aliases) != 1:
            attempts.append(Attempt(provider.name, "missing_or_ambiguous_range_alias"))
            continue
        for retry in range(retries + 1):
            try:
                capture = provider.fetch(aliases[0].symbol, request, timeout)
            except ProviderError as error:
                attempts.append(Attempt(provider.name, str(error)))
                if error.retryable and str(error) != "rate_limit" and retry < retries:
                    sleep(backoff * 2**retry)
                    continue
                break
            if (
                capture.provider != provider.name
                or capture.request != request
                or capture.symbol != aliases[0].symbol
                or capture.fetched_at.utcoffset() is None
            ):
                attempts.append(Attempt(provider.name, "capture_identity_mismatch", capture))
                break
            try:
                expected_units = (
                    ("index-points", "provider-index-activity")
                    if instrument.spec.asset_class == AssetClass.INDEX
                    else ("quote-per-share", "shares")
                )
                if (capture.price_unit, capture.volume_unit) != expected_units:
                    attempts.append(Attempt(provider.name, "instrument_unit_mismatch", capture))
                    break
                if calendar is not None and capture.timezone != calendar.timezone:
                    attempts.append(Attempt(provider.name, "calendar_timezone_mismatch", capture))
                    break
                bars = normalizer(capture)
                diagnostics = validate(
                    bars,
                    request,
                    instrument.spec.quote_asset,
                    capture.fetched_at,
                    expected_sessions,
                )
                if calendar is not None:
                    diagnostics += (
                        Diagnostic("exceptional_closures_unverified", "warning"),
                        Diagnostic("session_close_time_unverified", "warning"),
                    )
            except NormalizationError as error:
                attempts.append(
                    Attempt(
                        provider.name,
                        "invalid_response:missing_ohlc",
                        capture,
                        (Diagnostic("missing_ohlc", "error", error.session_date),),
                    )
                )
                break
            except (ValueError, KeyError, TypeError) as error:
                attempts.append(
                    Attempt(provider.name, f"invalid_response:{type(error).__name__}", capture)
                )
                break
            if any(item.severity == "error" for item in diagnostics):
                attempts.append(
                    Attempt(
                        provider.name,
                        "quality_rejected:"
                        + ",".join(item.code for item in diagnostics if item.severity == "error"),
                        capture,
                        diagnostics,
                    )
                )
                break
            attempts.append(Attempt(provider.name, "selected", capture))
            return Acquisition(
                bars,
                capture,
                diagnostics,
                tuple(attempts),
                normalization_version=normalization_version,
                venue=instrument.spec.venue,
                calendar_json=calendar_json,
                quote_asset=instrument.spec.quote_asset,
            )
    return Acquisition(
        (),
        None,
        (),
        tuple(attempts),
        normalization_version=normalization_version,
        venue=instrument.spec.venue,
        calendar_json=calendar_json,
        quote_asset=instrument.spec.quote_asset,
    )
